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

# (rótulo no menu, pergunta exibida como título, módulo, endereço da página)
PAGINAS = [
    ("1. Calor", "Onde está o calor em Teresina?", calor, "calor"),
    ("2. Vegetação", "Qual a relação entre calor e vegetação?", vegetacao, "vegetacao"),
    ("3. Acesso a pé", "Quem vive a até 500 m de parques e praças?", acesso, "acesso"),
    ("4. Vulnerabilidade", "Quem é mais vulnerável?", vulnerabilidade, "vulnerabilidade"),
    ("5. Prioridade", "Onde arborizar primeiro?", prioridade, "prioridade"),
    ("Metodologia", "Como a análise foi feita?", metodologia, "metodologia"),
]


def limpar_filtros() -> None:
    st.session_state["filtro_bairros"] = []


def main() -> None:
    df, geojson, meta, camadas = carregar_dados()

    # Regravar a chave impede o Streamlit de descartar os pesos ao trocar de página
    for chave in config.CRITERIOS:
        if chave in st.session_state:
            st.session_state[chave] = st.session_state[chave]

    # Só a página aberta é executada; ctx é definido abaixo, antes de atual.run()
    paginas = [
        st.Page(lambda m=modulo: m.mostrar(ctx), title=rotulo, url_path=url, default=i == 0)
        for i, (rotulo, _, modulo, url) in enumerate(PAGINAS)
    ]
    atual = st.navigation(paginas, position="hidden")

    with st.sidebar:
        st.markdown("### Sombra é privilégio?")
        for i, pagina in enumerate(paginas):
            # A chave do contêiner vira classe CSS, usada para destacar o item ativo
            ativo = pagina.url_path == atual.url_path
            with st.container(key="menu_ativo" if ativo else f"menu_{i}"):
                st.page_link(pagina)
        st.divider()
        selecionados = st.multiselect(
            "Filtrar bairro", options=sorted(df["NM_BAIRRO"].unique()),
            placeholder="Todos os bairros", key="filtro_bairros")
        if selecionados:
            st.button("Limpar filtros", on_click=limpar_filtros, width="stretch")
        with st.expander("Como ler este painel"):
            st.markdown(
                "- **▲ / ▼:** mais quente ou mais fresco que a média da cidade.\n"
                "- **Verde:** índice de vegetação (NDVI) visto por satélite.\n"
                "- **Acesso a pé:** até 500 m (~6 min) de parques ou praças.")

    df_filtro = df[df["NM_BAIRRO"].isin(selecionados)] if selecionados else df
    ctx = Contexto(df, df_filtro, selecionados, geojson, meta, camadas)

    st.title(next(pergunta for rotulo, pergunta, _, _ in PAGINAS if rotulo == atual.title))
    recorte = f" · Recorte: {frase_lista_bairros(selecionados)}" if selecionados else ""
    st.markdown(f"Teresina-PI · {config.PERIODO} · Censo IBGE 2022{recorte}")
    atual.run()


main()
