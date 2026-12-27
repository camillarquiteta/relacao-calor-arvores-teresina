"""Componentes visuais reutilizados pelas abas."""
from typing import cast

import folium
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from branca.element import Element, Figure

from src import config
from src.dados import Contexto

CSS = """
<style>
  .block-container { padding-top:2.5rem; }
  h1 { font-size:1.75rem !important; }
  [data-testid="stSidebar"] a { width:100%; min-height:44px; align-items:center; border-radius:8px; padding:0 .75rem; }
  .st-key-menu_ativo a { background:#C5E384 !important; }
  .st-key-menu_ativo a * { color:#14281F !important; font-weight:600; }
  [data-testid="stMetric"] { background:#FFF; border:1px solid #D5DDD8; border-radius:10px; padding:1rem; }
  [data-testid="stPlotlyChart"], [class*="st-key-cartao"] { background:#FFF; border:1px solid #D5DDD8; border-radius:10px; }
  [class*="st-key-cartao"] { padding:1rem; }
  [class*="st-key-cartao"] [data-testid="stPlotlyChart"] { border:0; }
  table.tabela { width:100%; border-collapse:collapse; background:#FFF; font-size:.92rem; }
  table.tabela th, table.tabela td { border:0 !important; border-bottom:1px solid #E3E8E5 !important;
    padding:.45rem .5rem; text-align:right; }
  table.tabela th:first-child, table.tabela td:first-child { text-align:left; }
  .tabela-rolagem { max-height:435px; overflow-y:auto; border:1px solid #D5DDD8; border-radius:10px; background:#FFF; }
  .tabela-rolagem table.tabela thead th { position:sticky; top:0; background:#FFF; z-index:2;
    box-shadow:0 1px 0 #D5DDD8; }
  .quente { color:#A3360A; font-weight:600; }
  .fresco { color:#1D4E89; font-weight:600; }
  .ponto-cat { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px;
    vertical-align:middle; border:1px solid rgba(0,0,0,.22); }
  .resumo-box { background:#FFF; border:1px solid #D5DDD8; border-radius:10px; padding:.85rem 1.1rem;
    margin:.4rem 0 1rem 0; color:#1F2933; line-height:1.5; }
  .legenda-barra { height:10px; border-radius:5px; margin:.45rem 0 .25rem 0; }
  .legenda-labels { display:flex; justify-content:space-between; font-size:.85rem; color:#4B5563; }
</style>
"""
ROTULO_HOVER = {"bgcolor": "white", "font_size": 13, "bordercolor": config.COR_NEUTRA}


def aplicar_estilo() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def caixa_resumo(texto_html: str) -> None:
    st.markdown(f'<div class="resumo-box">{texto_html}</div>', unsafe_allow_html=True)


def tabela_html(cabecalho: list, linhas: list, rolagem: bool = False) -> None:
    """Tabela estática e legível em pt-BR; as células já chegam formatadas e escapadas."""
    topo = "".join(f"<th>{c}</th>" for c in cabecalho)
    corpo = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in linha) + "</tr>" for linha in linhas)
    html_tab = f'<table class="tabela"><thead><tr>{topo}</tr></thead><tbody>{corpo}</tbody></table>'
    if rolagem:
        html_tab = f'<div class="tabela-rolagem">{html_tab}</div>'
    st.markdown(html_tab, unsafe_allow_html=True)


def legenda_gradiente(cores: list, esquerda: str, centro: str, direita: str) -> None:
    st.markdown(
        f'<div class="legenda-barra" style="background:linear-gradient(90deg,{", ".join(cores)});"></div>'
        f'<div class="legenda-labels"><span>{esquerda}</span><span>{centro}</span>'
        f"<span>{direita}</span></div>",
        unsafe_allow_html=True,
    )


def exibir(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})


def mapa_coropletico(df, geojson, coluna, titulo_barra, escala, colunas_hover, hover,
                     limites=None) -> go.Figure:
    fig = px.choropleth(
        df, geojson=geojson, locations="CD_BAIRRO", featureidkey="properties.CD_BAIRRO",
        color=coluna, color_continuous_scale=escala, range_color=limites,
        custom_data=colunas_hover,
    )
    fig.update_traces(hovertemplate=hover + "<extra></extra>",
                      marker_line_color="#475569", marker_line_width=0.45)
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    fig.update_layout(
        height=480, margin={"r": 0, "t": 6, "l": 0, "b": 0}, paper_bgcolor="rgba(0,0,0,0)",
        coloraxis_colorbar={"title": titulo_barra, "thickness": 14, "len": 0.72},
        hoverlabel=ROTULO_HOVER, separators=",.",
    )
    return fig


def mapa_categorico(df, geojson, coluna_cat, mapa_cores, ordem_categorias,
                    colunas_hover, hover) -> go.Figure:
    """Mapa coroplético discreto para as frentes de intervenção."""
    fig = px.choropleth(
        df, geojson=geojson, locations="CD_BAIRRO", featureidkey="properties.CD_BAIRRO",
        color=coluna_cat, color_discrete_map=mapa_cores,
        category_orders={coluna_cat: ordem_categorias},
        custom_data=colunas_hover,
    )
    fig.update_traces(hovertemplate=hover + "<extra></extra>",
                      marker_line_color="#334155", marker_line_width=0.5)
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    fig.update_layout(
        height=505, margin={"r": 0, "t": 6, "l": 0, "b": 6}, paper_bgcolor="rgba(0,0,0,0)",
        legend={
            "title": {"text": ""},
            "orientation": "h",
            "yanchor": "top",
            "y": -0.01,
            "xanchor": "left",
            "x": 0.0,
            "font": {"size": 11.5},
        },
        hoverlabel=ROTULO_HOVER, separators=",.",
    )
    return fig


def dispersao(ctx: Contexto, dados, x, y, titulo_x, titulo_y, colunas_hover, hover,
              limite_calor, tendencia=False, log_x=False, rotulos_ref=()) -> go.Figure:
    """Um ponto por bairro; com filtro, os demais ficam em cinza como referência."""
    fig = go.Figure()

    def pontos(parte, marcador):
        fig.add_trace(go.Scatter(
            x=parte[x], y=parte[y], mode="markers", marker=marcador,
            customdata=parte[colunas_hover].values, hovertemplate=hover + "<extra></extra>"))

    if tendencia:
        # Regressão linear sobre a cidade inteira: referência estável, independente do filtro
        base = dados.dropna(subset=[x, y])
        coef = np.polyfit(base[x], base[y], 1)
        eixo = np.linspace(base[x].min(), base[x].max(), 50)
        fig.add_trace(go.Scatter(x=eixo, y=np.polyval(coef, eixo), mode="lines",
                                 line={"color": "#52606D", "dash": "dash"}, hoverinfo="skip"))

    destaque, minimo = dados, 7
    if ctx.filtrado:
        marcados = dados["NM_BAIRRO"].isin(ctx.selecionados)
        pontos(dados[~marcados], {"size": 8, "color": config.COR_NEUTRA, "opacity": 0.55})
        destaque, minimo = dados[marcados], 12

    # Raiz da população: a área da bolha fica proporcional a ela (dentro dos limites de tamanho)
    marcador = {
        "size": np.clip(np.sqrt(destaque["populacao"].fillna(0)) * 0.16, minimo, 26),
        "color": destaque["anomalia_termica_c"], "colorscale": config.ESCALA_CALOR,
        "cmin": -limite_calor, "cmax": limite_calor,
        "line": {"color": config.COR_DESTAQUE if ctx.filtrado else "#475569",
                 "width": 1.8 if ctx.filtrado else 0.7},
    }
    if not ctx.filtrado:
        marcador["colorbar"] = {"title": "°C vs. média", "thickness": 12, "len": 0.7}
    pontos(destaque, marcador)

    if rotulos_ref and not ctx.filtrado:
        ancoras = dados[dados["NM_BAIRRO"].isin(rotulos_ref)].dropna(subset=[x, y])
        for _, linha in ancoras.iterrows():
            pos_x = np.log10(linha[x]) if log_x else linha[x]
            fig.add_annotation(
                x=pos_x, y=linha[y], text=linha["NM_BAIRRO"],
                showarrow=False, yshift=11,
                xanchor="right" if (log_x and linha["NM_BAIRRO"] == "Angelim") else "center",
                font={"size": 11, "color": "#1F2933"},
                bgcolor="rgba(255,255,255,0.78)", borderpad=2,
            )

    eixo_x = {"title": titulo_x}
    if log_x:
        eixo_x.update({
            "type": "log",
            "tickvals": [1200, 2000, 3500, 6000, 10000, 16000],
            "ticktext": ["R$ 1,2 mil", "R$ 2 mil", "R$ 3,5 mil", "R$ 6 mil", "R$ 10 mil", "R$ 16 mil"],
        })

    fig.update_layout(height=450, margin={"t": 14, "r": 12, "b": 40, "l": 12},
                      xaxis=eixo_x, yaxis_title=titulo_y, showlegend=False,
                      hoverlabel=ROTULO_HOVER, separators=",.")
    return fig


def mapa_base(meta: dict) -> folium.Map:
    limites = meta.get("bounds_folium")
    centro = np.mean(limites, axis=0).tolist() if limites else [-5.09, -42.80]
    mapa = folium.Map(location=centro, zoom_start=12, tiles=None, prefer_canvas=True)
    # get_root() devolve um Figure; o cast informa isso ao verificador de tipos
    cast(Figure, mapa.get_root()).header.add_child(
        Element("<style>.leaflet-container { background: #eef3f7; }</style>"))
    if limites:
        mapa.fit_bounds(limites)
    return mapa


def contornos(mapa, ctx: Contexto, campos, apelidos, preenchimento=0.0) -> None:
    def estilo(feicao):
        marcado = feicao["properties"].get("NM_BAIRRO") in ctx.selecionados
        return {"fillColor": "#FFFFFF", "fillOpacity": preenchimento,
                "color": config.COR_DESTAQUE if marcado else "#64748B",
                "weight": 2.3 if marcado else 0.6}

    folium.GeoJson(ctx.geojson, style_function=estilo,
                   tooltip=folium.GeoJsonTooltip(fields=campos, aliases=apelidos)).add_to(mapa)