from pathlib import Path
import geopandas as gpd

# Ajuste para o caminho/nome exato da sua malha de bairros do IBGE 2022
BAIRROS_PATH = Path("data-raw/ibge_bairros_2022_pi/PI_bairros_CD2022.shp")
PRACAS_PATH = Path("data-processed/pracas_teresina_limpas.geojson")
PARQUES_PATH = Path("data-processed/parques_ativos_teresina.geojson")

OUT_CSV = Path("data-processed/acesso_areas_verdes_bairros.csv")
OUT_BUFFERS = Path("data-processed/buffers_500m.geojson")

# Ajuste se as colunas de código/nome no seu shapefile tiverem outro nome
COL_ID_BAIRRO = "CD_BAIRRO"
COL_NOME_BAIRRO = "NM_BAIRRO"
RAIO_METROS = 500
CRS_METRICO = "EPSG:31983"  # SIRGAS 2000 / UTM 23S

bairros = gpd.read_file(BAIRROS_PATH)
pracas = gpd.read_file(PRACAS_PATH)
parques = gpd.read_file(PARQUES_PATH)

# Garante apenas Teresina no shapefile
if "CD_MUN" in bairros.columns:
    bairros = bairros[bairros["CD_MUN"].astype(str).str.startswith("2211001")].copy()

# Reprojeta tudo para metros antes de gerar buffers e calcular áreas
bairros_utm = bairros.to_crs(CRS_METRICO).copy()
pracas_utm = pracas.to_crs(CRS_METRICO)
parques_utm = parques.to_crs(CRS_METRICO)

# Corrige eventual geometria inválida na malha antes da interseção
invalidos = ~bairros_utm.is_valid
if invalidos.any():
    bairros_utm.loc[invalidos, "geometry"] = bairros_utm.loc[invalidos, "geometry"].buffer(0)

# Unifica antes de cruzar com os bairros para evitar dupla contagem em sobreposições
# e manter o efeito de borda (área verde no bairro vizinho atendendo este bairro)
buf_pracas = pracas_utm.geometry.buffer(RAIO_METROS).union_all()
buf_parques = parques_utm.geometry.buffer(RAIO_METROS).union_all()
buf_total = buf_pracas.union(buf_parques)

area_bairro_m2 = bairros_utm.geometry.area
bairros_utm["area_bairro_ha"] = (area_bairro_m2 / 10_000).round(2)

for sufixo, buf_geom in [
    ("total", buf_total),
    ("parque", buf_parques),
    ("praca", buf_pracas),
]:
    area_coberta = bairros_utm.geometry.intersection(buf_geom).area
    # clip(0, 100) evita resíduos de arredondamento como 100.00001%
    bairros_utm[f"pct_acesso_{sufixo}"] = (area_coberta / area_bairro_m2 * 100).clip(0, 100).round(2)

colunas_saida = [
    COL_ID_BAIRRO,
    COL_NOME_BAIRRO,
    "area_bairro_ha",
    "pct_acesso_total",
    "pct_acesso_parque",
    "pct_acesso_praca",
]
df_saida = bairros_utm[colunas_saida].copy()

OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
df_saida.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

# Salva os 3 buffers simplificados (10 m) só para exibição leve na aba 3 do Streamlit
buffers_gdf = gpd.GeoDataFrame(
    {
        "camada": ["total", "parque", "praca"],
        "geometry": [buf_total, buf_parques, buf_pracas],
    },
    crs=CRS_METRICO,
)
buffers_gdf["geometry"] = buffers_gdf.geometry.simplify(10, preserve_topology=True)
buffers_gdf.to_crs("EPSG:4326").to_file(OUT_BUFFERS, driver="GeoJSON")

print(f"Total de bairros processados: {len(df_saida)}")
print("\nMédia de cobertura (%) entre os bairros:")
print(df_saida[["pct_acesso_total", "pct_acesso_parque", "pct_acesso_praca"]].mean().round(2))
print("\n5 bairros com MENOR acesso combinado (500 m):")
print(df_saida.sort_values("pct_acesso_total")[[COL_NOME_BAIRRO, "pct_acesso_total", "pct_acesso_parque", "pct_acesso_praca"]].head(5))
print("\n5 bairros com MAIOR acesso combinado (500 m):")
print(df_saida.sort_values("pct_acesso_total", ascending=False)[[COL_NOME_BAIRRO, "pct_acesso_total", "pct_acesso_parque", "pct_acesso_praca"]].head(5))