from pathlib import Path
import xml.etree.ElementTree as ET
import geopandas as gpd
from shapely.geometry import Polygon, shape

KML_PATH = Path("data-raw/parques_ativos_teresina.kml")
OUT_GEOJSON = Path("data-processed/parques_ativos_teresina.geojson")

# Namespace obrigatório do KML para ler pastas e polígonos desenhados no Google Earth Pro
NS = {"kml": "http://www.opengis.net/kml/2.2"}

tree = ET.parse(KML_PATH)
root = tree.getroot()

rows = []
for pm in root.findall(".//kml:Placemark", NS):
    name = (pm.findtext("kml:name", default="", namespaces=NS) or "Parque sem nome").strip()
    coord_text = (pm.findtext(".//kml:Polygon//kml:coordinates", default="", namespaces=NS) or "").strip()
    if not coord_text:
        continue

    coords = []
    for token in coord_text.split():
        parts = [p.strip() for p in token.split(",")]
        if len(parts) >= 2:
            coords.append((float(parts[0]), float(parts[1])))

    if len(coords) < 4:
        continue

    poly = Polygon(coords)
    # buffer(0) corrige autointersecções simples deixadas no traçado manual
    if not poly.is_valid:
        poly = shape(poly).__class__(poly.exterior).buffer(0)

    rows.append({"nome": name, "geometry": poly})

gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326").reset_index(drop=True)
gdf.insert(0, "id_parque", [f"parque_{i:03d}" for i in range(1, len(gdf) + 1)])

# EPSG:31983 (SIRGAS 2000 / UTM 23S) garante área em m²/ha sem distorção de graus
gdf_utm = gdf.to_crs("EPSG:31983")
gdf["area_ha"] = (gdf_utm.geometry.area / 10_000).round(2)

OUT_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
gdf.to_file(OUT_GEOJSON, driver="GeoJSON")

print(f"Total de parques salvos: {len(gdf)}")
print(gdf[["id_parque", "nome", "area_ha"]])