"""Painel "Sombra é privilégio?": calor, vegetação e áreas verdes nos bairros de Teresina-PI.

Fontes: Landsat 8/9 (Google Earth Engine) e Censo IBGE 2022.
Execução, a partir da pasta do projeto: streamlit run app.py
"""
import streamlit as st

from abas import acesso, calor, metodologia, prioridade, vegetacao, vulnerabilidade
from src import config, graficos
from src.dados import Contexto, carregar_dados, frase_lista_bairros

st.set_page_config(
    page_title="Sombra é privilégio? — Teresina-PI", page_icon="🌳", layout="wide")
graficos.aplicar_estilo()

# (rótulo no menu, pergunta exibida como título, módulo, endereço da página)
PAGINAS = [
    ("1. Calor", "O calor de superfície se distribui por igual?", calor, "calor"),
    ("2. Vegetação", "Qual a relação entre calor e vegetação?", vegetacao, "vegetacao"),
    ("3. Acesso a pé", "Quem vive a até 500 m de parques e praças?", acesso, "acesso"),
    ("4. Vulnerabilidade", "Quem é mais vulnerável ao calor e à falta de parques?",
     vulnerabilidade, "vulnerabilidade"),
    ("5. Prioridade", "Onde e como intervir primeiro?", prioridade, "prioridade"),
    ("Metodologia", "Como a análise foi feita?", metodologia, "metodologia"),
]


def limpar_filtros() -> None:
    st.session_state["filtro_bairros"] = []


def main() -> None:
    df, geojson, meta, camadas = carregar_dados()

    # Só a página aberta é executada; ctx é definido abaixo, antes de atual.run()
    paginas = [
        st.Page(lambda m=modulo: m.mostrar(ctx),
                title=rotulo, url_path=url, default=i == 0)
        for i, (rotulo, _, modulo, url) in enumerate(PAGINAS)
    ]
    atual = st.navigation(paginas, position="hidden")
    eh_metodologia = atual.url_path == "metodologia"

    with st.sidebar:
        st.markdown("### Sombra é privilégio?")
        for i, pagina in enumerate(paginas):
            # A chave do contêiner vira classe CSS, usada para destacar o item ativo
            ativo = pagina.url_path == atual.url_path
            with st.container(key="menu_ativo" if ativo else f"menu_{i}"):
                st.page_link(pagina)
        st.divider()
        selecionados = st.multiselect(
            "Filtrar bairro",
            options=sorted(df["NM_BAIRRO"].unique()),
            placeholder="Todos os 123 bairros",
            key="filtro_bairros",
            disabled=eh_metodologia,
            help="Na aba Metodologia os indicadores exibem sempre o painel completo.",
        )
        if selecionados and not eh_metodologia:
            st.button("Limpar filtros",
                      on_click=limpar_filtros, width="stretch")
        with st.expander("Como ler este painel"):
            st.markdown(
                "- **▲ / ▼ (Calor):** diferença da **temperatura de superfície** (satélite, ~10h) "
                "frente à média dos 123 bairros (28,7 °C TOA).\n"
                "- **Vegetação (NDVI):** vigor fotossintético de dez. a jul. (inclui árvores e vegetação rasteira).\n"
                "- **Acesso a pé:** fração da área do bairro a até 500 m em linha reta de parques ou praças."
            )

    ativos = [] if eh_metodologia else selecionados
    df_filtro = df[df["NM_BAIRRO"].isin(ativos)] if ativos else df
    ctx = Contexto(df, df_filtro, ativos, geojson, meta, camadas)

    st.title(next(pergunta for rotulo, pergunta, _,
             _ in PAGINAS if rotulo == atual.title))
    recorte = f" · Recorte: {frase_lista_bairros(ativos)}" if ativos else ""
    st.markdown(
        f"Teresina-PI · Temperatura de superfície Landsat 8/9 ({config.PERIODO}) · Censo IBGE 2022{recorte}"
    )
    atual.run()


if __name__ == "__main__":
    main()
