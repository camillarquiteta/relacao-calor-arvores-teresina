"""Aba 1 — Onde está o calor? Anomalia da temperatura de superfície por bairro."""
import html

import streamlit as st

from src import config, graficos
from src.dados import Contexto, fmt_br


def _resumo(dados, base_completa) -> str:
    quente = dados.loc[dados["anomalia_termica_c"].idxmax()]
    fresco = dados.loc[dados["anomalia_termica_c"].idxmin()]
    if len(dados) == 1:
        return (
            f"<b>{html.escape(quente['NM_BAIRRO'])}</b> ({html.escape(quente['zona'])}, "
            f"{fmt_br(quente['populacao'], 0)} moradores) tem temperatura de superfície "
            f"<b>{quente['texto_calor']}</b>, cobertura vegetal <b>{quente['classe_verde']}</b> "
            f"(NDVI {fmt_br(quente['ndvi_media'], 2)}) e <b>{fmt_br(quente['pct_acesso_total'], 0)}%</b> "
            "da área a até 500 m de parques ou praças."
        )
    amplitude = quente["anomalia_termica_c"] - fresco["anomalia_termica_c"]
    texto = (
        f"<b>Temperatura de superfície na manhã (~10h):</b> entre o polígono mais quente "
        f"(<b>{html.escape(quente['NM_BAIRRO'])}</b>, {quente['texto_calor']}) e o mais fresco "
        f"(<b>{html.escape(fresco['NM_BAIRRO'])}</b>, {fresco['texto_calor']}) há "
        f"<b>{fmt_br(amplitude)} °C</b> de diferença no sensor TOA "
        "(equivalente a <b>7,8 °C</b> após correção atmosférica no produto <code>ST_B10</code>)."
    )
    if len(dados) == len(base_completa):
        residenciais = dados[dados["populacao"] >= config.MIN_POP_OCUPACAO]
        fresco_res = residenciais.loc[residenciais["anomalia_termica_c"].idxmin()]
        texto += (
            f" Como <b>Embrapa</b> e <b>Zoobotânico</b> são grandes áreas institucionais/ambientais "
            f"(&lt; 700 moradores), entre bairros residenciais (≥ 1.000 hab.) o extremo mais fresco é "
            f"<b>{html.escape(fresco_res['NM_BAIRRO'])}</b> ({fresco_res['texto_calor']})."
        )
    return texto


def _tabela(dados, titulo: str) -> None:
    st.subheader(titulo)
    linhas = []
    for _, bairro in dados.iterrows():
        valor = bairro["anomalia_termica_c"]
        # Seta e sinal repetem a informação da cor, para quem não distingue as cores
        if valor >= config.TOLERANCIA_C:
            calor = f'<span class="quente">▲ +{fmt_br(valor)} °C</span>'
        elif valor <= -config.TOLERANCIA_C:
            calor = f'<span class="fresco">▼ −{fmt_br(abs(valor))} °C</span>'
        else:
            calor = "≈ média"
        linhas.append([
            html.escape(bairro["NM_BAIRRO"]),
            calor,
            bairro["classe_verde"],
            fmt_br(bairro["populacao"], 0),
        ])
    graficos.tabela_html(["Bairro", "Calor", "Vegetação", "Moradores"], linhas)


def mostrar(ctx: Contexto) -> None:
    dados = ctx.df_filtro
    anomalia = dados["anomalia_termica_c"]
    graficos.caixa_resumo(_resumo(dados, ctx.df))

    c1, c2, c3 = st.columns(3)
    c1.metric(
        "População nos bairros",
        fmt_br(dados["populacao"].sum(), 0),
        help=(
            "Soma dos 123 bairros oficiais do Censo 2022 (788.718 hab.). Os demais 77.582 moradores "
            "do município (866.300 hab.) estão na zona rural ou fora da malha oficial de bairros."
        ),
    )
    if len(dados) == 1:
        c2.metric("Diferença vs. média da cidade", f"{fmt_br(anomalia.iloc[0])} °C")
    else:
        c2.metric(
            "Amplitude quente × fresco (TOA)",
            f"{fmt_br(anomalia.max() - anomalia.min())} °C",
            help=(
                "Anomalia calculada sobre T1_TOA para cobrir 100% dos bairros sem lacunas. "
                "No produto corrigido da atmosfera (ST_B10, 122 bairros), a amplitude atinge 7,8 °C."
            ),
        )
    acima = int((anomalia >= config.TOLERANCIA_C).sum())
    c3.metric(
        "Acima da média da cidade",
        f"{acima} de {len(dados)}",
        help=(
            "Referência (0 °C): média simples dos 123 bairros (28,7 °C TOA / 39,2 °C ST_B10). "
            "Considera bairros com anomalia ≥ +0,05 °C; valores entre −0,04 °C e +0,04 °C contam como na média."
        ),
    )

    col_mapa, col_tabela = st.columns([1.75, 1.1])
    limite = float(ctx.df["anomalia_termica_c"].abs().max())
    with col_mapa, st.container(key="cartao_mapa"):
        st.subheader("Anomalia de temperatura de superfície por bairro")
        graficos.exibir(graficos.mapa_coropletico(
            dados, ctx.geojson, "anomalia_termica_c", "°C vs. média", config.ESCALA_CALOR,
            ["NM_BAIRRO", "zona", "texto_calor", "texto_verde", "texto_pop"],
            "<b>%{customdata[0]}</b> (Zona %{customdata[1]})<br>%{customdata[2]}<br>"
            "Vegetação: %{customdata[3]}<br>%{customdata[4]}",
            # Escala simétrica: mantém o zero (média simples dos 123 bairros) no centro da paleta
            limites=[-limite, limite],
        ))
        st.caption(
            "Temperatura de superfície na passagem matinal do satélite (~10h), não temperatura do ar. "
            "Azul: abaixo da média dos 123 bairros; vermelho: acima."
        )

    with col_tabela, st.container(key="cartao_ranking"):
        ordenado = dados.sort_values("anomalia_termica_c", ascending=False)
        # Com menos de 12 bairros, os dois rankings de 6 repetiriam linhas
        if len(dados) < 12:
            _tabela(ordenado, "Bairros no recorte")
        else:
            _tabela(ordenado.head(6), "6 mais quentes")
            _tabela(ordenado.tail(6).iloc[::-1], "6 mais frescos")
        st.caption(
            "Faixas de NDVI: muito baixa (< 0,30) · baixa (0,30–0,42) · "
            "moderada (0,42–0,54) · alta (≥ 0,54)."
        )