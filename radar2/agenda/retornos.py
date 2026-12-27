"""Lembretes de quem nao respondeu: 2, 7 e 14 dias depois, as 10h de Brasilia (V5)."""
from datetime import timedelta

from radar2.dados import datas

DIAS, HORA = (2, 7, 14), 10


def criar(con, empresa_id: int, abordagem: int, agora: str) -> list[int]:
    """Repetir a mesma abordagem nao duplica (AGE1). Devolve os ids criados."""
    nome = con.execute("SELECT nome FROM empresas WHERE id=?", (empresa_id,)).fetchone()[0]
    criados = []
    for dias in DIAS:
        r = con.execute("INSERT OR IGNORE INTO compromissos(empresa_id,tipo,titulo,detalhe,inicio,chave_unica,criado_em) VALUES(?,'retorno',?,?,?,?,?)",
                        (empresa_id, f"Retornar: {nome}", f"{dias} dias sem resposta", datas.no_dia(datas.dia(agora) + timedelta(days=dias), HORA), f"retorno:{empresa_id}:{abordagem}:{dias}", agora))
        if r.rowcount:
            criados.append(r.lastrowid)
    return criados


def cancelar(con, empresa_id: int, so_retornos: bool = True) -> list[int]:
    filtro = " AND tipo='retorno'" if so_retornos else ""
    ids = [r[0] for r in con.execute(f"SELECT id FROM compromissos WHERE empresa_id=? AND situacao='aberto'{filtro}", (empresa_id,))]  # noqa: S608
    con.executemany("UPDATE compromissos SET situacao='cancelado' WHERE id=?", [(i,) for i in ids])
    return ids
