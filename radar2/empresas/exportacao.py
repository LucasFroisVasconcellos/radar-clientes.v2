"""CSV so com o filtrado, sem formula e com acento certo no Excel (FUN7, A9)."""
import csv
import io
import os
import re
import tempfile
import unicodedata
from pathlib import Path

from radar2.dados import dinheiro
from radar2.empresas import repositorio, telefones
from radar2.empresas.analise import SITUACOES
from radar2.empresas.etapas import ETAPAS
from radar2.erros import ErroApp

_COLUNAS = {"Empresa": lambda e: e["nome"], "Ramo": lambda e: e["ramo"], "Cidade": lambda e: e["cidade"], "UF": lambda e: e["uf"], "Telefone": lambda e: telefones.mostrar(e["telefone_e164"]),
            "Situação do site": lambda e: SITUACOES[e["situacao_site"]], "Nota": lambda e: e["pontuacao"], "Etapa": lambda e: ETAPAS[e["etapa"]],
            "Valor": lambda e: dinheiro.escrever(e["valor_venda_centavos"]) if e["valor_venda_centavos"] else ""}


def _formula(texto: str) -> bool:
    """Pula espacos, aspas e invisiveis, e compara a forma comum do primeiro sinal."""
    for c in texto:
        if c in "\"'" or c.isspace() or unicodedata.category(c) in ("Cf", "Cc", "Zs", "Zl", "Zp"):
            continue
        return unicodedata.normalize("NFKC", c)[:1] in tuple("=+-@")
    return False


def celula(valor) -> str:
    texto = "" if valor is None else str(valor)
    texto = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", " ", texto)).strip().encode("utf-8", "replace").decode()
    return "'" + texto if _formula(texto) else texto


def gravar(con, filtro: dict, arquivo: Path, agora: str | None = None) -> int:
    arquivo = Path(arquivo)
    if arquivo.suffix.lower() != ".csv" or not arquivo.parent.is_dir():
        raise ErroApp("arquivo_invalido", "Escolha uma pasta que existe e um nome que termina em .csv.")
    linhas = repositorio.listar(con, filtro, agora)["linhas"]
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    escritor.writerow(_COLUNAS)
    escritor.writerows([celula(f(e)) for f in _COLUNAS.values()] for e in linhas)
    ident, novo = tempfile.mkstemp(suffix=".tmp", dir=arquivo.parent)
    try:
        with os.fdopen(ident, "wb") as f:
            f.write(b"\xef\xbb\xbf" + saida.getvalue().encode("utf-8"))
        os.replace(novo, arquivo)
    except OSError:
        Path(novo).unlink(missing_ok=True)
        raise ErroApp("arquivo_invalido", "Não consegui gravar. Se o arquivo está aberto no Excel, feche e tente de novo.") from None
    return len(linhas)
