"""Carregamento dos dados, formatação em pt-BR e cálculo do índice de prioridade."""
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


@st.cache_data  # lê os arquivos uma vez; as reexecuções do script reutilizam o resultado
def carregar_dados():
    df = pd.read_csv(config.DATA_DIR / "bairros_indicadores.csv", encoding="utf-8-sig")
    df["CD_BAIRRO"] = df["CD_BAIRRO"].map(normalizar_codigo)

    # Textos formatados uma única vez, usados em tooltips e tabelas
    df["classe_verde"] = df["ndvi_media"].map(classificar_verde)
    df["texto_calor"] = df["anomalia_termica_c"].map(frase_calor)
    df["texto_verde"] = [f"{c} ({fmt_br(v, 2)})" for c, v in zip(df["classe_verde"], df["ndvi_media"])]
    df["texto_acesso"] = df["pct_acesso_total"].map(lambda v: f"{fmt_br(v, 0)}% da área")
    df["texto_renda"] = df["renda_media"].map(
        lambda v: f"R$ {fmt_br(v, 0)}" if pd.notna(v) else "não divulgada pelo IBGE")
    df["texto_pop"] = df["populacao"].map(lambda v: f"{fmt_br(v, 0)} moradores")

    geojson = _ler_json("bairros_indicadores.geojson")
    textos = df.set_index("CD_BAIRRO")[
        ["texto_calor", "texto_verde", "texto_acesso"]].to_dict(orient="index")
    for feicao in geojson["features"]:
        props = feicao["properties"]
        props["CD_BAIRRO"] = normalizar_codigo(props["CD_BAIRRO"])
        props.update(textos.get(props["CD_BAIRRO"], {}))

    existe_meta = (config.DATA_DIR / "rasters_bounds.json").exists()
    meta = _ler_json("rasters_bounds.json") if existe_meta else {}
    # Sem valor reserva: se faltar arquivo, o app acusa o erro em vez de exibir número fixo
    camadas = {
        "parques": _ler_json("parques_ativos_teresina.geojson"),
        "pracas": _ler_json("pracas_teresina_limpas.geojson"),
        "buffers": _ler_json("buffers_500m.geojson"),
    }
    return df, geojson, meta, camadas


def media_ponderada(df: pd.DataFrame, coluna: str) -> float:
    validos = df.dropna(subset=[coluna])
    return float(np.average(validos[coluna], weights=validos["populacao"]))


def calcular_prioridade(df: pd.DataFrame, pesos: dict) -> pd.DataFrame:
    """Nota de 0 a 100 e posição de cada bairro, em relação à base recebida."""
    soma = pd.Series(0.0, index=df.index)
    total = pd.Series(0.0, index=df.index)
    for coluna, peso in pesos.items():
        soma += df[coluna].fillna(0) * peso
        # Renormaliza por bairro: indicador ausente (ex.: renda) não conta como zero
        total += df[coluna].notna() * peso
    saida = df.copy()
    saida["nota"] = (soma / total.replace(0, np.nan) * 100).round(1)
    saida["posicao"] = saida["nota"].rank(ascending=False, method="min")
    return saida.sort_values("nota", ascending=False)
