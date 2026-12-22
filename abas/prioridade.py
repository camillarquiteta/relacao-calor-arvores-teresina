"""Aba 5 — Quais bairros priorizar no plano de arborização? Ranking e simulador de pesos."""
import html

import streamlit as st

from src import config, graficos
from src.dados import Contexto, calcular_prioridade, fmt_br


def _aplicar_cenario(pesos: tuple) -> None:
    for chave, peso in zip(config.CRITERIOS, pesos):
        st.session_state[chave] = peso


def _controles() -> dict:
    st.markdown("**Escolha um cenário pronto ou ajuste os pesos:**")
    for coluna, (nome, pesos) in zip(st.columns(3), config.CENARIOS.items()):
        coluna.button(nome, on_click=_aplicar_cenario, args=(pesos,), width="stretch")
    escolhidos = {}
    for coluna, (chave, (rotulo, campo)) in zip(st.columns(4), config.CRITERIOS.items()):
        st.session_state.setdefault(chave, 25)
        escolhidos[campo] = coluna.slider(rotulo, 0, 100, step=5, key=chave)
    st.caption("Os pesos são relativos: a nota é a média ponderada dos critérios.")
    return escolhidos


def _resumo(ctx: Contexto, ranking) -> str:
    if ctx.filtrado:
        topo = ranking.iloc[0]
        texto = (f"No recorte, a maior prioridade é <b>{html.escape(topo['NM_BAIRRO'])}</b>: "
                 f"posição <b>{fmt_br(topo['posicao'], 0)}</b> entre os {len(ctx.df)} bairros.")
    else:
        lideres = ", ".join(f"<b>{html.escape(n)}</b>" for n in ranking["NM_BAIRRO"].head(3))
        texto = f"<b>Com esses pesos</b>, lideram a prioridade: {lideres}."
    return texto + (" Calor e falta de verde trazem informação muito parecida; o cenário "
                    "<b>Foco em renda e acesso</b> reduz esse peso duplo.")


def mostrar(ctx: Contexto) -> None:
    pesos = _controles()
    if not sum(pesos.values()):
        st.warning("Aumente pelo menos um dos pesos acima de zero para montar o ranking.")
        return

    # Posição calculada na cidade inteira ANTES do filtro, para não perder o contexto
    ranking = calcular_prioridade(ctx.df, pesos)
    if ctx.filtrado:
        ranking = ranking[ranking["NM_BAIRRO"].isin(ctx.selecionados)]
    graficos.caixa_resumo(_resumo(ctx, ranking))

    col_mapa, col_tabela = st.columns([1.45, 1.15])
    with col_mapa:
        st.subheader("Mapa de prioridade (0 a 100)")
        graficos.exibir(graficos.mapa_coropletico(
            ranking, ctx.geojson, "nota", "Prioridade", config.ESCALA_PRIORIDADE,
            ["NM_BAIRRO", "nota", "posicao", "texto_calor", "texto_acesso", "texto_renda"],
            "<b>%{customdata[0]}</b><br>Nota: %{customdata[1]:.1f} (posição %{customdata[2]:.0f})<br>"
            "%{customdata[3]}<br>Acesso a pé: %{customdata[4]}<br>Renda média: %{customdata[5]}",
            limites=[0, 100],
        ))

    with col_tabela:
        st.subheader(f"Top {min(15, len(ranking))} para priorizar")
        st.dataframe(
            ranking[["posicao", "NM_BAIRRO", "nota", "anomalia_termica_c",
                     "pct_acesso_total", "renda_media", "populacao"]].head(15),
            hide_index=True, width="stretch", height=410,
            column_config={
                "posicao": st.column_config.NumberColumn("Posição", format="%d"),
                "NM_BAIRRO": "Bairro",
                "nota": st.column_config.NumberColumn("Nota", format="%.1f"),
                "anomalia_termica_c": st.column_config.NumberColumn("°C vs. média", format="%+.1f"),
                "pct_acesso_total": st.column_config.NumberColumn("Acesso 500 m", format="%.0f%%"),
                "renda_media": st.column_config.NumberColumn("Renda (R$)", format="R$ %.0f"),
                "populacao": st.column_config.NumberColumn("Moradores", format="%d"),
            },
        )
        colunas = ["posicao", "CD_BAIRRO", "NM_BAIRRO", "nota", "anomalia_termica_c",
                   "ndvi_media", "pct_acesso_total", "renda_media", "populacao"]
        # Separador ";" e vírgula decimal: o arquivo abre direto no Excel em português
        arquivo = ranking[colunas].to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
        st.download_button("Baixar ranking (CSV)", data=arquivo, mime="text/csv",
                           file_name="ranking_prioridade_teresina.csv", width="stretch")
