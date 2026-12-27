"""Aba 5 — Onde e como intervir primeiro? Tipologia de intervenção urbana.

Substitui pesos lineares arbitrários por 5 frentes mutuamente exclusivas de política
pública (evitando dupla contagem entre calor e NDVI e distorções de min–max na renda),
ordenadas pelo contingente populacional efetivamente impactado.
"""
import html

import pandas as pd
import streamlit as st

from src import config, graficos
from src.dados import Contexto, fmt_br, frase_lista_bairros

OPCAO_TODAS = "Todas as 5 frentes (visão integrada)"


def _resumo(ctx: Contexto, tabela: pd.DataFrame, id_frente: int | None) -> str:
    if ctx.filtrado:
        nomes = html.escape(frase_lista_bairros(ctx.df_filtro["NM_BAIRRO"].tolist()))
        frentes = ", ".join(f"<b>{html.escape(f)}</b>" for f in ctx.df_filtro["tipologia_curta"].unique())
        return (
            f"<b>Recorte selecionado ({nomes}):</b> enquadrado em {frentes}, somando "
            f"<b>{fmt_br(ctx.df_filtro['populacao'].sum(), 0)} moradores</b> "
            f"(<b>{fmt_br(ctx.df_filtro['pop_sem_acesso_total'].sum(), 0)}</b> fora do raio de 500 m)."
        )

    if id_frente is not None:
        _, titulo, acao, _ = config.TIPOLOGIAS[id_frente]
        lideres = ", ".join(f"<b>{html.escape(n)}</b>" for n in tabela["NM_BAIRRO"].head(3))
        alvo = (
            f"<b>{fmt_br(tabela['pop_sem_acesso_total'].sum(), 0)} moradores sem acesso</b>"
            if id_frente == 4
            else f"<b>{fmt_br(tabela['populacao'].sum(), 0)} moradores</b>"
        )
        return (
            f"<b>{html.escape(titulo)}:</b> reúne <b>{len(tabela)} bairros</b> ({alvo}). "
            f"Ação recomendada: <i>{html.escape(acao.lower())}</i>. "
            f"Maiores contingentes: {lideres}."
        )

    f12 = ctx.df[ctx.df["tipologia_id"].isin([1, 2])]
    f4 = ctx.df[ctx.df["tipologia_id"] == 4]
    return (
        "<b>Por que separar por tipo de ação em vez de somar pesos?</b> Bairros quentes consolidados "
        "já possuem pracinhas próximas, mas precisam de <b>arborização viária e sombreamento</b>; "
        "já as bordas de expansão ainda são permeáveis, mas carecem de <b>novos parques e praças</b>. "
        f"As frentes prioritárias de calor em áreas populares (<b>Frentes 1 e 2</b>) abrangem "
        f"<b>{fmt_br(f12['populacao'].sum(), 0)} moradores</b> em {len(f12)} bairros, enquanto a "
        f"<b>Frente 4</b> concentra <b>{fmt_br(f4['pop_sem_acesso_total'].sum(), 0)} moradores sem parque ou praça</b> "
        "(70% de todo o déficit de acesso da cidade)."
    )


def _formatar_calor(valor: float) -> str:
    if valor >= config.TOLERANCIA_C:
        return f'<span class="quente">▲ +{fmt_br(valor)} °C</span>'
    if valor <= -config.TOLERANCIA_C:
        return f'<span class="fresco">▼ −{fmt_br(abs(valor))} °C</span>'
    return "≈ 0,0 °C"


def mostrar(ctx: Contexto) -> None:
    opcoes_frente = {OPCAO_TODAS: None}
    for idx, (_, nome_completo, _, _) in config.TIPOLOGIAS.items():
        opcoes_frente[nome_completo] = idx

    col_sel, col_chk = st.columns([2.2, 1.2])
    escolha = col_sel.selectbox("Filtrar frente de intervenção:", list(opcoes_frente.keys()))
    id_frente = opcoes_frente[escolha]
    ocultar_baixa = col_chk.checkbox(
        "Ocultar baixa ocupação (< 1.000 moradores)",
        value=False,
        help=(
            "Remove da listagem 9 polígonos institucionais, ambientais ou de ocupação rarefeita "
            "(como Embrapa, Zoobotânico, Santa Rosa e Redonda) para focar em bairros residenciais."
        ),
    )

    base = ctx.df_filtro.copy()
    if ocultar_baixa:
        base = base[base["populacao"] >= config.MIN_POP_OCUPACAO]

    tabela = base[base["tipologia_id"] == id_frente].copy() if id_frente else base.copy()
    tabela = tabela.sort_values(["tipologia_id", "pop_prioridade"], ascending=[True, False])

    if tabela.empty:
        st.info("Nenhum bairro enquadrado nos filtros atuais.")
        return

    graficos.caixa_resumo(_resumo(ctx, tabela, id_frente))

    mediana_renda = fmt_br(tabela.loc[~tabela["renda_ausente"], "renda_media"].median(), 0)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Bairros listados", f"{len(tabela)}")
    c2.metric("Moradores nos bairros", fmt_br(tabela["populacao"].sum(), 0))
    c3.metric("Fora do raio de 500 m", fmt_br(tabela["pop_sem_acesso_total"].sum(), 0))
    c4.metric(
        "Perfil mediano do grupo",
        f"{'+' if tabela['anomalia_termica_c'].median() > 0 else ''}"
        f"{fmt_br(tabela['anomalia_termica_c'].median())} °C · {fmt_br(tabela['pct_acesso_total'].median(), 0)}%",
        help=f"Mediana térmica e de cobertura a 500 m nos bairros listados (renda mediana: R$ {mediana_renda}).",
    )

    col_mapa, col_tabela = st.columns([1.15, 1.35])
    with col_mapa:
        st.subheader("Mapa das frentes de intervenção")
        dados_mapa = base.copy()
        ordem = [v[0] for v in config.TIPOLOGIAS.values()]
        cores = {
            v[0]: (v[3] if (id_frente is None or k == id_frente) else config.COR_MAPA_INATIVO)
            for k, v in config.TIPOLOGIAS.items()
        }
        graficos.exibir(graficos.mapa_categorico(
            dados_mapa, ctx.geojson, "tipologia_curta", cores, ordem,
            ["NM_BAIRRO", "zona", "tipologia_nome", "tipologia_acao",
             "texto_pop", "texto_calor", "texto_acesso", "texto_renda"],
            "<b>%{customdata[0]}</b> (Zona %{customdata[1]})<br>"
            "<b>%{customdata[2]}</b><br><i>%{customdata[3]}</i><br>"
            "%{customdata[4]} · %{customdata[5]}<br>"
            "Acesso 500 m: %{customdata[6]} · Renda: %{customdata[7]}",
        ))
        st.caption(
            f"Critérios objetivos: ilha de calor ≥ +{fmt_br(config.CORTE_CALOR_C, 2)} °C (TOA), "
            f"déficit de acesso < {fmt_br(config.CORTE_ACESSO_PCT, 0)}% da área a 500 m e "
            "renda média do responsável ≤ mediana dos bairros (R$ 2.405)."
        )

    with col_tabela:
        subtitulo = "Priorização por moradores sem acesso" if id_frente == 4 else "Priorização por moradores impactados"
        st.subheader(f"{subtitulo} ({len(tabela)} bairros)")
        linhas_html = []
        for _, b in tabela.iterrows():
            badge = (
                f'<span class="ponto-cat" style="background:{b["tipologia_cor"]};"></span>'
                f'{html.escape(b["tipologia_curta"])}'
            )
            renda_txt = f"R$ {fmt_br(b['renda_media'], 0)}" if not b["renda_ausente"] else "sigilo"
            linhas_html.append([
                f"<b>{html.escape(b['NM_BAIRRO'])}</b>",
                html.escape(b["zona"]),
                badge,
                fmt_br(b["populacao"], 0),
                fmt_br(b["pop_sem_acesso_total"], 0),
                _formatar_calor(b["anomalia_termica_c"]),
                fmt_br(b["ndvi_media"], 2),
                f"{fmt_br(b['pct_acesso_total'], 0)}%",
                renda_txt,
            ])
        graficos.tabela_html(
            ["Bairro", "Zona", "Frente", "Moradores", "Sem 500 m", "Calor", "NDVI", "Acesso", "Renda"],
            linhas_html,
            rolagem=True,
        )

        exportar = tabela[[
            "CD_BAIRRO", "NM_BAIRRO", "zona", "tipologia_id", "tipologia_nome",
            "tipologia_acao", "populacao", "pop_sem_acesso_total",
            "anomalia_termica_c", "ndvi_media", "pct_acesso_total",
            "pct_acesso_parque", "pct_acesso_praca", "renda_media",
        ]].rename(columns={
            "zona": "ZONA",
            "tipologia_id": "ID_FRENTE",
            "tipologia_nome": "FRENTE_INTERVENCAO",
            "tipologia_acao": "ACAO_RECOMENDADA",
        })
        # Separador ";" e vírgula decimal: abre direto no Excel em português
        arquivo = exportar.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
        st.download_button(
            "Baixar classificação de intervenção (CSV)",
            data=arquivo,
            mime="text/csv",
            file_name="tipologia_intervencao_teresina.csv",
            width="stretch",
        )

