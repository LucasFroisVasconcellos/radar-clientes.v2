"""Leitura dos CSV do CNPJ (Receita). Municipios e CNAEs conferidos no arquivo real (nov/2026); os de empresa, so na descricao do formato."""
import csv
import io
import re
import unicodedata
from datetime import date

ESTAB = 30
_CPF = re.compile(r"(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)")
CNPJ = re.compile(r"[0-9A-Z]{12}\d{2}")


def norm(texto: str) -> str:
    sem = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]+", " ", sem).strip()


def linhas(binario):
    """Aceita o arquivo aberto de dentro do zip. Uma linha por vez: aspa solta estraga so a linha dela. NUL aparece em cargas antigas e quebra o csv."""
    for linha in io.TextIOWrapper(binario, encoding="latin-1", newline="\n"):
        linha = linha.rstrip("\r\n").replace("\0", "")
        if not linha:
            continue
        if linha[0] == linha[-1] == '"' and '""' not in linha.replace(';""', ""):       # o comum: tudo entre aspas, nenhuma aspa dentro
            yield linha[1:-1].split('";"')
            continue
        try:
            yield next(csv.reader([linha], delimiter=";", quotechar='"'))
        except (csv.Error, StopIteration):
            yield []


def dia(valor: str) -> str | None:
    if not re.fullmatch(r"\d{8}", valor) or valor == "00000000":
        return None
    try:
        d = date(int(valor[:4]), int(valor[4:6]), int(valor[6:]))
    except ValueError:
        return None
    return d.isoformat() if d.year >= 1900 else None


def sem_cpf(texto: str) -> str:
    """CPF nunca e gravado, em campo nenhum (REC4)."""
    return re.sub(r"\s+", " ", _CPF.sub("", texto)).strip()


def nome_sem_documento(razao: str) -> str:
    """MEI: tira CPF no fim (padrao antigo) e raiz do CNPJ no comeco (padrao novo)."""
    nome = re.sub(r"^\s*[0-9A-Z]{2}\.?[0-9A-Z]{3}\.?\d{3}\s+(?=\D)", "", razao) if re.match(r"\s*\d", razao) else razao
    return sem_cpf(nome)


def telefone(ddd: str, numero: str) -> str | None:
    d, n = re.sub(r"\D", "", ddd).lstrip("0"), re.sub(r"\D", "", numero)
    if len(n) == 8 and n[0] in "6789":
        n = "9" + n
    return f"+55{d}{n}" if len(d) == 2 and len(n) in (8, 9) else None


def estabelecimento(c: list[str], uf: str, municipios: set[str]) -> dict | None:
    """None = fora do filtro. ValueError = linha quebrada (contar em 'rejeitadas')."""
    if len(c) != ESTAB:
        raise ValueError("colunas")
    if c[19] != uf or c[20] not in municipios or c[5] != "02":   # 02 = ativa
        return None
    cnpj = (c[0] + c[1] + c[2]).upper()
    if not CNPJ.fullmatch(cnpj):
        raise ValueError("cnpj")
    return {
        "cnpj": cnpj, "raiz": c[0].upper(), "matriz": int(c[3] == "1"), "fantasia": nome_sem_documento(c[4]), "situacao": c[5], "abertura": dia(c[10]),
        "cnae": c[11], "uf": c[19], "municipio": c[20], "logradouro": sem_cpf(f"{c[13]} {c[14]}"), "numero": sem_cpf(c[15]), "bairro": sem_cpf(c[17]),
        "cep": c[18], "telefone": telefone(c[21], c[22]), "email": None,      # nada no app usa: nao se guarda (LGPD, "Minimo")
    }
