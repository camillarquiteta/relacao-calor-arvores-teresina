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


def _resumo(menor: dict, maior: dict) -> str:
    # A frase é montada a partir dos números: a conclusão muda se os dados mudarem
    dif = menor["calor"] - maior["calor"]
    if abs(dif) < config.TOLERANCIA_C:
        calor = "têm calor médio parecido com o dos"
    else:
        sentido = "quentes" if dif > 0 else "frescos"
        calor = f"são, em média, <b>{fmt_br(abs(dif))} °C mais {sentido}</b> que os"
    return (f"<b>Sombra é privilégio?</b> Os bairros do quarto de menor renda {calor} do quarto "
            f"de maior renda. A até 500 m de parques ou praças estão "
            f"<b>{fmt_br(menor['acesso'], 0)}%</b> dos moradores no primeiro grupo e "
            f"<b>{fmt_br(maior['acesso'], 0)}%</b> no segundo.")


def mostrar(ctx: Contexto) -> None:
    cidade = ctx.df[~ctx.df["renda_ausente"]]
    recorte = ctx.df_filtro[~ctx.df_filtro["renda_ausente"]]
    q25, q75 = cidade["renda_media"].quantile([0.25, 0.75])
    menor = _perfil(f"Menor renda (até R$ {fmt_br(q25, 0)})", cidade[cidade["renda_media"] <= q25])
    maior = _perfil(f"Maior renda (a partir de R$ {fmt_br(q75, 0)})", cidade[cidade["renda_media"] >= q75])
    graficos.caixa_resumo(_resumo(menor, maior))

    st.dataframe(
        pd.DataFrame([menor, maior]), hide_index=True, width="stretch",
        column_config={
            "grupo": "Grupo de bairros",
            "calor": st.column_config.NumberColumn("Calor (°C vs. média)", format="%+.1f"),
            "ndvi": st.column_config.NumberColumn("NDVI", format="%.2f"),
            "acesso": st.column_config.NumberColumn("Moradores a até 500 m", format="%.0f%%"),
            "moradores": st.column_config.NumberColumn("Moradores", format="%d"),
        },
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