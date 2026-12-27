"""Documento -> HTML. Quem monta e o app, nunca a IA (S1).
Regra que nao muda: todo texto passa por `e()`, todo endereco por `_href()` e todo valor de estilo vem do documento ja conferido."""
from functools import lru_cache
from html import escape
from urllib.parse import quote

from radar2.config import recurso
from radar2.sites import cores as conta
from radar2.sites import desenho
from radar2.sites.documento import FONTES, TIPOS, aparece, itens_visiveis

_ALINHAR = {"esquerda": "left", "centro": "center", "direita": "right"}
_ESPACO = {"justo": "clamp(2.25rem,5vw,4rem)", "normal": "clamp(3.25rem,8vw,6.5rem)", "folgado": "clamp(4.25rem,11vw,9rem)"}
_ZAP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 2a8 8 0 1 1-4.2 14.8l-.4-.2-2.6.7.7-2.5-.2-.4A8 8 0 0 1 12 4zM8.6 7.6c-.5 0-1.3.6-1.3 1.9 0 2.5 3.3 6.2 6.5 6.9 1.5.3 2.7-.5 2.9-1.5.1-.5 0-.7-.3-.9l-1.7-.8c-.3-.1-.5-.1-.7.2l-.7.8c-1.5-.6-2.7-1.7-3.4-3l.6-.8c.1-.2.2-.4.1-.6l-.8-1.8c-.1-.3-.3-.4-.6-.4z"/></svg>'
DIAS, HORAS = ("Seg", "Ter", "Qua", "Qui", "Sex"), ("9h", "10h30", "14h", "16h")


def e(texto: str) -> str:
    return escape(texto, quote=True)


@lru_cache(maxsize=1)
def _css() -> str:
    return "".join(linha.strip() for linha in recurso("sites", "estilo.css").read_text(encoding="utf-8").splitlines())


def telefone(numero: str) -> str:
    n = numero.removeprefix("55") if len(numero) > 11 else numero
    return f"({n[:2]}) {n[2:-4]}-{n[-4:]}"


def _com_55(numero: str) -> str:
    return numero if len(numero) > 11 else "55" + numero


class _Site:
    def __init__(self, doc, imagem, fonte):
        self.doc, self.tema, self.contato, self.imagem, self.fonte = doc, doc["tema"], doc["contato"], imagem, fonte
        self.cores = self.tema["cores"]
        self.secoes = [s for s in doc["secoes"] if aparece(s, self.contato)]
        self.nome = next((s["campos"]["nome"]["texto"] for s in doc["secoes"] if s["tipo"] == "topo"), "")
        self.regras, self.quadros, self.antes = [], {}, ""

    # ---- cores e estilos
    def _fundo(self, s) -> str:
        """A cor de verdade embaixo do texto. Com foto, o pano escuro garante a leitura."""
        f = s["fundo"]
        if f["tipo"] == "imagem" or (s["tipo"] == "capa" and s["variante"] == "cheia"):
            return "#2b2e32"
        c = self.cores
        return {"suave": conta.misturar(c["fundo"], c["principal"], 0.08)}.get(f["valor"], c.get(f["valor"], f["valor"]))

    def _quadro(self, fundo: str) -> dict:
        if fundo not in self.quadros:
            self.quadros[fundo] = conta.quadro(fundo, self.cores)
        return self.quadros[fundo]

    def _pintar(self, s) -> None:
        fundo = self._fundo(s)
        q = self._quadro(fundo)
        css = "".join(f"--{k}:{v};" for k, v in q.items())
        if s["fundo"]["tipo"] == "degrade":
            # clareia ou escurece para longe do texto: a leitura so melhora
            longe = "#000000" if conta.luz(q["c"]) > conta.luz(fundo) else "#ffffff"
            css += f"background:linear-gradient(135deg,{fundo},{conta.misturar(fundo, longe, 0.3)});"
        self.regras.append(f'[data-id={s["id"]}]{{{css}}}')
        caixa = {("chamada", "caixa"): "b", ("capa", "bloco"): "b", ("servicos", "cartoes"): "k", ("depoimentos", "cartoes"): "k", ("numeros", "grade"): "k"}.get((s["tipo"], s["variante"]))
        cartao = q[caixa] if caixa else fundo
        for campo in s["campos"].values():
            fora = s["tipo"] in ("servicos", "depoimentos", "numeros")
            if "ligacao" in campo:
                # botao: cheio usa a cor do botao; na caixa, as duas trocam de lugar
                self._estilo(campo, q["bc"] if caixa == "b" else q["b"])
            else:
                self._estilo(campo, fundo if fora else cartao)
        for i in s["itens"]:
            for nome in TIPOS[s["tipo"]].itens:
                self._estilo(i[nome], q["k"] if s["tipo"] == "demo_pedidos" else cartao)

    def _estilo(self, campo: dict, fundo: str) -> None:
        x = campo["estilo"]
        css = [f"color:{conta.legivel(x['cor'], fundo)}"] if "cor" in x else []
        if "tamanho" in x:
            t = x["tamanho"]
            css.append(f"font-size:{t}px" if t <= 32 else f"font-size:clamp(28px,{t / 9:.2f}vw + 12px,{t}px)")      # letra grande encolhe no celular
        if "peso" in x:
            css.append(f"font-weight:{x['peso']}")
        if "alinhar" in x:
            css.append(f"text-align:{_ALINHAR[x['alinhar']]};justify-self:stretch;max-width:none")
        if css:
            self.regras.append(f'.sec [data-id={campo["id"]}]{{{";".join(css)}}}')

    # ---- pecas
    def t(self, tag: str, campo: dict, classe: str = "", anima: int | None = None) -> str:
        if not campo["texto"].strip():
            return ""
        extra = (f' class="{classe}"' if classe else "") + (f' data-a style="--n:{anima}"' if anima is not None else "")
        return f'<{tag} data-id="{campo["id"]}"{extra}>{e(campo["texto"])}</{tag}>'

    def href(self, lig: dict) -> str | None:
        tipo, valor, c = lig["tipo"], lig["valor"], self.contato
        if tipo == "whatsapp":
            if c["whatsapp"]:
                return f"https://wa.me/{_com_55(c['whatsapp'])}?text={quote('Olá! Vi o site e quero saber mais.')}"
            return f"tel:+{_com_55(c['telefone'])}" if c["telefone"] else None
        if tipo == "telefone":
            numero = valor or c["telefone"] or c["whatsapp"]
            return f"tel:+{_com_55(numero)}" if numero else None
        if tipo == "email":
            return f"mailto:{valor}"
        if tipo == "secao":
            return f"#{valor}" if any(s["id"] == valor for s in self.secoes) else None
        return valor

    def botao(self, campo: dict, vazado: bool = False) -> str:
        destino = self.href(campo["ligacao"])
        if not campo["texto"].strip() or destino is None:
            return ""
        icone = _ZAP if destino.startswith("https://wa.me/") else ""
        fora = ' target="_blank" rel="noopener"' if destino.startswith("https:") else ""
        return f'<a class="botao{" vazado" if vazado else ""}" data-id="{campo["id"]}" href="{e(destino)}"{fora}>{icone}{e(campo["texto"])}</a>'

    def img(self, sha: str, alt: str, capa: bool = False) -> str:
        return f'<img src="{e(self.imagem(sha))}" alt="{e(alt)}"{"" if capa else " loading=lazy"} decoding="async">'

    def mosaico(self, extra: int = 0, colunas: int = 4, linhas: int = 4) -> str:
        return desenho.mosaico(self.tema["desenho"] + extra, self.doc["visual"], self.cores, colunas, linhas)

    def foto(self, s: dict, alt: str, colunas: int = 4, linhas: int = 4, extra: int = 0) -> str:
        dentro = self.img(s["imagem"], alt, s["tipo"] == "capa") if s["imagem"] else self.mosaico(extra, colunas, linhas)
        return f'<div class="quadro" data-a>{dentro}</div>'

    def abre(self, s: dict) -> str:
        dentro = self.t("h2", s["campos"]["titulo"]) + self.t("p", s["campos"]["texto"])
        return f'<div class="abre" data-a>{dentro}</div>' if dentro else ""

    # ---- secoes
    def topo(self, s):
        links = "".join(f'<a href="#{x["id"]}">{TIPOS[x["tipo"]].menu}</a>' for x in self._menu())
        logo = self.img(s["imagem"], "", True) if s["imagem"] else ""
        nome = s["campos"]["nome"]
        marca = f'<b data-id="{nome["id"]}">{e(nome["texto"])}</b>' if nome["texto"].strip() else ""
        return f'<a class="marca" href="#inicio">{logo}{marca}</a><nav aria-label="Seções">{links}</nav>{self.botao(s["campos"]["botao"])}'

    def _menu(self) -> list:
        vistos, lista = set(), []
        for s in self.secoes:
            if TIPOS[s["tipo"]].menu and s["tipo"] not in vistos:
                vistos.add(s["tipo"])
                lista.append(s)
        return lista[:5]

    def capa(self, s):
        c, v = s["campos"], s["variante"]
        acoes = self.botao(c["botao"]) + self.botao(c["botao2"], True)
        fala = (f'<div class="fala">{self.t("p", c["rotulo"], "rotulo", 0)}{self.t("h1", c["titulo"], "", 1)}{self.t("p", c["texto"], "texto", 2)}'
                + (f'<div class="acoes" data-a style="--n:3">{acoes}</div>' if acoes else "") + "</div>")
        if v == "cheia":
            return fala
        if v == "letras":
            return fala + self.foto(s, self.nome, 8, 3)
        if v == "bloco":
            return f'<div class="caixa">{fala}{self.foto(s, self.nome, 4, 5)}</div>'
        return fala + self.foto(s, self.nome, 4, 5)

    def servicos(self, s):
        itens = []
        for n, i in enumerate(itens_visiveis(s)):
            real = " real" if i["imagem"] else ""
            dentro = self.img(i["imagem"], i["nome"]["texto"]) if real else desenho.peca(self.tema["desenho"] + n, self.doc["visual"], self.cores)
            foto = f'<div class="quadro foto{real}">{dentro}</div>' if real or s["variante"] != "lista" else ""
            itens.append(f'<li data-id="{i["id"]}" data-a style="--n:{n % 4}">{foto}{self.t("h3", i["nome"])}{self.t("p", i["texto"])}</li>')
        return f'{self.abre(s)}<ul>{"".join(itens)}</ul>'

    def diferenciais(self, s):
        return f'{self.abre(s)}<ul>' + "".join(f'<li data-id="{i["id"]}" data-a style="--n:{n % 4}">{self.t("h3", i["nome"])}{self.t("p", i["texto"])}</li>' for n, i in enumerate(itens_visiveis(s))) + "</ul>"

    def sobre(self, s):
        return self.abre(s) if s["variante"] == "centro" else self.abre(s) + self.foto(s, s["campos"]["titulo"]["texto"], 4, 3, 11)

    def livre(self, s):
        c = s["campos"]
        fala = f'<div class="abre" data-a>{self.t("h2", c["titulo"])}{self.t("p", c["texto"])}{self.botao(c["botao"])}</div>'
        return fala + (self.foto(s, c["titulo"]["texto"], 4, 3, 23) if s["variante"] == "imagem" else "")

    def galeria(self, s):
        return f'{self.abre(s)}<ul>' + "".join(f'<li data-id="{i["id"]}" data-a style="--n:{n % 4}"><div class="quadro">{self.img(i["imagem"], i["nome"]["texto"])}</div>{self.t("p", i["nome"])}</li>' for n, i in enumerate(itens_visiveis(s))) + "</ul>"

    def depoimentos(self, s):
        itens = itens_visiveis(s)[:1] if s["variante"] == "destaque" else itens_visiveis(s)
        return f'{self.abre(s)}<ul>' + "".join(f'<li data-id="{i["id"]}" data-a>{self.t("blockquote", i["texto"], "fala")}<div class="quem">{self.t("strong", i["nome"])} · {self.t("span", i["origem"])}</div></li>' for i in itens) + "</ul>"

    def numeros(self, s):
        return f'{self.abre(s)}<ul>' + "".join(f'<li data-id="{i["id"]}" data-a>{self.t("b", i["nome"])}{self.t("p", i["texto"])}{self.t("small", i["origem"])}</li>' for i in itens_visiveis(s)) + "</ul>"

    def perguntas(self, s):
        itens = []
        for i in itens_visiveis(s):
            if s["variante"] == "sanfona":
                itens.append(f'<li data-id="{i["id"]}"><details>{self.t("summary", i["nome"])}{self.t("p", i["texto"], "resposta")}</details></li>')
            else:
                itens.append(f'<li data-id="{i["id"]}">{self.t("h3", i["nome"])}{self.t("p", i["texto"], "resposta")}</li>')
        return f'{self.abre(s)}<ul>{"".join(itens)}</ul>'

    def chamada(self, s):
        c = s["campos"]
        return f'<div class="fala" data-a>{self.t("h2", c["titulo"])}{self.t("p", c["texto"])}{self.botao(c["botao"])}</div>'

    def _horas(self) -> str:
        return '<dl class="horas">' + "".join(f'<div><dt>{e(h["dias"])}</dt><dd>{e(h["horas"])}</dd></div>' for h in self.contato["horarios"]) + "</dl>" if self.contato["horarios"] else ""

    def local(self, s):
        c = self.contato
        rua = ", ".join(x for x in (c["endereco"], c["cidade"]) if x)
        mapa = ""
        if c["endereco"]:
            mapa = f'<a class="botao vazado" target="_blank" rel="noopener" href="https://www.google.com/maps/search/?api=1&amp;query={quote(rua)}">Ver no mapa</a>'
        return f'{self.abre(s)}<div class="partes" data-a><div><p class="rua">{e(rua)}</p><div class="acoes">{mapa}{self.botao(s["campos"]["botao"])}</div></div>{self._horas()}</div>'

    def contatos(self) -> str:
        c, linhas = self.contato, []
        if c["whatsapp"]:
            linhas.append((self.href({"tipo": "whatsapp", "valor": ""}), "WhatsApp", telefone(c["whatsapp"])))
        if c["telefone"] and c["telefone"] != c["whatsapp"]:
            linhas.append((f"tel:+{_com_55(c['telefone'])}", "Telefone", telefone(c["telefone"])))
        if c["instagram"]:
            linhas.append((f"https://www.instagram.com/{c['instagram']}/", "Instagram", "@" + c["instagram"]))
        return '<div class="contatos">' + "".join(f'<a href="{e(u)}"><span>{n}</span>{e(v)}</a>' for u, n, v in linhas) + "</div>"

    def contato_(self, s):
        return f'{self.abre(s)}<div data-a>{self.botao(s["campos"]["botao"])}{self.contatos()}</div>'

    def rodape(self, s):
        c, assina = self.contato, ""
        if self.doc["extras"]["assinatura"] and self.assinatura:
            assina = f"<p>Site por {e(self.assinatura)}</p>"
        nome = f"<b>{e(self.nome)}</b>" if s["variante"] == "completo" else f"{e(self.nome)}. "
        rua = e(", ".join(x for x in (c["endereco"], c["cidade"]) if x)) if s["variante"] == "completo" else ""
        return f'<div><p>{nome}{rua}</p>{self.t("p", s["campos"]["texto"])}</div>{assina}'

    def demo_agenda(self, s):
        dias = "".join(f'<button type="button" data-demo="dia" aria-pressed="false">{d}</button>' for d in DIAS)
        horas = "".join(f'<button type="button" data-demo="hora" aria-pressed="false">{h}</button>' for h in HORAS)
        return f'{self.abre(s)}<div class="demo"><p class="aviso-demo">{TIPOS[s["tipo"]].demonstracao}</p><div class="opcoes" role="group" aria-label="Dia">{dias}</div><div class="opcoes" role="group" aria-label="Hora">{horas}</div><p role="status">Escolha o dia e a hora.</p></div>'

    def demo_pedidos(self, s):
        itens = "".join(f'<li data-id="{i["id"]}"><div>{self.t("strong", i["nome"])}{self.t("p", i["texto"])}</div><button type="button" data-demo="menos" aria-label="Tirar {e(i["nome"]["texto"])}">−</button><output>0</output><button type="button" data-demo="mais" aria-label="Pôr {e(i["nome"]["texto"])}">+</button></li>' for i in itens_visiveis(s))
        return f'{self.abre(s)}<div class="demo"><p class="aviso-demo">{TIPOS[s["tipo"]].demonstracao}</p><ul>{itens}</ul><p role="status">Toque em + para montar o pedido.</p></div>'

    def montar(self, s: dict, n: int) -> str:
        self._pintar(s)
        tipo, v = s["tipo"], s["variante"]
        dentro = getattr(self, "contato_" if tipo == "contato" else tipo)(s)
        classes = ["sec", tipo, f"v-{v}"]
        igual = s["fundo"]["tipo"] == "cor" and self._fundo(s) == self.antes      # mesma cor em seguida: um respiro so
        self.antes = self._fundo(s) if s["fundo"]["tipo"] == "cor" and tipo not in ("topo", "capa") else ""
        if igual and tipo not in ("topo", "capa", "rodape"):
            classes.append("segue")
        if (tipo, v) in (("sobre", "lado"), ("livre", "imagem"), ("demo_agenda", "lado"), ("demo_pedidos", "lado")):
            classes += ["lado", "troca"] if n % 2 else ["lado"]
        pano = ""
        if s["fundo"]["tipo"] == "imagem" or (tipo == "capa" and v == "cheia"):
            sha = s["fundo"]["valor"] if s["fundo"]["tipo"] == "imagem" else s["imagem"]
            pano = f'<div class="pano">{self.img(sha, "", True) if sha else self.mosaico(0, 8, 4)}</div>'
            classes.append("imagem")
        tag = {"topo": "header", "rodape": "footer"}.get(tipo, "section")
        return f'<{tag} id="{s["id"]}" data-id="{s["id"]}" class="{" ".join(classes)}">{pano}<div class="miolo">{dentro}</div></{tag}>'


def _raiz(tema: dict, q: dict) -> str:
    r, titulo = tema["raio"], tema["fonte_titulo"]
    condensada = titulo == "oswald"
    pares = {**q, "ft": f"'{FONTES[titulo]}'", "fx": f"'{FONTES[tema['fonte_texto']]}'", "raio": f"{r}px", "rq": f"{round(r * 1.5)}px", "rb": "999px" if r >= 16 else f"{r}px", "esp": _ESPACO[tema["espaco"]],
             "pt": {"fraunces": 600, "oswald": 600}.get(titulo, 800), "lt": "0" if condensada else "-.02em", "tt": "uppercase" if condensada else "none", "d": tema["cores"]["destaque"], "p": tema["cores"]["principal"], "f": tema["cores"]["fundo"]}
    return ":root{" + "".join(f"--{k}:{v};" for k, v in pares.items()) + "}"


def renderizar(doc: dict, amostra: bool = True, fim: str = "", *, assinatura: str = "", imagem=lambda sha: f"img/{sha}.webp", fonte=lambda nome: f"fontes/{nome}.woff2",
               script: str = '<script src="animar.js" defer></script>', cabeca: str = "") -> str:
    """`fim`, `script` e `cabeca` so recebem texto nosso, nunca de fora."""
    site = _Site(doc, imagem, fonte)
    site.assinatura = assinatura
    corpo = "".join(site.montar(s, n) for n, s in enumerate(site.secoes))
    tema, seo = doc["tema"], doc["seo"]
    capa = next((s["campos"]["titulo"]["texto"] for s in site.secoes if s["tipo"] == "capa"), "")
    titulo = seo["titulo"] or (f"{site.nome} | {doc['contato']['cidade']}" if site.nome and doc["contato"]["cidade"] else site.nome or capa or "Site")
    fontes = "".join(f"@font-face{{font-family:'{FONTES[n]}';src:url({fonte(n)}) format('woff2');font-weight:200 900;font-display:swap}}" for n in sorted({tema["fonte_titulo"], tema["fonte_texto"]}))
    zap = site.href({"tipo": "whatsapp", "valor": ""}) or ""
    flutuante = f'<a class="zap" href="{e(zap)}" target="_blank" rel="noopener" aria-label="Chamar no WhatsApp">{_ZAP}</a>' if zap.startswith("https:") else ""
    faixa = '<div class="faixa">Amostra de site · conteúdo ilustrativo</div>' if amostra else ""
    robos = '<meta name="robots" content="noindex">' if amostra else ""
    descricao = f'<meta name="description" content="{e(seo["descricao"])}">' if seo["descricao"] else ""
    return (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{robos}<title>{e(titulo)}</title>{descricao}'
            f'<meta name="theme-color" content="{tema["cores"]["principal"]}"><style id="fontes">{fontes}</style><style id="estilo">{_css()}html{{background:{site._fundo(site.secoes[-1]) if site.secoes else tema["cores"]["fundo"]}}}{_raiz(tema, site._quadro(tema["cores"]["fundo"]))}{"".join(site.regras)}</style>{cabeca}</head>'
            f'<body id="inicio" class="x-{doc["visual"]}" data-movimento="{tema["movimento"]}">{faixa}{corpo}{flutuante}{script}{fim}</body></html>')
