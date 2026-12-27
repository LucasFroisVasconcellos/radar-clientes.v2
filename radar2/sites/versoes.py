"""Toda mudanca vira linha nova. Nada e apagado (S6)."""
import json

from radar2.dados import db
from radar2.erros import ErroApp
from radar2.sites import documento


def _site(con, site_id: int):
    r = con.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
    if r is None:
        raise ErroApp("nao_achei", "Esse site não existe mais.")
    return r


def ler(con, site_id: int, numero: int | None = None) -> dict:
    numero = numero or _site(con, site_id)["versao_atual"]
    r = con.execute("SELECT conteudo FROM site_versoes WHERE site_id=? AND numero=?", (site_id, numero)).fetchone()
    if r is None:
        raise ErroApp("nao_achei", "Essa versão não existe.")
    return documento.abrir(r[0])


def escrever(con, site_id: int, doc: dict, origem: str, resumo: str, agora: str) -> int:
    """Dentro de uma escrita ja aberta. A versao nova nasce da atual."""
    documento.conferir(doc)
    atual = _site(con, site_id)["versao_atual"]
    numero = con.execute("SELECT coalesce(max(numero),0)+1 FROM site_versoes WHERE site_id=?", (site_id,)).fetchone()[0]
    con.execute("INSERT INTO site_versoes(site_id,numero,pai,conteudo,origem,resumo,criado_em) VALUES(?,?,?,?,?,?,?)",
                (site_id, numero, atual or None, json.dumps(doc, ensure_ascii=False, separators=(",", ":")), origem, resumo[:200], agora))
    con.execute("UPDATE sites SET versao_atual=?, atualizado_em=? WHERE id=?", (numero, agora, site_id))
    con.executemany("INSERT OR IGNORE INTO site_imagens(site_id,sha256) VALUES(?,?)", [(site_id, sha) for sha in sorted(documento.imagens(doc))])
    return numero


def gravar(con, site_id: int, doc: dict, origem: str, resumo: str, agora: str) -> int:
    with db.escrita(con):
        return escrever(con, site_id, doc, origem, resumo, agora)


def _ir(con, site_id: int, consulta: str, agora: str) -> int | None:
    with db.escrita(con):
        r = con.execute(consulta, (site_id, _site(con, site_id)["versao_atual"])).fetchone()
        if r is None or r[0] is None:
            return None
        con.execute("UPDATE sites SET versao_atual=?, atualizado_em=? WHERE id=?", (r[0], agora, site_id))
        return r[0]


def desfazer(con, site_id: int, agora: str) -> int | None:
    return _ir(con, site_id, "SELECT pai FROM site_versoes WHERE site_id=? AND numero=?", agora)


def refazer(con, site_id: int, agora: str) -> int | None:
    return _ir(con, site_id, "SELECT max(numero) FROM site_versoes WHERE site_id=? AND pai=?", agora)


def pode(con, site_id: int) -> tuple[bool, bool]:
    atual = _site(con, site_id)["versao_atual"]
    pai = con.execute("SELECT pai FROM site_versoes WHERE site_id=? AND numero=?", (site_id, atual)).fetchone()
    return bool(pai and pai[0]), con.execute("SELECT 1 FROM site_versoes WHERE site_id=? AND pai=? LIMIT 1", (site_id, atual)).fetchone() is not None


def voltar_para(con, site_id: int, numero: int, agora: str) -> int:
    doc = ler(con, site_id, numero)
    return gravar(con, site_id, doc, "restauracao", f"Voltou para a versão {numero}", agora)


def listar(con, site_id: int, limite: int = -1) -> list[dict]:
    atual = _site(con, site_id)["versao_atual"]
    return [{**dict(r), "atual": r["numero"] == atual} for r in con.execute(
        "SELECT numero, pai, origem, resumo, nome, criado_em FROM site_versoes WHERE site_id=? ORDER BY numero DESC LIMIT ?", (site_id, limite))]
