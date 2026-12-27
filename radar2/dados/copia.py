"""Copia diaria (D1) e a volta dela. Leva o segredo da lista "Nao contatar"; chave de servico e receita.db, nunca (LGP1, LGP2, LGP7)."""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import zipfile
import zlib
from contextlib import closing, suppress
from pathlib import Path

from radar2 import segredos
from radar2.config import pasta_dados
from radar2.dados import ajustes, datas, db, trabalhos
from radar2.erros import ErroApp

GUARDAR = 14
LOTE = 25                  # arquivos entre um progresso e outro
PASTAS = ("imagens", "recibos", "propostas", "entregas")
_COPIA = re.compile(r"radar-copia-\d{4}-\d{2}-\d{2}\.zip")
_DENTRO = re.compile(r"(?:dados\.db|segredo-da-lista\.json|(?:" + "|".join(PASTAS) + r")/[^\\:*?\"<>|\x00-\x1f]{1,300})")
_MAIOR = 20_000_000_000
_RUIM = "Esse arquivo não é uma cópia do Radar, ou está estragado. Nada mudou."


def _destino(pasta: str) -> Path:
    if not pasta:
        raise ErroApp("falta_pasta", "Escolha a pasta da cópia em Ajustes, Dados.")
    casa = Path(pasta)
    if not casa.is_dir():
        raise ErroApp("pasta_sumiu", "Não achei a pasta da cópia. Se ela fica num pendrive, ligue o pendrive.")
    return casa


def conferir_pasta(pasta: Path) -> str:
    casa, dados = pasta.resolve(), pasta_dados().resolve()
    if not casa.is_dir() or casa == dados or dados in casa.parents:
        raise ErroApp("ajuste_invalido", "Escolha uma pasta fora da pasta de dados do app.")
    return str(casa)


def existentes(pasta: str) -> list[Path]:
    """Da mais nova para a mais velha. So os nomes que o proprio app da."""
    try:
        return sorted((a for a in Path(pasta).iterdir() if _COPIA.fullmatch(a.name)), key=lambda a: a.name, reverse=True) if pasta else []
    except OSError:
        return []


def _passar(de, para) -> str:
    soma = hashlib.sha256()
    while pedaco := de.read(1_048_576):
        soma.update(pedaco)
        para.write(pedaco)
    return soma.hexdigest()


def fazer(con, pasta: str, agora: str) -> Path:
    """Trabalho longo: fica na tabela `trabalhos`, um por vez."""
    ident = trabalhos.comecar(con, "copia", agora)
    try:
        final = gravar(con, pasta, agora, lambda p: trabalhos.anotar(con, ident, p, db.agora()))
    except Exception as erro:
        trabalhos.terminar(con, ident, "falhou", erro.mensagem if isinstance(erro, ErroApp) else "", db.agora())
        raise
    trabalhos.terminar(con, ident, "feito", "", db.agora())
    return final


def gravar(con, pasta: str, agora: str, passo=lambda _p: None) -> Path:
    """`passo` conta os arquivos e pode parar no meio: nada pela metade fica na pasta."""
    casa, base = _destino(pasta), pasta_dados()
    final = casa / f"radar-copia-{datas.dia(agora).isoformat()}.zip"
    parte, foto = final.with_suffix(".parte"), base / "copia-em-andamento.db"
    hmac = segredos.ler().get("hmac", "")
    if not hmac and con.execute("SELECT 1 FROM telefones_marcados LIMIT 1").fetchone():
        raise ErroApp("falta_segredo_marcados", "Falta o segredo da lista Não contatar neste computador. Volte uma cópia antiga antes de fazer uma nova.")
    outros = [a for nome in PASTAS if (base / nome).is_dir() for a in sorted((base / nome).rglob("*")) if a.is_file() and not a.name.endswith((".parte", ".novo"))]
    try:
        passo({"feitos": 0, "total": len(outros) + 1})
        foto.unlink(missing_ok=True)
        with closing(sqlite3.connect(foto)) as alvo:
            con.backup(alvo)
            alvo.execute("PRAGMA journal_mode=DELETE")
        somas = {}
        with zipfile.ZipFile(parte, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            def por(nome, arquivo, jeito=zipfile.ZIP_DEFLATED):
                info = zipfile.ZipInfo(nome)
                info.compress_type = jeito
                with arquivo.open("rb") as de, z.open(info, "w", force_zip64=True) as para:
                    somas[nome] = _passar(de, para)
            por("dados.db", foto)
            z.writestr("segredo-da-lista.json", texto := json.dumps({"hmac": hmac}))
            somas["segredo-da-lista.json"] = hashlib.sha256(texto.encode()).hexdigest()
            for n, arquivo in enumerate(outros, 1):
                if n % LOTE == 0:
                    passo({"feitos": n, "total": len(outros) + 1})
                por(arquivo.relative_to(base).as_posix(), arquivo, zipfile.ZIP_STORED)
            z.writestr("manifesto.json", json.dumps({"feita_em": agora, "somas": somas}))
        with zipfile.ZipFile(parte) as z:
            if z.testzip():
                raise OSError
        os.replace(parte, final)
    except OSError:
        raise ErroApp("copia_falhou", "Não consegui gravar a cópia. Confira a pasta e o espaço livre nela.") from None
    finally:
        for resto in (foto, parte):
            with suppress(OSError):
                resto.unlink(missing_ok=True)
    for velha in existentes(pasta)[GUARDAR:]:
        velha.unlink(missing_ok=True)
    return final


class Diaria:
    """Item do relogio: uma por dia, na primeira abertura. Falhou: avisa no Inicio e tenta na proxima abertura."""
    def __init__(self):
        self.tentou, self.erro = "", ""

    def __call__(self, con, agora: str) -> None:
        pasta, hoje = ajustes.ler(con, "pasta_copia"), datas.dia(agora).isoformat()
        if not pasta or self.tentou == hoje:
            return
        self.tentou, self.erro = hoje, ""
        if any(hoje in a.name for a in existentes(pasta)):
            return
        try:
            fazer(con, pasta, agora)
        except ErroApp as erro:
            self.erro = erro.mensagem


# ---- a volta: prepara com o app aberto, troca na proxima abertura, antes de alguem ler o banco
def preparar_volta(arquivo: Path, agora: str) -> str:
    """Confere tudo numa pasta a parte. Devolve o dia em que a copia foi feita."""
    base = pasta_dados()
    nova, pronta = base / "volta-nova", base / "volta-pronta"
    shutil.rmtree(nova, ignore_errors=True)
    try:
        with zipfile.ZipFile(arquivo) as z:
            itens = {i.filename: i for i in z.infolist()}
            if len(itens) != len(z.infolist()) or "manifesto.json" not in itens or itens["manifesto.json"].file_size > 50_000_000 or sum(i.file_size for i in itens.values()) > _MAIOR:
                raise ValueError
            manifesto = json.loads(z.read("manifesto.json"))
            somas, feita = manifesto["somas"], manifesto["feita_em"]
            if not isinstance(somas, dict) or not isinstance(feita, str) or not datas.valida(feita) or somas.keys() != itens.keys() - {"manifesto.json"} or not {"dados.db", "segredo-da-lista.json"} <= somas.keys():
                raise ValueError
            if sum(i.file_size for i in itens.values()) + 500_000_000 > shutil.disk_usage(base).free:
                raise ErroApp("sem_espaco", "Falta espaço no disco para voltar essa cópia.")
            for nome, soma in somas.items():
                if not _DENTRO.fullmatch(nome) or any(p in ("", ".", "..") or p != p.rstrip(". ") for p in nome.split("/")):
                    raise ValueError
                alvo = nova / nome
                alvo.parent.mkdir(parents=True, exist_ok=True)
                with z.open(itens[nome]) as de, alvo.open("wb") as para:
                    if _passar(de, para) != soma:
                        raise ValueError
        segredo = json.loads((nova / "segredo-da-lista.json").read_text(encoding="utf-8"))["hmac"]
        if not isinstance(segredo, str) or not re.fullmatch(r"([0-9a-f]{64})?", segredo):
            raise ValueError
        with closing(db.migrar(nova / "dados.db")) as con:            # versao mais nova que o app: recusa aqui, com a mensagem certa
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError
            con.execute("PRAGMA journal_mode=DELETE")
        for resto in nova.glob("dados.antes-da-*.db"):
            resto.unlink()
        (nova / "guardar-em.txt").write_text(f"antes-da-volta-{re.sub(r'[^0-9]', '', agora)}", encoding="utf-8")
        shutil.rmtree(pronta, ignore_errors=True)
        nova.rename(pronta)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, NotImplementedError, EOFError, RecursionError, zipfile.BadZipFile, zlib.error, sqlite3.DatabaseError):
        raise ErroApp("copia_ruim", _RUIM) from None
    finally:
        shutil.rmtree(nova, ignore_errors=True)
    return datas.dia(feita).strftime("%d/%m/%Y")


def volta_pendente() -> bool:
    return (pasta_dados() / "volta-pronta" / "guardar-em.txt").exists()


def cancelar_volta() -> None:
    shutil.rmtree(pasta_dados() / "volta-pronta", ignore_errors=True)


def terminar_volta() -> bool:
    """Antes de abrir o banco. Cada passo pode repetir: se o PC desligar no meio, a proxima abertura termina (QUA7)."""
    base = pasta_dados()
    pronta = base / "volta-pronta"
    if not volta_pendente():
        shutil.rmtree(pronta, ignore_errors=True)
        return False
    try:
        guarda = base / (pronta / "guardar-em.txt").read_text(encoding="utf-8")
        guarda.mkdir(exist_ok=True)
        if (segredo := pronta / "segredo-da-lista.json").exists():
            if (base / "segredos.bin").exists() and not (guarda / "segredos.bin").exists():
                shutil.copy2(base / "segredos.bin", guarda / "segredos.bin")
            if hmac := json.loads(segredo.read_text(encoding="utf-8"))["hmac"]:
                segredos.gravar("hmac", hmac)
        if (pronta / "dados.db").exists():
            for nome in ("dados.db-wal", "dados.db-shm", "dados.db"):       # o banco novo nunca encontra o WAL do velho
                if (base / nome).exists():
                    os.replace(base / nome, guarda / nome)
            os.replace(pronta / "dados.db", base / "dados.db")
        for nome in PASTAS:
            if (base / nome).exists() and not (guarda / nome).exists():
                os.replace(base / nome, guarda / nome)
            if (pronta / nome).exists():
                os.replace(pronta / nome, base / nome)
        (pronta / "guardar-em.txt").unlink()
    except OSError:
        raise ErroApp("volta_falhou", "A volta da cópia parou no meio. Feche outros programas e abra o app de novo: ela continua.") from None
    shutil.rmtree(pronta, ignore_errors=True)
    return True
