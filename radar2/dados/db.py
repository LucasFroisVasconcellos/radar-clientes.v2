"""Uma conexao por thread, migrations com conferencia e transacao curta."""
import hashlib
import re
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from radar2.config import recurso
from radar2.erros import ErroApp

_NOME = re.compile(r"(\d{4})_[a-z0-9_]+\.sql")


def agora() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def abrir(arquivo: Path) -> sqlite3.Connection:
    con = sqlite3.connect(arquivo, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        for ajuste in ("foreign_keys=ON", "busy_timeout=5000", "journal_mode=WAL", "synchronous=NORMAL"):
            con.execute(f"PRAGMA {ajuste}")
    except sqlite3.Error:
        con.close()                 # arquivo que nao e banco: nao fica preso
        raise
    return con


@contextmanager
def escrita(con: sqlite3.Connection):
    """Tudo ou nada. Nunca chamar rede aqui dentro."""
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
        con.execute("COMMIT")
    except BaseException as erro:
        if con.in_transaction:          # com o disco cheio o SQLite ja pode ter desfeito sozinho
            con.execute("ROLLBACK")
        if isinstance(erro, sqlite3.OperationalError) and getattr(erro, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL:
            raise ErroApp("sem_espaco", "O disco está cheio. Não gravei esta mudança e o que havia antes continua. Libere espaço e tente de novo.") from None
        raise


def migrar(arquivo: Path, pasta: Path | None = None) -> sqlite3.Connection:
    pasta = pasta or recurso("dados", "migrations")
    novo = not arquivo.exists()
    con = abrir(arquivo)
    tem = con.execute("SELECT 1 FROM sqlite_master WHERE name='schema_migrations'").fetchone()
    feitas = {n: s for n, s in con.execute("SELECT numero, sha256 FROM schema_migrations")} if tem else {}
    arquivos = sorted(p for p in pasta.iterdir() if _NOME.fullmatch(p.name))
    numeros = [int(p.name[:4]) for p in arquivos]
    if feitas and max(feitas) > max(numeros):
        con.close()
        raise ErroApp("banco_mais_novo", "Estes dados são de uma versão mais nova do app. Atualize o app.")
    if numeros != list(range(1, len(numeros) + 1)):
        raise RuntimeError("migrations fora de ordem")
    copiado = False
    for numero, caminho in zip(numeros, arquivos):
        texto = caminho.read_text(encoding="utf-8").replace("\r\n", "\n")
        soma = hashlib.sha256(texto.encode()).hexdigest()
        if numero in feitas:
            if feitas[numero] != soma:
                con.close()
                raise ErroApp("migration_alterada", f"A migration {numero} mudou depois de aplicada.")
            continue
        if not novo and not copiado:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            shutil.copy2(arquivo, arquivo.with_name(f"{arquivo.stem}.antes-da-{numero:04d}.db"))
            copiado = True
        try:
            con.executescript(f"BEGIN IMMEDIATE;\n{texto}")
            con.execute("INSERT INTO schema_migrations VALUES(?,?,?,?)", (numero, caminho.name, soma, agora()))
            con.execute("COMMIT")
        except BaseException:
            if con.in_transaction:
                con.execute("ROLLBACK")
            con.close()
            raise
    return con
