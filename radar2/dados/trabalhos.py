"""Estado durável dos trabalhos, com uma execução por tipo."""
import json

from radar2.dados import db
from radar2.erros import ErroApp


def comecar(con, tipo, agora) -> int:
    with db.escrita(con):
        if con.execute("SELECT 1 FROM trabalhos WHERE tipo=? AND estado='rodando' LIMIT 1", (tipo,)).fetchone():
            raise ErroApp("ja_rodando") from None
        cursor = con.execute(
            "INSERT INTO trabalhos(tipo, estado, criado_em, atualizado_em) VALUES(?,'rodando',?,?)",
            (tipo, agora, agora),
        )
        return cursor.lastrowid


def anotar(con, id, progresso, agora):
    if not isinstance(progresso, dict):
        raise TypeError("O progresso deve ser um dicionário.") from None
    texto = json.dumps(progresso, ensure_ascii=False, allow_nan=False)
    with db.escrita(con):
        con.execute("UPDATE trabalhos SET progresso=?, atualizado_em=? WHERE id=?", (texto, agora, id))


def terminar(con, id, estado, erro, agora):
    with db.escrita(con):
        con.execute("UPDATE trabalhos SET estado=?, erro=?, atualizado_em=? WHERE id=?", (estado, erro, agora, id))


def ao_abrir(con, agora) -> int:
    with db.escrita(con):
        return con.execute(
            "UPDATE trabalhos SET estado='parado', atualizado_em=? WHERE estado IN ('rodando','fila')", (agora,),
        ).rowcount


def parado(con, tipo) -> dict | None:
    linha = con.execute("SELECT * FROM trabalhos WHERE tipo=? ORDER BY id DESC LIMIT 1", (tipo,)).fetchone()
    if linha is None or linha["estado"] != "parado":
        return None
    resultado = dict(linha)
    resultado["progresso"] = json.loads(resultado["progresso"])
    return resultado
