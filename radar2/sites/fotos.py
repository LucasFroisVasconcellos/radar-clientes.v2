"""Fotos da empresa: varias de uma vez, na capa, no Sobre e na Galeria (S11), e a que veio na busca do Google (B9)."""
from radar2 import rede
from radar2.sites import documento, imagens, operacoes
from radar2.sites.documento import MAX_ITENS


def do_google(con, url: str, agora: str, pedir=rede.pedir) -> str:
    """Baixa a foto principal em tamanho de site. Entra como foto da empresa: so vai no link com o ok do dono (E5)."""
    dados = pedir("GET", url.rsplit("=", 1)[0] + "=w1600", limite=15_000_000).corpo
    return imagens.guardar(con, dados, "foto_empresa", agora)


def distribuir(con, doc: dict, shas: list[str]) -> tuple[dict, int]:
    """(documento novo, quantas entraram). Troca imagem de IA, nunca outra foto da empresa.
    Servico fica de fora: o app nao sabe qual foto e de qual servico."""
    novas = [s for s in dict.fromkeys(shas) if s not in documento.imagens(doc)]
    if not novas:
        return doc, 0
    lugares = [s["id"] for tipo in ("capa", "sobre") for s in doc["secoes"]
               if s["tipo"] == tipo and s["variante"] != "centro" and documento.aparece(s, doc["contato"]) and imagens.origem(con, s["imagem"] or "") != "foto_empresa"]
    resto = novas[len(lugares):]
    if resto:
        doc, vagas = _vagas(doc, len(resto))
        lugares += vagas
    pares = list(zip(lugares, novas, strict=False))
    ops = [{"op": "imagem", "id": ident, "sha256": sha} for ident, sha in pares]
    return operacoes.aplicar(doc, ops) if ops else doc, len(pares)


def _vagas(doc: dict, quantas: int) -> tuple[dict, list[str]]:
    """Lugares vazios na Galeria, criando o que faltar."""
    def galeria():
        return next((s for s in doc["secoes"] if s["tipo"] == "galeria"), None)
    if galeria() is None:
        antes = next((s["id"] for s in reversed(doc["secoes"]) if s["tipo"] in ("sobre", "servicos", "capa", "topo")), None)
        doc = operacoes.aplicar(doc, [{"op": "inserir", "tipo": "galeria", "variante": None, "depois_de": antes}])
    g = galeria()
    livres = sum(not i["imagem"] for i in g["itens"])
    criar = max(0, min(quantas - livres, MAX_ITENS - len(g["itens"])))
    ops = [{"op": "inserir_item", "secao": g["id"], "depois_de": g["itens"][-1]["id"] if g["itens"] else None}] * criar
    if not g["visivel"]:
        ops.append({"op": "visivel", "id": g["id"], "valor": True})
    if ops:
        doc = operacoes.aplicar(doc, ops)
    vagas = [i["id"] for i in galeria()["itens"] if not i["imagem"]][:quantas]
    if vagas:                   # foto de verdade nao e item de exemplo
        doc = operacoes.aplicar(doc, [{"op": "conferido", "id": i} for i in vagas])
    return doc, vagas
