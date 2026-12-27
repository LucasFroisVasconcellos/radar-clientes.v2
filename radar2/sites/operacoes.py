"""Unica porta para mudar um site. Clique, campo, painel e conversa com a IA geram a mesma lista de operacoes."""
import copy

from radar2.config import ID_ELEMENTO
from radar2.sites import documento
from radar2.sites.documento import CORES, MAX_ITENS, MAX_SECOES, MAX_TEXTO, TIPOS, limpar, recusar

CAMPOS = {"definir": {"id", "valor"}, "estilo": {"id", "prop", "valor"}, "remover": {"id"}, "duplicar": {"id"}, "mover": {"id", "depois_de"}, "visivel": {"id", "valor"},
          "tema": {"campo", "valor"}, "inserir": {"tipo", "variante", "depois_de"}, "inserir_item": {"secao", "depois_de"}, "variante": {"id", "valor"}, "fundo": {"id", "tipo", "valor"},
          "imagem": {"id", "sha256"}, "ligacao": {"id", "tipo", "valor"}, "contato": {"campo", "valor"}, "seo": {"campo", "valor"}, "extra": {"campo", "valor"}, "conferido": {"id"}}
# O que a conversa com a IA pode usar. Contato, imagem, ligacao, extras e "conferido" sao so dele.
DA_IA = {"definir", "estilo", "remover", "duplicar", "mover", "visivel", "tema", "inserir", "inserir_item", "variante", "fundo", "seo"}
MAX_OPERACOES = 100


def _elementos(no):
    """Todo dicionario com `id`, com a lista onde ele mora (None quando e um campo fixo)."""
    if isinstance(no, dict):
        for valor in no.values():
            if isinstance(valor, dict):
                if "id" in valor:
                    yield valor, None
                yield from _elementos(valor)
            elif isinstance(valor, list):
                for item in valor:
                    if isinstance(item, dict) and "id" in item:
                        yield item, valor
                    yield from _elementos(item)


def achar(doc: dict, ident) -> tuple[dict, list | None]:
    if isinstance(ident, str) and ID_ELEMENTO.fullmatch(ident):
        for item, lista in _elementos({"secoes": doc["secoes"]}):
            if item["id"] == ident:
                return item, lista
    raise recusar("esse elemento não existe mais")


def dono(doc: dict, ident: str) -> tuple[dict | None, dict | None]:
    """Secao e item onde o elemento mora."""
    for s in doc["secoes"]:
        if s["id"] == ident or any(c["id"] == ident for c in s["campos"].values()):
            return s, None
        for i in s["itens"]:
            if i["id"] == ident or any(isinstance(c, dict) and c["id"] == ident for c in i.values()):
                return s, i
    return None, None


def _secao(doc: dict, ident) -> dict:
    achada, _ = achar(doc, ident)
    if "tipo" not in achada:
        raise recusar("isso só vale para uma seção")
    return achada


def _novos_ids(item: dict) -> None:
    item["id"] = documento.novo_id(item["id"][0])
    for filho, _ in _elementos(item):
        filho["id"] = documento.novo_id(filho["id"][0])


def _depois(lista: list, vizinho, novo: dict) -> None:
    if vizinho is None:
        lista.insert(0, novo)
        return
    lugar = next((n for n, x in enumerate(lista) if x["id"] == vizinho), None)
    if lugar is None:
        raise recusar("só dá para mover dentro da mesma lista")
    lista.insert(lugar + 1, novo)


def _ordem(doc: dict) -> None:
    """O topo fica em cima e o rodape embaixo, sempre."""
    doc["secoes"].sort(key=lambda s: {"topo": 0, "rodape": 2}.get(s["tipo"], 1))


def _uma(doc: dict, op) -> None:
    tipo = op.get("op") if isinstance(op, dict) else None
    if not isinstance(tipo, str) or tipo not in CAMPOS or set(op) != CAMPOS[tipo] | {"op"}:
        raise recusar("pedido fora do formato")
    if tipo == "tema":
        alvo = doc["tema"]["cores"] if op["campo"] in CORES else doc["tema"]
        if not isinstance(op["campo"], str) or op["campo"] not in alvo or op["campo"] == "cores":
            raise recusar("isso não existe no visual")
        alvo[op["campo"]] = op["valor"]
    elif tipo in ("contato", "seo", "extra"):
        alvo = doc["extras" if tipo == "extra" else tipo]
        if not isinstance(op["campo"], str) or op["campo"] not in alvo:
            raise recusar("esse campo não existe")
        alvo[op["campo"]] = copy.deepcopy(op["valor"])
    elif tipo == "inserir":
        if not isinstance(op["tipo"], str) or op["tipo"] not in TIPOS or not (op["variante"] is None or op["variante"] in TIPOS[op["tipo"]].variantes):
            raise recusar("essa seção não existe")
        if len(doc["secoes"]) >= MAX_SECOES:
            raise recusar("o site já tem seções demais")
        nova = documento.secao(op["tipo"], op["variante"], {"titulo": TIPOS[op["tipo"]].nome, "botao": "Fale com a gente"})
        if TIPOS[op["tipo"]].itens:
            nova["itens"] = [documento.item(op["tipo"])]
        _depois(doc["secoes"], op["depois_de"], nova)
        _ordem(doc)
    elif tipo == "inserir_item":
        s = _secao(doc, op["secao"])
        if not TIPOS[s["tipo"]].itens or len(s["itens"]) >= MAX_ITENS:
            raise recusar("não cabe mais item aqui")
        _depois(s["itens"], op["depois_de"], documento.item(s["tipo"]))
    else:
        _no_elemento(doc, tipo, op)


def _no_elemento(doc: dict, tipo: str, op: dict) -> None:
    item, lista = achar(doc, op["id"])
    if tipo == "definir":
        if "texto" not in item or not isinstance(item["texto"], str) or not isinstance(op["valor"], str) or len(op["valor"]) > MAX_TEXTO:
            raise recusar("texto inválido")
        item["texto"] = limpar(op["valor"])
    elif tipo == "estilo":
        if "estilo" not in item or not isinstance(op["prop"], str) or op["prop"] not in documento.ESTILO:
            raise recusar("estilo inválido")
        if op["valor"] is None:
            item["estilo"].pop(op["prop"], None)
        else:
            item["estilo"][op["prop"]] = op["valor"]
    elif tipo == "visivel":
        if "visivel" not in item:
            raise recusar("só seções podem ser escondidas")
        item["visivel"] = op["valor"]
    elif tipo == "variante":
        _secao(doc, op["id"])["variante"] = op["valor"]
    elif tipo == "fundo":
        _secao(doc, op["id"])["fundo"] = {"tipo": op["tipo"], "valor": op["valor"]}
    elif tipo == "imagem":
        if "imagem" not in item:
            raise recusar("aqui não vai imagem")
        item["imagem"] = op["sha256"]
    elif tipo == "ligacao":
        if "ligacao" not in item:
            raise recusar("só botões têm ligação")
        if op["tipo"] == "secao":
            _secao(doc, op["valor"])
        item["ligacao"] = {"tipo": op["tipo"], "valor": op["valor"]}
    elif tipo == "conferido":
        if "exemplo" not in item:
            raise recusar("só itens têm a marca de exemplo")
        item["exemplo"] = False
    elif lista is None:
        raise recusar("este elemento é fixo")
    elif tipo == "remover":
        lista.remove(item)
        _soltar(doc)
    elif tipo == "duplicar":
        if len(lista) >= (MAX_SECOES if "tipo" in item else MAX_ITENS) or ("tipo" in item and TIPOS[item["tipo"]].unica):
            raise recusar("não cabe mais um aqui")
        copia = copy.deepcopy(item)
        _novos_ids(copia)
        lista.insert(next(n for n, x in enumerate(lista) if x is item) + 1, copia)
    elif tipo == "mover":
        if op["depois_de"] == item["id"]:
            raise recusar("só dá para mover dentro da mesma lista")
        lista.remove(item)
        _depois(lista, op["depois_de"], item)
        if "tipo" in item:
            _ordem(doc)


def _soltar(doc: dict) -> None:
    """Botao que apontava para uma secao removida passa a abrir o WhatsApp."""
    existem = {s["id"] for s in doc["secoes"]}
    for no, _ in _elementos({"secoes": doc["secoes"]}):
        if no.get("ligacao", {}).get("tipo") == "secao" and no["ligacao"]["valor"] not in existem:
            no["ligacao"] = {"tipo": "whatsapp", "valor": ""}


def aplicar(doc: dict, operacoes: list) -> dict:
    """Devolve um documento novo, conferido inteiro. Se uma operacao e invalida, nenhuma vale."""
    if not isinstance(operacoes, list) or not 1 <= len(operacoes) <= MAX_OPERACOES:
        raise recusar("lista vazia ou grande demais")
    novo = copy.deepcopy(doc)
    for op in operacoes:
        _uma(novo, op)
    return documento.conferir(novo)
