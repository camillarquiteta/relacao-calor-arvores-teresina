"""Constantes do painel: caminhos, paletas, limiares e tipologia de intervenção."""
from pathlib import Path

# Caminhos ancorados na raiz do projeto, e não na pasta de onde o comando é executado
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data-processed"
ASSETS_DIR = BASE_DIR / "assets"

PERIODO = "dezembro a julho (2023–2025)"
POP_MUNICIPIO = 866_300  # Censo IBGE 2022, município inteiro

# Escala divergente para a anomalia (tem ponto neutro); sequenciais para as demais grandezas
ESCALA_CALOR = "RdYlBu_r"
ESCALA_VERDE = "YlGn"
ESCALA_RENDA = "PuBu"
COR_DESTAQUE = "#1F2933"
COR_NEUTRA = "#CBD2D9"
COR_MAPA_INATIVO = "#E2E8F0"

PALETA_RASTER_CALOR = ["#313695", "#74add1", "#fee090", "#f46d43", "#a50026"]
PALETA_RASTER_NDVI = ["#d73027", "#fee08b", "#66bd63", "#006837"]
# Deve ser igual ao mínimo/máximo usado na exportação do PNG de anomalia
LIMITE_RASTER_C = 5

# Faixas de NDVI para leitura rápida: impermeabilizado (<0,30), urbano esparso (0,30–0,42),
# arborização/lotes permeáveis parciais (0,42–0,54) e cobertura vegetal densa (>=0,54, Q4).
CLASSES_NDVI = [(0.30, "muito baixa"), (0.42, "baixa"), (0.54, "moderada")]
# Diferenças abaixo disso somem no arredondamento de 1 casa: tratadas como "na média"
TOLERANCIA_C = 0.05

# Correções pontuais de grafia/capitalização presentes na malha bruta do Censo
NOMES_CORRIGIDOS = {
    "Angelica": "Angélica",
    "Cidade jardim": "Cidade Jardim",
    "Flor do campo": "Flor do Campo",
    "Monte castelo": "Monte Castelo",
    "N.S.das Graças": "N. S. das Graças",
}

# Subdistritos oficiais do IBGE 2022 indexados pelos 3 dígitos finais de CD_BAIRRO (2211001XXX)
ZONAS_POR_SUFIXO = {
    "Centro": (2, 4, 6, 8, 10, 12, 14, 16, 18, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107),
    "Leste": (67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 119, 121),
    "Norte": (3, 7, 9, 11, 13, 15, 17, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 66, 108, 111, 117, 120, 122, 123, 124, 125, 129),
    "Sudeste": (51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 109, 113, 114, 116),
    "Sul": (30, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 118, 126, 127, 128),
}
MAPA_ZONAS = {f"2211001{s:03d}": zona for zona, sufixos in ZONAS_POR_SUFIXO.items() for s in sufixos}

# Bairros-âncora rotulados nos gráficos de dispersão quando não há filtro ativo
BAIRROS_REFERENCIA = ("Promorar", "Angelim", "Jóquei", "Embrapa")

# Correlações calculadas fora do app (notebook). Atualizar se os dados mudarem
R_LST_L2_TOA = 0.9842
R_NDVI_LST_L2 = -0.9553
R_NDVI_CALOR_SECA = -0.80

# Limiares objetivos da Aba 5 (Tipologia de Intervenção)
CORTE_CALOR_C = 0.25      # Anomalia TOA >= +0,25 °C (equivale a NDVI <= 0,40 e ST_B10 >= ~39,7 °C)
CORTE_ACESSO_PCT = 50.0   # Menos da metade da área do bairro a até 500 m de parque ou praça
MIN_POP_OCUPACAO = 1_000  # Corte opcional para ocultar glebas institucionais e microbairros

# id: (rótulo curto, título da frente, ação pública recomendada, cor acessível a daltônicos)
TIPOLOGIAS = {
    1: (
        "1. Dupla carência",
        "1. Dupla carência: arborização + novas praças",
        "Arborização viária e implantação prioritária de praças ou parques sombreados",
        "#6B21A8",
    ),
    2: (
        "2. Arborização popular",
        "2. Arborização urgente em bairros populares",
        "Sombreamento de calçadas e requalificação arbórea das praças áridas existentes",
        "#B91C1C",
    ),
    3: (
        "3. Arborização consolidada",
        "3. Arborização viária em áreas consolidadas",
        "Corredores arborizados nas vias e incentivo à permeabilidade nos lotes privados",
        "#F59E0B",
    ),
    4: (
        "4. Novos parques (expansão)",
        "4. Novos parques e praças na expansão urbana",
        "Reserva de áreas públicas e criação de parques antes que o solo seja impermeabilizado",
        "#0284C7",
    ),
    5: (
        "5. Manutenção ambiental",
        "5. Manutenção e preservação ambiental",
        "Preservação da cobertura vegetal remanescente e manutenção dos espaços existentes",
        "#A7F3D0",
    ),
}