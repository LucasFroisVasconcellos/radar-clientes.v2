"""O site e um documento fechado. Campo fora daqui e recusado ao gravar e ao abrir."""
import json
import re
import secrets
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from radar2.config import ID_ELEMENTO
from radar2.erros import ErroApp

MAX_BYTES, MAX_SECOES, MAX_ITENS, MAX_TEXTO = 300_000, 40, 24, 2000
MODELOS = {"simples": "Simples", "completo": "Completo", "animado": "Animado", "sistema": "Sistema"}
FONTES = {"bricolage": "Bricolage Grotesque", "figtree": "Figtree", "fraunces": "Fraunces", "nunito": "Nunito", "oswald": "Oswald", "manrope": "Manrope"}
CORES = {"principal": "Principal", "destaque": "Destaque", "fundo": "Fundo", "texto": "Texto"}
FUNDOS = {"fundo": "Fundo", "suave": "Suave", "principal": "Principal", "destaque": "Destaque", "texto": "Escuro"}
ESPACOS = {"justo": "Justo", "normal": "Normal", "folgado": "Folgado"}
MOVIMENTOS = {"nenhum": "Parado", "suave": "Suave", "forte": "Forte"}
LIGACOES = {"whatsapp": "WhatsApp", "telefone": "Telefone", "secao": "Seção do site", "https": "Endereço https", "email": "E-mail"}
COR = re.compile(r"#[0-9a-f]{6}")
SHA = re.compile(r"[0-9a-f]{64}")
_EMAIL = re.compile(r"[A-Za-z0-9._+-]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}")
_FORA = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")


@dataclass(frozen=True)
class Tipo:
    nome: str
    variantes: dict
    campos: tuple = ("titulo", "texto")
    botoes: tuple = ()
    itens: tuple = ()               # campos de cada item; vazio = sem itens
    item: str = ""                  # como se chama um item na tela
    imagem: bool = False
    item_imagem: bool = False
    so_digitado: bool = False       # I5: so entra digitado por ele, com "de onde veio"
    demonstracao: str = ""
    unica: bool = False
    menu: str = ""
    nomes: dict = field(default_factory=dict)


TIPOS = {
    "topo": Tipo("Topo", {"linha": "Em linha", "centro": "No centro"}, ("nome",), ("botao",), imagem=True, unica=True, nomes={"nome": "Nome"}),
    "capa": Tipo("Capa", {"dividida": "Dividida", "cheia": "Tela cheia", "letras": "Letras grandes", "bloco": "Bloco de cor"}, ("rotulo", "titulo", "texto"), ("botao", "botao2"), imagem=True, nomes={"rotulo": "Linha de cima"}),
    "servicos": Tipo("Serviços", {"lista": "Lista", "cartoes": "Cartões", "vitrine": "Vitrine"}, itens=("nome", "texto"), item="serviço", item_imagem=True, menu="Serviços"),
    "diferenciais": Tipo("Diferenciais", {"colunas": "Colunas", "linhas": "Linhas"}, itens=("nome", "texto"), item="diferencial"),
    "sobre": Tipo("Sobre", {"lado": "Ao lado da imagem", "centro": "Texto grande"}, imagem=True, menu="Sobre"),
    "galeria": Tipo("Galeria", {"mosaico": "Mosaico", "grade": "Grade"}, itens=("nome",), item="foto", item_imagem=True, menu="Fotos"),
    "depoimentos": Tipo("Depoimentos", {"cartoes": "Cartões", "destaque": "Um grande"}, itens=("nome", "texto", "origem"), item="depoimento", so_digitado=True),
    "numeros": Tipo("Números", {"faixa": "Faixa", "grade": "Grade"}, itens=("nome", "texto", "origem"), item="número", so_digitado=True),
    "perguntas": Tipo("Perguntas", {"sanfona": "Abre e fecha", "aberta": "Sempre aberta"}, itens=("nome", "texto"), item="pergunta", menu="Dúvidas"),
    "chamada": Tipo("Chamada", {"faixa": "Faixa", "caixa": "Caixa"}, botoes=("botao",)),
    "local": Tipo("Onde fica", {"dividida": "Duas colunas", "cartao": "Cartão"}, botoes=("botao",), menu="Onde fica"),
    "contato": Tipo("Contato", {"grande": "Grande", "colunas": "Colunas"}, botoes=("botao",), menu="Contato"),
    "rodape": Tipo("Rodapé", {"simples": "Simples", "completo": "Completo"}, ("texto",), unica=True),
    "livre": Tipo("Livre", {"texto": "Só texto", "imagem": "Com imagem"}, botoes=("botao",), imagem=True),
    "demo_agenda": Tipo("Demonstração de agenda", {"lado": "Ao lado", "centro": "No centro"}, demonstracao="Demonstração: não agenda de verdade"),
    "demo_pedidos": Tipo("Demonstração de pedidos", {"lado": "Ao lado", "centro": "No centro"}, itens=("nome", "texto"), item="produto", demonstracao="Demonstração: não envia pedido de verdade"),
}
NOMES_CAMPOS = {"titulo": "Título", "texto": "Texto", "botao": "Botão", "botao2": "Segundo botão", "nome": "Nome", "origem": "De onde veio"}
CONTATO = {"whatsapp": 13, "telefone": 13, "endereco": 200, "cidade": 80, "instagram": 30}


def recusar(motivo: str) -> ErroApp:
    return ErroApp("operacao_invalida", f"Não mudei nada: {motivo}.")


def limpar(texto: str) -> str:
    return _FORA.sub("", texto)


def novo_id(letra: str) -> str:
    return f"{letra}_{secrets.token_hex(4)}"


def _exigir(certo, motivo: str) -> None:
    if not certo:
        raise recusar(motivo)


def _chaves(no, esperadas: set, onde: str, livres: set = frozenset()) -> None:
    _exigir(isinstance(no, dict) and esperadas <= set(no) <= esperadas | livres, f"formato de {onde}")


def _texto(valor, limite: int, onde: str) -> None:
    _exigir(isinstance(valor, str) and len(valor) <= limite and limpar(valor) == valor, f"texto de {onde}")


ESTILO = {"cor": lambda v: isinstance(v, str) and COR.fullmatch(v), "tamanho": lambda v: type(v) is int and 10 <= v <= 120,
          "peso": lambda v: type(v) is int and v in (400, 500, 600, 700, 800), "alinhar": lambda v: v in ("esquerda", "centro", "direita")}


def _ligacao(lig) -> None:
    _chaves(lig, {"tipo", "valor"}, "ligação")
    tipo, valor = lig["tipo"], lig["valor"]
    _exigir(isinstance(tipo, str) and tipo in LIGACOES and isinstance(valor, str) and len(valor) <= 500, "ligação desconhecida")
    if tipo == "https":
        try:
            p = urlsplit(valor)
            certo = p.scheme == "https" and p.hostname and "." in p.hostname and p.username is None and not re.search(r"[\s\"'<>\\\x00-\x1f\x7f]", valor)
        except ValueError:
            certo = False
        _exigir(certo, "o endereço precisa começar com https://")
    elif tipo == "email":
        _exigir(_EMAIL.fullmatch(valor), "o e-mail está incompleto")
    elif tipo == "secao":
        _exigir(ID_ELEMENTO.fullmatch(valor), "seção da ligação")
    elif tipo == "telefone":
        _exigir(valor == "" or re.fullmatch(r"\d{10,13}", valor), "o telefone precisa do DDD e só números")


def _elemento(no, vistos: set, botao: bool = False) -> None:
    _chaves(no, {"id", "texto", "estilo"} | ({"ligacao"} if botao else set()), "texto")
    _ident(no["id"], vistos)
    _texto(no["texto"], MAX_TEXTO, "elemento")
    _exigir(isinstance(no["estilo"], dict) and all(isinstance(k, str) and k in ESTILO and ESTILO[k](v) for k, v in no["estilo"].items()), "estilo inválido")
    if botao:
        _ligacao(no["ligacao"])


def _ident(valor, vistos: set) -> None:
    _exigir(isinstance(valor, str) and ID_ELEMENTO.fullmatch(valor) and valor not in vistos, "identificação repetida")
    vistos.add(valor)


def _imagem(valor) -> None:
    _exigir(valor is None or (isinstance(valor, str) and SHA.fullmatch(valor)), "imagem inválida")


def _secao(s, vistos: set) -> None:
    _exigir(isinstance(s, dict) and isinstance(s.get("tipo"), str) and s["tipo"] in TIPOS, "seção desconhecida")
    t = TIPOS[s["tipo"]]
    _chaves(s, {"id", "tipo", "variante", "visivel", "fundo", "campos", "itens"} | ({"imagem"} if t.imagem else set()), "seção")
    _ident(s["id"], vistos)
    _exigir(isinstance(s["variante"], str) and s["variante"] in t.variantes, "essa seção não tem esse desenho")
    _exigir(type(s["visivel"]) is bool, "visível")
    f = s["fundo"]
    _chaves(f, {"tipo", "valor"}, "fundo")
    _exigir(isinstance(f["valor"], str) and ((f["tipo"] in ("cor", "degrade") and (f["valor"] in FUNDOS or COR.fullmatch(f["valor"]))) or (f["tipo"] == "imagem" and SHA.fullmatch(f["valor"]))), "fundo inválido")
    _chaves(s["campos"], {*t.campos, *t.botoes}, "campos")
    for nome, campo in s["campos"].items():
        _elemento(campo, vistos, nome in t.botoes)
    if t.imagem:
        _imagem(s["imagem"])
    _exigir(isinstance(s["itens"], list) and len(s["itens"]) <= (MAX_ITENS if t.itens else 0), "itens demais")
    for i in s["itens"]:
        _chaves(i, {"id", "exemplo", *t.itens} | ({"imagem"} if t.item_imagem else set()), "item")
        _ident(i["id"], vistos)
        _exigir(type(i["exemplo"]) is bool, "exemplo")
        for nome in t.itens:
            _elemento(i[nome], vistos)
        if t.item_imagem:
            _imagem(i["imagem"])


def conferir_contato(c) -> None:
    _chaves(c, {*CONTATO, "horarios"}, "contato")
    for nome, limite in CONTATO.items():
        _texto(c[nome], limite, "contato")
    for nome in ("whatsapp", "telefone"):
        _exigir(c[nome] == "" or re.fullmatch(r"\d{10,13}", c[nome]), "o telefone precisa do DDD e só números")
    _exigir(re.fullmatch(r"[A-Za-z0-9._]{0,30}", c["instagram"]), "Instagram: só o nome do perfil, sem @")
    _exigir(isinstance(c["horarios"], list) and len(c["horarios"]) <= 7, "horários")
    for h in c["horarios"]:
        _chaves(h, {"dias", "horas"}, "horário")
        _texto(h["dias"], 60, "horário")
        _texto(h["horas"], 60, "horário")


def conferir(doc) -> dict:
    """Devolve o proprio documento, ou recusa."""
    _chaves(doc, {"v", "modelo", "visual", "tema", "contato", "secoes", "seo", "extras"}, "site")
    _exigir(doc["v"] == 1 and isinstance(doc["modelo"], str) and doc["modelo"] in MODELOS and isinstance(doc["visual"], str) and re.fullmatch(r"[a-z]{3,20}", doc["visual"]), "versão do site")
    t = doc["tema"]
    _chaves(t, {"cores", "fonte_titulo", "fonte_texto", "raio", "espaco", "movimento", "desenho"}, "tema")
    _chaves(t["cores"], set(CORES), "cores")
    _exigir(all(isinstance(c, str) and COR.fullmatch(c) for c in t["cores"].values()), "cor inválida")
    _exigir(all(isinstance(t[k], str) for k in ("fonte_titulo", "fonte_texto", "espaco", "movimento")), "tema")
    _exigir(t["fonte_titulo"] in FONTES and t["fonte_texto"] in FONTES, "fonte desconhecida")
    _exigir(type(t["raio"]) is int and 0 <= t["raio"] <= 40, "canto de 0 a 40")
    _exigir(t["espaco"] in ESPACOS and t["movimento"] in MOVIMENTOS, "espaço ou movimento")
    _exigir(type(t["desenho"]) is int and 0 <= t["desenho"] < 1_000_000, "desenho")
    conferir_contato(doc["contato"])
    vistos: set = set()
    _exigir(isinstance(doc["secoes"], list) and len(doc["secoes"]) <= MAX_SECOES, "seções demais")
    for s in doc["secoes"]:
        _secao(s, vistos)
    tipos = [s["tipo"] for s in doc["secoes"]]
    _exigir(all(tipos.count(nome) < 2 for nome, t in TIPOS.items() if t.unica), "essa seção só cabe uma vez")
    _chaves(doc["seo"], {"titulo", "descricao"}, "busca do Google")
    _texto(doc["seo"]["titulo"], 120, "título da página")
    _texto(doc["seo"]["descricao"], 300, "descrição da página")
    x = doc["extras"]
    _chaves(x, {"pixel", "ga4", "assinatura"}, "extras")
    _exigir(isinstance(x["pixel"], str) and re.fullmatch(r"(\d{8,20})?", x["pixel"]), "o Pixel tem só números")
    _exigir(isinstance(x["ga4"], str) and re.fullmatch(r"(G-[A-Z0-9]{4,14})?", x["ga4"]), "o Analytics começa com G-")
    _exigir(type(x["assinatura"]) is bool, "assinatura")
    _exigir(len(json.dumps(doc, ensure_ascii=False).encode()) <= MAX_BYTES, "o site passou do tamanho máximo")
    return doc


def abrir(texto: str) -> dict:
    try:
        doc = json.loads(texto)
        return conferir(doc)
    except (ValueError, RecursionError, ErroApp):
        raise ErroApp("site_estragado", "Esta versão do site não abre. Volte para uma versão anterior.") from None


def elemento(texto: str = "", ligacao: tuple | None = None) -> dict:
    novo = {"id": novo_id("e"), "texto": limpar(texto)[:MAX_TEXTO], "estilo": {}}
    if ligacao:
        novo["ligacao"] = {"tipo": ligacao[0], "valor": ligacao[1]}
    return novo


def item(tipo: str, textos: dict | None = None, exemplo: bool = True) -> dict:
    t, textos = TIPOS[tipo], textos or {}
    novo = {"id": novo_id("i"), "exemplo": exemplo, **{c: elemento(textos.get(c, "")) for c in t.itens}}
    if t.item_imagem:
        novo["imagem"] = None
    return novo


def secao(tipo: str, variante: str | None = None, textos: dict | None = None, itens: list | None = None, fundo: str = "fundo") -> dict:
    t, textos = TIPOS[tipo], textos or {}
    nova = {"id": novo_id("s"), "tipo": tipo, "variante": variante or next(iter(t.variantes)), "visivel": True, "fundo": {"tipo": "cor", "valor": fundo},
            "campos": {**{c: elemento(textos.get(c, "")) for c in t.campos}, **{b: elemento(textos.get(b, ""), ("whatsapp", "")) for b in t.botoes}}, "itens": itens or []}
    if t.imagem:
        nova["imagem"] = None
    return nova


def aparece(s: dict, contato: dict) -> bool:
    """Secao sem conteudo nao aparece."""
    t = TIPOS[s["tipo"]]
    if not s["visivel"]:
        return False
    if t.itens:
        return bool(itens_visiveis(s))
    if s["tipo"] == "local":
        return bool(contato["endereco"] or contato["horarios"])
    if s["tipo"] == "contato":
        return bool(contato["whatsapp"] or contato["telefone"] or contato["instagram"])
    if s["tipo"] in ("topo", "rodape") or t.demonstracao:
        return True
    return any(c["texto"].strip() for c in s["campos"].values()) or bool(s.get("imagem"))


def itens_visiveis(s: dict) -> list:
    t = TIPOS[s["tipo"]]
    if s["tipo"] == "galeria":
        return [i for i in s["itens"] if i["imagem"]]
    if t.so_digitado:
        return [i for i in s["itens"] if all(i[c]["texto"].strip() for c in t.itens)]
    return [i for i in s["itens"] if i["nome"]["texto"].strip()]


def imagens(doc: dict) -> set[str]:
    achadas = set()
    for s in doc["secoes"]:
        achadas |= {s.get("imagem"), *(i.get("imagem") for i in s["itens"])}
        if s["fundo"]["tipo"] == "imagem":
            achadas.add(s["fundo"]["valor"])
    return achadas - {None}
