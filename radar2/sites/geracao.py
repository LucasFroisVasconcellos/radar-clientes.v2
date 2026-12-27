"""Monta o primeiro site de uma empresa com os textos prontos. O mesmo numero da sempre o mesmo site; numeros diferentes, sites diferentes (S3)."""
import json
import random
from dataclasses import dataclass, field
from functools import lru_cache

from radar2.config import recurso
from radar2.dados.textos import normal
from radar2.erros import ErroApp
from radar2.ia import reserva_textos
from radar2.sites import documento
from radar2.sites.documento import MODELOS


@dataclass(frozen=True)
class Negocio:
    nome: str
    ramo: str = ""
    cidade: str = ""
    descricao: str = ""             # digitada por ele: entra como esta na secao Sobre
    contato: dict = field(default_factory=dict)


@lru_cache(maxsize=1)
def visuais() -> dict:
    return json.loads(recurso("sites", "visuais.json").read_text(encoding="utf-8"))


def visual_do_ramo(ramo: str) -> str:
    """'geral' quando o ramo ainda nao tem visual proprio."""
    return reserva_textos.do_ramo(ramo)["visual"]


def _preencher(opcoes: list, n: Negocio, sorte: random.Random):
    """Sorteia um texto que da para completar: sem cidade, nao usa frase com cidade."""
    def serve(x):
        juntos = x if isinstance(x, str) else " ".join(x)
        return n.cidade or "{cidade}" not in juntos

    def trocar(t):
        return t.replace("{nome}", n.nome).replace("{cidade}", n.cidade)
    escolhido = sorte.choice([x for x in opcoes if serve(x)])
    return trocar(escolhido) if isinstance(escolhido, str) else [trocar(t) for t in escolhido]


def _varios(opcoes: list, quantos: int, n: Negocio, sorte: random.Random) -> list:
    servem = [x for x in opcoes if n.cidade or "{cidade}" not in " ".join(x)]
    return [[t.replace("{nome}", n.nome).replace("{cidade}", n.cidade) for t in x] for x in sorte.sample(servem, min(quantos, len(servem)))]


def tema(visual: str, sorte: random.Random, sorteio: int, movimento: str = "suave") -> dict:
    v = visuais()[visual]
    # a paleta anda com o numero do site: vizinhos na lista nunca saem com a mesma cor
    principal, destaque, fundo, texto = v["paletas"][sorteio % len(v["paletas"])]
    titulo, corpo = sorte.choice(v["fontes"])
    return {"cores": {"principal": principal, "destaque": destaque, "fundo": fundo, "texto": texto}, "fonte_titulo": titulo, "fonte_texto": corpo, "raio": sorte.choice(v["raios"]),
            "espaco": sorte.choice(("normal", "normal", "folgado")), "movimento": movimento, "desenho": sorteio % 1_000_000}


def _secoes(n: Negocio, modelo: str, visual: str, sorte: random.Random, sorteio: int) -> list[dict]:
    r, secao, item = reserva_textos.do_ramo(n.ramo), documento.secao, documento.item
    capas = visuais()[visual]["capas"]
    chamar = sorte.choice(("Chamar no WhatsApp", "Falar no WhatsApp", "Mandar mensagem"))
    completo = modelo != "simples"
    servicos = secao("servicos", sorte.choice(("lista", "cartoes", "vitrine")), {"titulo": sorte.choice(("Serviços", "O que fazemos", "Escolha o que você precisa")), "texto": ""},
                     [item("servicos", {"nome": a, "texto": b}) for a, b in _varios(r["servicos"], sorte.choice((4, 6)), n, sorte)])
    capa = secao("capa", capas[(sorteio // 2 + sorteio) % len(capas)], {"rotulo": " em ".join(x for x in (n.ramo or r["nome"], n.cidade) if x), "titulo": _preencher(r["titulos"], n, sorte), "texto": _preencher(r["apoios"], n, sorte), "botao": chamar, "botao2": "Ver serviços"},
                 fundo=sorte.choice(("fundo", "suave", "texto")))
    capa["campos"]["botao2"]["ligacao"] = {"tipo": "secao", "valor": servicos["id"]}
    chama = _preencher(r["chamadas"], n, sorte)
    local = secao("local", sorte.choice(("dividida", "cartao")), {"titulo": sorte.choice(("Onde fica", "Venha nos visitar", "Como chegar")), "botao": ""}, fundo=sorte.choice(("fundo", "suave")))
    contato = secao("contato", sorte.choice(("grande", "colunas")), {"titulo": chama[0] if not completo else sorte.choice(("Fale com a gente", "Vamos conversar?", "Chame quando quiser")), "texto": chama[1] if not completo else "", "botao": chamar}, fundo=sorte.choice(("texto", "principal")))
    topo = secao("topo", sorte.choice(("linha", "linha", "centro")), {"nome": n.nome, "botao": sorte.choice(("Chamar", "WhatsApp", "Fale conosco"))})
    rodape = secao("rodape", sorte.choice(("simples", "completo")), {"texto": ""}, fundo="texto")
    if not completo:
        if n.descricao:
            capa["campos"]["texto"]["texto"] = documento.limpar(n.descricao)[:400]
        return [topo, capa, servicos, local, contato, rodape]
    onde = f" em {n.cidade}" if n.cidade else ""
    sobre = secao("sobre", sorte.choice(("lado", "centro")), {"titulo": sorte.choice((f"Sobre {n.nome}", "Quem atende você", "Quem somos")), "texto": n.descricao or (f"{n.nome} atende{onde}. " if onde else "") + "Aqui você vê o que fazemos, onde estamos e como falar com a gente."}, fundo=sorte.choice(("fundo", "suave")))
    diferenciais = secao("diferenciais", sorte.choice(("colunas", "linhas")), {"titulo": sorte.choice(("Como funciona", "Como atendemos", "O que esperar daqui"))}, [item("diferenciais", {"nome": a, "texto": b}) for a, b in _varios(r["diferenciais"], 3, n, sorte)], fundo=sorte.choice(("suave", "fundo", "texto")))
    perguntas = secao("perguntas", sorte.choice(("sanfona", "aberta")), {"titulo": sorte.choice(("Dúvidas comuns", "Antes de vir", "Perguntas de quem chega"))}, [item("perguntas", {"nome": a, "texto": b}) for a, b in _varios(r["perguntas"], 3, n, sorte)], fundo=sorte.choice(("fundo", "suave")))
    chamada = secao("chamada", sorte.choice(("faixa", "caixa")), {"titulo": chama[0], "texto": chama[1], "botao": chamar}, fundo=sorte.choice(("principal", "destaque", "suave")))
    vazias = [secao("galeria", sorte.choice(("mosaico", "grade")), {"titulo": "Fotos"}), secao("depoimentos", None, {"titulo": "Quem já veio conta"}), secao("numeros", None, {"titulo": ""}, fundo="suave"), secao("livre")]
    meio = [diferenciais, sobre] if sorte.random() < 0.5 else [sobre, diferenciais]
    fim = [chamada, perguntas] if sorte.random() < 0.5 else [perguntas, chamada]
    demos = []
    if modelo == "sistema":
        demos = [secao("demo_agenda", sorte.choice(("lado", "centro")), {"titulo": "Agende sem esperar resposta", "texto": "Uma ideia de como o cliente escolheria o dia e a hora pelo site."}, fundo="suave"),
                 secao("demo_pedidos", sorte.choice(("lado", "centro")), {"titulo": "Monte o pedido pelo site", "texto": "Uma ideia de como o cliente montaria o pedido antes de chamar."}, [item("demo_pedidos", {"nome": a, "texto": b}) for a, b in _varios(r["servicos"], 3, n, sorte)])]
    return [topo, capa, servicos, *demos, *meio, *vazias, *fim, local, contato, rodape]


def _fixar_ids(doc: dict, sorte: random.Random) -> None:
    """Ids sorteados pela mesma sorte: gerar de novo da o mesmo documento, letra por letra."""
    novos = {}

    def trocar(no):
        if isinstance(no, dict):
            if "id" in no:
                antes = no["id"]
                no["id"] = f"{antes[0]}_{sorte.getrandbits(40):010x}"
                novos[antes] = no["id"]
            for v in no.values():
                trocar(v)
        elif isinstance(no, list):
            for v in no:
                trocar(v)
    trocar(doc["secoes"])
    for s in doc["secoes"]:
        for c in s["campos"].values():
            if c.get("ligacao", {}).get("tipo") == "secao":
                c["ligacao"]["valor"] = novos[c["ligacao"]["valor"]]


def gerar(n: Negocio, modelo: str, visual: str, sorteio: int) -> dict:
    if modelo not in MODELOS or visual not in visuais():
        raise ErroApp("modelo_invalido", "Escolha um modelo e um visual da lista.")
    if not normal(n.nome):
        raise ErroApp("falta_dado", "Falta o nome da empresa.")
    sorte = random.Random(f"{sorteio}/{modelo}/{visual}")  # noqa: S311  sorteio do desenho, nao e segredo
    doc = {"v": 1, "modelo": modelo, "visual": visual, "tema": tema(visual, sorte, sorteio, "forte" if modelo == "animado" else "suave"),
           "contato": {"whatsapp": "", "telefone": "", "endereco": "", "cidade": n.cidade, "instagram": "", "horarios": [], **n.contato},
           "secoes": _secoes(n, modelo, visual, sorte, sorteio),
           "seo": {"titulo": "", "descricao": f"{n.nome}{': ' + n.ramo if n.ramo else ''}{' em ' + n.cidade if n.cidade else ''}. Veja os serviços e o endereço, e chame no WhatsApp."[:300]},
           "extras": {"pixel": "", "ga4": "", "assinatura": True}}
    _fixar_ids(doc, sorte)
    return documento.conferir(doc)
