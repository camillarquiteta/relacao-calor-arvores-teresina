"""Aba 3 — Quanto da população vive a até 500 m de parques e praças?

Método: buffer euclidiano de 500 m (a partir da borda nos 26 parques em polígono e radial
nas 220 praças em ponto). População atendida estimada pela fração de área coberta do bairro.
"""
import html

import folium
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from src import config, graficos
from src.dados import Contexto, fmt_br, frase_lista_bairros


def _mapa(ctx: Contexto) -> None:
    st.subheader("Cobertura de parques e praças (500 m)")
    if not st.checkbox("Mostrar localização de parques, praças e alcance de 500 m"):
        graficos.exibir(graficos.mapa_coropletico(
            ctx.df_filtro, ctx.geojson, "pct_acesso_total", "Acesso (%)", config.ESCALA_VERDE,
            ["NM_BAIRRO", "zona", "texto_acesso", "pct_acesso_parque", "pct_acesso_praca", "texto_pop"],
            "<b>%{customdata[0]}</b> (Zona %{customdata[1]})<br>Acesso combinado: %{customdata[2]}<br>"
            "Parques: %{customdata[3]:.0f}% · Praças: %{customdata[4]:.0f}%<br>%{customdata[5]}",
            limites=[0, 100],
        ))
        st.caption(
            "Percentual da área do bairro a até 500 m em linha reta de ao menos um parque ou praça."
        )
        return

    mapa = graficos.mapa_base(ctx.meta)
    graficos.contornos(mapa, ctx, ["NM_BAIRRO", "texto_acesso"], ["Bairro:", "Área atendida:"], 0.65)
    # Ordem de desenho: buffers primeiro, para não cobrir parques e praças
    for chave, rotulo, cor, opacidade in [
        ("buffers", "Raio de 500 m", "#3182CE", 0.14),
        ("parques", "Parques", "#166534", 0.65),
        ("pracas", "Praças", "#4ADE80", 0.75),
    ]:
        _camada(mapa, ctx.camadas[chave], rotulo, cor, opacidade)
    st_folium(mapa, width=None, height=455, returned_objects=[],
              key=f"mapa_acesso_{'_'.join(ctx.selecionados)}")
    st.caption("Verde-escuro: 26 parques (polígonos) · Verde-claro: 220 praças (pontos) · Azul: raio de 500 m.")


def _camada(mapa, geojson, rotulo, cor, opacidade) -> None:
    # Os arquivos usam nomes de coluna diferentes; procura o primeiro que existir
    props = geojson["features"][0]["properties"] if geojson["features"] else {}
    campo = next((c for c in ("NM_PARQUE", "NM_PRACA", "nome", "NOME", "name", "NAME", "Nome")
                  if c in props), None)
    folium.GeoJson(
        geojson,
        style_function=lambda _: {"fillColor": cor, "color": cor, "weight": 0.8,
                                  "fillOpacity": opacidade},
        tooltip=folium.GeoJsonTooltip(fields=[campo], aliases=[f"{rotulo}:"]) if campo else None,
    ).add_to(mapa)


def _ranking_sem_acesso(ctx: Contexto) -> None:
    st.subheader("Onde há mais moradores fora do raio de 500 m")
    dados = ctx.df_filtro
    piores = dados[dados["pop_sem_acesso_total"] > 0].nlargest(12, "pop_sem_acesso_total").iloc[::-1].copy()
    if piores.empty:
        st.info("Todos os moradores do recorte estão a até 500 m (estimativa).")
        return

    piores["rotulo_barra"] = [
        f"{fmt_br(pop, 0)} ({fmt_br(pct, 0)}%)"
        for pop, pct in zip(piores["pop_sem_acesso_total"], piores["pct_sem_acesso"])
    ]
    limite = float(ctx.df["anomalia_termica_c"].abs().max())
    fig = px.bar(
        piores, x="pop_sem_acesso_total", y="NM_BAIRRO", orientation="h",
        text="rotulo_barra",
        color="anomalia_termica_c", color_continuous_scale=config.ESCALA_CALOR,
        range_color=[-limite, limite],
        custom_data=["zona", "pct_sem_acesso", "texto_acesso", "texto_pop", "texto_calor"],
    )
    fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        marker_line_color="#64748B",
        marker_line_width=0.9,
        hovertemplate=(
            "<b>%{y}</b> (Zona %{customdata[0]})<br>"
            "Fora de 500 m: %{x:,.0f} moradores (%{customdata[1]:.0f}% do bairro)<br>"
            "Área atendida: %{customdata[2]}<br>%{customdata[3]}<br>"
            "%{customdata[4]}<extra></extra>"
        ),
    )
    fig.update_layout(
        height=485, margin={"t": 12, "r": 32, "b": 36, "l": 6}, separators=",.",
        xaxis={"range": [0, piores["pop_sem_acesso_total"].max() * 1.34],
               "title": "Moradores estimados sem acesso (e % fora do raio no bairro)"},
        yaxis_title="",
        coloraxis_colorbar={"title": "°C vs. média", "thickness": 10, "len": 0.65},
        hoverlabel=graficos.ROTULO_HOVER,
    )
    graficos.exibir(fig)
    st.caption(
        "Cor da barra = calor do bairro: os maiores déficits de praças estão em bairros periféricos "
        "ainda permeáveis e mais frescos (azul). Nota: a estimativa por área pode superestimar os "
        "desassistidos em bairros extensos com glebas não urbanizadas (como Angelim e Pedra Mole)."
    )


def mostrar(ctx: Contexto) -> None:
    dados = ctx.df_filtro
    populacao = dados["populacao"].sum()
    pct_total = dados["pop_acesso_total"].sum() / populacao * 100 if populacao else 0
    pct_parque = dados["pop_acesso_parque"].sum() / populacao * 100 if populacao else 0
    pct_praca = dados["pop_acesso_praca"].sum() / populacao * 100 if populacao else 0
    sem = dados["pop_sem_acesso_total"].sum()
    parques = len(ctx.camadas["parques"]["features"])
    pracas = len(ctx.camadas["pracas"]["features"])

    if ctx.filtrado:
        frase = (
            f"No recorte selecionado, cerca de <b>{fmt_br(sem, 0)} moradores</b> "
            f"(<b>{fmt_br(100 - pct_total, 0)}%</b>) estão fora do raio de 500 m. "
            f"A cobertura por praças atinge <b>{fmt_br(pct_praca, 0)}%</b> dos moradores, "
            f"contra <b>{fmt_br(pct_parque, 0)}%</b> por parques estruturados."
        )
    else:
        maiores = dados.nlargest(3, "pop_sem_acesso_total")
        nomes = html.escape(frase_lista_bairros(maiores["NM_BAIRRO"].tolist()))
        soma_mil = maiores["pop_sem_acesso_total"].sum() / 1000
        frase = (
            f"Cerca de <b>{round(sem / populacao * 10)} em cada 10 moradores</b> (42%) vivem fora do "
            f"alcance de 500 m — só {nomes} concentram <b>{fmt_br(soma_mil, 0)} mil</b> deles, em "
            "áreas de borda ainda permeáveis e mais frescas (barras azuis). Já na cidade consolidada, "
            f"o acesso apoia-se em <b>praças pontuais ({fmt_br(pct_praca, 0)}% atendidos)</b> e pouco em "
            f"<b>parques urbanos ({fmt_br(pct_parque, 0)}%)</b>, explicando por que bairros quentes "
            "como Promorar e Itararé têm praça perto, mas pouca sombra efetiva."
        )
    graficos.caixa_resumo(frase)

    c1, c2, c3 = st.columns(3)
    c1.metric(
        "População a até 500 m (estimativa)",
        f"{fmt_br(pct_total, 0)}%",
        help=(
            f"Cobertura combinada sem dupla contagem. Separadamente: {fmt_br(pct_praca, 0)}% vivem "
            f"a até 500 m de praças e {fmt_br(pct_parque, 0)}% a até 500 m de parques."
        ),
    )
    c2.metric(
        "Moradores sem acesso próximo",
        fmt_br(sem, 0),
        help="Estimativa obtida aplicando a fração de área descoberta de cada bairro à população do Censo 2022.",
    )
    c3.metric(
        "Equipamentos públicos mapeados",
        f"{parques} parques · {pracas} praças",
        help=f"Total de {parques + pracas} espaços públicos (26 parques em polígono, somando 827,5 ha, e 220 praças em ponto).",
    )

    col_mapa, col_ranking = st.columns([1.4, 1.1])
    with col_mapa:
        _mapa(ctx)
    with col_ranking:
        _ranking_sem_acesso(ctx)
