"""Trazer do Radar antigo so telefone, etapa e data (P11, LGP5). O arquivo dele nunca e escrito: leio uma copia, que e apagada."""
import shutil
import sqlite3
import tempfile
from pathlib import Path

from radar2.config import pasta_dados
from radar2.dados import datas, db
from radar2.empresas import funil, marcados, telefones
from radar2.erros import ErroApp

_NAO_E = "Esse arquivo não é o banco do Radar antigo. Escolha o arquivo que termina em .db."


def _ler(arquivo: Path) -> list[tuple]:
    with tempfile.TemporaryDirectory(dir=pasta_dados(), prefix="importar-") as pasta:
        copia = Path(pasta) / "copia.db"
        try:
            shutil.copyfile(arquivo, copia)
            wal = arquivo.with_name(arquivo.name + "-wal")      # o que o Radar antigo ainda nao juntou no arquivo principal
            if wal.exists():
                shutil.copyfile(wal, copia.with_name("copia.db-wal"))
            con = sqlite3.connect(copia)
        except (OSError, sqlite3.Error):
            raise ErroApp("arquivo_invalido", "Não consegui ler esse arquivo.") from None
        try:
            return con.execute("SELECT telefone_e164, status, contatado_em, atualizado_em FROM leads").fetchall()
        except sqlite3.Error:
            raise ErroApp("arquivo_invalido", _NAO_E) from None
        finally:
            con.close()


def do_radar_antigo(con, arquivo: Path, agora: str, segredo: bytes) -> dict:
    conta = {"abordados": 0, "nao_contatar": 0, "sem_telefone": 0}
    linhas = _ler(Path(arquivo))
    with db.escrita(con):
        for telefone, status, contatado_em, atualizado_em in linhas:
            if status == "nao_contatar":
                motivo = "nao_contatar"
            elif contatado_em or status in ("contatado", "respondeu", "negociando", "fechado", "perdido"):
                motivo = "ja_abordado"
            else:
                continue
            fone = telefones.normalizar(telefone)
            if fone is None:
                conta["sem_telefone"] += 1
                continue
            quando = next((d for d in (contatado_em, atualizado_em) if datas.valida(d)), agora)
            nova = marcados.marcar(con, fone[0], motivo, "radar_antigo", quando, segredo)
            conta["abordados" if motivo == "ja_abordado" else "nao_contatar"] += nova
            if motivo == "nao_contatar":
                funil.bloquear_telefone(con, fone[0], agora)
    return conta
