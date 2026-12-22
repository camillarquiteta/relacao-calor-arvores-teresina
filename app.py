"""Painel "Sombra é privilégio?": calor, vegetação e áreas verdes nos bairros de Teresina-PI.

Fontes: Landsat 8/9 (Google Earth Engine) e Censo IBGE 2022.
Execução, a partir da pasta do projeto: streamlit run app.py
"""
import streamlit as st

from abas import acesso, calor, metodologia, prioridade, vegetacao, vulnerabilidade
from src import config, graficos
from src.dados import Contexto, carregar_dados, frase_lista_bairros

st.set_page_config(page_title="Sombra é privilégio? — Teresina-PI", page_icon="🌳", layout="wide")
graficos.aplicar_estilo()

# Uma aba por pergunta da análise; a metodologia fica fora da numeração
ABAS = {
    "1. Onde está o calor": calor,
    "2. Calor × vegetação": vegetacao,
    "3. Acesso a pé (500 m)": acesso,
    "4. Quem é mais vulnerável": vulnerabilidade,
    "5. Onde arborizar primeiro": prioridade,
    "Metodologia": metodologia,
}


def limpar_filtros() -> None:
    st.session_state["filtro_bairros"] = []


def barra_lateral(df) -> list:
    with st.sidebar:
        st.header("Explorar bairros")
        selecionados = st.multiselect(
            "Selecione um ou mais bairros", options=sorted(df["NM_BAIRRO"].unique()),
            placeholder="Todos os bairros", key="filtro_bairros")
        if selecionados:
            st.button("Limpar filtros", on_click=limpar_filtros, width="stretch")
        st.divider()
        st.markdown("**Como ler este painel**")
        st.markdown(
            "- **Calor:** diferença em °C acima ou abaixo da média de Teresina.\n"
            "- **Verde:** índice de vegetação (NDVI) visto por satélite; quanto maior, mais vegetação ativa.\n"
            "- **Acesso a pé:** o que está a até **500 m** (~6 min) de parques ou praças.\n"
            "- Detalhes e fontes na aba **Metodologia**.")
    return selecionados


def cabecalho(selecionados: list) -> None:
    if not selecionados:
        st.title("Sombra é privilégio? Uma análise de como o calor afeta os bairros de Teresina-PI")
        st.markdown(f"Bairros de Teresina-PI · Período de {config.PERIODO} · "
                    "População e renda do Censo IBGE 2022")
        return
    st.title(f"🌳 Recorte: {frase_lista_bairros(selecionados)}")
    st.markdown("Use **Limpar filtros** na lateral para voltar à visão completa.")


def main() -> None:
    df, geojson, meta, camadas = carregar_dados()
    selecionados = barra_lateral(df)
    df_filtro = df[df["NM_BAIRRO"].isin(selecionados)] if selecionados else df
    ctx = Contexto(df, df_filtro, selecionados, geojson, meta, camadas)

    cabecalho(selecionados)
    for aba, modulo in zip(st.tabs(list(ABAS)), ABAS.values()):
        with aba:
            modulo.mostrar(ctx)


main()
