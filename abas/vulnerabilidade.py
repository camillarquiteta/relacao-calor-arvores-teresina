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


# Diferença de acesso, em pontos percentuais, a partir da qual é tratada como relevante
DIF_ACESSO_PP = 5


def _resumo(menor: dict, maior: dict) -> str:
    # Conclusão e números saem dos dados: o texto muda se os dados mudarem
    calor = menor["calor"] - maior["calor"]
    mais_quente = calor >= config.TOLERANCIA_C
    menos_acesso = maior["acesso"] - menor["acesso"] >= DIF_ACESSO_PP
    if menos_acesso and not mais_quente:
        conclusao = "Nestes dados, o privilégio está no acesso a parques e praças, não na temperatura."
    elif menos_acesso:
        conclusao = "A desigualdade aparece na temperatura e no acesso a parques e praças."
    elif mais_quente:
        conclusao = "A desigualdade aparece na temperatura, não no acesso."
    else:
        conclusao = "Não há desvantagem clara para os bairros de menor renda."

    if abs(calor) < config.TOLERANCIA_C:
        temperatura = "têm calor médio parecido com o dos"
    else:
        sentido = "quentes" if calor > 0 else "frescos"
        temperatura = f"são, em média, {fmt_br(abs(calor))} °C mais {sentido} que os"
    return (f"<b>Sombra é privilégio? {conclusao}</b><br>"
            f"{'Só ' if menos_acesso else ''}<b>{fmt_br(menor['acesso'], 0)}%</b> dos moradores do quarto de menor renda estão a "
            f"até 500 m de um parque ou praça, contra <b>{fmt_br(maior['acesso'], 0)}%</b> no de maior "
            f"renda. Os bairros de menor renda {temperatura} de maior renda.")


def mostrar(ctx: Contexto) -> None:
    cidade = ctx.df[~ctx.df["renda_ausente"]]
    recorte = ctx.df_filtro[~ctx.df_filtro["renda_ausente"]]
    q25, q75 = cidade["renda_media"].quantile([0.25, 0.75])
    menor = _perfil(f"Menor renda (até R$ {fmt_br(q25, 0)})", cidade[cidade["renda_media"] <= q25])
    maior = _perfil(f"Maior renda (a partir de R$ {fmt_br(q75, 0)})", cidade[cidade["renda_media"] >= q75])
    graficos.caixa_resumo(_resumo(menor, maior))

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
