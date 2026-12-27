"""Leva os compromissos ao Google Agenda (V6). O app so envia: o que mudar la nao volta. Falhou: 1, 5 e 30 min, depois a cada abertura."""
import json
import time

from radar2 import rede, segredos
from radar2.agenda import google
from radar2.dados import ajustes, db
from radar2.erros import ErroApp

ESPERAS = (60, 300, 1800)


def conta() -> dict:
    """`id` e `segredo` do arquivo; `renova` e `agenda` depois do login."""
    guardado = segredos.ler().get("google")
    try:
        d = json.loads(guardado) if guardado else {}
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def guardar_conta(d: dict) -> None:
    segredos.gravar({"google": json.dumps(d)}, None)


def conectar(con, login, agora: str, *, pedir=rede.pedir) -> None:
    """Espera o login, cria a agenda propria e poe tudo na fila de novo: a agenda e nova."""
    renova, c = login.esperar(), conta()
    cliente = {k: c[k] for k in ("id", "segredo")}
    if c.get("agenda") and c.get("renova"):          # "Entrar de novo": a mesma agenda, se ela ainda responde
        token = google.acesso(cliente, renova, pedir=pedir)
        if google.agenda_existe(token, c["agenda"], pedir=pedir):
            guardar_conta({**cliente, "renova": renova, "agenda": c["agenda"]})
            ajustes.gravar(con, "agenda_google", True, agora)
            return
    agenda = google.criar_agenda(google.acesso(cliente, renova, pedir=pedir), pedir=pedir)
    guardar_conta({**cliente, "renova": renova, "agenda": agenda})
    with db.escrita(con):
        con.execute("UPDATE compromissos SET google_situacao='nao', google_id=NULL")
        ajustes.escrever(con, "agenda_google", True, agora)


def sair(con, agora: str, *, pedir=rede.pedir) -> None:
    c = conta()
    ajustes.gravar(con, "agenda_google", False, agora)
    if c.get("renova"):
        google.revogar(c["renova"], pedir=pedir)
        guardar_conta({k: v for k, v in c.items() if k != "renova"})


def fila(con, agora: str) -> tuple[list, list]:
    """(por enviar, por apagar). O concluido antes da hora sai do Google; o que ja passou fica la."""
    enviar = con.execute("SELECT * FROM compromissos WHERE situacao='aberto' AND inicio>? AND google_situacao IN ('nao','pendente') ORDER BY inicio LIMIT 200", (agora,)).fetchall()
    apagar = con.execute("SELECT * FROM compromissos WHERE situacao<>'aberto' AND google_id IS NOT NULL AND google_situacao<>'nao' AND google_situacao<>'falhou' AND (situacao='cancelado' OR inicio>?) LIMIT 200", (agora,)).fetchall()
    return enviar, apagar


def passar(con, agora: str, *, pedir=rede.pedir) -> int:
    enviar, apagar = fila(con, agora)
    if not enviar and not apagar:
        return 0
    c = conta()
    token = google.acesso({k: c[k] for k in ("id", "segredo")}, c["renova"], pedir=pedir)
    feitos = 0
    for x in apagar:
        feitos += _um(con, x["id"], lambda x=x: google.apagar(token, c["agenda"], x["google_id"], pedir=pedir), "UPDATE compromissos SET google_situacao='nao', google_id=NULL WHERE id=? AND situacao<>'aberto'", (x["id"],))
    for x in enviar:
        ident = f"radar{x['id']:08d}"        # sempre o mesmo: repetir nao cria dois (AGE2)
        with db.escrita(con):
            con.execute("UPDATE compromissos SET google_id=?, google_situacao='pendente' WHERE id=?", (ident, x["id"]))
        evento = {"id": ident, "titulo": x["titulo"], "detalhe": x["detalhe"], "inicio": x["inicio"], "fim": x["fim"]}
        feitos += _um(con, x["id"], lambda evento=evento: google.enviar(token, c["agenda"], evento, pedir=pedir), "UPDATE compromissos SET google_situacao='ok' WHERE id=? AND inicio=?", (x["id"], x["inicio"]))
    return feitos


def _um(con, ident: int, acao, certo: str, valores: tuple) -> int:
    """O Google recusou este: marca e segue com os outros. Rede ou login: para tudo e tenta depois."""
    try:
        acao()
    except ErroApp as erro:
        if erro.codigo != "pedido_recusado":
            raise
        certo, valores = "UPDATE compromissos SET google_situacao='falhou' WHERE id=?", (ident,)
    with db.escrita(con):
        con.execute(certo, valores)
    return "falhou" not in certo


class Sincronia:
    """Item do relogio. `erro` e o que a tela mostra."""
    def __init__(self, pedir=rede.pedir, relogio=time.monotonic):
        self.pedir, self.relogio, self.abriu = pedir, relogio, False
        self.zerar()

    def zerar(self) -> None:
        self.falhas, self.depois, self.erro = 0, 0.0, ("", "")

    def __call__(self, con, agora: str) -> None:
        if not self.abriu:
            self.abriu = True
            with db.escrita(con):
                con.execute("UPDATE compromissos SET google_situacao='pendente' WHERE google_situacao='falhou'")
        if not ajustes.ler(con, "agenda_google") or self.falhas > len(ESPERAS) or self.relogio() < self.depois or not any(fila(con, agora)) or not conta().get("renova"):
            return
        try:
            passar(con, agora, pedir=self.pedir)
        except ErroApp as erro:
            self.falhas = len(ESPERAS) + 1 if erro.codigo == "login_vencido" else self.falhas + 1
            self.depois = self.relogio() + ESPERAS[min(self.falhas, len(ESPERAS)) - 1]
            self.erro = (erro.codigo, erro.mensagem)
        else:
            self.zerar()
