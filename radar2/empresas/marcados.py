"""Telefones que nao podem ser chamados ou ja foram abordados. So o HMAC fica guardado, e sobrevive a exclusao (LGP4)."""
import hashlib
import hmac
import secrets

from radar2 import segredos
from radar2.erros import ErroApp


def segredo(con) -> bytes:
    """O segredo do HMAC. Se ha telefone marcado e ele sumiu, avisa: criar outro soltaria os 'nao contatar'."""
    guardado = segredos.ler().get("hmac")
    if guardado:
        return guardado.encode()
    if con.execute("SELECT 1 FROM telefones_marcados LIMIT 1").fetchone():
        raise ErroApp("falta_segredo_marcados", "Não consigo conferir quem pediu para não ser contatado. Volte uma cópia em Ajustes antes de buscar.")
    novo = secrets.token_hex(32)
    segredos.gravar("hmac", novo)
    return novo.encode()


def codigo(e164: str, chave: bytes) -> str:
    return hmac.new(chave, e164.encode(), hashlib.sha256).hexdigest()


def marcar(con, e164: str, motivo: str, origem: str, agora: str, chave: bytes) -> bool:
    """Verdadeiro se a marca e nova."""
    return con.execute("INSERT OR IGNORE INTO telefones_marcados VALUES(?,?,?,?)", (codigo(e164, chave), motivo, origem, agora)).rowcount == 1


def desmarcar(con, e164: str, motivo: str, chave: bytes) -> None:
    con.execute("DELETE FROM telefones_marcados WHERE hmac_telefone=? AND motivo=?", (codigo(e164, chave), motivo))


def situacao(con, e164: str | None, chave: bytes) -> str | None:
    if not e164:
        return None
    motivos = {r[0] for r in con.execute("SELECT motivo FROM telefones_marcados WHERE hmac_telefone=?", (codigo(e164, chave),))}
    return "nao_contatar" if "nao_contatar" in motivos else "ja_abordado" if motivos else None
