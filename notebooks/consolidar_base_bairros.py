from pathlib import Path
import re
import unicodedata
import geopandas as gpd
import pandas as pd

BAIRROS_GEE_PATH = Path("data-processed/bairros_teresina_gee.geojson")
ACESSO_PATH = Path("data-processed/acesso_areas_verdes_bairros.csv")
LST_NDVI_PATH = Path("data-processed/lst_ndvi_bairros_teresina.csv")
POP_RENDA_PATH = next(Path("data-processed").glob("teresina_merge_populacao_renda*.csv"))

OUT_GEOJSON = Path("data-processed/bairros_indicadores.geojson")
OUT_CSV = Path("data-processed/bairros_indicadores.csv")


def norm_id(series: pd.Series) -> pd.Series:
    # Evita falha de merge por int64 vs string ou sufixo ".0" vindo do CSV
    return series.astype(str).str.strip().str.replace(r"\.0$", "", regex=True)


def norm_nome(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFKD", str(texto)) if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


def ler_csv_seguro(path: Path) -> pd.DataFrame:
    primeira_linha = path.read_text(encoding="utf-8-sig").splitlines()[0]
    sep = ";" if primeira_linha.count(";") > primeira_linha.count(",") else ","
    return pd.read_csv(path, sep=sep, encoding="utf-8-sig")


def para_numero(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    s = series.astype(str).str.strip()
    if s.str.contains(",").any():
        s = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(s, errors="coerce")


def detectar_coluna(df: pd.DataFrame, candidatos: list[str], label: str) -> str:
    lower_map = {c.lower(): c for c in df.columns}
    for cand in candidatos:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    for col in df.columns:
        cl = col.lower()
        if any(cand.lower() in cl for cand in candidatos):
            return col
    raise KeyError(f"Não encontrei coluna para {label}. Colunas disponíveis: {df.columns.tolist()}")


def minmax_01(series: pd.Series) -> pd.Series:
    mn, mx = series.min(skipna=True), series.max(skipna=True)
    if pd.isna(mn) or pd.isna(mx) or mx == mn:
        return pd.Series(0.0, index=series.index)
    return (series - mn) / (mx - mn)


# 1. Leitura e padronização da chave CD_BAIRRO
bairros = gpd.read_file(BAIRROS_GEE_PATH)[["CD_BAIRRO", "NM_BAIRRO", "geometry"]].copy()
acesso = ler_csv_seguro(ACESSO_PATH)
lst_ndvi = ler_csv_seguro(LST_NDVI_PATH)
pop_renda = ler_csv_seguro(POP_RENDA_PATH)
print(f"IBGE carregado: {POP_RENDA_PATH.name} | linhas: {len(pop_renda)} | colunas: {len(pop_renda.columns)}")

for df in (bairros, acesso, lst_ndvi, pop_renda):
    col_id = detectar_coluna(df, ["CD_BAIRRO", "cd_bairro"], "CD_BAIRRO")
    df["CD_BAIRRO"] = norm_id(df[col_id])
    if col_id != "CD_BAIRRO":
        df.drop(columns=[col_id], inplace=True)

# 2. Identifica colunas de população e renda sem assumir nome fixo
col_pop = detectar_coluna(pop_renda, ["populacao", "v0001", "pop_total", "pop"], "população")
col_renda = detectar_coluna(pop_renda, ["renda_media", "renda_responsavel", "v06004", "renda"], "renda")

pr_limpo = pd.DataFrame({
    "CD_BAIRRO": pop_renda["CD_BAIRRO"],
    "populacao": para_numero(pop_renda[col_pop]),
    "renda_media": para_numero(pop_renda[col_renda]).round(2),
})

# 3. Junção única mantendo os 123 bairros da malha oficial (left join)
gdf = (
    bairros
    .merge(acesso.drop(columns=["NM_BAIRRO"], errors="ignore"), on="CD_BAIRRO", how="left")
    .merge(lst_ndvi.drop(columns=["NM_BAIRRO"], errors="ignore"), on="CD_BAIRRO", how="left")
    .merge(pr_limpo, on="CD_BAIRRO", how="left")
)

# 4. Métricas derivadas para o dashboard
gdf["area_km2"] = (gdf["area_bairro_ha"] / 100).round(3)
gdf["densidade_hab_km2"] = (gdf["populacao"] / gdf["area_km2"]).round(1)

for sufixo in ("total", "parque", "praca"):
    gdf[f"pop_acesso_{sufixo}"] = (gdf["populacao"] * gdf[f"pct_acesso_{sufixo}"] / 100).round(0)
gdf["pop_sem_acesso_total"] = (gdf["populacao"] - gdf["pop_acesso_total"]).round(0)

# Flag explícita para não mascarar sigilo estatístico (ex.: Santa Rosa)
gdf["renda_ausente"] = gdf["renda_media"].isna()

# Componentes 0–1 para recálculo dinâmico dos pesos na aba 5 do Streamlit
gdf["norm_calor"] = minmax_01(gdf["anomalia_termica_c"]).round(4)
gdf["norm_deficit_ndvi"] = (1 - minmax_01(gdf["ndvi_media"])).round(4)
gdf["norm_deficit_acesso"] = (1 - minmax_01(gdf["pct_acesso_total"])).round(4)
gdf["norm_vulnerabilidade"] = (1 - minmax_01(gdf["renda_media"])).round(4)  # menor renda = maior risco

# Índice padrão com pesos iguais, renormalizando apenas onde houver dado válido
cols_norm = ["norm_calor", "norm_deficit_ndvi", "norm_deficit_acesso", "norm_vulnerabilidade"]
gdf["indice_prioridade"] = (gdf[cols_norm].mean(axis=1, skipna=True) * 100).round(1)

# 5. Exportação (GeoJSON para mapas no app + CSV leve para consulta/GitHub)
OUT_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
gdf.to_crs("EPSG:4326").to_file(OUT_GEOJSON, driver="GeoJSON")
gdf.drop(columns=["geometry"]).sort_values("indice_prioridade", ascending=False).to_csv(
    OUT_CSV, index=False, encoding="utf-8-sig"
)

# 6. Validações rápidas
print(f"Bairros consolidados: {len(gdf)} | População somada: {gdf['populacao'].sum():,.0f}".replace(",", "."))
print(f"Colunas usadas de população/renda: '{col_pop}' e '{col_renda}'")
print(f"Correlação NDVI x anomalia térmica (dez–jul): r = {gdf['ndvi_media'].corr(gdf['anomalia_termica_c']):.4f}")
print("\nNulos por coluna principal:")
print(gdf[["populacao", "renda_media", "anomalia_termica_c", "ndvi_media", "pct_acesso_total"]].isna().sum())

print("\nBairros com renda ausente:")
print(gdf[gdf["renda_ausente"]][["CD_BAIRRO", "NM_BAIRRO", "populacao", "anomalia_termica_c", "pct_acesso_total"]])

print("\n10 bairros com MAIOR índice de prioridade padrão (0–100):")
print(
    gdf.sort_values("indice_prioridade", ascending=False)[
        ["NM_BAIRRO", "indice_prioridade", "anomalia_termica_c", "ndvi_media", "pct_acesso_total", "renda_media"]
    ].head(10).to_string(index=False)
)

# Comparativo rápido com os bairros citados pelo GT da Prefeitura (2022)
gt_2022 = [
    "Centro", "Fátima", "Horto", "Ininga", "Jóquei", "Planalto",
    "Parque Brasil", "Santa Maria da Codipi", "Santa Maria das Vassouras",
    "Jacinta Andrade", "Dilma Rousseff", "Padre Humberto", "Padre Eduardo",
    "Palitolândia", "Portal da Alegria", "Angelim", "Promorar",
    "Parque Piauí", "Santa Fé", "Porto Alegre", "Santa Rosa",
]
mapa_nomes = {norm_nome(n): n for n in gdf["NM_BAIRRO"]}
encontrados = [mapa_nomes[norm_nome(g)] for g in gt_2022 if norm_nome(g) in mapa_nomes]
nao_encontrados = [g for g in gt_2022 if norm_nome(g) not in mapa_nomes]

print("\nBairros do GT 2022 encontrados na malha IBGE:")
print(
    gdf[gdf["NM_BAIRRO"].isin(encontrados)]
    .sort_values("anomalia_termica_c", ascending=False)[
        ["NM_BAIRRO", "anomalia_termica_c", "ndvi_media", "pct_acesso_total", "indice_prioridade"]
    ].to_string(index=False)
)
print("\nNomes do GT 2022 sem correspondência exata no IBGE:", nao_encontrados)
