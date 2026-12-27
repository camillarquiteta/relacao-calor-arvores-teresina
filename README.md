# Dashboard de relacao entre temperatura, vegetacao, presenca de parques e praças e renda em Teresina-PI

Um painel analítico e geoespacial construído com Python e Streamlit para investigar desigualdades térmicas, cobertura vegetal e acesso a pé a parques e praças nos **123 bairros de Teresina-PI** (788.718 moradores). O projeto cruza 81 cenas orbitais dos satélites Landsat 8/9 (Google Earth Engine, dez–jul de 2023–2025) com dados demográficos e de renda do Censo IBGE 2022.

Construí este projeto para aplicar análise de dados espaciais a um problema urbano real da capital mais quente do Nordeste. O foco principal está no rigor metodológico e na tradução de métricas orbitais em decisões de política pública: o painel mede **temperatura de superfície matinal (~10h)** — e não temperatura do ar — no período chuvoso e pós-chuva, priorizando cobertura contínua de 100% da malha oficial de bairros.

## 📦 Tecnologias

- `Python`
- `Streamlit`
- `Google Earth Engine`
- `Pandas`
- `NumPy`
- `GeoPandas`
- `Shapely`
- `Plotly`
- `Folium`
- `Landsat 8/9 (T1_TOA & L2 ST_B10)`
- `Censo IBGE 2022`

## 🦄 Funcionalidades

Veja o que você pode explorar no painel:

- **1. Mapear Ilhas de Calor Superficial**: Compare a anomalia térmica de superfície entre todos os bairros (amplitude de **4,5 °C no sensor TOA**, equivalente a **7,8 °C** após correção atmosférica em `ST_B10`) e identifique os extremos residenciais e institucionais da cidade.

- **2. Cruzar Vegetação e Temperatura em Duas Escalas**: Analise a relação entre vigor vegetal (NDVI) e calor na média por bairro (`r = -0,97` no TOA; `r = -0,96` em `ST_B10`) e alterne para o mapa de manchas contínuas em resolução de **pixel de 30 m** para enxergar variações dentro de um mesmo bairro.

- **3. Avaliar Acesso a Pé (Raio de 500 m)**: Visualize onde vivem os **331,9 mil moradores (42%)** fora do alcance de 500 m de 26 parques e 220 praças, ligando ou desligando as camadas vetoriais de polígonos, pontos e buffers dissolvidos.

- **4. Diagnosticar Vulnerabilidade Socioambiental**: Compare os **4 quartis completos de renda** (ponderados pela população) em temperatura, NDVI, densidade e acesso separado entre **parques estruturados** e **praças pontuais**, com gráficos em escala logarítmica para lidar com a forte assimetria de renda.

- **5. Priorizar Ações por Tipologia de Intervenção**: Em vez de depender de pesos arbitrários, filtre os bairros em **5 frentes mutuamente exclusivas de política pública** (como *Dupla carência*, *Arborização urgente em bairros populares* e *Novos parques na expansão urbana*), ordenadas diretamente pelo número de moradores impactados.

- **6. Auditar a Metodologia**: Consulte na própria aplicação as escolhas de pipeline, testes de consistência entre produtos orbitais e limitações conhecidas da análise.

### 🎯 Recursos de Exploração:

Agilize a leitura dos dados com estes controles interativos:

- **Filtro Global de Bairros**: Selecione um ou mais bairros na barra lateral para destacar sua posição nos mapas e gráficos de dispersão mantendo o restante da cidade como referência em cinza.
- **Camadas Vetoriais e Rasters Sob Demanda**: Ative contornos de bairros, manchas intrabairro de calor/NDVI e o alcance espacial de 500 m dos equipamentos públicos.
- **Filtro de Ocupação Residencial**: Oculte com um clique glebas institucionais e áreas de baixa ocupação (`< 1.000 moradores`, como Embrapa e Zoobotânico) na aba de priorização.
- **Exportação Pronta para Excel (`pt-BR`)**: Baixe a classificação completa de intervenção em `.csv` formatado com separador `;` e vírgula decimal.

## 👩🏽‍🍳 O Processo

Comecei no Google Earth Engine processando cenas dos satélites Landsat 8 e 9 entre dezembro e julho (2023–2025). Apliquei filtragem de nuvens e usei o índice **MNDWI** para mascarar os rios Parnaíba e Poti, evitando que a água distorcesse as médias térmicas dos bairros ribeirinhos. Ao testar o produto oficial de temperatura de superfície Nível 2 (`ST_B10`), notei lacunas de pixels por falhas de emissividade ASTER que deixavam bairros inteiros sem dado (como *Árvores Verdes*). Para garantir cobertura de 100% da malha urbana, calculei a temperatura sobre `T1_TOA` ajustada por emissividade via NDVI e validei sua consistência contra o `ST_B10` nos 122 bairros válidos (`r = 0,9842`).

Na etapa espacial, reprojetei a malha oficial de 123 bairros do Censo IBGE 2022, os 26 parques urbanos (polígonos, somando 827,5 ha) e as 220 praças (pontos) para **SIRGAS 2000 / UTM 23S (`EPSG:31983`)**. Gerei buffers euclidianos de 500 m a partir das bordas dos parques e dos pontos das praças, unificando as geometrias (`unary_union`) para eliminar dupla contagem em áreas sobrepostas antes de estimar a cobertura areal e cruzar com população e renda média do responsável pelo domicílio.

Ao integrar tudo na primeira versão do dashboard, construí inicialmente um simulador de prioridade com sliders de pesos e normalização *min–max*. Porém, ao auditar os resultados contra a tabela real de bairros, percebi três problemas clássicos de modelagem: `Calor` e `NDVI` tinham correlação quase perfeita (gerando dupla contagem oculta), a normalização *min–max* na renda altamente assimétrica (`R$ 1,1 mil` a `R$ 16,6 mil`) comprimia bairros de alta renda no topo de vulnerabilidade, e somar "falta de praças" com "excesso de calor" misturava políticas urbanas completamente diferentes.

Refatorei então a priorização para uma **Tipologia de Intervenção em 5 frentes mutuamente exclusivas**, baseada em cortes objetivos (`Calor ≥ +0,25 °C`, `Acesso < 50%` e `Renda ≤ mediana de R$ 2.405`) e ordenada pelo contingente populacional impactado. Também abri a análise de vulnerabilidade nos 4 quartis completos de renda, separando parques de praças.

Documentar as limitações e auditar cada frase do painel contra os CSVs brutos mudou a qualidade final do projeto. Ficou claro na prática que um bom produto de dados não é o que esconde nuances para forçar uma narrativa simples, mas o que explica *por que* os dados se comportam daquela forma no mundo real.

## 📚 O Que Aprendi

Durante o desenvolvimento deste projeto, aprofundei habilidades técnicas em geoprocessamento, estatística aplicada e design de produtos de dados.

### 🛰️ Física Termal e Produtos Orbitais (`T1_TOA` vs. `ST_B10`):

- **Cobertura vs. Amplitude Física**: Aprendi na prática o *trade-off* entre produtos de satélite: enquanto a estimativa via `T1_TOA` evita buracos na malha urbana, a ausência de correção atmosférica de vapor d'água comprime a amplitude térmica real (`4,5 °C` no TOA contra `7,8 °C` em `ST_B10`), além de exigir transparência sobre o acoplamento matemático do NDVI no cálculo de emissividade.
- **Sazonalidade do NDVI**: Entendi como o NDVI no período úmido (`dez–jul`) capta tanto copas arbóreas quanto gramíneas e lotes permeáveis — que resfriam a superfície por evapotranspiração, mas não oferecem sombra ao pedestre.

### 📊 Armadilhas em Índices Multicritério:

- **Multicolinearidade e Assimetria**: Vi como um score linear ponderado aparentemente intuitivo pode produzir rankings inválidos quando variáveis colineares são somadas e variáveis de cauda longa (como renda) passam por *min–max*, e como árvores de decisão/tipologias resolvem o problema com muito mais clareza para tomadores de decisão.

### 🏙️ Morfologia Urbana ("Praça perto ≠ Sombra"):

- **Leitura Crítica dos Dados**: Descobri nos dados que a cobertura de praças a 500 m tem correlação positiva com o calor (`r = +0,73`), porque conjuntos populares consolidados (como *Promorar* e *Itararé*, nos quartis intermediários de renda) possuem várias pracinhas pontuais, mas solo intensamente impermeabilizado e zero parques estruturados — enquanto as bordas mais pobres (*Angelim*, *Santa Maria*) são mais frescas por ainda terem solo permeável, mas concentram 70% do déficit de acesso a equipamentos públicos.

### 🗺️ Operações Espaciais e Ponderação Areal:

- **Precisão Cartográfica**: Trabalhei com reprojeção métrica em UTM, dissolução de polígonos sobrepostos (`unary_union`) e avaliação crítica das premissas de distribuição populacional uniforme em megabairros periféricos parcialmente urbanizados.

### 🎨 UX de Dados e Acessibilidade Visual:

- **Comunicação Clara**: Apliquei escalas logarítmicas para destravar nuvens de pontos comprimidas, paletas categóricas distinguíveis por daltônicos, redundância visual com símbolos (`▲` / `▼`) além da cor e padronização numérica rigorosa em `pt-BR`.

### 📈 Crescimento Geral:

Este projeto consolidou minha capacidade de conectar um pipeline completo — da extração orbital no Earth Engine e cruzamento censitário até a interface em Streamlit — tratando qualidade metodológica e clareza para o usuário final com o mesmo peso.

## 💭 Como pode ser melhorado?

- Estimar a população atendida cruzando os buffers de 500 m com a **Grade Estatística do IBGE (200 × 200 m)** ou setores censitários, reduzindo a superestimação de moradores sem acesso em grandes bairros de borda com vazios urbanos.
- Adicionar um recorte sazonal específico do pico da seca (**B-R-O Bró**, agosto a novembro) para isolar copas arbóreas perenes da vegetação rasteira que seca no estio.
- Substituir o buffer euclidiano em linha reta por **isócronas reais de caminhada** na rede viária (`OSMnx` / `NetworkX`), considerando travessias, muros e pontes.
- Calcular o NDVI interno e a área efetiva de cada uma das 220 praças (convertendo-as de pontos para polígonos) para distinguir praças sombreadas de praças áridas.
- Incluir testes automatizados (`pytest`) para validar invariantes dos dados e contratos de colunas entre o pipeline de pré-processamento e o app.

## 🚦 Rodando o Projeto

Para executar o painel localmente na sua máquina, siga estes passos:

1. Clone o repositório para o seu ambiente local.
2. Crie e ative um ambiente virtual Python (recomendado Python 3.11 ou 3.12) e instale as dependências com `pip install -r requirements.txt`.
3. Execute `streamlit run app.py` na pasta raiz do projeto.
4. Abra [http://localhost:8501](http://localhost:8501) (ou o endereço exibido no seu terminal) no navegador para explorar o painel.

## 🍿 Vídeo

<!-- Arraste e solte aqui o seu arquivo .mp4 pela interface web do GitHub para gerar o player nativo -->
[EM BREVE: Cole aqui o link do asset de vídeo gerado pelo GitHub]
