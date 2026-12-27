"""Situacao do site (B4), nota explicada e dica de venda. 'Nao deu para conferir' nunca vira 'fora do ar'."""
import json
import queue
import re
import ssl
import threading
import time
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlsplit

from radar2 import rede
from radar2.config import recurso
from radar2.dados import db
from radar2.empresas import busca_segura
from radar2.empresas.pontuacao import pontuar
from radar2.erros import ErroApp

SITUACOES = {"sem_site": "Sem site", "so_rede_social": "Só rede social", "so_plataforma": "Só plataforma", "fora_do_ar": "Fora do ar",
             "com_problemas": "Com problemas", "bom": "Bom", "desconhecida": "Não deu para conferir"}
_DICAS = {
    "sem_site": "Quem procura no Google não acha uma página deles. Mostre a amostra já com o nome da empresa.",
    "so_rede_social": "Eles já cuidam da rede social. Mostre como o site junta endereço, horário e WhatsApp num lugar só.",
    "so_plataforma": "Hoje a página é de outra empresa. Fale de ter um endereço próprio, sem deixar a plataforma.",
    "fora_do_ar": "O endereço do Google leva a uma página que não abre. Avise com educação e mostre a amostra.",
    "com_problemas": "O site existe, mas tem falhas que o cliente deles percebe. Mostre uma falha só e a amostra ao lado.",
    "bom": "O site está bom. Só vale falar se você tiver uma ideia clara do que melhorar.",
    "desconhecida": "Abra o site no navegador e veja com seus olhos antes de falar dele.",
}
_ITENS = ("abre", "ssl", "celular", "contato", "meta")
_FONE = re.compile(r"\(?\b\d{2}\)?[ .-]?9?\d{4}[ .-]?\d{4}\b")
_LISTAS = json.loads(recurso("empresas", "enderecos_de_site.json").read_text(encoding="utf-8"))


def _pertence(host: str, lista: list[str]) -> bool:
    return any(host == d or host.endswith("." + d) for d in lista)


def classificar(site: str | None, rede_social: str | None = None) -> str | None:
    """Situacao que o endereco ja diz sozinho. None: precisa visitar."""
    if not site:
        return "so_rede_social" if rede_social else "sem_site"
    host = (urlsplit(site).hostname or "").lower()
    if _pertence(host, _LISTAS["rede_social"]):
        return "so_rede_social"
    return "so_plataforma" if _pertence(host, _LISTAS["plataforma"]) else None


class _Leitor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titulo, self.descricao, self.celular, self.contato, self.scripts = "", "", False, False, 0
        self.texto, self._dentro = [], []

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag in ("title", "script", "style", "noscript"):
            self._dentro.append(tag)
            self.scripts += tag == "script"
        elif tag == "meta":
            nome = a.get("name", "").lower()
            if nome == "viewport":
                self.celular = "width=device-width" in a.get("content", "").lower().replace(" ", "")
            elif nome == "description":
                self.descricao = a.get("content", "").strip()
        elif tag == "form":
            self.contato = True
        elif tag == "a":
            alvo = a.get("href", "").strip().lower()
            self.contato |= alvo.startswith(("tel:", "mailto:", "whatsapp:")) or any(x in alvo for x in ("//wa.me/", "whatsapp.com/", "//wa.link/"))

    def handle_endtag(self, tag):
        if tag in self._dentro:
            while self._dentro.pop() != tag:
                pass

    def handle_data(self, dado):
        if self._dentro:
            if self._dentro[-1] == "title":
                self.titulo += dado
        else:
            self.texto.append(dado)


def _resposta(situacao, motivo="", codigo=None, **itens):
    itens = {i: itens.get(i, "nao_deu") for i in _ITENS}
    problemas = [i for i in ("ssl", "celular", "contato") if itens[i] == "nao"] if situacao == "com_problemas" else []
    return {**itens, "codigo_http": codigo, "motivo": motivo, "situacao": situacao, "problemas": problemas}


def _ler_pagina(r):
    if "html" not in r["tipo"].lower():
        return _resposta("desconhecida", "o endereço não é uma página", r["status"])
    charset = re.search(r"charset=([\w-]+)", r["tipo"])
    try:
        texto = r["corpo"].decode(charset[1] if charset else "utf-8", "replace")
    except LookupError:
        texto = r["corpo"].decode("utf-8", "replace")
    p = _Leitor()
    p.feed(texto)
    p.close()
    visivel = unescape(" ".join(" ".join(p.texto).split()))
    so_javascript = len(visivel) < 200 and p.scripts > 0
    falta = "nao_deu" if so_javascript else "nao"
    itens = {"abre": "sim", "ssl": "sim" if r["url"].lower().startswith("https:") else "nao", "celular": "sim" if p.celular else falta,
             "contato": "sim" if p.contato or _FONE.search(visivel) else falta, "meta": "sim" if p.titulo.strip() and p.descricao else falta}
    if any(itens[i] == "nao" for i in ("ssl", "celular", "contato")):
        return _resposta("com_problemas", "", r["status"], **itens)
    if any(itens[i] == "nao_deu" for i in ("celular", "contato")):
        return _resposta("desconhecida", "a página só monta com JavaScript", r["status"], **itens)
    return _resposta("bom", "", r["status"], **itens)


def analisar(site, rede_social=None, *, baixar=busca_segura.baixar, dormir=time.sleep) -> dict:
    if direta := classificar(site, rede_social):
        return _resposta(direta)
    motivo, codigo = "", None
    for tentativa in (1, 2):
        if tentativa == 2:
            dormir(30)
        try:
            r = baixar(site)
        except ssl.SSLCertVerificationError:
            return _resposta("com_problemas", "o certificado de segurança não vale", ssl="nao")
        except busca_segura.SemEndereco:
            motivo = "o endereço não existe"
        except ConnectionRefusedError:
            motivo = "o servidor recusou a conexão"
        except busca_segura.Bloqueado:
            return _resposta("desconhecida", "endereço que o app não visita")
        except (OSError, ValueError, busca_segura.http.client.HTTPException):
            return _resposta("desconhecida", "o site não respondeu a tempo")
        else:
            codigo = r["status"]
            if 200 <= codigo < 300:
                return _ler_pagina(r)
            if codigo in (401, 403, 429):
                return _resposta("desconhecida", "o site recusou a visita", codigo)
            if codigo < 500:
                return _resposta("desconhecida", "a página não foi encontrada", codigo)
            motivo = "o servidor deu erro"
    return _resposta("fora_do_ar", motivo, codigo, abre="nao")


def recalcular(con, empresa_id: int) -> None:
    e = con.execute("SELECT * FROM empresas WHERE id=?", (empresa_id,)).fetchone()
    con.execute("UPDATE empresas SET pontuacao=? WHERE id=?", (_pontos(con, e)["total"], empresa_id))


def _pontos(con, e) -> dict:
    a = con.execute("SELECT ssl, celular, contato FROM analises_site WHERE empresa_id=?", (e["id"],)).fetchone()
    problemas = frozenset(k for k in ("ssl", "celular", "contato") if a and a[k] == "nao")
    return pontuar(e["situacao_site"], e["tipo_telefone"], e["avaliacoes"], e["nota"], problemas)


def gravar(con, empresa_id: int, r: dict, agora: str) -> None:
    with db.escrita(con):
        con.execute("INSERT INTO analises_site VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(empresa_id) DO UPDATE SET abre=excluded.abre, ssl=excluded.ssl, celular=excluded.celular, "
                    "contato=excluded.contato, meta=excluded.meta, codigo_http=excluded.codigo_http, motivo=excluded.motivo, analisado_em=excluded.analisado_em",
                    (empresa_id, *(r[i] for i in _ITENS), r["codigo_http"], r["motivo"], agora))
        con.execute("UPDATE empresas SET situacao_site=?, atualizado_em=? WHERE id=?", (r["situacao"], agora, empresa_id))
        recalcular(con, empresa_id)


def explicar(con, empresa_id: int) -> list[dict]:
    e = con.execute("SELECT * FROM empresas WHERE id=?", (empresa_id,)).fetchone()
    p = _pontos(con, e)["partes"]
    contato = {"celular": "Tem celular", "fixo": "Só telefone fixo", "nenhum": "Sem telefone"}[e["tipo_telefone"]]
    avaliacoes = {0: "Sem avaliações no Google", 1: "1 avaliação no Google"}.get(e["avaliacoes"], f"{e['avaliacoes']} avaliações no Google")
    nota = "Sem nota no Google" if e["nota"] is None else f"Nota {e['nota']:.1f} no Google".replace(".", ",")
    return [{"icone": "janela", "texto": SITUACOES[e["situacao_site"]], "pontos": p["site"]}, {"icone": "conversa", "texto": contato, "pontos": p["contato"]},
            {"icone": "pessoas", "texto": avaliacoes, "pontos": p["movimento"]}, {"icone": "certo", "texto": nota, "pontos": p["reputacao"]}]


def dica(situacao: str) -> str:
    return _DICAS[situacao]


def continuavel(con) -> list[int]:
    """Os sites que faltaram na ultima conferencia, se ela parou ou a internet caiu."""
    t = con.execute("SELECT estado, progresso FROM trabalhos WHERE tipo='analise' ORDER BY id DESC LIMIT 1").fetchone()
    ids = json.loads(t["progresso"]).get("ids", []) if t and t["estado"] in ("parado", "falhou") else []
    return [r[0] for r in con.execute(f"SELECT id FROM empresas e WHERE id IN ({','.join('?' * len(ids))}) AND excluido_em IS NULL AND site IS NOT NULL AND NOT EXISTS (SELECT 1 FROM analises_site a WHERE a.empresa_id=e.id) ORDER BY id", ids)]  # noqa: S608


def varias(controle, con, ids: list[int], *, olhar=analisar, internet=rede.tem_internet, agora=db.agora, juntos=4) -> int:
    """Visita os sites, ate 4 ao mesmo tempo, e grava um por um. So a rede roda nas outras threads."""
    controle.passo({"feitos": 0, "total": len(ids), "ids": ids})
    if not internet():
        raise ErroApp("sem_internet", "Sem internet para conferir os sites. As empresas já estão guardadas.")
    marcas = ",".join("?" * len(ids))
    fila, prontos, parar = queue.SimpleQueue(), queue.SimpleQueue(), threading.Event()
    linhas = con.execute(f"SELECT id, site, rede_social FROM empresas WHERE excluido_em IS NULL AND id IN ({marcas})", ids).fetchall()  # noqa: S608
    for linha in linhas:
        fila.put(tuple(linha))

    def visitar():
        while not parar.is_set():
            try:
                ident, site, social = fila.get_nowait()
            except queue.Empty:
                return
            try:
                prontos.put((ident, olhar(site, social, dormir=parar.wait)))
            except Exception as erro:
                prontos.put((ident, erro))
    for _ in range(min(juntos, len(linhas))):
        threading.Thread(target=visitar, daemon=True).start()
    try:
        for feitos in range(1, len(linhas) + 1):
            ident, r = prontos.get()
            if isinstance(r, Exception):
                raise r
            if r["situacao"] == "fora_do_ar" and not internet():
                raise ErroApp("sem_internet", "A internet caiu no meio. O que já foi conferido está guardado.")
            gravar(con, ident, r, agora())
            controle.passo({"feitos": feitos, "total": len(linhas), "ids": ids})
    finally:
        parar.set()
    return len(linhas)
