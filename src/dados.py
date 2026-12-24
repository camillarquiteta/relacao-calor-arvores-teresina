"""Carregamento dos dados, enriquecimento em memória, formatação pt-BR e tipologia."""
import json
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from src import config


@dataclass
class Contexto:
    """O que cada aba recebe: base completa, recorte filtrado e camadas de mapa."""
    df: pd.DataFrame
    df_filtro: pd.DataFrame
    selecionados: list
    geojson: dict
    meta: dict
    camadas: dict

    @property
    def filtrado(self) -> bool:
        return bool(self.selecionados)


def fmt_br(valor: Any, casas: int = 1) -> str:
    # Any: aceita float do Python e do NumPy sem alerta do verificador de tipos
    if pd.isna(valor):
        return "não informado"
    txt = f"{float(valor):,.{casas}f}"
    return txt.replace(",", "X").replace(".", ",").replace("X", ".")


def frase_calor(valor: float) -> str:
    if pd.isna(valor):
        return "sem medição"
    if valor >= config.TOLERANCIA_C:
        return f"{fmt_br(valor)} °C mais quente que a média"
    if valor <= -config.TOLERANCIA_C:
        return f"{fmt_br(abs(valor))} °C mais fresco que a média"
    return "próximo da média da cidade"


def classificar_verde(ndvi: float) -> str:
    if pd.isna(ndvi):
        return "sem dado"
    return next((nome for limite, nome in config.CLASSES_NDVI if ndvi < limite), "alta")


def frase_lista_bairros(nomes: list) -> str:
    if len(nomes) > 3:
        return f"{len(nomes)} bairros selecionados"
    if len(nomes) == 1:
        return nomes[0]
    return f"{', '.join(nomes[:-1])} e {nomes[-1]}"


def normalizar_codigo(valor: Any) -> str:
    # O código do bairro pode chegar como texto ou float ("123.0"), o que quebraria o join
    return re.sub(r"\.0$", "", str(valor).strip())


def _ler_json(nome: str) -> dict:
    return json.loads((config.DATA_DIR / nome).read_text(encoding="utf-8"))


def classificar_tipologia(df: pd.DataFrame) -> pd.DataFrame:
    """Classifica cada bairro em uma das 5 frentes mutuamente exclusivas de intervenção."""
    saida = df.copy()
    mediana_renda = float(saida.loc[~saida["renda_ausente"], "renda_media"].median())

    quente = saida["anomalia_termica_c"] >= config.CORTE_CALOR_C
    sem_acesso = saida["pct_acesso_total"] < config.CORTE_ACESSO_PCT
    renda_menor = saida["renda_media"].le(mediana_renda)

    saida["tipologia_id"] = np.select(
        [
            quente & sem_acesso,
            quente & (~sem_acesso) & renda_menor,
            quente & (~sem_acesso) & (~renda_menor),
            (~quente) & sem_acesso,
            (~quente) & (~sem_acesso),
        ],
        [1, 2, 3, 4, 5],
        default=5,
    )
    saida["tipologia_curta"] = saida["tipologia_id"].map(lambda i: config.TIPOLOGIAS[i][0])
    saida["tipologia_nome"] = saida["tipologia_id"].map(lambda i: config.TIPOLOGIAS[i][1])
    saida["tipologia_acao"] = saida["tipologia_id"].map(lambda i: config.TIPOLOGIAS[i][2])
    saida["tipologia_cor"] = saida["tipologia_id"].map(lambda i: config.TIPOLOGIAS[i][3])
    # Na frente 4 (expansão sem parques/praças), prioriza quem está fora do raio de 500 m
    saida["pop_prioridade"] = np.where(
        saida["tipologia_id"] == 4, saida["pop_sem_acesso_total"], saida["populacao"]
    )
    return saida


@st.cache_data  # lê os arquivos uma vez; as reexecuções do script reutilizam o resultado
def carregar_dados():
    df = pd.read_csv(config.DATA_DIR / "bairros_indicadores.csv", encoding="utf-8-sig")
    df["CD_BAIRRO"] = df["CD_BAIRRO"].map(normalizar_codigo)
    df["NM_BAIRRO"] = df["NM_BAIRRO"].replace(config.NOMES_CORRIGIDOS)

    geojson = _ler_json("bairros_indicadores.geojson")
    zonas_geo = {
        normalizar_codigo(f["properties"].get("CD_BAIRRO", "")): f["properties"].get("NM_SUBDIST")
        for f in geojson["features"]
        if f["properties"].get("NM_SUBDIST")
    }
    df["zona"] = df["CD_BAIRRO"].map(lambda c: zonas_geo.get(c) or config.MAPA_ZONAS.get(c, "—"))
    df["pct_sem_acesso"] = 100.0 - df["pct_acesso_total"]

    # Textos formatados uma única vez, usados em tooltips e tabelas
    df["classe_verde"] = df["ndvi_media"].map(classificar_verde)
    df["texto_calor"] = df["anomalia_termica_c"].map(frase_calor)
    df["texto_verde"] = [f"{c} ({fmt_br(v, 2)})" for c, v in zip(df["classe_verde"], df["ndvi_media"])]
    df["texto_acesso"] = df["pct_acesso_total"].map(lambda v: f"{fmt_br(v, 0)}% da área")
    df["texto_renda"] = df["renda_media"].map(
        lambda v: f"R$ {fmt_br(v, 0)}" if pd.notna(v) else "não divulgada pelo IBGE")
    df["texto_pop"] = df["populacao"].map(lambda v: f"{fmt_br(v, 0)} moradores")
    df = classificar_tipologia(df)

    # Sincroniza nomes corrigidos e atributos enriquecidos com o GeoJSON em memória
    textos = df.set_index("CD_BAIRRO")[
        ["NM_BAIRRO", "zona", "texto_calor", "texto_verde", "texto_acesso", "tipologia_curta"]
    ].to_dict(orient="index")
    for feicao in geojson["features"]:
        props = feicao["properties"]
        props["CD_BAIRRO"] = normalizar_codigo(props["CD_BAIRRO"])
        props.update(textos.get(props["CD_BAIRRO"], {}))

    existe_meta = (config.DATA_DIR / "rasters_bounds.json").exists()
    meta = _ler_json("rasters_bounds.json") if existe_meta else {}
    camadas = {
        "parques": _ler_json("parques_ativos_teresina.geojson"),
        "pracas": _ler_json("pracas_teresina_limpas.geojson"),
        "buffers": _ler_json("buffers_500m.geojson"),
    }
    return df, geojson, meta, camadas


def media_ponderada(df: pd.DataFrame, coluna: str) -> float:
    validos = df.dropna(subset=[coluna])
    return float(np.average(validos[coluna], weights=validos["populacao"]))
