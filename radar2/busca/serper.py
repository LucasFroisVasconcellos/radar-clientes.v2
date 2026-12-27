"""Uma pagina do Google Maps pelo Serper. A resposta e dado de fora: tipo, tamanho e formato conferidos."""
import re
from urllib.parse import urlsplit

from radar2 import rede
from radar2.dados.textos import limpar as limpo
from radar2.empresas import telefones
from radar2.erros import ErroApp

URL_MAPS, URL_CONTA = "https://google.serper.dev/maps", "https://google.serper.dev/account"
POR_PAGINA, ZOOM = 20, 13
_ENDERECO = re.compile(r"(?:(?:^|- )(?P<bairro>[^,-]{2,80}), )?(?P<cidade>[^,]{2,80}) - (?P<uf>[A-Z]{2})(?:, (?P<cep>\d{5}-?\d{3}))?")


def link(valor) -> str | None:
    if not isinstance(valor, str) or len(valor) > 500 or re.search(r"[\x00-\x20\x7f\\\ud800-\udfff]", valor):
        return None
    try:
        p = urlsplit(valor)
        return valor if p.scheme in ("http", "https") and p.hostname and "." in p.hostname and not p.username and not p.password else None
    except ValueError:
        return None


def _numero(valor, maximo):
    return valor if type(valor) in (int, float) and 0 <= valor <= maximo else None


def _ponto(lat, lon):
    certo = all(type(v) in (int, float) and v == v for v in (lat, lon)) and -90 <= lat <= 90 and -180 <= lon <= 180
    return (float(lat), float(lon)) if certo else None


def _foto(valor) -> str | None:
    """So foto hospedada pelo Google. Mapa e vista da rua nao sao foto do negocio."""
    valor = link(valor)
    return valor if valor and valor.startswith("https://") and rede.FOTO_GOOGLE.fullmatch(urlsplit(valor).hostname) else None


def limpar(item) -> dict | None:
    nome = limpo(item.get("title"), 160) if isinstance(item, dict) else ""
    if not nome:
        return None
    place, cid = item.get("placeId"), item.get("cid")
    place = place if isinstance(place, str) and re.fullmatch(r"[A-Za-z0-9_-]{5,200}", place) else None
    cid = str(cid) if type(cid) in (int, str) and re.fullmatch(r"[0-9]{1,25}", str(cid)) else None
    fone = telefones.normalizar(item.get("phoneNumber")) or (None, "nenhum")
    endereco = limpo(item.get("address"), 300)
    partes = _ENDERECO.search(endereco)
    partes = {k: (v or "").strip() for k, v in partes.groupdict().items()} if partes else {}
    nota, avaliacoes = _numero(item.get("rating"), 5), item.get("ratingCount")
    return {"nome": nome, "categoria": limpo(item.get("type"), 100) or limpo(item.get("category"), 100), "endereco": endereco, "bairro": partes.get("bairro", ""), "cidade": partes.get("cidade", ""),
            "uf": partes.get("uf", ""), "cep": partes.get("cep", "").replace("-", ""), "telefone_e164": fone[0], "tipo_telefone": fone[1], "site": link(item.get("website")),
            "nota": float(nota) if nota is not None else None, "avaliacoes": avaliacoes if type(avaliacoes) is int and 0 <= avaliacoes <= 10_000_000 else 0,
            "chave_externa": f"g:{place or cid}" if place or cid else None, "link_google": f"https://www.google.com/maps?cid={cid}" if cid else None,
            "foto_google": _foto(item.get("thumbnailUrl")), "ponto": _ponto(item.get("latitude"), item.get("longitude"))}


def ponto_central(lugares: list[dict]) -> tuple[float, float] | None:
    """Mediana: um resultado perdido em outra cidade nao puxa o ponto. O Serper exige um ponto da pagina 2 em diante."""
    pontos = [x["ponto"] for x in lugares if x["ponto"]]
    return tuple(sorted(v)[len(v) // 2] for v in zip(*pontos)) if pontos else None


def pagina(consulta: str, chave: str, numero: int = 1, ponto=None, pedir=rede.pedir) -> tuple[list[dict], int | None, bool]:
    """(lugares limpos, creditos gastos ou None se nao disse, se veio cheia)."""
    corpo = {"q": consulta, "hl": "pt-br"}
    if numero > 1:
        corpo |= {"page": numero, "ll": f"@{ponto[0]:.7f},{ponto[1]:.7f},{ZOOM}z"}
    dados = pedir("POST", URL_MAPS, cabecalhos={"X-API-KEY": chave}, corpo=corpo, gasta=True).json()
    crus, creditos = dados.get("places", []), dados.get("credits")
    if not isinstance(crus, list):
        raise ErroApp("resposta_ruim")
    return [x for x in map(limpar, crus[:60]) if x], creditos if type(creditos) is int and 0 <= creditos <= 1000 else None, len(crus) >= POR_PAGINA


def saldo(chave: str, pedir=rede.pedir) -> int:
    """Nao gasta credito."""
    valor = pedir("GET", URL_CONTA, cabecalhos={"X-API-KEY": chave}).json().get("balance")
    if type(valor) is not int or not 0 <= valor <= 1_000_000_000:
        raise ErroApp("resposta_ruim")
    return valor
