"""Aba 2 — Qual a relação entre calor e cobertura vegetal? (NDVI × anomalia térmica)."""
import html

import streamlit as st
from folium.raster_layers import ImageOverlay
from streamlit_folium import st_folium

from src import config, graficos
from src.dados import Contexto, fmt_br


def _resumo(df) -> str:
    # Pearson entre as médias por bairro
    r = df["ndvi_media"].corr(df["anomalia_termica_c"])
    # Extremos de temperatura, para ilustrar a tendência com números
    frescos = df.nsmallest(6, "anomalia_termica_c")
    quentes = df.nlargest(6, "anomalia_termica_c")
    return (
        f"<b>Vegetação × calor:</b> entre os bairros analisados, a correlação é "
        f"<b>r = {fmt_br(r, 2)}</b> (quanto mais perto de −1, mais os bairros verdes tendem "
        "a ser os mais frescos). Correlação sozinha não prova causa, mas nos mostra a tendência: "
        f"<b>Quanto mais verde, menos calor</b>. Os 6 bairros mais frescos têm índice de vegetação (NDVI) médio de "
        f"<b>{fmt_br(frescos['ndvi_media'].mean(), 2)}</b> e ficam "
        f"<b>{fmt_br(abs(frescos['anomalia_termica_c'].mean()))} °C abaixo</b> da média da cidade, "
        f"enquanto os 6 mais quentes têm <b>{fmt_br(quentes['ndvi_media'].mean(), 2)}</b> "
        f"e ficam <b>{fmt_br(quentes['anomalia_termica_c'].mean())} °C acima</b>.")


def _manchas(ctx: Contexto) -> None:
    st.subheader("Manchas dentro dos bairros")
    png_calor = config.DATA_DIR / "lst_anomalia_teresina.png"
    png_ndvi = config.DATA_DIR / "ndvi_teresina.png"
    limites = ctx.meta.get("bounds_folium")
    if not (limites and png_calor.exists()):
        st.info("As imagens de manchas contínuas não foram encontradas em `data-processed/`.")
        return

    opcoes = ["Calor (manchas)"] + (["Vegetação (manchas)"] if png_ndvi.exists() else [])
    escolha = st.radio("Exibir mapa de:", opcoes, horizontal=True, label_visibility="collapsed")
    bordas = st.checkbox("Mostrar contorno dos bairros", value=True)
    eh_calor = escolha.startswith("Calor")

    mapa = graficos.mapa_base(ctx.meta)
    ImageOverlay(image=str(png_calor if eh_calor else png_ndvi),
                 bounds=limites, opacity=0.9).add_to(mapa)
    if bordas:
        graficos.contornos(mapa, ctx, ["NM_BAIRRO", "texto_calor", "texto_verde"],
                           ["Bairro:", "Calor:", "Vegetação:"])
    st_folium(mapa, width=None, height=390, returned_objects=[],
              key=f"manchas_{escolha}_{bordas}_{'_'.join(ctx.selecionados)}")

    if eh_calor:
        n = config.LIMITE_RASTER_C
        graficos.legenda_gradiente(ctx.meta.get("palette_anomalia", config.PALETA_RASTER_CALOR),
                                   f"−{n} °C (mais fresco)", "Média", f"+{n} °C (mais quente)")
    else:
        graficos.legenda_gradiente(ctx.meta.get("palette_ndvi", config.PALETA_RASTER_NDVI),
                                   "Pouca vegetação", "Moderada", "Muita vegetação")
    st.caption("As faixas brancas acompanham os rios, retirados do cálculo para não distorcer a cor.")


def mostrar(ctx: Contexto) -> None:
    graficos.caixa_resumo(_resumo(ctx.df))
    col_dispersao, col_manchas = st.columns([1.08, 1])
    with col_dispersao:
        st.subheader("Vegetação × calor em cada bairro")
        graficos.exibir(graficos.dispersao(
            ctx, ctx.df, "ndvi_media", "anomalia_termica_c",
            "Índice de vegetação (NDVI)", "Diferença de calor da média (°C)",
            ["NM_BAIRRO", "texto_calor", "texto_verde"],
            "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>Vegetação: %{customdata[2]}",
            limite_calor=float(ctx.df["anomalia_termica_c"].abs().max()), tendencia=True,
        ))
        st.caption("O tamanho da bolha representa a população. A linha tracejada é a tendência da cidade.")
    with col_manchas:
        _manchas(ctx)
        