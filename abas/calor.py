"""Aba 1 — Onde está o calor? Anomalia da temperatura de superfície por bairro."""
import html

import streamlit as st

from src import config, graficos
from src.dados import Contexto, fmt_br


def _resumo(dados) -> str:
    quente = dados.loc[dados["anomalia_termica_c"].idxmax()]
    fresco = dados.loc[dados["anomalia_termica_c"].idxmin()]
    if len(dados) == 1:
        return (f"<b>{html.escape(quente['NM_BAIRRO'])}</b> está <b>{quente['texto_calor']}</b>, "
                f"tem vegetação <b>{quente['classe_verde']}</b> e "
                f"<b>{fmt_br(quente['pct_acesso_total'], 0)}%</b> da área a até 500 m de parques ou praças.")
    amplitude = quente["anomalia_termica_c"] - fresco["anomalia_termica_c"]
    return (f"<b>O calor se distribui por igual?</b> Entre o bairro mais quente "
            f"(<b>{html.escape(quente['NM_BAIRRO'])}</b>, {quente['texto_calor']}) e o mais fresco "
            f"(<b>{html.escape(fresco['NM_BAIRRO'])}</b>, {fresco['texto_calor']}) há "
            f"<b>{fmt_br(amplitude)} °C</b> de diferença.")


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
        linhas.append([html.escape(bairro["NM_BAIRRO"]), calor, bairro["classe_verde"]])
    graficos.tabela_html(["Bairro", "Calor", "Vegetação"], linhas)


def mostrar(ctx: Contexto) -> None:
    dados = ctx.df_filtro
    anomalia = dados["anomalia_termica_c"]
    graficos.caixa_resumo(_resumo(dados))

    c1, c2, c3 = st.columns(3)
    c1.metric("População no recorte", fmt_br(dados["populacao"].sum(), 0))
    if len(dados) == 1:
        c2.metric("Diferença da média", f"{fmt_br(anomalia.iloc[0])} °C")
    else:
        c2.metric("Diferença quente × fresco", f"{fmt_br(anomalia.max() - anomalia.min())} °C")
    acima = int((anomalia >= config.TOLERANCIA_C).sum())
    c3.metric("Bairros acima da média", f"{acima} de {len(dados)}")

    col_mapa, col_tabela = st.columns([1.85, 1])
    limite = float(ctx.df["anomalia_termica_c"].abs().max())
    with col_mapa, st.container(key="cartao_mapa"):
        st.subheader("Diferença de calor por bairro")
        graficos.exibir(graficos.mapa_coropletico(
            dados, ctx.geojson, "anomalia_termica_c", "°C vs. média", config.ESCALA_CALOR,
            ["NM_BAIRRO", "texto_calor", "texto_verde"],
            "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>Vegetação: %{customdata[2]}",
            # Escala simétrica: mantém o zero (média da cidade) no centro da paleta
            limites=[-limite, limite],
        ))
        st.caption("Azul indica bairros mais frescos que a média; vermelho, mais quentes.")

    with col_tabela, st.container(key="cartao_ranking"):
        ordenado = dados.sort_values("anomalia_termica_c", ascending=False)
        # Com menos de 12 bairros, os dois rankings de 6 repetiriam linhas
        if len(dados) < 12:
            _tabela(ordenado, "Bairros no recorte")
        else:
            _tabela(ordenado.head(6), "6 mais quentes")
            _tabela(ordenado.tail(6).iloc[::-1], "6 mais frescos")

            