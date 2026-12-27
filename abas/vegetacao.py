"""Aba 2 — Qual a relação entre calor de superfície e cobertura vegetal? (NDVI × anomalia)."""
import html

import streamlit as st
from folium.raster_layers import ImageOverlay
from streamlit_folium import st_folium

from src import config, graficos
from src.dados import Contexto, fmt_br, frase_lista_bairros


def _resumo(ctx: Contexto) -> str:
    df = ctx.df
    r = df["ndvi_media"].corr(df["anomalia_termica_c"])
    frescos = df.nsmallest(6, "anomalia_termica_c")
    quentes = df.nlargest(6, "anomalia_termica_c")
    texto = (
        f"<b>Vegetação × calor superficial:</b> entre os 123 bairros, a correlação é "
        f"<b>r = {fmt_br(r, 2)}</b> (e <b>r = {fmt_br(config.R_NDVI_LST_L2, 2)}</b> no produto "
        "atmosférico <code>ST_B10</code>). Correlação não prova causa isolada — e parte dela vem "
        "do ajuste de emissividade pelo próprio NDVI —, mas confirma a tendência física: "
        "<b>quanto maior a cobertura vegetal ativa, menor a temperatura de superfície</b>. "
        f"Os 6 polígonos mais frescos têm NDVI médio de <b>{fmt_br(frescos['ndvi_media'].mean(), 2)}</b> "
        f"(<b>{fmt_br(abs(frescos['anomalia_termica_c'].mean()))} °C abaixo</b> da média), contra "
        f"<b>{fmt_br(quentes['ndvi_media'].mean(), 2)}</b> nos 6 mais quentes "
        f"(<b>+{fmt_br(quentes['anomalia_termica_c'].mean())} °C</b>)."
    )
    if ctx.filtrado:
        rec = ctx.df_filtro
        nomes = html.escape(frase_lista_bairros(rec["NM_BAIRRO"].tolist()))
        calor_med = rec["anomalia_termica_c"].mean()
        sinal = "+" if calor_med > 0 else ""
        texto += (
            f"<br><b>Recorte selecionado ({nomes}):</b> NDVI médio de "
            f"<b>{fmt_br(rec['ndvi_media'].mean(), 2)}</b> e anomalia térmica média de "
            f"<b>{sinal}{fmt_br(calor_med)} °C</b>."
        )
    return texto


def _manchas(ctx: Contexto) -> None:
    st.subheader("Manchas intrabairro — pixel de 30 m (escala ±5 °C)")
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
    st.caption(
        "Atenção à escala: no pixel de 30 m a variação vai de −5 °C a +5 °C (mais ampla que a média por bairro). "
        "Faixas brancas correspondem aos rios Parnaíba e Poti, removidos via máscara MNDWI."
    )


def mostrar(ctx: Contexto) -> None:
    graficos.caixa_resumo(_resumo(ctx))
    col_dispersao, col_manchas = st.columns([1.08, 1])
    with col_dispersao:
        st.subheader("Média por bairro (escala ±2,7 °C)")
        graficos.exibir(graficos.dispersao(
            ctx, ctx.df, "ndvi_media", "anomalia_termica_c",
            "Índice de vegetação ativo — NDVI (dez–jul)", "Diferença de calor da média (°C)",
            ["NM_BAIRRO", "zona", "texto_calor", "texto_verde", "texto_pop"],
            "<b>%{customdata[0]}</b> (Zona %{customdata[1]})<br>%{customdata[2]}<br>"
            "Vegetação: %{customdata[3]}<br>%{customdata[4]}",
            limite_calor=float(ctx.df["anomalia_termica_c"].abs().max()),
            tendencia=True,
            rotulos_ref=config.BAIRROS_REFERENCIA,
        ))
        st.caption(
            "Tamanho da bolha: população (Censo 2022) · Linha tracejada: regressão linear simples (123 bairros). "
            "Em dez–jul, o NDVI inclui tanto copas arbóreas quanto gramíneas e terrenos permeáveis úmidos."
        )
    with col_manchas:
        _manchas(ctx)
