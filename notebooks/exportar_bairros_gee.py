from pathlib import Path
import geopandas as gpd

BAIRROS_PATH = Path("data-raw/ibge_bairros_2022_pi/PI_bairros_CD2022.shp")
OUT_GEE = Path("data-processed/bairros_teresina_gee.geojson")

bairros = gpd.read_file(BAIRROS_PATH)
bairros = bairros[bairros["CD_MUN"].astype(str).str.startswith("2211001")].copy()

# Simplifica 5 m em UTM só para deixar o upload e a leitura no GEE leves e rápidos
bairros_utm = bairros.to_crs("EPSG:31983")
invalidos = ~bairros_utm.is_valid
if invalidos.any():
    bairros_utm.loc[invalidos, "geometry"] = bairros_utm.loc[invalidos, "geometry"].buffer(0)
bairros_utm["geometry"] = bairros_utm.geometry.simplify(5, preserve_topology=True)

bairros_gee = bairros_utm.to_crs("EPSG:4326")[["CD_BAIRRO", "NM_BAIRRO", "geometry"]].copy()
OUT_GEE.parent.mkdir(parents=True, exist_ok=True)
bairros_gee.to_file(OUT_GEE, driver="GeoJSON")

print(f"Arquivo salvo: {OUT_GEE} ({len(bairros_gee)} bairros)")