"""Registro local, sem telefone, e-mail, CPF, CNPJ, chave nem texto de cliente."""
import logging
import re
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from radar2.config import pasta_dados

_MASCARAS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"\b[0-9A-Z]{2}\.?[0-9A-Z]{3}\.?[0-9A-Z]{3}/?[0-9A-Z]{4}-?\d{2}\b"), "[cnpj]"),
    (re.compile(r"\+?\d[\d().\s-]{8,}\d"), "[numero]"),
    (re.compile(r"(?i)(bearer\s+|key=|token=|chave=)\S+"), r"\1[chave]"),
]


def mascarar(texto: str) -> str:
    for padrao, troca in _MASCARAS:
        texto = padrao.sub(troca, texto)
    return texto


def _pilha(erro: BaseException) -> str:
    """Tipo, arquivo, linha e funcao. O texto do erro e a linha de codigo ficam de fora: podem ter nome de cliente."""
    cadeia, vistos = [], set()
    while erro is not None and id(erro) not in vistos:
        vistos.add(id(erro))
        cadeia.append(erro)
        erro = erro.__cause__ or (None if erro.__suppress_context__ else erro.__context__)
    linhas = []
    for item in reversed(cadeia):
        for quadro, linha in traceback.walk_tb(item.__traceback__):
            codigo = quadro.f_code
            linhas.append(f"  {Path(codigo.co_filename).name}:{linha} em {codigo.co_name}")
        linhas.append(type(item).__name__)
    return "\n".join(linhas)


class _Limpo(logging.Formatter):
    def formatException(self, info):
        return _pilha(info[1])

    def format(self, registro):
        return mascarar(super().format(registro))


def iniciar() -> logging.Logger:
    log = logging.getLogger("radar2")
    if not log.handlers:
        arquivo = RotatingFileHandler(pasta_dados() / "registro.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
        arquivo.setFormatter(_Limpo("%(asctime)s %(levelname)s %(name)s %(message)s"))
        log.addHandler(arquivo)
        log.setLevel(logging.INFO)
    return log
