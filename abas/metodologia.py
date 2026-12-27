"""Metodologia, fontes, verificação de consistência e limitações."""
import streamlit as st

from src import config
from src.dados import Contexto, fmt_br


def mostrar(ctx: Contexto) -> None:
    st.subheader("Metodologia e decisões técnicas")
    periodo = ctx.meta.get("periodo", config.PERIODO)
    parques = len(ctx.camadas["parques"]["features"])
    pracas = len(ctx.camadas["pracas"]["features"])
    soma_bairros = ctx.df["populacao"].sum()
    n_l2 = int(ctx.df["lst_l2_c"].notna().sum())
    media_toa = ctx.df["lst_toa_c"].mean()
    media_l2 = ctx.df["lst_l2_c"].mean()
    mediana_renda = ctx.df.loc[~ctx.df["renda_ausente"], "renda_media"].median()

    col_satelite, col_social = st.columns(2)
    col_satelite.markdown(f"""
**Dados orbitais (temperatura de superfície e vegetação)**
- **Fonte:** Google Earth Engine, composições Landsat 8 e 9 no recorte **{periodo}** (81 cenas com filtragem de nuvens).
- **Por que dez–jul (e o que muda na seca)?** O recorte chuvoso e pós-chuva reduz perdas por nebulosidade severa ou fumaça de queimadas e evidencia o contraste térmico superficial. Nesse período, porém, o **NDVI** responde tanto a **copas arbóreas** quanto a **gramíneas, pastos e lotes permeáveis úmidos** — que resfriam o solo por evapotranspiração sem prover sombra ao pedestre. No pico da seca (*B-R-O Bró*, ago–nov), a vegetação rasteira seca e aquece próximo ao solo exposto (reduzindo a correlação global para r ≈ {fmt_br(config.R_NDVI_CALOR_SECA, 2)}), o que ajuda a distinguir copas perenes, mas exige série dedicada.
- **NDVI e MNDWI:** o NDVI mede vigor fotossintético (vermelho e infravermelho próximo), não percentual exato de copa arbórea. A máscara de água **MNDWI** remove os rios Parnaíba e Poti das médias.
- **Temperatura (`T1_TOA` vs. `ST_B10`) e referência `0 °C`:** estimada a partir da banda termal `B10` (`C02/T1_TOA`) ajustada por emissividade via NDVI para cobrir 100% dos 123 bairros sem as falhas de emissividade ASTER do produto Nível 2 (`ST_B10`, ausente em *Árvores Verdes* e parcial em *Verde Lar*). O valor `0 °C` equivale à **média simples dos 123 bairros** ({fmt_br(media_toa, 1)} °C no TOA; {fmt_br(media_l2, 1)} °C em `ST_B10`). Sem correção de vapor d'água atmosférico, o TOA comprime a amplitude física: **4,5 °C no TOA equivalem a 7,8 °C em `ST_B10`**.
""")
    col_social.markdown(f"""
**Acesso a pé, socioeconomia e tipologia de intervenção**
- **Malha e demografia:** {len(ctx.df)} bairros oficiais e áreas de ponderação do **Censo IBGE 2022** (população residente e rendimento médio mensal do responsável pelo domicílio). Apenas *Santa Rosa* (9 moradores, 378 ha) não tem renda divulgada por sigilo estatístico.
- **Base de parques e praças:** levantamento georreferenciado composto por **{parques} parques urbanos ativos** mapeados como **polígonos** (827,5 ha totais; buffer de 500 m gerado a partir das bordas) e **{pracas} praças** mapeadas como **pontos** (buffer radial de 500 m), dissolvidos (`unary_union` em SIRGAS 2000 / UTM 23S) para eliminar dupla contagem.
- **Tipologia de Intervenção (Aba 5):** substitui a soma linear de pesos min–max — que sofria dupla contagem entre calor e NDVI e compressão pela assimetria da renda (R$ 1,1 mil a R$ 16,6 mil) — por **5 frentes mutuamente exclusivas** baseadas em três cortes objetivos:
  1. *Ilha de calor:* anomalia TOA ≥ **+{fmt_br(config.CORTE_CALOR_C, 2)} °C** (NDVI ≤ 0,40);
  2. *Déficit de acesso:* cobertura combinada a 500 m < **{fmt_br(config.CORTE_ACESSO_PCT, 0)}%** da área do bairro;
  3. *Prioridade socioeconômica:* renda média ≤ mediana dos bairros (**R$ {fmt_br(mediana_renda, 0)}**).
  Dentro de cada frente, a ordem é definida diretamente pelo **total de moradores impactados**.
""")

    st.divider()
    st.markdown("**Verificação de consistência entre produtos termais e vegetação (dez–jul)**")
    r_toa = ctx.df["ndvi_media"].corr(ctx.df["anomalia_termica_c"])
    c1, c2, c3 = st.columns(3)
    c1.metric(f"Consistência térmica: ST_B10 × TOA (n = {n_l2})", f"r = {fmt_br(config.R_LST_L2_TOA, 4)}")
    c2.metric(f"NDVI × superfície corrigida ST_B10 (n = {n_l2})", f"r = {fmt_br(config.R_NDVI_LST_L2, 4)}")
    c3.metric(f"NDVI × anomalia TOA do painel (n = {len(ctx.df)})", f"r = {fmt_br(r_toa, 4)}")
    st.caption(
        "Nota de independência estatística: tanto a estimativa TOA quanto o produto oficial L2 (ST_B10) "
        "incorporam índices de vegetação no ajuste de emissividade superficial, e a agregação espacial em "
        "123 polígonos vizinhos eleva o coeficiente r em relação ao nível de pixel."
    )

    st.markdown(f"""
**Limitações conhecidas**
- **Superfície ≠ ar:** temperatura radiométrica do solo/telhados/copas por volta das 10h solares não equivale à temperatura do ar a 1,5 m, ao índice de conforto térmico humano nem à ilha de calor noturna.
- **Sazonalidade:** o recorte dez–jul não captura o estresse térmico máximo do *B-R-O Bró* (ago–nov).
- **Acesso euclidiano e distribuição uniforme:** o raio de 500 m em linha reta não desconta barreiras viárias, muros ou qualidade/arborização real das praças. Estimar moradores pela fração de área assume densidade intrabairro uniforme — o que tende a superestimar a população sem acesso em megabairros periféricos parcialmente não urbanizados (ex.: *Angelim*, *Chapadinha* e *Pedra Mole*; um refinamento natural é cruzar os buffers com a Grade Estatística de 200 m do IBGE).
- **Recorte territorial:** os 123 bairros somam **{fmt_br(soma_bairros, 0)} moradores** contra **{fmt_br(config.POP_MUNICIPIO, 0)}** no município inteiro (diferença na zona rural e em setores urbanos fora da malha oficial de bairros).
""")

    for pasta in (config.ASSETS_DIR, config.DATA_DIR):
        imagem = pasta / "comparacao_seca_vs_fora_seca.png"
        if imagem.exists():
            with st.expander("Comparativo sazonal (seca ago–nov × dez–jul)"):
                st.image(str(imagem), width="stretch")
            break
