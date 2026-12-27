"""Base da Receita: REC1 a REC5 e REC7, A14, e o caminho ate o funil."""
from contextlib import closing
from datetime import date

import pytest

from radar2.config import pasta_dados
from radar2.dados import ajustes, db
from radar2.empresas import repositorio
from radar2.erros import ErroApp
from radar2.receita import baixar, importar, recentes
from tests.receita_falsa import BASE, CPF, Controle, Receita, carregar, estab, linha_csv, zipado

AGORA, HOJE, SEGREDO = "2026-12-25T12:00:00Z", date(2026, 12, 25), b"s" * 32


@pytest.fixture
def con():
    c = db.migrar(pasta_dados() / "dados.db")
    yield c
    c.close()


@pytest.fixture
def pequeno(monkeypatch):
    monkeypatch.setattr(baixar, "PEDACO", 100)


def codigo(funcao, *a, **k):
    with pytest.raises(ErroApp) as e:
        funcao(*a, **k)
    return e.value.codigo


def pedir(con, s, cidades=({"uf": "SP", "nome": "São Carlos"},), dono=True):
    mes, arquivos = baixar.mais_novo("https://arquivos.receitafederal.gov.br/public.php/webdav/", dono, s)
    with closing(importar.abrir()) as r:
        importar.pedir_carga(r, list(cidades), dono, mes, arquivos, AGORA)


def cnpjs():
    with closing(importar.abrir()) as r:
        return [x[0] for x in r.execute("SELECT cnpj FROM estabelecimentos ORDER BY cnpj")]


def test_carga_guarda_so_a_cidade_e_apaga_os_zips(con):
    s = Receita()
    assert carregar(con, s) == {"pronta": 4}
    assert cnpjs() == ["11111111000100", "12ABC34501DE35", "22222222000100", "33333333000100"]      # REC5: letras; SC, fechada e outra cidade ficam fora
    assert not (pasta_dados() / "receita").exists() and list(pasta_dados().rglob("*.zip")) == []
    with closing(importar.abrir()) as r:
        b = importar.base(r)
        assert b["mes"] == "2026-12" and b["rejeitadas"] == 0 and importar.pedido(r) is None and recentes.ate(b["mes"]) == "dezembro de 2026"
        assert [tuple(x) for x in r.execute("SELECT razao, mei FROM estabelecimentos ORDER BY cnpj")][:3] == [("LANCHONETE EXEMPLO LTDA", 0), ("ZE INVENTADO BAR LTDA", None), ("ANA FICTICIA", 1)]
        assert r.execute("SELECT count(*) FROM novos_estabelecimentos").fetchone()[0] == 0


def test_sem_descobrir_dono_nao_baixa_socios(con):
    s = Receita()
    carregar(con, s, dono=False)
    assert not any(n.startswith("Socios") for n, _ in s.baixados)


def test_REC1_cai_no_meio_e_continua_do_ultimo_pedaco(con, pequeno):
    s = Receita()
    pedir(con, s)
    s.cair_em = 9
    assert codigo(importar.executar, Controle(con), pedir=s) == "sem_internet"
    s.cair_em = None
    with pytest.raises(InterruptedError):         # agora ele parou, ou o PC desligou, no meio da leitura
        importar.executar(Controle(con, lambda p: p["fase"] == "lendo" and p["arquivo"] == "Estabelecimentos0.zip"), pedir=s)
    assert importar.executar(Controle(con), pedir=s) == {"pronta": 4}
    certos = [x for x in s.baixados]
    del certos[8]                                 # o pedido que caiu nao trouxe nada
    assert len(certos) == len(set(certos)), "nenhum pedaco veio duas vezes"
    assert sum(1 for n, _ in certos if n == "Estabelecimentos0.zip") == -(-len(s.arquivos["Estabelecimentos0.zip"]) // 100)


def test_REC2_arquivo_trocado_no_servidor_recomeca_so_ele(con, pequeno):
    s = Receita()
    pedir(con, s)

    def trocar(serv, url):
        if url.endswith("Estabelecimentos0.zip") and sum(n == "Estabelecimentos0.zip" for n, _ in serv.baixados) == 3:
            serv.arquivos["Estabelecimentos0.zip"] = zipado([estab("77777777", fantasia="SO NA NOVA"), *BASE["Estabelecimentos0"]])
            serv.etag["Estabelecimentos0.zip"] = '"b"'
    s.antes = trocar
    assert importar.executar(Controle(con), pedir=s) == {"pronta": 5} and "77777777000100" in cnpjs()
    assert [n for n, faixa in s.baixados if faixa.startswith("bytes=0-")].count("Estabelecimentos0.zip") == 2
    assert [n for n, faixa in s.baixados if faixa.startswith("bytes=0-")].count("Cnaes.zip") == 1


def test_REC3_linha_quebrada_conta_e_segue_ate_1_por_cento(con):
    boas = [estab(f"{n:08d}", fantasia=f"LOJA {n}") for n in range(10_000_001, 10_000_200)]
    quebrada = '"10000999";"0001";"sem fim'
    assert carregar(con, Receita(Estabelecimentos0=[*boas[:50], quebrada, *boas[50:]])) == {"pronta": 199}     # 1 em 200: segue, e a aspa aberta nao engole as de baixo
    with closing(importar.abrir()) as r:
        assert importar.base(r)["rejeitadas"] == 1
    ruim = Receita(meses=("2027-01",), Estabelecimentos0=[*boas[:50], quebrada, linha_csv(["x"]), "lixo"])
    assert codigo(carregar, con, ruim) == "carga_ruim"
    with closing(importar.abrir()) as r:
        assert importar.base(r)["mes"] == "2026-12" and len(cnpjs()) == 199 and importar.pedido(r) is None, "a anterior continua valendo"


def test_REC4_cpf_nunca_e_gravado(con, caplog):
    carregar(con)
    with closing(importar.abrir()) as r:
        recentes.guardar(con, r, "33333333000100", AGORA, SEGREDO)
        r.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    for a in pasta_dados().rglob("*"):
        if a.is_file():
            bruto = a.read_bytes()
            assert CPF.encode() not in bruto and b"982247" not in bruto, a.name
    assert CPF not in caplog.text and con.execute("SELECT nome FROM empresas").fetchone()[0] == "MARIA INVENTADA"


def test_REC7_apagar_a_base_nao_toca_nas_guardadas(con):
    carregar(con)
    with closing(importar.abrir()) as r:
        ident, nova = recentes.guardar(con, r, "11111111000100", AGORA, SEGREDO)
    importar.apagar()
    assert nova and not list(pasta_dados().glob("receita*"))
    e = repositorio.ficha(con, ident)
    assert (e["nome"], e["origem"], e["cidade"], e["uf"], e["situacao_site"], e["no_funil"]) == ("LANCHONETE EXEMPLO", "receita", "São Carlos", "SP", "desconhecida", 1)


def test_cidade_que_a_receita_escreve_de_outro_jeito_vira_pergunta(con):
    s = Receita()
    r = carregar(con, s, cidades=[{"uf": "SP", "nome": "São Carlos"}, {"uf": "SP", "nome": "Moji Mirim"}])
    assert [d["nome"] for d in r["perguntar"]] == ["Moji Mirim"] and "MOGI MIRIM" in [o["nome"] for o in r["perguntar"][0]["opcoes"]]
    assert {n for n, _ in s.baixados} == {"Municipios.zip", "Cnaes.zip"}, "pergunta antes de baixar os grandes"
    with closing(importar.abrir()) as c:
        assert codigo(importar.responder, c, "SP", "Moji Mirim", "9999") == "pedido_invalido"
        importar.responder(c, "SP", "Moji Mirim", "6717")
    assert importar.executar(Controle(con), pedir=s) == {"pronta": 5}


@pytest.mark.parametrize("ruim", [b"nao e zip", zipado(["a"] * 3)[:-30]])
def test_a14_zip_estragado_so_ele_e_baixado_de_novo(con, ruim):
    s = Receita()
    bom = s.arquivos["Empresas0.zip"]
    s.arquivos["Empresas0.zip"] = ruim
    assert codigo(carregar, con, s) == "arquivo_ruim"
    s.arquivos["Empresas0.zip"], s.etag["Empresas0.zip"] = bom, '"novo"'
    assert importar.executar(Controle(con), pedir=s) == {"pronta": 4}
    assert [n for n, _ in s.baixados].count("Estabelecimentos0.zip") == 1


def test_a14_bomba_e_nome_com_caminho(con):
    assert codigo(carregar, con, Receita(Estabelecimentos0=zipado(["0" * 60_000_000]))) == "arquivo_ruim"
    assert not [a for a in pasta_dados().parent.rglob("K3241*")], "o nome de dentro do zip nunca vira caminho"


def test_pouco_espaco_e_limite_de_cidades(con, monkeypatch):
    s = Receita()
    assert codigo(pedir, con, s, [{"uf": "SP", "nome": f"Cidade {n}"} for n in range(21)]) == "pedido_invalido"
    assert codigo(pedir, con, s, []) == "pedido_invalido"
    monkeypatch.setattr(importar, "livre", lambda: 4_999_999_999)
    assert codigo(pedir, con, s) == "sem_espaco"


def test_endereco_mudou_e_mes_incompleto():
    def nao_ha(*_a, **_k):
        raise ErroApp("pedido_recusado")
    assert codigo(baixar.meses, "https://arquivos.receitafederal.gov.br/x/", nao_ha) == "receita_mudou"
    s = Receita()

    def pela_metade(metodo, url, **k):
        r = s(metodo, url, **k)
        if "2026-12" in url:
            r.corpo = r.corpo.replace(b"Simples.zip", b"Outro.zip")
        return r
    assert baixar.mais_novo("https://arquivos.receitafederal.gov.br/x/", True, pela_metade)[0] == "2026-11"


def test_filtros_dos_recentes(con):
    carregar(con)
    with closing(importar.abrir()) as r:
        def ver(**k):
            return [x["cnpj"][:8] for x in recentes.listar(r, "SP", "São Carlos", hoje=HOJE, **k)["linhas"]]
        assert ver() == ["11111111", "12ABC345"] and ver(com_telefone=False) == ["22222222", "11111111", "12ABC345"]
        assert ver(dias=30) == ["11111111"] and ver(ramo="cabeleireiros", com_telefone=False) == ["22222222"] and ver(ramo="ze") == ["12ABC345"]
        assert ver(ramo="5611") == ["11111111", "12ABC345"] and ver(ramo="%") == []
        assert codigo(recentes.listar, r, "RJ", "São Carlos", hoje=HOJE) == "filtro_invalido"


def test_guardar_nao_repete_nem_junta_pelo_telefone_do_contador(con):
    carregar(con)
    ja = repositorio.cadastrar(con, {"nome": "Lanchonete Exemplo", "telefone": "(16) 3333-0001"}, AGORA, SEGREDO)
    with closing(importar.abrir()) as r:
        assert recentes.guardar(con, r, "11111111000100", AGORA, SEGREDO) == (ja, False)
        assert recentes.guardar(con, r, "11111111000100", AGORA, SEGREDO) == (ja, False)
        repositorio.cadastrar(con, {"nome": "Escritório Contábil", "telefone": "(16) 99999-0002"}, AGORA, SEGREDO)
        ident, nova = recentes.guardar(con, r, "12ABC34501DE35", AGORA, SEGREDO)
        assert nova and con.execute("SELECT cnpj, chave_externa FROM empresas WHERE id=?", (ident,)).fetchone()[:] == ("12ABC34501DE35", "r:12ABC34501DE35")
        assert recentes.guardadas(con, [{"cnpj": "12ABC34501DE35"}, {"cnpj": "22222222000100"}]) == {"12ABC34501DE35"}
        con.execute("UPDATE empresas SET excluido_em=? WHERE id=?", (AGORA, ident))
        assert codigo(recentes.guardar, con, r, "12ABC34501DE35", AGORA, SEGREDO) == "na_lixeira"


def test_conferir_toda_semana_so_lista_e_so_se_ligado(con):
    s = Receita()
    importar.conferir_mes(con, AGORA, s)
    assert s.pedidos == []
    carregar(con, s)
    s.pedidos.clear()
    importar.conferir_mes(con, AGORA, s)
    assert s.pedidos == [], "desligado por padrao"
    ajustes.gravar(con, "receita_semanal", True, AGORA)
    s.meses.append("2027-01")
    importar.conferir_mes(con, AGORA, s)
    importar.conferir_mes(con, "2026-12-30T12:00:00Z", s)
    assert {m for m, _, _ in s.pedidos} == {"PROPFIND"} and len(s.pedidos) == 2
    with closing(importar.abrir()) as r:
        assert r.execute("SELECT mes FROM conferencia").fetchone()[0] == "2027-01" and importar.base(r)["mes"] == "2026-12"
