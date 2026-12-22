"""Constantes do painel: caminhos, paletas, limiares e cenários de peso."""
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
ESCALA_PRIORIDADE = "YlOrRd"
COR_DESTAQUE = "#1F2933"
COR_NEUTRA = "#CBD2D9"

PALETA_RASTER_CALOR = ["#313695", "#74add1", "#fee090", "#f46d43", "#a50026"]
PALETA_RASTER_NDVI = ["#d73027", "#fee08b", "#66bd63", "#006837"]
# Deve ser igual ao mínimo/máximo usado na exportação do PNG de anomalia
LIMITE_RASTER_C = 5

# (limite superior, rótulo) do NDVI. TODO: registrar a origem destes cortes
CLASSES_NDVI = [(0.30, "muito baixa"), (0.42, "baixa"), (0.54, "moderada")]
# Diferenças abaixo disso somem no arredondamento de 1 casa: tratadas como "na média"
TOLERANCIA_C = 0.05

BAIRRO_EXEMPLO = "Promorar"

# Correlações calculadas fora do app (notebook). Atualizar se os dados mudarem
R_LST_L2_TOA = 0.9842
R_NDVI_LST_L2 = -0.9553
R_NDVI_CALOR_SECA = -0.80

# chave do controle deslizante: (rótulo, coluna normalizada de 0 a 1)
CRITERIOS = {
    "w_calor": ("Mais calor", "norm_calor"),
    "w_verde": ("Falta de verde", "norm_deficit_ndvi"),
    "w_acesso": ("Falta de parques/praças", "norm_deficit_acesso"),
    "w_renda": ("Menor renda", "norm_vulnerabilidade"),
}
# pesos na mesma ordem de CRITERIOS
CENARIOS = {
    "Equilibrado (25% cada)": (25, 25, 25, 25),
    "Foco em calor e verde": (40, 30, 15, 15),
    "Foco em renda e acesso": (15, 15, 35, 35),
}