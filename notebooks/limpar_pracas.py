from pathlib import Path
import re
import xml.etree.ElementTree as ET
import geopandas as gpd
from shapely.geometry import Point

KML_PATH = Path("data-raw/teresina_geo_pracas_parques.kml")
OUT_GEOJSON = Path("data-processed/pracas_teresina_limpas.geojson")

# Namespace obrigatório do KML; sem ele, as buscas no XML retornam vazio
NS = {"kml": "http://www.opengis.net/kml/2.2"}

tree = ET.parse(KML_PATH)
root = tree.getroot()

rows = []
for pm in root.findall(".//kml:Placemark", NS):
    name = (pm.findtext("kml:name", default="", namespaces=NS) or "").strip()
    # Padroniza espaços duplicados ou invisíveis vindos do KML
    name = re.sub(r"\s+", " ", name)
    style = (pm.findtext("kml:styleUrl", default="", namespaces=NS) or "").strip()
    coord_text = (pm.findtext(".//kml:Point/kml:coordinates", default="", namespaces=NS) or "").strip()

    if not coord_text:
        continue

    # No KML, a ordem das coordenadas é sempre longitude, latitude (e altitude opcional)
    parts = [p.strip() for p in coord_text.split(",")]
    lon, lat = float(parts[0]), float(parts[1])

    # #icon-1720-7CB342 identifica praças (e variante -nodesc); parques manuais,
    # rótulas, viveiros e o corredor da Frei Serafim ficam de fora
    is_praca_style = style.startswith("#icon-1720-7CB342")
    is_excluded_name = (
        name.lower().startswith(("parque ", "rótula ", "viveiro ", "jardim botânico"))
        or name.lower() == "passeio da avenida frei serafim"
    )

    if is_praca_style and not is_excluded_name:
        rows.append({
            "nome": name,
            "style_url": style,
            "lon": lon,
            "lat": lat,
            "geometry": Point(lon, lat),
        })

# KML vem em WGS 84 (graus); a conversão para metros (EPSG:31983) entra só no buffer de 500 m
gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")

# Só remove duplicata se nome E coordenada (~1 m) coincidirem, mantendo homônimos em locais distintos
gdf["coord_key"] = gdf["lon"].round(5).astype(str) + "_" + gdf["lat"].round(5).astype(str)
gdf = (
    gdf.drop_duplicates(subset=["nome", "coord_key"])
    .drop(columns=["coord_key"])
    .reset_index(drop=True)
)

# ID único para diferenciar praças com nomes repetidos ou genéricos nas próximas etapas
gdf.insert(0, "id_praca", [f"praca_{i:03d}" for i in range(1, len(gdf) + 1)])

OUT_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
gdf.to_file(OUT_GEOJSON, driver="GeoJSON")

print(f"Total de praças salvas: {len(gdf)}")
print(gdf["nome"].value_counts().head(10))