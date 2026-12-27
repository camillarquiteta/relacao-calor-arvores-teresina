"""Aba 4 — Quem é mais vulnerável? Renda cruzada com calor, vegetação e acesso a parques/praças.

Exibe os 4 quartis completos de renda dos 122 bairros com dado divulgado pelo IBGE,
com médias ponderadas pela população para refletir a condição vivida pelo morador.
"""
import pandas as pd
import streamlit as st

from src import config, graficos
from src.dados import Contexto, fmt_br, media_ponderada


def _perfil_quartil(rotulo: str, grupo: pd.DataFrame) -> list[str]:
    pop = grupo["populacao"].sum()
    calor = media_ponderada(grupo, "anomalia_termica_c")
    ndvi = media_ponderada(grupo, "ndvi_media")
    densidade = media_ponderada(grupo, "densidade_hab_km2")
    acesso_tot = grupo["pop_acesso_total"].sum() / pop * 100
    acesso_parq = grupo["pop_acesso_parque"].sum() / pop * 100
    acesso_prac = grupo["pop_acesso_praca"].sum() / pop * 100

    if calor >= config.TOLERANCIA_C:
        txt_calor = f'<span class="quente">▲ +{fmt_br(calor)} °C</span>'
    elif calor <= -config.TOLERANCIA_C:
        txt_calor = f'<span class="fresco">▼ −{fmt_br(abs(calor))} °C</span>'
    else:
        txt_calor = "≈ 0,0 °C"

    return [
        rotulo,
        txt_calor,
        fmt_br(ndvi, 2),
        f"{fmt_br(acesso_tot, 0)}%",
        f"{fmt_br(acesso_parq, 0)}%",
        f"{fmt_br(acesso_prac, 0)}%",
        f"{fmt_br(densidade, 0)} hab/km²",
        fmt_br(pop, 0),
    ]


def _resumo(acesso_q1: float, acesso_q4: float, parq_q12: float, parq_q4: float,
            pop_quentes_mediana: float) -> str:
    return (
        f"<b>Duas desigualdades distintas:</b> o acesso a áreas públicas sobe fortemente com a renda "
        f"— de <b>{fmt_br(acesso_q1, 0)}%</b> no quartil mais pobre para <b>{fmt_br(acesso_q4, 0)}%</b> "
        f"no mais rico (em <b>parques estruturados</b>, vai de <b>{fmt_br(parq_q12, 0)}%</b> na metade "
        f"de menor renda para <b>{fmt_br(parq_q4, 0)}%</b> no topo). Já o <b>calor superficial</b> "
        "concentra-se nos <b>bairros populares adensados de renda média-baixa e média-alta "
        "(Q2 e Q3, +0,3 °C a +0,5 °C)</b>, como Promorar e Itararé, enquanto o 1º quartil (−0,4 °C) "
        f"reúne periferias menos impermeabilizadas, porém sem praças. Ao todo, "
        f"<b>{fmt_br(pop_quentes_mediana, 0)} moradores</b> vivem em bairros quentes (≥ +0,25 °C) "
        "com renda até a mediana da cidade."
    )


def mostrar(ctx: Contexto) -> None:
    cidade = ctx.df[~ctx.df["renda_ausente"]].copy()
    recorte = ctx.df_filtro[~ctx.df_filtro["renda_ausente"]].copy()

    q25, q50, q75 = cidade["renda_media"].quantile([0.25, 0.50, 0.75])
    faixas = [
        (f"1º quartil — Menor renda (até R$ {fmt_br(q25, 0)})", cidade["renda_media"] <= q25),
        (f"2º quartil — Média-baixa (R$ {fmt_br(q25, 0)} a R$ {fmt_br(q50, 0)})",
         (cidade["renda_media"] > q25) & (cidade["renda_media"] <= q50)),
        (f"3º quartil — Média-alta (R$ {fmt_br(q50, 0)} a R$ {fmt_br(q75, 0)})",
         (cidade["renda_media"] > q50) & (cidade["renda_media"] <= q75)),
        (f"4º quartil — Maior renda (acima de R$ {fmt_br(q75, 0)})", cidade["renda_media"] > q75),
    ]

    g_q1 = cidade[faixas[0][1]]
    g_q4 = cidade[faixas[3][1]]
    g_metade_menor = cidade[cidade["renda_media"] <= q50]
    quentes_cidade = cidade[(cidade["renda_media"] <= q50)
                            & (cidade["anomalia_termica_c"] >= config.CORTE_CALOR_C)]

    graficos.caixa_resumo(_resumo(
        g_q1["pop_acesso_total"].sum() / g_q1["populacao"].sum() * 100,
        g_q4["pop_acesso_total"].sum() / g_q4["populacao"].sum() * 100,
        g_metade_menor["pop_acesso_parque"].sum() / g_metade_menor["populacao"].sum() * 100,
        g_q4["pop_acesso_parque"].sum() / g_q4["populacao"].sum() * 100,
        quentes_cidade["populacao"].sum(),
    ))

    graficos.tabela_html(
        ["Quartil de bairros (122 bairros)", "Calor vs. média", "NDVI", "Acesso 500 m",
         "Só parques", "Só praças", "Densidade média", "Moradores"],
        [_perfil_quartil(rotulo, cidade[mascara]) for rotulo, mascara in faixas],
    )
    st.caption(
        "Cobre 100% dos 122 bairros com renda divulgada (788.709 moradores); médias ponderadas pela população de cada bairro."
    )

    if recorte.empty:
        st.info("Não há renda média divulgada pelo IBGE para o recorte selecionado (sigilo estatístico).")
    else:
        vuln_mediana = recorte[(recorte["renda_media"] <= q50)
                               & (recorte["anomalia_termica_c"] >= config.CORTE_CALOR_C)]
        vuln_q1 = recorte[(recorte["renda_media"] <= q25)
                          & (recorte["anomalia_termica_c"] >= config.TOLERANCIA_C)]
        c1, c2, c3 = st.columns(3)
        c1.metric("População no recorte", fmt_br(ctx.df_filtro["populacao"].sum(), 0))
        c2.metric("Renda mediana entre bairros", f"R$ {fmt_br(recorte['renda_media'].median(), 0)}")
        c3.metric(
            "Moradores em ilhas de calor (renda ≤ mediana)",
            fmt_br(vuln_mediana["populacao"].sum(), 0),
            help=(
                f"Bairros com anomalia ≥ +{fmt_br(config.CORTE_CALOR_C, 2)} °C e renda até a mediana "
                f"da cidade (R$ {fmt_br(q50, 0)}). No recorte estrito do 1º quartil (até R$ {fmt_br(q25, 0)}) "
                f"com anomalia ≥ +0,05 °C, são {fmt_br(vuln_q1['populacao'].sum(), 0)} moradores."
            ),
        )

        col_mapa, col_dispersao = st.columns([1.05, 1])
        with col_mapa:
            st.subheader("Renda média por bairro")
            graficos.exibir(graficos.mapa_coropletico(
                recorte, ctx.geojson, "renda_media", "Renda (R$)", config.ESCALA_RENDA,
                ["NM_BAIRRO", "zona", "texto_renda", "texto_pop", "texto_calor", "texto_acesso"],
                "<b>%{customdata[0]}</b> (Zona %{customdata[1]})<br>Renda média: %{customdata[2]}<br>"
                "%{customdata[3]}<br>%{customdata[4]}<br>Acesso 500 m: %{customdata[5]}",
                limites=[cidade["renda_media"].min(), cidade["renda_media"].max()],
            ))
        with col_dispersao:
            st.subheader("Renda × condições do bairro (escala log)")
            opcoes = {
                "Calor": ("anomalia_termica_c", "Diferença de calor da média (°C)"),
                "Acesso total (500 m)": ("pct_acesso_total", "Área a até 500 m de parque/praça (%)"),
                "Acesso a parques": ("pct_acesso_parque", "Área a até 500 m de parques (%)"),
            }
            coluna, titulo = opcoes[st.radio("Comparar renda com:", list(opcoes), horizontal=True)]
            graficos.exibir(graficos.dispersao(
                ctx, cidade, "renda_media", coluna,
                "Renda média do responsável — escala logarítmica (R$)", titulo,
                ["NM_BAIRRO", "zona", "texto_renda", "texto_acesso", "pct_acesso_parque", "texto_calor"],
                "<b>%{customdata[0]}</b> (Zona %{customdata[1]})<br>Renda: %{customdata[2]}<br>"
                "Acesso combinado: %{customdata[3]} (Parques: %{customdata[4]:.0f}%)<br>%{customdata[5]}",
                limite_calor=float(ctx.df["anomalia_termica_c"].abs().max()),
                log_x=True,
                rotulos_ref=config.BAIRROS_REFERENCIA,
            ))
            st.caption("Eixo horizontal em escala logarítmica para evitar compressão dos bairros entre R$ 1,1 mil e R$ 4 mil.")

    sem_renda = ctx.df[ctx.df["renda_ausente"]]
    if not sem_renda.empty:
        nomes_sr = ", ".join(
            f"{r['NM_BAIRRO']} ({fmt_br(r['populacao'], 0)} moradores)" for _, r in sem_renda.iterrows()
        )
        st.caption(
            f"Nota: bairro sem renda média divulgada no Censo 2022 por sigilo estatístico do IBGE: {nomes_sr}."
        )
