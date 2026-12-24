"""Aba 4 — Quem é mais vulnerável? Renda cruzada com calor, vegetação e acesso.

Compara o quarto de bairros de menor renda com o de maior renda. As médias são
ponderadas pela população, para descrever a situação do morador e não a do polígono.
"""
import pandas as pd
import streamlit as st

from src import config, graficos
from src.dados import Contexto, fmt_br, media_ponderada


def _perfil(nome: str, grupo: pd.DataFrame) -> dict:
    return {
        "grupo": nome,
        "calor": media_ponderada(grupo, "anomalia_termica_c"),
        "ndvi": media_ponderada(grupo, "ndvi_media"),
        "acesso": grupo["pop_acesso_total"].sum() / grupo["populacao"].sum() * 100,
        "moradores": grupo["populacao"].sum(),
    }


def _resumo(menor: dict, maior: dict, quentes: float) -> str:
    # Percentuais convertidos em "x em cada y", mais fáceis de ler
    em_3 = round(menor["acesso"] / 100 * 3)
    em_10 = round(maior["acesso"] / 10)
    return (f"Só <b>{em_3} em cada 3 moradores</b> dos bairros de menor renda "
            f"{'tem' if em_3 == 1 else 'têm'} parque ou praça perto, contra "
            f"<b>{em_10} em cada 10</b> nos de maior renda. E cerca de "
            f"<b>{fmt_br(quentes / 1000, 0)} mil pessoas</b> somam duas desvantagens: "
            "menor renda e bairro mais quente que a média.")


def mostrar(ctx: Contexto) -> None:
    cidade = ctx.df[~ctx.df["renda_ausente"]]
    recorte = ctx.df_filtro[~ctx.df_filtro["renda_ausente"]]
    q25, q75 = cidade["renda_media"].quantile([0.25, 0.75])
    menor = _perfil(f"Menor renda (até R$ {fmt_br(q25, 0)})", cidade[cidade["renda_media"] <= q25])
    maior = _perfil(f"Maior renda (a partir de R$ {fmt_br(q75, 0)})", cidade[cidade["renda_media"] >= q75])
    # Moradores que acumulam menor renda e calor acima da média, na cidade inteira
    quentes = cidade[(cidade["renda_media"] <= q25)
                     & (cidade["anomalia_termica_c"] >= config.TOLERANCIA_C)]
    graficos.caixa_resumo(_resumo(menor, maior, quentes["populacao"].sum()))

    graficos.tabela_html(
        ["Grupo de bairros", "Calor vs. média", "NDVI", "A até 500 m", "Moradores"],
        [[g["grupo"], f'{"+" if g["calor"] > 0 else ""}{fmt_br(g["calor"])} °C', fmt_br(g["ndvi"], 2),
          f'{fmt_br(g["acesso"], 0)}%', fmt_br(g["moradores"], 0)] for g in (menor, maior)],
    )
    st.caption("Comparação feita com a cidade inteira; médias ponderadas pela população.")

    if recorte.empty:
        st.info("Não há renda média divulgada pelo IBGE para o recorte selecionado.")
    else:
        vulneraveis = recorte[(recorte["renda_media"] <= q25)
                              & (recorte["anomalia_termica_c"] >= config.TOLERANCIA_C)]
        c1, c2, c3 = st.columns(3)
        c1.metric("População no recorte", fmt_br(ctx.df_filtro["populacao"].sum(), 0))
        c2.metric("Renda mediana entre bairros", f"R$ {fmt_br(recorte['renda_media'].median(), 0)}")
        c3.metric("Moradores em bairros quentes e de menor renda",
                  fmt_br(vulneraveis["populacao"].sum(), 0))

        col_mapa, col_dispersao = st.columns([1.05, 1])
        with col_mapa:
            st.subheader("Renda média por bairro")
            graficos.exibir(graficos.mapa_coropletico(
                recorte, ctx.geojson, "renda_media", "Renda (R$)", config.ESCALA_RENDA,
                ["NM_BAIRRO", "texto_renda", "texto_pop", "texto_calor"],
                "<b>%{customdata[0]}</b><br>Renda média: %{customdata[1]}<br>"
                "%{customdata[2]}<br>%{customdata[3]}",
                limites=[cidade["renda_media"].min(), cidade["renda_media"].max()],
            ))
        with col_dispersao:
            st.subheader("Renda × condições do bairro")
            opcoes = {
                "Calor": ("anomalia_termica_c", "Diferença de calor da média (°C)"),
                "Acesso a pé": ("pct_acesso_total", "Área a até 500 m (%)"),
            }
            coluna, titulo = opcoes[st.radio("Comparar renda com:", list(opcoes), horizontal=True)]
            graficos.exibir(graficos.dispersao(
                ctx, cidade, "renda_media", coluna, "Renda média do responsável (R$)", titulo,
                ["NM_BAIRRO", "texto_renda", "texto_acesso", "texto_calor"],
                "<b>%{customdata[0]}</b><br>Renda: %{customdata[1]}<br>"
                "Acesso a pé: %{customdata[2]}<br>%{customdata[3]}",
                limite_calor=float(ctx.df["anomalia_termica_c"].abs().max()),
            ))

    sem_renda = int(ctx.df["renda_ausente"].sum())
    if sem_renda:
        st.caption(f"Nota: bairros sem renda média divulgada no Censo 2022 (provável sigilo "
                   f"estatístico): {sem_renda}.")
