"""Metodologia, fontes, verificação de consistência e limitações."""
import streamlit as st

from src import config
from src.dados import Contexto, fmt_br


def mostrar(ctx: Contexto) -> None:
    st.subheader("Metodologia e indicadores")
    periodo = ctx.meta.get("periodo", config.PERIODO)
    parques = len(ctx.camadas["parques"]["features"])
    pracas = len(ctx.camadas["pracas"]["features"])
    soma_bairros = ctx.df["populacao"].sum()

    col_satelite, col_social = st.columns(2)
    col_satelite.markdown(f"""
**Dados de satélite (calor e vegetação)**
- **Fonte:** Google Earth Engine, Landsat 8 e 9, recorte {periodo}.
- **Por que dez–jul?** No pico da seca (ago–nov), vegetação rasteira e pastos secam e o solo exposto aquece quase tanto quanto asfalto e telhados. O contraste térmico diminui (r NDVI × calor ≈ {fmt_br(config.R_NDVI_CALOR_SECA, 2)}), o que dificulta isolar o papel da arborização.
- **NDVI:** índice de vigor da vegetação (bandas do vermelho e infravermelho próximo). Não é a porcentagem de área coberta.
- **MNDWI:** máscara de água que exclui os rios Parnaíba e Poti das médias.
- **Temperatura:** superfície calculada sobre `T1_TOA`, com emissividade estimada pelo NDVI (cobre todos os bairros, sem os vazios da `ST_B10`). Exibida apenas como anomalia em relação à média.
""")
    col_social.markdown(f"""
**Acesso, socioeconomia e índice**
- **Malha:** {len(ctx.df)} bairros oficiais do Censo IBGE 2022.
- **Acesso:** buffers de 500 m em linha reta ao redor de {parques} parques ativos e {pracas} praças, unidos para descontar sobreposições.
- **População e renda:** Censo IBGE 2022 (renda média do responsável). Bairros sem renda ficam fora dos gráficos de renda.
- **Índice:** normalização min–max (0 a 1) de calor, déficit de NDVI, déficit de acesso e menor renda. Pesos iguais ampliam o eixo térmico/vegetal, pois calor e NDVI são muito correlacionados.
""")

    st.divider()
    st.markdown("**Verificação de consistência da temperatura e da vegetação (dez–jul)**")
    r_toa = ctx.df["ndvi_media"].corr(ctx.df["anomalia_termica_c"])
    c1, c2, c3 = st.columns(3)
    c1.metric("LST_L2 × LST_TOA", f"r = {fmt_br(config.R_LST_L2_TOA, 4)}")
    c2.metric("NDVI × LST_L2 (ST_B10)", f"r = {fmt_br(config.R_NDVI_LST_L2, 4)}")
    c3.metric("NDVI × LST_TOA (por bairro)", f"r = {fmt_br(r_toa, 4)}")
    st.caption("O produto L2 também usa o NDVI para ajustar a emissividade; por isso a comparação "
               "não é um teste totalmente independente.")

    st.markdown(f"""
**Limitações**
- Temperatura de superfície na passagem do satélite (manhã) não é temperatura do ar, sensação térmica nem calor noturno.
- O recorte não descreve o calor no pico da seca (ago–nov).
- O buffer é euclidiano: não considera calçadas nem travessias. A população atendida é estimada pela área.
- Os bairros somam {fmt_br(soma_bairros, 0)} moradores, contra {fmt_br(config.POP_MUNICIPIO, 0)} no município. A diferença está fora da malha de bairros (zona rural e parte da área urbana).
- Correlação não demonstra causa. Bairros oficiais podem divergir dos nomes populares.
""")

    for pasta in (config.ASSETS_DIR, config.DATA_DIR):
        imagem = pasta / "comparacao_seca_vs_fora_seca.png"
        if imagem.exists():
            with st.expander("Comparativo sazonal (seca ago–nov × dez–jul)"):
                st.image(str(imagem), width="stretch")
            break