"""CSV (FUN7, A9) e importar do Radar antigo (LGP5, P11). Banco antigo inventado."""
import csv
import hashlib
import io
import sqlite3

import pytest

from radar2.empresas import exportacao, importar, marcados
from radar2.erros import ErroApp
from tests.apoio import SEGREDO, N, banco, empresa


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


def test_FUN7_so_o_filtrado_com_acento_e_sem_formula(con, tmp_path):
    for n, nome in enumerate(["=1+1", "+SOMA(A1)", "@x", "-2", "\t=1", '"=1', "\uff1d1+1", "Ótica; \"Boa\"\nVista"]):
        empresa(con, nome=nome, telefone_e164=f"+551690000{n:04}", cidade="A")
    empresa(con, nome="Fora", cidade="B", telefone_e164=None)
    arquivo = tmp_path / "saida.csv"
    assert exportacao.gravar(con, {"cidade": "A"}, arquivo) == 8
    bruto = arquivo.read_bytes()
    assert bruto.startswith(b"\xef\xbb\xbf") and b"Fora" not in bruto
    linhas = list(csv.DictReader(io.StringIO(bruto.decode("utf-8-sig")), delimiter=";"))
    nomes = [x["Empresa"] for x in linhas]
    assert 'Ótica; "Boa" Vista' in nomes and sum(n.startswith("'") for n in nomes) == 7
    assert all(not c or c[0] not in "=+-@\t\r" for x in linhas for c in x.values())


def test_exportar_nao_inclui_nao_contatar_e_nao_deixa_metade(con, tmp_path, monkeypatch):
    empresa(con, etapa="nao_contatar")
    assert exportacao.gravar(con, {}, tmp_path / "a.csv") == 0
    with pytest.raises(ErroApp):
        exportacao.gravar(con, {}, tmp_path / "a.exe")
    with pytest.raises(ErroApp):
        exportacao.gravar(con, {}, tmp_path / "nao-existe" / "a.csv")
    assert not list(tmp_path.glob("*.tmp"))


@pytest.fixture
def antigo(tmp_path):
    """So as colunas de `leads` que interessam, com os nomes das migrations da versao antiga."""
    arquivo = tmp_path / "antigo.db"
    c = sqlite3.connect(arquivo)
    c.executescript("CREATE TABLE leads(id INTEGER PRIMARY KEY, nome TEXT, telefone_e164 TEXT, status TEXT, contatado_em TEXT, atualizado_em TEXT, excluido_em TEXT);")
    c.executemany("INSERT INTO leads(nome,telefone_e164,status,contatado_em,atualizado_em) VALUES('NOME QUE NAO PODE VIR',?,?,?,?)",
                  [(t, s, N if s != "novo" else None, N) for t, s in (("+5516900000001", "contatado"), ("+5516900000002", "novo"), ("+5516900000003", "perdido"), ("+5516900000004", "nao_contatar"), (None, "contatado"), ("+5516900000001", "respondeu"))])
    c.commit()
    c.close()
    return arquivo


def test_LGP5_le_so_telefone_etapa_e_data(con, antigo):
    soma = hashlib.sha256(antigo.read_bytes()).hexdigest()
    r = importar.do_radar_antigo(con, antigo, N, SEGREDO)
    assert (r["abordados"], r["nao_contatar"], r["sem_telefone"]) == (2, 1, 1)
    assert hashlib.sha256(antigo.read_bytes()).hexdigest() == soma and not [p for p in antigo.parent.iterdir() if p.name.startswith("antigo.db-")]
    assert marcados.situacao(con, "+5516900000001", SEGREDO) == "ja_abordado" and marcados.situacao(con, "+5516900000004", SEGREDO) == "nao_contatar" and marcados.situacao(con, "+5516900000002", SEGREDO) is None
    assert con.execute("SELECT count(*) FROM empresas").fetchone()[0] == 0
    assert importar.do_radar_antigo(con, antigo, N, SEGREDO)["abordados"] == 0
    assert con.execute("SELECT count(DISTINCT origem), min(origem) FROM telefones_marcados").fetchone()[:] == (1, "radar_antigo")


def test_arquivo_errado_explica(con, tmp_path):
    ruim = tmp_path / "x.db"
    ruim.write_bytes(b"nao sou banco" * 100)
    vazio = tmp_path / "v.db"
    sqlite3.connect(vazio).executescript("CREATE TABLE t(x)")
    for a in (ruim, vazio, tmp_path / "falta.db"):
        with pytest.raises(ErroApp):
            importar.do_radar_antigo(con, a, N, SEGREDO)
    assert not (tmp_path / "falta.db").exists()
