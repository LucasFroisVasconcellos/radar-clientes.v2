"""Meses e arquivos publicados pela Receita, e o download em pedacos que continua de onde parou."""
import base64
import os
import re
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree

from radar2 import rede
from radar2.erros import ErroApp

USUARIO = "YggdBLfdninEJX9"        # codigo publico da pasta, nao e senha
PEDACO = 2 * 1024 * 1024          # cabe em 30 s mesmo com o servidor lento
_MES = re.compile(r"20\d\d-(?:0[1-9]|1[0-2])")
_MUDOU = "A lista da Receita não abriu. Ela pode ter mudado de endereço: confira a página oficial de dados abertos do CNPJ e corrija em Ajustes, Limites e serviços."


class Mudou(Exception):
    """O arquivo no servidor nao e mais o que comecamos a baixar."""


def _entrada() -> dict:
    return {"Authorization": "Basic " + base64.b64encode(f"{USUARIO}:".encode()).decode()}


def necessarios(dono: bool) -> list[str]:
    """Na ordem de leitura: cada um depende do anterior."""
    return ["Municipios.zip", "Cnaes.zip", *(f"Estabelecimentos{n}.zip" for n in range(10)), *(f"Empresas{n}.zip" for n in range(10)), "Simples.zip",
            *(f"Socios{n}.zip" for n in range(10) if dono)]


def _pasta(url: str, pedir) -> list[tuple[str, int, str]]:
    """(nome, tamanho, etag) do que ha na pasta. Nome de fora serve so para comparar: nunca vira caminho no disco."""
    try:
        corpo = pedir("PROPFIND", url, cabecalhos={**_entrada(), "Depth": "1"}).corpo
        if b"<!DOCTYPE" in corpo or b"<!ENTITY" in corpo:
            raise ErroApp("resposta_ruim")
        raiz = ElementTree.fromstring(corpo)  # noqa: S314  sem DOCTYPE nao ha entidade para expandir
    except ElementTree.ParseError:
        raise ErroApp("receita_mudou", _MUDOU) from None
    except ErroApp as erro:
        if erro.codigo in {"pedido_recusado", "chave_recusada", "resposta_ruim", "endereco_proibido"}:
            raise ErroApp("receita_mudou", _MUDOU) from None
        raise
    itens = []
    for r in raiz.iter("{DAV:}response"):
        nome = unquote(urlsplit(r.findtext("{DAV:}href") or "").path).rstrip("/").rpartition("/")[2]
        tamanho = next((x.text for x in r.iter("{DAV:}getcontentlength")), None) or ""
        etag = next((x.text for x in r.iter("{DAV:}getetag")), None) or ""
        itens.append((nome, int(tamanho) if tamanho.isdecimal() else 0, etag if len(etag) <= 200 and etag.isprintable() else ""))
    return itens


def _base(endereco: str) -> str:
    return endereco.rstrip("/") + "/"


def meses(endereco: str, pedir=rede.pedir) -> list[str]:
    achados = sorted({n for n, _, _ in _pasta(_base(endereco), pedir) if _MES.fullmatch(n)}, reverse=True)
    if not achados:
        raise ErroApp("receita_mudou", _MUDOU)
    return achados


def arquivos(endereco: str, mes: str, pedir=rede.pedir) -> dict[str, tuple[int, str]]:
    querem = set(necessarios(True))
    return {n: (t, e) for n, t, e in _pasta(f"{_base(endereco)}{mes}/", pedir) if n in querem and t > 0}


def mais_novo(endereco: str, dono: bool, pedir=rede.pedir) -> tuple[str, dict]:
    """O mes mais novo que ja esta completo: a Receita publica aos poucos."""
    querem = necessarios(dono)
    for mes in meses(endereco, pedir)[:3]:
        tem = arquivos(endereco, mes, pedir)
        if all(n in tem for n in querem):
            return mes, {n: tem[n] for n in querem}
    raise ErroApp("receita_incompleta", "A Receita ainda está publicando os arquivos. Tente amanhã.")


def um(endereco: str, mes: str, nome: str, tamanho: int, etag: str, destino: Path, passo, pedir=rede.pedir) -> None:
    """Baixa o que falta de um arquivo. `passo(feito)` depois de cada pedaco guardado."""
    feito = destino.stat().st_size if destino.exists() else 0
    if feito > tamanho:
        raise Mudou
    while feito < tamanho:
        fim = min(feito + PEDACO, tamanho) - 1
        cabecalhos = {**_entrada(), "Range": f"bytes={feito}-{fim}"} | ({"If-Range": etag} if etag else {})
        try:
            r = pedir("GET", f"{_base(endereco)}{mes}/{quote(nome)}", cabecalhos=cabecalhos, limite=PEDACO)
        except ErroApp as erro:
            if erro.codigo in {"resposta_grande", "pedido_recusado"}:       # veio inteiro em vez do pedaco, ou o pedaco nao existe mais
                raise Mudou from None
            raise
        inteiro = r.status == 200 and feito == 0 and fim == tamanho - 1
        if len(r.corpo) != fim - feito + 1 or not (inteiro or (r.status == 206 and r.cabecalhos.get("content-range") == f"bytes {feito}-{fim}/{tamanho}")):
            raise Mudou
        with destino.open("ab") as arquivo:
            arquivo.write(r.corpo)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        feito = fim + 1
        passo(feito)
