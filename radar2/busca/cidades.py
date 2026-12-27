"""Municipios do IBGE, guardados na primeira vez."""
import json

from radar2 import rede
from radar2.dados import db
from radar2.dados.textos import limpar, normal
from radar2.erros import ErroApp

URL = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
_UF = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE", "29": "BA",
       "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
UFS = tuple(sorted(_UF.values()))


def garantir(con, pedir=rede.pedir) -> int:
    """Quantos municipios ha. Baixa so se ainda nao houver nenhum."""
    if total := con.execute("SELECT count(*) FROM municipios").fetchone()[0]:
        return total
    corpo = pedir("GET", URL, limite=8 * 1024 * 1024).corpo
    try:
        dados = json.loads(corpo.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ErroApp("resposta_ruim") from None
    linhas = {}
    for item in dados if isinstance(dados, list) else []:
        codigo, nome = (str(item.get("id")), limpar(item.get("nome"), 100)) if isinstance(item, dict) else ("", "")
        if len(codigo) == 7 and codigo.isdecimal() and codigo[:2] in _UF and nome:
            linhas[codigo] = (codigo, _UF[codigo[:2]], nome, normal(nome))
    if not linhas:
        raise ErroApp("resposta_ruim")
    with db.escrita(con):
        con.executemany("INSERT OR IGNORE INTO municipios VALUES(?,?,?,?)", linhas.values())
    return len(linhas)


def sugerir(con, uf: str, texto: str, limite: int = 8) -> list[dict]:
    alvo = normal(texto)
    if not alvo:
        return []
    linhas = con.execute("SELECT codigo_ibge, nome, uf FROM municipios WHERE uf=? AND substr(nome_norm, 1, ?)=? ORDER BY nome_norm LIMIT ?", (uf, len(alvo), alvo, limite))
    return [dict(x) for x in linhas]
