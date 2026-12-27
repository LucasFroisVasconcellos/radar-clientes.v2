"""Compromissos e retornos: criar, adiar, concluir e listar por dia. O envio ao Google fica em `sincronia`."""
from datetime import date, timedelta
from urllib.parse import urlencode

from radar2.dados import datas, db
from radar2.erros import ErroApp

TIPOS = {"reuniao": "Reunião", "ligacao": "Ligação", "retorno": "Retorno", "outro": "Outro"}
_COLUNAS = "SELECT c.*, coalesce(e.nome,'') empresa FROM compromissos c LEFT JOIN empresas e ON e.id=c.empresa_id "


def criar(con, tipo: str, titulo: str, inicio: str, agora: str, *, empresa_id: int | None = None, detalhe: str = "") -> int:
    titulo, detalhe = " ".join(titulo.split())[:160], " ".join(detalhe.split())[:300]
    if tipo not in TIPOS or not titulo:
        raise ErroApp("falta_dado", "Escreva o que é o compromisso.")
    _futuro(inicio, agora)
    if empresa_id is not None:
        e = con.execute("SELECT etapa FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone()
        if e is None:
            raise ErroApp("nao_achei", "Essa empresa não existe mais.")
        if e["etapa"] == "nao_contatar":
            raise ErroApp("nao_contatar", "Essa empresa pediu para não ser contatada.")
    with db.escrita(con):
        return con.execute("INSERT INTO compromissos(empresa_id,tipo,titulo,detalhe,inicio,criado_em) VALUES(?,?,?,?,?,?)", (empresa_id, tipo, titulo, detalhe, inicio, agora)).lastrowid


def _futuro(inicio: str, agora: str) -> None:
    if not datas.valida(inicio) or inicio <= agora:
        raise ErroApp("falta_dado", "Escolha um dia e uma hora que ainda não passaram.")


def ler(con, ident: int) -> dict:
    r = con.execute(_COLUNAS + "WHERE c.id=?", (ident,)).fetchone()
    if r is None:
        raise ErroApp("nao_achei", "Esse compromisso não existe mais.")
    return dict(r)


def _so_aberto(con, ident: int) -> dict:
    c = ler(con, ident)
    if c["situacao"] != "aberto":
        raise ErroApp("ja_mudou", "Esse compromisso já foi concluído ou cancelado.")
    return c


def adiar(con, ident: int, inicio: str, agora: str) -> str:
    """Devolve a hora antiga, para desfazer. O que ja foi ao Google volta para a fila."""
    c = _so_aberto(con, ident)
    _futuro(inicio, agora)
    mover(con, ident, inicio)
    return c["inicio"]


def mover(con, ident: int, inicio: str) -> None:
    with db.escrita(con):
        con.execute("UPDATE compromissos SET inicio=?, fim=NULL, google_situacao=CASE google_situacao WHEN 'nao' THEN 'nao' ELSE 'pendente' END WHERE id=?", (inicio, ident))


def concluir(con, ident: int, situacao: str) -> None:
    if situacao not in ("feito", "cancelado"):
        raise ErroApp("falta_dado", "Escolha feito ou cancelar.")
    _so_aberto(con, ident)
    with db.escrita(con):
        con.execute("UPDATE compromissos SET situacao=? WHERE id=?", (situacao, ident))


def reabrir(con, ident: int) -> None:
    with db.escrita(con):
        con.execute("UPDATE compromissos SET situacao='aberto' WHERE id=?", (ident,))


def no_periodo(con, primeiro: date, dias: int) -> list[dict]:
    """Do dia inteiro de Brasilia, inclusive perto da meia-noite (AGE4). Cancelado nao aparece."""
    de, ate = datas.no_dia(primeiro), datas.no_dia(primeiro + timedelta(days=dias))
    return [dict(r) for r in con.execute(_COLUNAS + "WHERE c.situacao<>'cancelado' AND c.inicio>=? AND c.inicio<? ORDER BY c.inicio, c.id", (de, ate))]


def por_dia(con, primeiro: date, dias: int, hoje: date) -> list[tuple[date, list[dict]]]:
    """So os dias com algo. O aberto de um dia que ja passou fica de fora: ele esta em Atrasados."""
    grupos = {}
    for c in no_periodo(con, primeiro, dias):
        quando = datas.dia(c["inicio"])
        if c["situacao"] != "aberto" or quando >= hoje:
            grupos.setdefault(quando, []).append(c)
    return list(grupos.items())


def atrasados(con, agora: str) -> list[dict]:
    return [dict(r) for r in con.execute(_COLUNAS + "WHERE c.situacao='aberto' AND c.inicio<? ORDER BY c.inicio, c.id", (datas.no_dia(datas.dia(agora)),))]


def retornos(con) -> list[dict]:
    return [dict(r) for r in con.execute(_COLUNAS + "WHERE c.situacao='aberto' AND c.tipo='retorno' ORDER BY c.inicio, c.id")]


def da_empresa(con, empresa_id: int) -> list[dict]:
    return [dict(r) for r in con.execute(_COLUNAS + "WHERE c.situacao='aberto' AND c.empresa_id=? ORDER BY c.inicio, c.id", (empresa_id,))]


def link_google(c: dict) -> str:
    """Google Agenda ja preenchido, para quem nao fez login. So titulo, hora e o que fazer."""
    inicio = datas.ler(c["inicio"])
    fim = datas.ler(c["fim"]) if c["fim"] else inicio + timedelta(minutes=30)
    junto = "/".join(m.strftime("%Y%m%dT%H%M%SZ") for m in (inicio, fim))
    return "https://calendar.google.com/calendar/render?" + urlencode({"action": "TEMPLATE", "text": c["titulo"], "dates": junto, "details": c["detalhe"]})
