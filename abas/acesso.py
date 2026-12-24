"""Aba 3 — Quanto da população vive a até 500 m de parques e praças?

Método: buffer euclidiano de 500 m. A população atendida é estimada pela fração de
área coberta, supondo moradores distribuídos uniformemente dentro de cada bairro.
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
            ["NM_BAIRRO", "texto_acesso", "pct_acesso_parque", "pct_acesso_praca"],
            "<b>%{customdata[0]}</b><br>Acesso combinado: %{customdata[1]}<br>"
            "Só parques: %{customdata[2]:.0f}% · Só praças: %{customdata[3]:.0f}%",
            limites=[0, 100],
        ))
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
    st.caption("Verde escuro: parques · Verde claro: praças · Azul: raio de 500 m.")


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
    st.subheader("Onde há mais moradores sem acesso")
    dados = ctx.df_filtro
    # Ordena por pessoas, não por %: evita barras zeradas e considera o tamanho do bairro
    piores = dados[dados["pop_sem_acesso_total"] > 0].nlargest(12, "pop_sem_acesso_total").iloc[::-1]
    if piores.empty:
        st.info("Todos os moradores do recorte estão a até 500 m (estimativa).")
        return
    limite = float(ctx.df["anomalia_termica_c"].abs().max())
    fig = px.bar(
        piores, x="pop_sem_acesso_total", y="NM_BAIRRO", orientation="h",
        color="anomalia_termica_c", color_continuous_scale=config.ESCALA_CALOR,
        range_color=[-limite, limite], custom_data=["texto_acesso", "texto_pop", "texto_calor"],
    )
    fig.update_traces(
        texttemplate="%{x:,.0f}", textposition="outside",
        hovertemplate="<b>%{y}</b><br>Sem acesso: %{x:,.0f} (estimativa)<br>"
                      "Área atendida: %{customdata[0]}<br>%{customdata[1]}<br>"
                      "%{customdata[2]}<extra></extra>",
    )
    fig.update_layout(
        height=485, margin={"t": 12, "r": 24, "b": 36, "l": 6}, separators=",.",
        xaxis={"range": [0, piores["pop_sem_acesso_total"].max() * 1.2],
               "title": "Moradores fora do raio de 500 m"},
        yaxis_title="", coloraxis_colorbar={"title": "°C", "thickness": 10, "len": 0.65},
        hoverlabel=graficos.ROTULO_HOVER,
    )
    graficos.exibir(fig)


def mostrar(ctx: Contexto) -> None:
    dados = ctx.df_filtro
    populacao = dados["populacao"].sum()
    pct = dados["pop_acesso_total"].sum() / populacao * 100 if populacao else 0
    sem = dados["pop_sem_acesso_total"].sum()
    parques = len(ctx.camadas["parques"]["features"])
    pracas = len(ctx.camadas["pracas"]["features"])

    if ctx.filtrado:
        # Com filtro, "os 3 maiores" não faz sentido: mostra só o total do recorte
        frase = (f"No recorte, cerca de <b>{fmt_br(sem, 0)} moradores</b> não têm "
                 "parque ou praça a até 500 m.")
    else:
        maiores = dados.nlargest(3, "pop_sem_acesso_total")
        nomes = html.escape(frase_lista_bairros(maiores["NM_BAIRRO"].tolist()))
        soma_mil = maiores["pop_sem_acesso_total"].sum() / 1000
        frase = (f"Cerca de <b>{round(sem / populacao * 10)} em cada 10 moradores</b> não têm "
                 f"acesso a equipamentos públicos de lazer até 500 m. Só {nomes} somam cerca de "
                 f"<b>{fmt_br(soma_mil, 0)} mil</b> deles. "
                 f"A falta predomina nas áreas mais distantes do centro, o que sugere que a "
                 "cidade se expandiu e a infraestrutura precisa acompanhar esse crescimento.")
    graficos.caixa_resumo(frase)

    c1, c2, c3 = st.columns(3)
    c1.metric("População a até 500 m (estimativa)", f"{fmt_br(pct, 0)}%")
    c2.metric("Moradores sem acesso próximo", fmt_br(sem, 0))
    c3.metric("Parques e praças mapeados", f"{parques} e {pracas}")

    col_mapa, col_ranking = st.columns([1.45, 1.05])
    with col_mapa:
        _mapa(ctx)
    with col_ranking:
        _ranking_sem_acesso(ctx)
