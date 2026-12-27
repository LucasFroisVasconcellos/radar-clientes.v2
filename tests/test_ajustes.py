import pytest

from radar2.dados import ajustes, db
from radar2.erros import ErroApp


@pytest.fixture
def con(tmp_path):
    c = db.migrar(tmp_path / "t.db")
    yield c
    c.close()


def test_padrao_e_gravar(con):
    assert ajustes.ler(con, "teto_microdolar") == 0 and ajustes.ler(con, "tema_escuro") is False and ajustes.ler(con, "gemini_texto") == "gemini-3.5-flash-lite"
    ajustes.gravar(con, "tema_escuro", True, "2026-12-25T17:00:00Z")
    ajustes.gravar(con, "tema_escuro", True, "2026-12-25T17:00:00Z")
    assert ajustes.ler(con, "tema_escuro") is True and ajustes.todos(con)["tema_escuro"] is True
    assert set(ajustes.todos(con)) == set(ajustes.PADROES)


@pytest.mark.parametrize("chave, valor", [("serper", "x"), ("inventada", 1), ("tema_escuro", "sim"), ("teto_microdolar", -1), ("teto_microdolar", True), ("gemini_texto", ""), ("gemini_texto", "../x"),
                                          ("receita_endereco", "http://arquivos.receitafederal.gov.br/"), ("receita_endereco", "https://malvado.com/"), ("meu_worker", "malvado.com"), ("movimento", "talvez")])
def test_recusa_chave_ou_valor_errado(con, chave, valor):
    with pytest.raises(ErroApp):
        ajustes.gravar(con, chave, valor, "2026-12-25T17:00:00Z")
    assert con.execute("SELECT count(*) FROM ajustes").fetchone()[0] == 0


def test_valor_estragado_no_banco_vira_padrao(con):
    con.execute("INSERT INTO ajustes VALUES('teto_microdolar','\"muito\"','2026-12-25T17:00:00Z')")
    assert ajustes.ler(con, "teto_microdolar") == 0
