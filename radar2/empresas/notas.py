"""Notas da ficha: com data, editaveis (FUN5)."""
from radar2.erros import ErroApp


def _texto(texto) -> str:
    texto = texto.strip() if isinstance(texto, str) else ""
    if not 1 <= len(texto) <= 4000:
        raise ErroApp("nota_invalida", "Escreva a nota, com até 4.000 letras.")
    return texto


def criar(con, empresa_id: int, texto: str, agora: str) -> int:
    return con.execute("INSERT INTO notas(empresa_id,texto,criado_em,atualizado_em) VALUES(?,?,?,?)", (empresa_id, _texto(texto), agora, agora)).lastrowid


def editar(con, nota_id: int, texto: str, agora: str) -> None:
    if con.execute("UPDATE notas SET texto=?, atualizado_em=? WHERE id=?", (_texto(texto), agora, nota_id)).rowcount != 1:
        raise ErroApp("nao_achei", "Essa nota não existe mais.")


def apagar(con, nota_id: int) -> None:
    con.execute("DELETE FROM notas WHERE id=?", (nota_id,))


def listar(con, empresa_id: int) -> list[dict]:
    return [dict(r) for r in con.execute("SELECT id, texto, criado_em, atualizado_em FROM notas WHERE empresa_id=? ORDER BY criado_em DESC, id DESC", (empresa_id,))]
