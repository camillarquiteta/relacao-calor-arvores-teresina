# Dashboard de relação entre temperatura, vegetação, presença de parques e praças e renda em Teresina-PI

🔗 **[Painel ao vivo no Streamlit](https://calor-vegetacao-teresina.streamlit.app)**

Um painel interativo feito com Python e Streamlit para analisar calor, vegetação e acesso a pé a parques e praças nos **123 bairros de Teresina-PI** (788.718 moradores). O projeto cruza imagens dos satélites Landsat 8 e 9 (Google Earth Engine, dez–jul de 2023–2025) com dados de população e renda do Censo IBGE 2022.

Construí este projeto para aplicar análise de dados a um problema real da minha cidade. O foco principal foi trabalhar com dados públicos de fontes diferentes, validar os números com cuidado e transformar a análise em uma ferramenta fácil de explorar. Importante: o satélite mede a **temperatura da superfície pela manhã (~10h)** — como telhados, asfalto e áreas verdes — e não a temperatura do ar medida na sombra.

## 📦 Tecnologias

- `Python`
- `Streamlit`
- `Pandas`
- `NumPy`
- `Plotly`
- `Folium`
- `Google Earth Engine` (extração dos dados de satélite)
- `GeoPandas` / `Shapely` (preparo dos mapas e raios de 500 m)

## 🦄 Funcionalidades

Veja o que você pode fazer no painel:

- **1. Comparar o Calor entre Bairros**: Veja quais bairros são mais quentes ou mais frescos que a média da cidade (diferença de **4,5 °C** na leitura sem buracos usada no mapa, que equivale a **7,8 °C** no produto da NASA corrigido pela atmosfera) e consulte os 6 extremos de cada lado.

- **2. Cruzar Vegetação e Calor**: Explore o gráfico que relaciona o índice de vegetação (NDVI) com a temperatura de cada bairro (`r = -0,97`) e alterne para o mapa de manchas (quadradinhos de 30 m) para ver onde estão as áreas mais quentes dentro de um mesmo bairro.

- **3. Medir o Acesso a Pé (até 500 m)**: Descubra onde vivem os cerca de **332 mil moradores (42%)** que moram a mais de 500 metros de qualquer um dos 26 parques e 220 praças mapeados, podendo ligar no mapa a localização exata de cada espaço e seu raio de alcance.

- **4. Analisar Renda e Vulnerabilidade**: Compare os bairros divididos em **4 faixas (quartis) de renda** para entender quem tem menos acesso a parques e onde o calor pesa mais, usando escala logarítmica no gráfico para visualizar bem desde os bairros mais pobres até os mais ricos.

- **5. Priorizar Bairros por Tipo de Ação**: Filtre os bairros em **5 grupos práticos de intervenção** (como *Dupla carência*, *Arborização urgente em bairros populares* e *Novos parques na expansão urbana*), ordenados pelo total de moradores beneficiados.

- **6. Consultar a Metodologia**: Veja em uma aba dedicada de onde vieram os dados, por que escolhi cada métrica e quais são as limitações do estudo.

### 🎯 Controles Interativos:

Para facilitar a navegação pelos dados:

- **Filtro de Bairros na Barra Lateral**: Escolha um ou mais bairros para destacá-los nos mapas e gráficos sem perder a comparação com o resto da cidade.
- **Camadas nos Mapas**: Ligue ou desligue contornos dos bairros, manchas internas de calor/vegetação e os raios de 500 m das praças e parques.
- **Filtro de Bairros Residenciais**: Na aba de prioridade, oculte áreas grandes com pouquíssimos moradores (`< 1.000 habitantes`, como *Embrapa* e *Zoobotânico*) para focar onde há mais gente morando.
- **Download em CSV**: Baixe a tabela final classificada já no padrão brasileiro (`;` e vírgula decimal), pronta para abrir no Excel.

## 👩🏽‍🍳 O Processo

Comecei extraindo as imagens dos satélites Landsat 8 e 9 no Google Earth Engine (período de dezembro a julho, entre 2023 e 2025), limpando as nuvens e removendo os rios Parnaíba e Poti do cálculo para que a água não puxasse a temperatura dos bairros vizinhos para baixo. Quando testei a banda térmica pronta da NASA (`ST_B10`), vi que ela vinha com falhas que deixavam alguns bairros sem dados. Para cobrir todos os 123 bairros sem buracos no mapa, calculei a temperatura a partir da banda `T1_TOA` e comparei as duas versões (`r = 0,98`) para garantir que o ranking térmico continuava fiel.

Depois, cruzei a malha de bairros e os dados de população e renda do Censo IBGE 2022 com o mapeamento de 26 parques (áreas completas) e 220 praças (pontos). Converti as coordenadas para metros, desenhei um raio de 500 metros ao redor de cada parque e praça e juntei os círculos sobrepostos para não contar a mesma área duas vezes. A partir da porcentagem de área coberta em cada bairro, estimei quantos moradores vivem perto desses espaços.

Fiz a aba de prioridades com  **5 grupos claros de ação** (baseados em regras diretas de calor, cobertura de 500 m e renda mediana) e ordenei a lista pelo número de moradores impactados. Também ampliei a aba de vulnerabilidade para mostrar as 4 faixas de renda completas, separando o acesso a parques do acesso a praças.

Revisar cada texto comparando com o CSV bruto me mostrou o quanto é importante questionar o próprio dashboard. O trabalho real de dados foi perceber onde a minha primeira fórmula falhava e corrigir a lógica para que o painel fizesse sentido na vida real.

## 📚 O Que Aprendi

Construir e revisar este painel me ensinou lições práticas que vão além do código:

### 🛰️ Trabalhar com Dados de Satélite Reais:

- **Escolhas e Limitações**: Aprendi a lidar com dados faltantes comparando dois produtos do Landsat (`T1_TOA` e `ST_B10`) e entendi na prática a diferença entre medir o verdor na época de chuvas (quando até terrenos baldios e gramados ficam verdes e refrescam o chão) e medir sombra de árvores.

### 📊 Cuidado ao Criar Notas e Rankings:

- **Quando uma Média Ponderada Falha**: Vi na prática como somar variáveis muito parecidas dobra o peso de um critério sem querer, e como valores extremos de renda distorcem escalas simples de 0 a 100 (*min–max*). Separar os bairros por tipo de problema gerou uma resposta muito mais útil.

### 🏙️ O Que os Dados Revelaram sobre Teresina ("Praça perto ≠ Sombra"):

- **Olhar Além do Óbvio**: Descobri que muitos bairros populares muito quentes (como *Promorar* e *Itararé*, nas faixas intermediárias de renda) têm várias pracinhas a menos de 500 m, mas quase nenhuma árvore ou parque grande, além de muito concreto e asfalto. Já vários bairros mais pobres nas bordas da cidade (*Angelim*, *Santa Maria*) aparecem mais frescos porque ainda têm menos asfalto e mais terreno natural, mas são justamente os que mais sofrem com a falta de praças e parques públicos.

### 🗺️ Cruzamento de Mapas e Censo:

- **Geoprocessamento na Prática**: Aprendi a converter projeções geográficas para medir distâncias em metros com precisão, unir áreas sobrepostas de alcance e entender os limites de estimar população pela área do bairro.

### 🎨 Visualização Clara e Acessível:

- **Pensar em Quem Lê**: Usei escala logarítmica para destravar gráficos espremidos pela diferença de renda, escolhi cores e setas (`▲` / `▼`) fáceis de distinguir e padronizei todos os números para o formato brasileiro.

### 📈 Crescimento Geral:

Esse projeto conectou todas as pontas do trabalho com dados: buscar fontes públicas, limpar e cruzar bases espaciais, testar se as conclusões batiam com os números e construir uma aplicação web limpa e rápida no Streamlit.

## 💭 Como pode ser melhorado?

- Estimar os moradores atendidos usando os quadradinhos menores do Censo (setores censitários ou grade de 200 m do IBGE) em vez da área inteira do bairro, melhorando a conta em bairros grandes que têm áreas desocupadas.
- Incluir uma comparação com os meses mais secos do ano (**B-R-O Bró**, de agosto a novembro), quando o mato rasteiro seca e fica mais fácil isolar o efeito apenas das árvores.
- Medir os 500 metros pelas ruas e calçadas reais em vez de usar um raio em linha reta.
- Mapear o tamanho e a quantidade de árvores dentro de cada praça para diferenciar praças bem arborizadas de praças sem sombra.
- Adicionar testes automatizados simples para conferir os dados sempre que a base for atualizada.

## 🚦 Rodando o Projeto

Para rodar o painel na sua máquina, siga estes passos:

1. Clone este repositório.
2. Crie um ambiente virtual Python (recomendado Python 3.11 ou 3.12) e instale as bibliotecas com `pip install -r requirements.txt`.
3. Na pasta raiz do projeto, execute `streamlit run app.py`.
4. Abra [http://localhost:8501](http://localhost:8501) no navegador para ver o painel.

## 🍿 Vídeo

https://github.com/user-attachments/assets/4a9845fd-13ef-4400-85cf-2766324b8767

