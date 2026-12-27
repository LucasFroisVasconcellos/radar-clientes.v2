import sqlite3

import pytest

from radar2.config import recurso
from radar2.dados import db
from radar2.erros import ErroApp

N = "2026-12-25T17:00:00Z"


def inserir(con, tabela, **k):
    return con.execute(f"INSERT INTO {tabela}({','.join(k)}) VALUES({','.join('?' * len(k))})", tuple(k.values())).lastrowid


def empresa(con, **k):
    return inserir(con, "empresas", **{"origem": "manual", "nome": "X", "movimento_em": N, "criado_em": N, "atualizado_em": N, **k})


@pytest.fixture
def con(tmp_path):
    c = db.migrar(tmp_path / "t.db")
    yield c
    c.close()


def test_migrar_duas_vezes(tmp_path):
    db.migrar(tmp_path / "a.db").close()
    c = db.migrar(tmp_path / "a.db")
    arquivos = list(recurso("dados", "migrations").glob("*.sql"))
    assert c.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == len(arquivos) >= 2


def pasta(tmp_path, *textos):
    p = tmp_path / "m"
    p.mkdir(exist_ok=True)
    for i, t in enumerate(textos, 1):
        (p / f"{i:04d}_x.sql").write_text(t)
    return p


BASE = recurso("dados", "migrations", "0001_base.sql").read_text(encoding="utf-8")


def test_JAN5_migration_que_falha_nao_deixa_metade(tmp_path):
    p = pasta(tmp_path, BASE)
    db.migrar(tmp_path / "a.db", p).close()
    pasta(tmp_path, BASE, "CREATE TABLE nova(x); CREATE TABLE nova(x);")
    with pytest.raises(sqlite3.Error):
        db.migrar(tmp_path / "a.db", p)
    c = db.abrir(tmp_path / "a.db")
    assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='nova'").fetchone()
    assert (tmp_path / "a.antes-da-0002.db").exists()


def test_migration_alterada_ou_banco_novo(tmp_path):
    p = pasta(tmp_path, BASE)
    db.migrar(tmp_path / "a.db", p).close()
    pasta(tmp_path, BASE + "\n-- mudou")
    with pytest.raises(ErroApp, match="mudou"):
        db.migrar(tmp_path / "a.db", p)
    pasta(tmp_path, BASE)
    c = db.abrir(tmp_path / "a.db")
    c.execute("INSERT INTO schema_migrations VALUES(9,'x','x',?)", (N,))
    c.close()
    with pytest.raises(ErroApp, match="mais nova"):
        db.migrar(tmp_path / "a.db", p)


def test_escrita_desfaz(con):
    with pytest.raises(RuntimeError), db.escrita(con):
        empresa(con)
        raise RuntimeError
    assert con.execute("SELECT count(*) FROM empresas").fetchone()[0] == 0


@pytest.mark.parametrize("campo", [{"etapa": "fechado"}, {"pontuacao": 101}, {"nota": 6}, {"cnpj": "1"}])
def test_empresa_invalida(con, campo):
    with pytest.raises(sqlite3.IntegrityError):
        empresa(con, **campo)


def test_cobranca_e_exclusao(con):
    e = empresa(con)
    contrato = inserir(con, "contratos_mensais", empresa_id=e, nome_cliente="X", valor_centavos=3000, dia=5, inicio="2026-12-01")
    base = dict(empresa_id=e, nome_cliente="X", descricao="Site", valor_centavos=100, vencimento="2026-12-30", criado_em=N)
    inserir(con, "cobrancas", **base, txid="A", contrato_id=contrato, competencia="2027-01")
    for ruim in (dict(txid="B", contrato_id=contrato, competencia="2027-01"), dict(txid="C", situacao="paga"), dict(txid="A")):
        with pytest.raises(sqlite3.IntegrityError):
            inserir(con, "cobrancas", **base, **ruim)
    s = inserir(con, "sites", empresa_id=e, nome="s", modelo="simples", provedor_imagem="cloudflare", criado_em=N, atualizado_em=N)
    inserir(con, "site_versoes", site_id=s, numero=1, conteudo="{}", origem="geracao", criado_em=N)
    con.execute("DELETE FROM empresas WHERE id=?", (e,))
    assert con.execute("SELECT (SELECT count(*) FROM site_versoes), (SELECT count(*) FROM cobrancas WHERE empresa_id IS NULL)").fetchone()[:] == (0, 1)


def test_receita(tmp_path):
    db_receita = sqlite3.connect(tmp_path / "r.db")
    db_receita.executescript(recurso("dados", "receita", "0001_receita.sql").read_text(encoding="utf-8"))
