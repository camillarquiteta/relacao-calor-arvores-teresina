import html
import json
from pathlib import Path

import folium
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Sombra é privilégio? — Teresina-PI",
    page_icon="🌳",
    layout="wide",
)

DATA_DIR = Path("data-processed")
ASSETS_DIR = Path("assets")

# Paletas coerentes em duas famílias:
# - Calor / Prioridade: divergente térmico (azul → amarelo → vermelho) e quente (amarelo → vermelho)
# - Verde / Acesso e Renda: verdes e azuis suaves (mesma ponta fria da escala térmica)
ESCALA_CALOR = "RdYlBu_r"
ESCALA_VERDE = "YlGn"
ESCALA_RENDA = "PuBu"
ESCALA_PRIORIDADE = "YlOrRd"

COR_DESTAQUE = "#1F2933"
COR_NEUTRA = "#CBD2D9"

# Estilo leve só para as caixas de leitura rápida e legendas dos mapas raster
st.markdown(
    """
    <style>
      .resumo-box {
        background-color: #F4F7F5;
        border-left: 4px solid #2E6F4E;
        padding: 0.85rem 1.1rem;
        border-radius: 6px;
        margin: 0.4rem 0 1.0rem 0;
        color: #1F2933;
        font-size: 0.96rem;
        line-height: 1.5;
      }
      .resumo-box b { color: #163A29; }
      .legenda-barra {
        height: 10px;
        border-radius: 5px;
        margin: 0.45rem 0 0.25rem 0;
      }
      .legenda-labels {
        display: flex;
        justify-content: space-between;
        font-size: 0.78rem;
        color: #52606D;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# Formatação em português e textos para tooltips
# ---------------------------------------------------------
def fmt_br(valor: float, casas: int = 1) -> str:
    if pd.isna(valor):
        return "não informado"
    txt = f"{valor:,.{casas}f}"
    return txt.replace(",", "X").replace(".", ",").replace("X", ".")


def frase_calor(val: float) -> str:
    if pd.isna(val):
        return "sem medição"
    if val >= 0.05:
        return f"+{fmt_br(val, 1)} °C mais quente que a média"
    if val <= -0.05:
        return f"{fmt_br(abs(val), 1)} °C mais fresco que a média"
    return "próximo da média da cidade"


def classificar_verde(ndvi: float) -> str:
    if pd.isna(ndvi):
        return "sem dado"
    if ndvi < 0.30:
        return "muito baixa"
    if ndvi < 0.42:
        return "baixa"
    if ndvi < 0.54:
        return "moderada"
    return "alta"


def frase_lista_bairros(nomes: list[str]) -> str:
    if len(nomes) == 1:
        return nomes[0]
    if len(nomes) == 2:
        return f"{nomes[0]} e {nomes[1]}"
    if len(nomes) == 3:
        return f"{nomes[0]}, {nomes[1]} e {nomes[2]}"
    return f"{len(nomes)} bairros selecionados"


def caixa_resumo(texto_html: str) -> None:
    st.markdown(
        f'<div class="resumo-box">{texto_html}</div>', unsafe_allow_html=True)


def legenda_gradiente(cores_hex: list[str], esq: str, centro: str, dir_: str) -> None:
    grad = ", ".join(cores_hex)
    st.markdown(
        f"""
        <div class="legenda-barra" style="background: linear-gradient(90deg, {grad});"></div>
        <div class="legenda-labels"><span>{esq}</span><span>{centro}</span><span>{dir_}</span></div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------
# Callbacks de estado (limpar filtros e atalhos de peso)
# ---------------------------------------------------------
def limpar_filtros() -> None:
    st.session_state["filtro_bairros"] = []


def aplicar_preset(calor: int, verde: int, acesso: int, renda: int) -> None:
    st.session_state["w_calor"] = calor
    st.session_state["w_verde"] = verde
    st.session_state["w_acesso"] = acesso
    st.session_state["w_renda"] = renda


# ---------------------------------------------------------
# Carregamento em cache (roda apenas uma vez)
# ---------------------------------------------------------
@st.cache_data
def carregar_dados():
    df = pd.read_csv(DATA_DIR / "bairros_indicadores.csv",
                     encoding="utf-8-sig")
    df["CD_BAIRRO"] = df["CD_BAIRRO"].astype(
        str).str.strip().str.replace(r"\.0$", "", regex=True)

    # Colunas legíveis pré-formatadas para tooltips claros em português
    df["texto_calor"] = df["anomalia_termica_c"].apply(frase_calor)
    df["texto_verde"] = df["ndvi_media"].apply(
        lambda v: f"{classificar_verde(v)} ({fmt_br(v, 2)})" if pd.notna(
            v) else "sem dado"
    )
    df["texto_acesso"] = df["pct_acesso_total"].apply(
        lambda v: f"{fmt_br(v, 0)}% da área")
    df["texto_renda"] = df["renda_media"].apply(
        lambda v: f"R$ {fmt_br(v, 0)}" if pd.notna(
            v) else "não divulgada pelo IBGE"
    )
    df["texto_pop"] = df["populacao"].apply(
        lambda v: f"{fmt_br(v, 0)} moradores")

    with open(DATA_DIR / "bairros_indicadores.geojson", "r", encoding="utf-8") as f:
        geojson_bairros = json.load(f)

    lookup = df.set_index("CD_BAIRRO")[
        ["texto_calor", "texto_verde", "texto_acesso", "texto_renda", "texto_pop"]
    ].to_dict(orient="index")
    for feat in geojson_bairros["features"]:
        cid = str(feat["properties"]["CD_BAIRRO"]).strip().replace(".0", "")
        feat["properties"]["CD_BAIRRO"] = cid
        if cid in lookup:
            feat["properties"].update(lookup[cid])

    meta_path = DATA_DIR / "rasters_bounds.json"
    meta_raster = json.loads(meta_path.read_text(
        encoding="utf-8")) if meta_path.exists() else None

    camadas = {}
    for chave, arquivo in [
        ("parques", "parques_ativos_teresina.geojson"),
        ("pracas", "pracas_teresina_limpas.geojson"),
        ("buffers", "buffers_500m.geojson"),
    ]:
        p = DATA_DIR / arquivo
        if p.exists():
            camadas[chave] = json.loads(p.read_text(encoding="utf-8"))

    return df, geojson_bairros, meta_raster, camadas


# ---------------------------------------------------------
# Helpers de visualização
# ---------------------------------------------------------
def estilo_layout_mapa(fig: go.Figure, titulo_barra: str, altura: int = 500) -> go.Figure:
    fig.update_geos(fitbounds="locations", visible=False,
                    bgcolor="rgba(0,0,0,0)")
    fig.update_traces(marker_line_color="#475569", marker_line_width=0.45)
    fig.update_layout(
        margin={"r": 0, "t": 6, "l": 0, "b": 0},
        height=altura,
        paper_bgcolor="rgba(0,0,0,0)",
        coloraxis_colorbar={"title": titulo_barra,
                            "thickness": 14, "len": 0.72},
        hoverlabel={"bgcolor": "white",
                    "font_size": 13, "bordercolor": "#CBD2D9"},
    )
    return fig


def mapa_coropletico(
    df_in: pd.DataFrame,
    geojson: dict,
    coluna: str,
    titulo_barra: str,
    escala_cor: str,
    hover_template: str,
    custom_cols: list[str],
    range_color=None,
    altura: int = 500,
) -> go.Figure:
    fig = px.choropleth(
        df_in,
        geojson=geojson,
        locations="CD_BAIRRO",
        featureidkey="properties.CD_BAIRRO",
        color=coluna,
        color_continuous_scale=escala_cor,
        range_color=range_color,
        custom_data=custom_cols,
    )
    fig.update_traces(hovertemplate=hover_template)
    return estilo_layout_mapa(fig, titulo_barra, altura=altura)


def detectar_campo_nome(geojson_obj: dict):
    if not geojson_obj or not geojson_obj.get("features"):
        return None
    props = geojson_obj["features"][0].get("properties", {})
    for cand in ("NM_PARQUE", "NM_PRACA", "nome", "NOME", "name", "NAME", "Nome"):
        if cand in props:
            return cand
    return None


def adicionar_camada_vetor(mapa, geojson_obj, rotulo, cor, opacidade_fill=0.45, peso=1.0):
    campo_nome = detectar_campo_nome(geojson_obj)
    tooltip = folium.GeoJsonTooltip(fields=[campo_nome], aliases=[
                                    f"{rotulo}:"]) if campo_nome else None
    folium.GeoJson(
        geojson_obj,
        name=rotulo,
        style_function=lambda _f: {
            "fillColor": cor,
            "color": cor,
            "weight": peso,
            "fillOpacity": opacidade_fill,
        },
        tooltip=tooltip,
    ).add_to(mapa)


# ---------------------------------------------------------
# Inicialização dos dados e do estado
# ---------------------------------------------------------
df, geojson_bairros, meta_raster, camadas = carregar_dados()

for chave, val_padrao in [
    ("filtro_bairros", []),
    ("w_calor", 25),
    ("w_verde", 25),
    ("w_acesso", 25),
    ("w_renda", 25),
]:
    if chave not in st.session_state:
        st.session_state[chave] = val_padrao

n_parques = len(camadas["parques"]["features"]) if "parques" in camadas else 26
n_pracas = len(camadas["pracas"]["features"]) if "pracas" in camadas else 220
vmax_calor = float(
    max(abs(df["anomalia_termica_c"].min()), abs(df["anomalia_termica_c"].max())))
r_ndvi_calor = float(df["ndvi_media"].corr(df["anomalia_termica_c"]))

# ---------------------------------------------------------
# Barra lateral — filtro simples e botão de reset
# ---------------------------------------------------------
with st.sidebar:
    st.header("Explorar bairros")
    st.multiselect(
        "Selecione um ou mais bairros",
        options=sorted(df["NM_BAIRRO"].unique()),
        placeholder="Todos os bairros",
        key="filtro_bairros",
    )
    selecionados = st.session_state["filtro_bairros"]
    if selecionados:
        st.button("Limpar filtros", on_click=limpar_filtros, width="stretch")

    st.divider()
    st.markdown("**Como ler este painel**")
    st.markdown(
        "- **Calor:** mostrado como diferença em °C acima ou abaixo da média de Teresina.\n"
        "- **Verde:** cobertura de vegetação vista por satélite (quanto maior, mais arborizado).\n"
        "- **Acesso a pé:** porcentagem da área do bairro a até **500 m** (~6 min de caminhada) de parques ou praças.\n"
        "- Detalhes técnicos e fontes ficam na aba **6. Como foi feito**."
    )

esta_filtrado = len(selecionados) > 0
df_filtro = df[df["NM_BAIRRO"].isin(
    selecionados)].copy() if esta_filtrado else df.copy()
pop_filtro = float(df_filtro["populacao"].sum())
pct_acesso_filtro = (
    float(df_filtro["pop_acesso_total"].sum()) /
    pop_filtro * 100 if pop_filtro > 0 else 0.0
)

# ---------------------------------------------------------
# Cabeçalho dinâmico
# ---------------------------------------------------------
if not esta_filtrado:
    titulo_pagina = "Sombra é privilégio? Uma análise de como o calor afeta os bairros de Teresina-PI"
    subtitulo_pagina = (
        "Análise dos bairros do perímetro urbano de Teresina-PI · Período de dezembro a julho (2023–2025) · "
        "População e renda do Censo IBGE 2022"
    )
elif len(selecionados) == 1:
    titulo_pagina = f"🌳 Recorte: {selecionados[0]}"
    subtitulo_pagina = (
        "Mostrando dados do bairro selecionado em comparação com a média da cidade · "
        "Use **Limpar filtros** na lateral para voltar à visão completa."
    )
else:
    titulo_pagina = f"🌳 Recorte: {frase_lista_bairros(selecionados)}"
    subtitulo_pagina = (
        f"Mostrando **{len(selecionados)} bairros** · Período de dezembro a julho (2023–2025) · "
        "Use **Limpar filtros** na lateral para voltar à visão completa."
    )

st.title(titulo_pagina)
st.markdown(subtitulo_pagina)

# ---------------------------------------------------------
# 5 abas para o público + 1 aba técnica
# ---------------------------------------------------------
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "1. Onde está o calor",
    "2. O papel do verde",
    "3. Acesso a pé (500 m)",
    "4. Quem sente mais",
    "5. Onde agir primeiro",
    "6. Como foi feito",
])

# =========================================================
# ABA 1 — Onde está o calor (Visão geral: 2 blocos)
# =========================================================
with tab1:
    qtd_acima_f = int((df_filtro["anomalia_termica_c"] >= 0.05).sum())
    if not esta_filtrado:
        mais_quente = df.sort_values(
            "anomalia_termica_c", ascending=False).iloc[0]
        mais_fresco = df.sort_values("anomalia_termica_c").iloc[0]
        pct_acima = qtd_acima_f / len(df) * 100
        amplitude = float(
            mais_quente["anomalia_termica_c"] - mais_fresco["anomalia_termica_c"])
        caixa_resumo(
            f"<b>O calor se distribui por igual?</b> Não: <b>{fmt_br(pct_acima, 0)}% dos bairros</b> ficam mais quentes que a média da cidade. "
            f"A diferença entre o bairro mais quente (<b>{html.escape(mais_quente['NM_BAIRRO'])}</b>, "
            f"+{fmt_br(mais_quente['anomalia_termica_c'], 1)} °C) e o mais fresco "
            f"(<b>{html.escape(mais_fresco['NM_BAIRRO'])}</b>, "
            f"{fmt_br(abs(mais_fresco['anomalia_termica_c']), 1)} °C abaixo da média) chega a "
            f"<b>{fmt_br(amplitude, 1)} °C</b>."
        )
    elif len(df_filtro) == 1:
        row = df_filtro.iloc[0]
        caixa_resumo(
            f"<b>{html.escape(row['NM_BAIRRO'])}</b> está <b>{row['texto_calor']}</b>, "
            f"tem vegetação <b>{classificar_verde(row['ndvi_media'])}</b> e "
            f"<b>{fmt_br(row['pct_acesso_total'], 0)}%</b> da área a até 500 m de parques ou praças."
        )
    else:
        mais_quente = df_filtro.sort_values(
            "anomalia_termica_c", ascending=False).iloc[0]
        palavra_b = "bairro fica" if qtd_acima_f == 1 else "bairros ficam"
        caixa_resumo(
            f"No recorte selecionado, <b>{qtd_acima_f} {palavra_b}</b> acima da média de Teresina. "
            f"O ponto mais quente é <b>{html.escape(mais_quente['NM_BAIRRO'])}</b> "
            f"(<b>{mais_quente['texto_calor']}</b>)."
        )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("População no recorte", fmt_br(pop_filtro, 0))
    if not esta_filtrado:
        c2.metric("Bairros acima da média",
                  f"{qtd_acima_f} ({fmt_br(qtd_acima_f / len(df_filtro) * 100, 0)}%)")
    else:
        c2.metric("Bairros acima da média",
                  f"{qtd_acima_f} de {len(df_filtro)}")
    if len(df_filtro) == 1:
        v_unica = float(df_filtro["anomalia_termica_c"].iloc[0])
        c3.metric("Diferença da média",
                  f"{'+' if v_unica > 0 else ''}{fmt_br(v_unica, 1)} °C")
    else:
        amp = float(df_filtro["anomalia_termica_c"].max() -
                    df_filtro["anomalia_termica_c"].min())
        c3.metric("Diferença quente × fresco", f"{fmt_br(amp, 1)} °C")
    c4.metric("População a até 500 m", f"{fmt_br(pct_acesso_filtro, 0)}%")

    col_mapa, col_rank = st.columns([1.85, 1])
    with col_mapa:
        st.subheader("Diferença de calor por bairro")
        fig_calor = mapa_coropletico(
            df_filtro,
            geojson_bairros,
            coluna="anomalia_termica_c",
            titulo_barra="°C vs. média",
            escala_cor=ESCALA_CALOR,
            custom_cols=["NM_BAIRRO", "texto_calor",
                         "texto_verde", "texto_acesso"],
            hover_template=(
                "<b>%{customdata[0]}</b><br>"
                "%{customdata[1]}<br>"
                "Vegetação: %{customdata[2]}<br>"
                "Acesso a pé: %{customdata[3]}<extra></extra>"
            ),
            range_color=[-vmax_calor, vmax_calor],
            altura=500,
        )
        st.plotly_chart(fig_calor, width="stretch",
                        config={"displaylogo": False})
        st.caption(
            "Azul indica bairros mais frescos que a média; vermelho, mais quentes.")

    with col_rank:
        if len(df_filtro) <= 10:
            st.subheader("Bairros no recorte")
            tab_sel = df_filtro.sort_values("anomalia_termica_c", ascending=False)[
                ["NM_BAIRRO", "anomalia_termica_c", "texto_verde"]
            ].copy()
            tab_sel["texto_verde"] = df_filtro.loc[tab_sel.index,
                                                   "ndvi_media"].apply(classificar_verde)
            st.dataframe(
                tab_sel,
                hide_index=True,
                width="stretch",
                column_config={
                    "NM_BAIRRO": "Bairro",
                    "anomalia_termica_c": st.column_config.NumberColumn("°C vs. média", format="%+.1f"),
                    "texto_verde": "Vegetação",
                },
            )
        else:
            st.subheader("6 mais quentes")
            top_q = df_filtro.sort_values(
                "anomalia_termica_c", ascending=False).head(6).copy()
            st.dataframe(
                top_q[["NM_BAIRRO", "anomalia_termica_c", "pct_acesso_total"]],
                hide_index=True,
                width="stretch",
                column_config={
                    "NM_BAIRRO": "Bairro",
                    "anomalia_termica_c": st.column_config.NumberColumn("°C vs. média", format="%+.1f"),
                    "pct_acesso_total": st.column_config.NumberColumn("Acesso 500 m", format="%.0f%%"),
                },
            )
            st.subheader("6 mais frescos")
            top_f = df_filtro.sort_values("anomalia_termica_c").head(6).copy()
            st.dataframe(
                top_f[["NM_BAIRRO", "anomalia_termica_c", "pct_acesso_total"]],
                hide_index=True,
                width="stretch",
                column_config={
                    "NM_BAIRRO": "Bairro",
                    "anomalia_termica_c": st.column_config.NumberColumn("°C vs. média", format="%+.1f"),
                    "pct_acesso_total": st.column_config.NumberColumn("Acesso 500 m", format="%.0f%%"),
                },
            )


# =========================================================
# ABA 2 — O papel do verde (Dispersão + manchas pixel a pixel)
# =========================================================
with tab2:
    promorar = df[df["NM_BAIRRO"] == "Promorar"]
    detalhe_promorar = ""
    if not promorar.empty:
        pr = promorar.iloc[0]
        detalhe_promorar = (
            f" Um exemplo claro é o <b>Promorar</b>: mesmo com <b>{fmt_br(pr['pct_acesso_total'], 0)}%</b> "
            f"da área perto de parques ou praças, a vegetação é <b>{classificar_verde(pr['ndvi_media'])}</b> "
            f"e o calor fica <b>+{fmt_br(pr['anomalia_termica_c'], 1)} °C acima da média</b>."
        )

    caixa_resumo(
        "<b>Mais verde, menos calor:</b> em Teresina, a quantidade de vegetação explica quase toda a diferença "
        "de temperatura entre os bairros. Ter uma praça por perto ajuda, mas não substitui árvores espalhadas pelo bairro."
        f"{detalhe_promorar}"
    )

    col_scat, col_mancha = st.columns([1.08, 1])
    with col_scat:
        st.subheader("Vegetação × calor em cada bairro")
        fig_scat = go.Figure()

        # Linha de tendência sempre calculada sobre toda a cidade para referência
        coef = np.polyfit(df["ndvi_media"], df["anomalia_termica_c"], 1)
        xs = np.linspace(df["ndvi_media"].min(), df["ndvi_media"].max(), 50)
        fig_scat.add_trace(
            go.Scatter(
                x=xs,
                y=np.polyval(coef, xs),
                mode="lines",
                name="Tendência da cidade",
                line={"color": "#52606D", "width": 1.6, "dash": "dash"},
                hoverinfo="skip",
            )
        )

        # Se há filtro ativo, destaca os bairros selecionados sobre o fundo cinza
        if esta_filtrado:
            df_bg = df[~df["NM_BAIRRO"].isin(selecionados)]
            df_fg = df[df["NM_BAIRRO"].isin(selecionados)]
            fig_scat.add_trace(
                go.Scatter(
                    x=df_bg["ndvi_media"],
                    y=df_bg["anomalia_termica_c"],
                    mode="markers",
                    name="Demais bairros",
                    marker={"size": 8, "color": COR_NEUTRA, "opacity": 0.55},
                    customdata=df_bg[["NM_BAIRRO", "texto_calor",
                                      "texto_verde", "texto_acesso"]].values,
                    hovertemplate=(
                        "<b>%{customdata[0]}</b><br>"
                        "%{customdata[1]}<br>"
                        "Vegetação: %{customdata[2]}<br>"
                        "Acesso a pé: %{customdata[3]}<extra></extra>"
                    ),
                )
            )
            tam_fg = np.clip(
                np.sqrt(df_fg["populacao"].fillna(0)) * 0.16, 12, 26)
            fig_scat.add_trace(
                go.Scatter(
                    x=df_fg["ndvi_media"],
                    y=df_fg["anomalia_termica_c"],
                    mode="markers",
                    name="Selecionados",
                    marker={
                        "size": tam_fg,
                        "color": df_fg["anomalia_termica_c"],
                        "colorscale": ESCALA_CALOR,
                        "cmin": -vmax_calor,
                        "cmax": vmax_calor,
                        "line": {"color": COR_DESTAQUE, "width": 1.8},
                    },
                    customdata=df_fg[["NM_BAIRRO", "texto_calor",
                                      "texto_verde", "texto_acesso"]].values,
                    hovertemplate=(
                        "<b>%{customdata[0]}</b><br>"
                        "%{customdata[1]}<br>"
                        "Vegetação: %{customdata[2]}<br>"
                        "Acesso a pé: %{customdata[3]}<extra></extra>"
                    ),
                )
            )
        else:
            tam = np.clip(np.sqrt(df["populacao"].fillna(0)) * 0.16, 7, 25)
            fig_scat.add_trace(
                go.Scatter(
                    x=df["ndvi_media"],
                    y=df["anomalia_termica_c"],
                    mode="markers",
                    name="Bairros",
                    marker={
                        "size": tam,
                        "color": df["anomalia_termica_c"],
                        "colorscale": ESCALA_CALOR,
                        "cmin": -vmax_calor,
                        "cmax": vmax_calor,
                        "line": {"color": "#FFFFFF", "width": 0.6},
                        "colorbar": {"title": "°C vs. média", "thickness": 12, "len": 0.7},
                    },
                    customdata=df[["NM_BAIRRO", "texto_calor",
                                   "texto_verde", "texto_acesso"]].values,
                    hovertemplate=(
                        "<b>%{customdata[0]}</b><br>"
                        "%{customdata[1]}<br>"
                        "Vegetação: %{customdata[2]}<br>"
                        "Acesso a pé: %{customdata[3]}<extra></extra>"
                    ),
                )
            )

        fig_scat.add_hline(y=0, line_width=1, line_color="#CBD2D9")
        fig_scat.update_layout(
            height=450,
            margin={"t": 12, "r": 12, "b": 40, "l": 12},
            xaxis_title="Cobertura de vegetação (quanto maior, mais verde)",
            yaxis_title="Diferença de calor da média (°C)",
            showlegend=False,
            hoverlabel={"bgcolor": "white",
                        "font_size": 13, "bordercolor": "#CBD2D9"},
        )
        st.plotly_chart(fig_scat, width="stretch",
                        config={"displaylogo": False})
        st.caption(
            "O tamanho de cada bolha representa a população do bairro. Passe o mouse para ler os detalhes.")

    with col_mancha:
        st.subheader("Manchas dentro dos bairros")
        lst_png = DATA_DIR / "lst_anomalia_teresina.png"
        ndvi_png = DATA_DIR / "ndvi_teresina.png"

        if meta_raster and lst_png.exists():
            opcoes_camada = ["Calor (manchas)"]
            if ndvi_png.exists():
                opcoes_camada.append("Vegetação (manchas)")
            escolha = st.radio("Exibir mapa de:", opcoes_camada,
                               horizontal=True, label_visibility="collapsed")
            mostrar_bordas = st.checkbox(
                "Mostrar contorno dos bairros", value=True)

            bounds = meta_raster["bounds_folium"]
            centro = [(bounds[0][0] + bounds[1][0]) / 2,
                      (bounds[0][1] + bounds[1][1]) / 2]
            m = folium.Map(location=centro, zoom_start=12,
                           tiles=None, prefer_canvas=True)
            m.get_root().header.add_child(
                folium.Element(
                    "<style>.leaflet-container { background: #eef3f7; }</style>")
            )

            img_path = lst_png if escolha.startswith("Calor") else ndvi_png
            folium.raster_layers.ImageOverlay(
                image=str(img_path),
                bounds=bounds,
                opacity=0.9,
                name=escolha,
            ).add_to(m)

            if mostrar_bordas:
                def estilo_bairro(feat):
                    nome = feat["properties"].get("NM_BAIRRO", "")
                    if esta_filtrado and nome in selecionados:
                        return {"fillColor": "transparent", "fillOpacity": 0, "color": COR_DESTAQUE, "weight": 2.4}
                    return {"fillColor": "transparent", "fillOpacity": 0, "color": "#334155", "weight": 0.6}

                folium.GeoJson(
                    geojson_bairros,
                    style_function=estilo_bairro,
                    tooltip=folium.GeoJsonTooltip(
                        fields=["NM_BAIRRO", "texto_calor", "texto_verde"],
                        aliases=["Bairro:", "Calor:", "Vegetação:"],
                    ),
                ).add_to(m)

            m.fit_bounds(bounds)
            st_folium(
                m,
                width=None,
                height=390,
                returned_objects=[],
                key=f"manchas_{escolha}_{int(mostrar_bordas)}_{len(selecionados)}",
            )

            if escolha.startswith("Calor"):
                cores = meta_raster.get("palette_anomalia", [
                                        "#313695", "#74add1", "#fee090", "#f46d43", "#a50026"])
                legenda_gradiente(cores, "−5 °C (mais fresco)",
                                  "Média", "+5 °C (mais quente)")
            else:
                cores = meta_raster.get(
                    "palette_ndvi", ["#d73027", "#fee08b", "#66bd63", "#006837"])
                legenda_gradiente(cores, "Pouca vegetação",
                                  "Moderada", "Muita vegetação")
            st.caption(
                "As faixas brancas acompanham os rios, retirados do cálculo para não distorcer a cor.")
        else:
            st.info(
                "As imagens de manchas contínuas não foram encontradas em `data-processed/`.")


# =========================================================
# ABA 3 — Acesso a pé (500 m)
# =========================================================
with tab3:
    pop_sem_filtro = float(df_filtro["pop_sem_acesso_total"].sum())
    pct_sem_filtro = (pop_sem_filtro / pop_filtro *
                      100) if pop_filtro > 0 else 0.0
    sem_nenhum = int((df_filtro["pct_acesso_total"] == 0).sum())

    if not esta_filtrado:
        caixa_resumo(
            f"<b>Quem tem parque ou praça perto?</b> Cerca de <b>{fmt_br(pct_acesso_filtro, 0)}% dos moradores</b> "
            f"vivem em áreas a até 500 m (~6 min a pé) de algum dos <b>{n_parques} parques</b> ou "
            f"<b>{n_pracas} praças</b> mapeados. Por outro lado, cerca de <b>{fmt_br(pop_sem_filtro, 0)} pessoas</b> "
            f"moram fora desse alcance — e <b>{sem_nenhum} bairros</b> não têm nenhum equipamento nesse raio."
        )
    else:
        caixa_resumo(
            f"No recorte selecionado, cerca de <b>{fmt_br(pct_acesso_filtro, 0)}% dos moradores</b> têm "
            f"parque ou praça a até 500 m, enquanto aproximadamente <b>{fmt_br(pop_sem_filtro, 0)} pessoas</b> "
            f"({fmt_br(pct_sem_filtro, 0)}%) ficam fora dessa distância."
        )

    a1, a2, a3, a4 = st.columns(4)
    a1.metric("População a até 500 m", f"{fmt_br(pct_acesso_filtro, 0)}%")
    a2.metric("Moradores sem acesso próximo", fmt_br(pop_sem_filtro, 0))
    a3.metric("Parques e praças", f"{n_parques} e {n_pracas}")
    a4.metric("Média de área atendida",
              f"{fmt_br(df_filtro['pct_acesso_total'].mean(), 0)}%")

    col_am, col_ab = st.columns([1.45, 1.05])
    with col_am:
        st.subheader("Cobertura de parques e praças (500 m)")
        ver_equipamentos = st.checkbox(
            "Mostrar localização de parques, praças e alcance de 500 m",
            value=False,
        )
        if not ver_equipamentos:
            fig_acesso = mapa_coropletico(
                df_filtro,
                geojson_bairros,
                coluna="pct_acesso_total",
                titulo_barra="Acesso (%)",
                escala_cor=ESCALA_VERDE,
                custom_cols=["NM_BAIRRO", "texto_acesso",
                             "pct_acesso_parque", "pct_acesso_praca", "texto_calor"],
                hover_template=(
                    "<b>%{customdata[0]}</b><br>"
                    "Acesso combinado: %{customdata[1]}<br>"
                    "Só parques: %{customdata[2]:.0f}% · Só praças: %{customdata[3]:.0f}%<br>"
                    "%{customdata[4]}<extra></extra>"
                ),
                range_color=[0, 100],
                altura=470,
            )
            st.plotly_chart(fig_acesso, width="stretch",
                            config={"displaylogo": False})
        else:
            if meta_raster:
                bounds = meta_raster["bounds_folium"]
                centro = [(bounds[0][0] + bounds[1][0]) / 2,
                          (bounds[0][1] + bounds[1][1]) / 2]
            else:
                bounds = None
                centro = [-5.09, -42.80]
            m_ac = folium.Map(location=centro, zoom_start=12,
                              tiles=None, prefer_canvas=True)
            m_ac.get_root().header.add_child(
                folium.Element(
                    "<style>.leaflet-container { background: #eef3f7; }</style>")
            )
            folium.GeoJson(
                geojson_bairros,
                name="Bairros",
                style_function=lambda feat: {
                    "fillColor": "#FFFFFF",
                    "fillOpacity": 0.65,
                    "color": COR_DESTAQUE if (esta_filtrado and feat["properties"].get("NM_BAIRRO") in selecionados) else "#64748B",
                    "weight": 2.2 if (esta_filtrado and feat["properties"].get("NM_BAIRRO") in selecionados) else 0.6,
                },
                tooltip=folium.GeoJsonTooltip(
                    fields=["NM_BAIRRO", "texto_acesso"],
                    aliases=["Bairro:", "Área atendida:"],
                ),
            ).add_to(m_ac)
            if "buffers" in camadas:
                adicionar_camada_vetor(
                    m_ac, camadas["buffers"], "Raio de 500 m", "#3182CE", opacidade_fill=0.14, peso=0.5)
            if "parques" in camadas:
                adicionar_camada_vetor(
                    m_ac, camadas["parques"], "Parques", "#166534", opacidade_fill=0.65, peso=1.0)
            if "pracas" in camadas:
                adicionar_camada_vetor(
                    m_ac, camadas["pracas"], "Praças", "#4ADE80", opacidade_fill=0.75, peso=0.8)
            if bounds:
                m_ac.fit_bounds(bounds)
            st_folium(m_ac, width=None, height=455, returned_objects=[],
                      key=f"mapa_acesso_{len(selecionados)}")
            st.caption(
                "Verde escuro: parques · Verde claro: praças · Azul suave: raio de 500 m ao redor deles.")

    with col_ab:
        st.subheader("Menores taxas de acesso")
        piores = df_filtro.sort_values(
            ["pct_acesso_total", "populacao"], ascending=[True, False]).head(12)
        piores_ord = piores.iloc[::-1].copy()
        max_x = float(piores_ord["pct_acesso_total"].max())

        fig_bar = px.bar(
            piores_ord,
            x="pct_acesso_total",
            y="NM_BAIRRO",
            orientation="h",
            color="anomalia_termica_c",
            color_continuous_scale=ESCALA_CALOR,
            range_color=[-vmax_calor, vmax_calor],
            custom_data=["NM_BAIRRO", "texto_acesso",
                         "texto_pop", "texto_calor"],
        )
        fig_bar.update_traces(
            texttemplate="%{x:.0f}%",
            textposition="outside",
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Área atendida: %{customdata[1]}<br>"
                "%{customdata[2]}<br>"
                "%{customdata[3]}<extra></extra>"
            ),
        )
        fig_bar.update_layout(
            height=485,
            margin={"t": 12, "r": 24, "b": 36, "l": 6},
            xaxis={"range": [0, max(max_x * 1.25, 18)],
                   "title": "Área a até 500 m (%)"},
            yaxis={"title": "", "categoryorder": "array",
                   "categoryarray": piores_ord["NM_BAIRRO"].tolist()},
            coloraxis_colorbar={"title": "°C", "thickness": 10, "len": 0.65},
            hoverlabel={"bgcolor": "white",
                        "font_size": 13, "bordercolor": "#CBD2D9"},
        )
        st.plotly_chart(fig_bar, width="stretch",
                        config={"displaylogo": False})


# =========================================================
# ABA 4 — Quem sente mais (Renda e população)
# =========================================================
with tab4:
    df_renda_cidade = df[~df["renda_ausente"]].copy()
    df_renda_filtro = df_filtro[~df_filtro["renda_ausente"]].copy()

    # Comparativo objetivo entre o quarto de menor renda e o de maior renda na cidade
    q25 = df_renda_cidade["renda_media"].quantile(0.25)
    q75 = df_renda_cidade["renda_media"].quantile(0.75)
    baixo = df_renda_cidade[df_renda_cidade["renda_media"] <= q25]
    alto = df_renda_cidade[df_renda_cidade["renda_media"] >= q75]

    caixa_resumo(
        f"<b>Renda e acesso andam desalinhados:</b> os 25% de bairros com menor renda "
        f"(até <b>R$ {fmt_br(q25, 0)}</b>) têm, em média, <b>{fmt_br(baixo['pct_acesso_total'].mean(), 0)}%</b> "
        f"da área perto de parques ou praças — contra <b>{fmt_br(alto['pct_acesso_total'].mean(), 0)}%</b> "
        f"nos 25% de maior renda (a partir de <b>R$ {fmt_br(q75, 0)}</b>)."
    )

    if df_renda_filtro.empty:
        st.info("Não há renda média divulgada pelo IBGE para o recorte selecionado.")
    else:
        rmin = float(df_renda_cidade["renda_media"].min())
        rmax = float(df_renda_cidade["renda_media"].max())
        qtd_ate_1500 = int((df_renda_filtro["renda_media"] <= 1500).sum())

        k1, k2, k3 = st.columns(3)
        k1.metric("População no recorte", fmt_br(pop_filtro, 0))
        k2.metric("Renda mediana entre bairros",
                  f"R$ {fmt_br(df_renda_filtro['renda_media'].median(), 0)}")
        if not esta_filtrado:
            k3.metric("Bairros com renda até R$ 1.500",
                      f"{qtd_ate_1500} ({fmt_br(qtd_ate_1500 / len(df_renda_filtro) * 100, 0)}%)")
        else:
            k3.metric("Bairros com renda até R$ 1.500",
                      f"{qtd_ate_1500} de {len(df_renda_filtro)}")

        v1, v2 = st.columns([1.05, 1])
        with v1:
            st.subheader("Renda média por bairro")
            fig_renda = mapa_coropletico(
                df_renda_filtro,
                geojson_bairros,
                coluna="renda_media",
                titulo_barra="Renda (R$)",
                escala_cor=ESCALA_RENDA,
                custom_cols=["NM_BAIRRO", "texto_renda",
                             "texto_pop", "texto_acesso", "texto_calor"],
                hover_template=(
                    "<b>%{customdata[0]}</b><br>"
                    "Renda média: %{customdata[1]}<br>"
                    "%{customdata[2]}<br>"
                    "Acesso a pé: %{customdata[3]}<br>"
                    "%{customdata[4]}<extra></extra>"
                ),
                range_color=[rmin, rmax],
                altura=480,
            )
            st.plotly_chart(fig_renda, width="stretch",
                            config={"displaylogo": False})

        with v2:
            st.subheader("Renda × acesso a parques e praças")
            fig_vr = go.Figure()
            if esta_filtrado:
                df_bg = df_renda_cidade[~df_renda_cidade["NM_BAIRRO"].isin(
                    selecionados)]
                fig_vr.add_trace(
                    go.Scatter(
                        x=df_bg["renda_media"],
                        y=df_bg["pct_acesso_total"],
                        mode="markers",
                        name="Demais bairros",
                        marker={"size": 8, "color": COR_NEUTRA,
                                "opacity": 0.55},
                        customdata=df_bg[["NM_BAIRRO", "texto_renda",
                                          "texto_acesso", "texto_calor"]].values,
                        hovertemplate=(
                            "<b>%{customdata[0]}</b><br>"
                            "Renda: %{customdata[1]}<br>"
                            "Acesso a pé: %{customdata[2]}<br>"
                            "%{customdata[3]}<extra></extra>"
                        ),
                    )
                )
                tam_fg = np.clip(
                    np.sqrt(df_renda_filtro["populacao"].fillna(0)) * 0.16, 12, 26)
                fig_vr.add_trace(
                    go.Scatter(
                        x=df_renda_filtro["renda_media"],
                        y=df_renda_filtro["pct_acesso_total"],
                        mode="markers",
                        name="Selecionados",
                        marker={
                            "size": tam_fg,
                            "color": df_renda_filtro["anomalia_termica_c"],
                            "colorscale": ESCALA_CALOR,
                            "cmin": -vmax_calor,
                            "cmax": vmax_calor,
                            "line": {"color": COR_DESTAQUE, "width": 1.8},
                        },
                        customdata=df_renda_filtro[[
                            "NM_BAIRRO", "texto_renda", "texto_acesso", "texto_calor"]].values,
                        hovertemplate=(
                            "<b>%{customdata[0]}</b><br>"
                            "Renda: %{customdata[1]}<br>"
                            "Acesso a pé: %{customdata[2]}<br>"
                            "%{customdata[3]}<extra></extra>"
                        ),
                    )
                )
            else:
                tam = np.clip(
                    np.sqrt(df_renda_cidade["populacao"].fillna(0)) * 0.16, 7, 25)
                fig_vr.add_trace(
                    go.Scatter(
                        x=df_renda_cidade["renda_media"],
                        y=df_renda_cidade["pct_acesso_total"],
                        mode="markers",
                        name="Bairros",
                        marker={
                            "size": tam,
                            "color": df_renda_cidade["anomalia_termica_c"],
                            "colorscale": ESCALA_CALOR,
                            "cmin": -vmax_calor,
                            "cmax": vmax_calor,
                            "line": {"color": "#FFFFFF", "width": 0.6},
                            "colorbar": {"title": "°C vs. média", "thickness": 12, "len": 0.7},
                        },
                        customdata=df_renda_cidade[[
                            "NM_BAIRRO", "texto_renda", "texto_acesso", "texto_calor"]].values,
                        hovertemplate=(
                            "<b>%{customdata[0]}</b><br>"
                            "Renda: %{customdata[1]}<br>"
                            "Acesso a pé: %{customdata[2]}<br>"
                            "%{customdata[3]}<extra></extra>"
                        ),
                    )
                )
            fig_vr.update_layout(
                height=480,
                margin={"t": 12, "r": 12, "b": 40, "l": 12},
                xaxis_title="Renda média do responsável (R$)",
                yaxis_title="Área a até 500 m de parques ou praças (%)",
                showlegend=False,
                hoverlabel={"bgcolor": "white",
                            "font_size": 13, "bordercolor": "#CBD2D9"},
            )
            st.plotly_chart(fig_vr, width="stretch",
                            config={"displaylogo": False})

    n_sem_renda = int(df["renda_ausente"].sum())
    if n_sem_renda > 0:
        lbl = "1 bairro não possui" if n_sem_renda == 1 else f"{n_sem_renda} bairros não possuem"
        st.caption(
            f"Nota: {lbl} renda média divulgada pelo IBGE 2022 por sigilo estatístico.")


# =========================================================
# ABA 5 — Onde agir primeiro (Simulador com atalhos)
# =========================================================
with tab5:
    st.markdown("**Escolha um cenário pronto ou ajuste os pesos manualmente:**")
    bp1, bp2, bp3 = st.columns(3)
    bp1.button("Equilibrado (25% cada)", on_click=aplicar_preset,
               args=(25, 25, 25, 25), width="stretch")
    bp2.button("Foco em calor e verde", on_click=aplicar_preset,
               args=(40, 30, 15, 15), width="stretch")
    bp3.button("Foco em renda e acesso", on_click=aplicar_preset,
               args=(15, 15, 35, 35), width="stretch")

    s1, s2, s3, s4 = st.columns(4)
    w_calor = s1.slider("Mais calor", 0, 100, step=5, key="w_calor")
    w_verde = s2.slider("Falta de verde", 0, 100, step=5, key="w_verde")
    w_acesso = s3.slider("Falta de parques/praças", 0,
                         100, step=5, key="w_acesso")
    w_renda = s4.slider("Menor renda", 0, 100, step=5, key="w_renda")

    pesos = {
        "norm_calor": w_calor,
        "norm_deficit_ndvi": w_verde,
        "norm_deficit_acesso": w_acesso,
        "norm_vulnerabilidade": w_renda,
    }

    if sum(pesos.values()) == 0:
        st.warning(
            "Aumente pelo menos um dos pesos acima de zero para montar o ranking.")
    else:
        df_sim = df_filtro.copy()
        num = pd.Series(0.0, index=df_sim.index)
        den = pd.Series(0.0, index=df_sim.index)
        for col, peso in pesos.items():
            if peso > 0:
                valido = df_sim[col].notna()
                num += df_sim[col].fillna(0) * peso
                den += valido.astype(float) * peso
        df_sim["score_simulado"] = np.round(
            np.where(den > 0, (num / den) * 100, np.nan), 1)
        df_sim["texto_score"] = df_sim["score_simulado"].apply(
            lambda v: f"{fmt_br(v, 1)} de 100")
        df_sim = df_sim.sort_values(
            "score_simulado", ascending=False).reset_index(drop=True)

        top3 = df_sim["NM_BAIRRO"].head(3).tolist()
        lista_top3 = ", ".join(f"<b>{html.escape(n)}</b>" for n in top3)
        caixa_resumo(
            f"<b>Com esses pesos:</b> os bairros no topo da prioridade são {lista_top3}. "
            "Dica: como calor e falta de verde costumam coincidir nos mesmos lugares, "
            "use o botão <b>Foco em renda e acesso</b> se quiser evitar peso duplo no fator térmico."
        )

        p1, p2 = st.columns([1.45, 1.15])
        with p1:
            st.subheader("Mapa de prioridade (0 a 100)")
            fig_pri = mapa_coropletico(
                df_sim,
                geojson_bairros,
                coluna="score_simulado",
                titulo_barra="Prioridade",
                escala_cor=ESCALA_PRIORIDADE,
                custom_cols=["NM_BAIRRO", "texto_score",
                             "texto_calor", "texto_acesso", "texto_renda"],
                hover_template=(
                    "<b>%{customdata[0]}</b><br>"
                    "Prioridade: %{customdata[1]}<br>"
                    "%{customdata[2]}<br>"
                    "Acesso a pé: %{customdata[3]}<br>"
                    "Renda média: %{customdata[4]}<extra></extra>"
                ),
                range_color=[0, 100],
                altura=480,
            )
            st.plotly_chart(fig_pri, width="stretch",
                            config={"displaylogo": False})

        with p2:
            qtd_tab = min(15, len(df_sim))
            st.subheader(f"Top {qtd_tab} para priorizar")
            cols_tab = [
                "NM_BAIRRO",
                "score_simulado",
                "anomalia_termica_c",
                "pct_acesso_total",
                "renda_media",
            ]
            st.dataframe(
                df_sim[cols_tab].head(qtd_tab),
                hide_index=True,
                width="stretch",
                height=410,
                column_config={
                    "NM_BAIRRO": "Bairro",
                    "score_simulado": st.column_config.NumberColumn("Nota", format="%.1f"),
                    "anomalia_termica_c": st.column_config.NumberColumn("°C vs. média", format="%+.1f"),
                    "pct_acesso_total": st.column_config.NumberColumn("Acesso 500 m", format="%.0f%%"),
                    "renda_media": st.column_config.NumberColumn("Renda (R$)", format="R$ %.0f"),
                },
            )
            csv_dl = df_sim.drop(columns=["texto_calor", "texto_verde", "texto_acesso", "texto_renda", "texto_pop", "texto_score"]).to_csv(
                index=False, encoding="utf-8-sig"
            ).encode("utf-8-sig")
            st.download_button(
                "Baixar ranking completo (CSV)",
                data=csv_dl,
                file_name="ranking_prioridade_teresina.csv",
                mime="text/csv",
                width="stretch",
            )


# =========================================================
# ABA 6 — Como foi feito (Bastidores técnicos e fontes)
# =========================================================
with tab6:
    st.subheader("Metodologia, indicadores e validação")
    periodo_txt = meta_raster["periodo"] if meta_raster else "Dez–Jul (2023–2025) · Landsat 8/9"

    col_m1, col_m2 = st.columns(2)
    with col_m1:
        st.markdown(
            f"""
            **Dados de satélite (calor e vegetação)**
            - **Fonte:** Google Earth Engine — **Landsat 8 e 9**, recorte **{periodo_txt}** (fora do pico da seca).
            - **Por que `dez–jul`?** O padrão espacial de calor ficou mais coerente com o tecido urbano consolidado e com o diagnóstico do GT da Agenda 2030 da Prefeitura (2022), no qual Centro e Zona Leste se destacam no risco de ondas de calor.
            - **NDVI (vegetação):** índice espectral (bandas do infravermelho próximo e vermelho, coleção `L2`). No painel, foi traduzido como *cobertura de vegetação*.
            - **MNDWI (máscara de água):** usado para excluir pixels dos rios Parnaíba e Poti e evitar distorções térmicas na média dos bairros.
            - **LST_TOA vs. LST_L2:** a temperatura de superfície principal usa `T1_TOA` com emissividade estimada pelo NDVI (cobertura integral nos 123 bairros, sem blocos vazios da `ST_B10`). Como a escala absoluta de `TOA` fica abaixo da `L2`, o painel exibe apenas a **anomalia térmica** (°C acima ou abaixo da média do período).
            """
        )

    with col_m2:
        st.markdown(
            f"""
            **Acesso, socioeconomia e índice**
            - **Malha territorial:** 123 bairros urbanos oficiais do **Censo IBGE 2022** (zona rural excluída).
            - **Acesso (500 m):** buffers de 500 m em linha reta ao redor de **{n_parques} parques ativos** e **{n_pracas} praças**, com união geométrica para descontar sobreposições. A população atendida aplica o percentual de área atendida à população total do bairro.
            - **População e renda:** Censo IBGE 2022 (`{fmt_br(df['populacao'].sum(), 0)}` moradores; renda média do responsável). Bairros sem renda divulgada por sigilo estatístico são mantidos fora dos gráficos de renda e renormalizados no índice.
            - **Índice de prioridade:** normalização min–max (0 a 1) de quatro componentes — calor, déficit de NDVI, déficit de acesso e menor renda. Como calor e NDVI têm correlação muito forte, pesos iguais ampliam a influência do eixo térmico/vegetal.
            """
        )

    st.divider()
    st.markdown("**Validação cruzada da temperatura e vegetação (dez–jul)**")
    vc1, vc2, vc3 = st.columns(3)
    vc1.metric("LST_L2 × LST_TOA", "r = 0,9842")
    vc2.metric("NDVI × LST_L2 (ST_B10)", "r = -0,9553")
    vc3.metric("NDVI × LST_TOA", f"r = {fmt_br(r_ndvi_calor, 4)}")
    st.caption(
        "A proximidade entre r(NDVI × LST_L2) = −0,9553 e r(NDVI × LST_TOA) = −0,9745 confirma que "
        "a forte relação entre calor e vegetação se mantém mesmo sem depender da fórmula de emissividade aplicada na TOA."
    )

    st.markdown(
        "**Limitações importantes:** temperatura de superfície medida por satélite na passagem da manhã não é "
        "sinônimo de temperatura do ar, sensação térmica ou retenção de calor noturna; o buffer de 500 m é euclidiano "
        "(não considera travessias de avenidas ou calçadas); e os bairros oficiais do IBGE podem divergir de nomes populares."
    )

    for caminho_comp in [
        ASSETS_DIR / "comparacao_seca_vs_fora_seca.png",
        DATA_DIR / "comparacao_seca_vs_fora_seca.png",
    ]:
        if caminho_comp.exists():
            with st.expander("Ver comparativo sazonal (seca ago–nov × fora da seca dez–jul)"):
                st.image(str(caminho_comp), width="stretch")
            break
