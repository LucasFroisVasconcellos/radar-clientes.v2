"""Dominio e hospedagem do site vendido: lembrete 30 e 7 dias antes, na agenda (E10)."""
import re
from datetime import date, timedelta

from radar2.dados import datas, db
from radar2.dados.textos import limpar
from radar2.erros import ErroApp

ANTES, HORA = (30, 7), 9
_DOMINIO = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}")


def _data(valor) -> str | None:
    if valor is None or datas.do_dia(valor):
        return valor
    raise ErroApp("falta_dado", "Confira o dia da renovação. Exemplo: 28/12/2027.")


def ler(con, site_id: int) -> dict | None:
    r = con.execute("SELECT * FROM sites_entregues WHERE site_id=?", (site_id,)).fetchone()
    return dict(r) if r else None


def gravar(con, site_id: int, agora: str, *, dominio: str, hospedagem: str, renova_dominio: str | None, renova_hospedagem: str | None) -> None:
    dominio = str(dominio).strip().lower()
    if dominio and not _DOMINIO.fullmatch(dominio):
        raise ErroApp("falta_dado", "Escreva só o domínio. Exemplo: nomedaloja.com.br.")
    if not isinstance(hospedagem, str) or len(hospedagem) > 80:
        raise ErroApp("falta_dado", "O nome da hospedagem ficou grande demais.")
    renova = {"dominio": _data(renova_dominio), "hospedagem": _data(renova_hospedagem)}
    with db.escrita(con):
        s = con.execute("SELECT s.nome, s.empresa_id FROM sites s JOIN sites_entregues x ON x.site_id=s.id WHERE s.id=?", (site_id,)).fetchone()
        if s is None:
            raise ErroApp("nao_achei", "Entregue o site antes de anotar a renovação.")
        con.execute("UPDATE sites_entregues SET dominio=?, hospedagem=?, renova_dominio=?, renova_hospedagem=? WHERE site_id=?", (dominio, limpar(hospedagem, 80), *renova.values(), site_id))
        con.execute("UPDATE compromissos SET situacao='cancelado' WHERE situacao='aberto' AND chave_unica LIKE ?", (f"renova:{site_id}:%",))
        for oque, quando in renova.items():
            for dias in ANTES if quando else ():
                inicio = datas.no_dia(date.fromisoformat(quando) - timedelta(days=dias), HORA)
                if inicio <= agora:
                    continue
                nome = "o domínio" if oque == "dominio" else "a hospedagem"
                # lembrete ja feito continua feito; cancelado pela troca de data volta
                con.execute("INSERT INTO compromissos(empresa_id,tipo,titulo,detalhe,inicio,chave_unica,criado_em) VALUES(?,'renovacao',?,?,?,?,?) "
                            "ON CONFLICT(chave_unica) DO UPDATE SET situacao='aberto' WHERE situacao='cancelado'",
                            (s["empresa_id"], f"Renovar {nome} de {s['nome']}"[:160], f"Vence em {date.fromisoformat(quando):%d/%m/%Y}", inicio, f"renova:{site_id}:{oque}:{quando}:{dias}", agora))
