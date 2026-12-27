"""Funil, ficha, notas, retornos e WhatsApp (V1, V4, V5, P11)."""
import json
import sqlite3
import time
from urllib.parse import parse_qs, urlsplit

import pytest

from radar2.agenda import retornos
from radar2.empresas import funil, marcados, notas, repositorio
from radar2.erros import ErroApp
from tests.apoio import SEGREDO, N, banco, empresa, inserir


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


def ver(con, e):
    return dict(con.execute("SELECT * FROM empresas WHERE id=?", (e,)).fetchone())


def abertos(con, e):
    return [r[0] for r in con.execute("SELECT inicio FROM compromissos WHERE empresa_id=? AND situacao='aberto' ORDER BY inicio", (e,))]


def mudar(con, e, nova, **k):
    return funil.mudar_etapa(con, e, ver(con, e)["versao"], nova, N, segredo=SEGREDO, **k)


def eventos(con, e):
    return [tuple(r) for r in con.execute("SELECT tipo, de, para FROM eventos_empresa WHERE empresa_id=? ORDER BY id", (e,))]


def test_FUN1_cada_mudanca_registra(con):
    e = empresa(con)
    mudar(con, e, "abordado")
    mudar(con, e, "follow_up")
    assert eventos(con, e) == [("etapa", "base", "abordado"), ("etapa", "abordado", "follow_up")] and ver(con, e)["movimento_em"] == N


def test_V5_abordado_cria_2_7_14_dias_as_10h_de_brasilia(con):
    e = empresa(con)
    mudar(con, e, "abordado")
    assert abertos(con, e) == ["2026-12-27T13:00:00Z", "2027-01-01T13:00:00Z", "2027-01-08T13:00:00Z"] and ver(con, e)["abordado_em"] == N


def test_AGE1_repetir_a_abordagem_nao_duplica(con):
    e = empresa(con)
    retornos.criar(con, e, 1, N)
    retornos.criar(con, e, 1, N)
    assert len(abertos(con, e)) == 3


def test_AGE4_perto_da_meia_noite_conta_o_dia_de_brasilia(con):
    e = empresa(con)
    retornos.criar(con, e, 1, "2026-12-26T02:30:00Z")       # ainda 25/12 em Brasilia
    assert abertos(con, e)[0] == "2026-12-27T13:00:00Z"


def test_respondeu_e_marca_nao_etapa(con):
    e = empresa(con)
    mudar(con, e, "abordado")
    funil.respondeu(con, e, ver(con, e)["versao"], N)
    assert ver(con, e)["etapa"] == "abordado" and ver(con, e)["respondeu_em"] == N and abertos(con, e) == []


def test_V1_follow_up_so_muda_a_etapa(con):
    e = empresa(con)
    mudar(con, e, "abordado")
    mudar(con, e, "follow_up")
    assert len(abertos(con, e)) == 3


def test_agendado_pede_dia_e_hora(con):
    e = empresa(con)
    with pytest.raises(ErroApp) as erro:
        mudar(con, e, "agendado")
    assert erro.value.codigo == "falta_dado" and ver(con, e)["etapa"] == "base"
    mudar(con, e, "abordado")
    mudar(con, e, "agendado", inicio="2026-12-28T13:00:00Z", tipo="ligacao")
    assert abertos(con, e) == ["2026-12-28T13:00:00Z"] and con.execute("SELECT tipo FROM compromissos WHERE situacao='aberto'").fetchone()[0] == "ligacao"


def test_convertido_pede_valor_e_perdido_pede_motivo(con):
    e = empresa(con)
    for etapa, ruim in (("convertido", {}), ("convertido", {"valor_centavos": 0}), ("convertido", {"valor_centavos": 10.5}), ("perdido", {}), ("perdido", {"motivo": "inventado"})):
        with pytest.raises(ErroApp):
            mudar(con, e, etapa, **ruim)
    mudar(con, e, "abordado")
    mudar(con, e, "convertido", valor_centavos=25000)
    assert (ver(con, e)["valor_venda_centavos"], ver(con, e)["fechado_em"], abertos(con, e)) == (25000, N, [])
    mudar(con, e, "perdido", motivo="preco")
    assert ver(con, e)["motivo_perdido"] == "preco" and "preco" in funil.MOTIVOS_PERDIDO and 4 <= len(funil.MOTIVOS_PERDIDO) <= 8


def test_FUN2_nao_contatar_faz_tudo_ou_nada(con, monkeypatch):
    e = empresa(con)
    mudar(con, e, "abordado")
    real = marcados.marcar

    def quebra(*_a, **_k):
        raise sqlite3.OperationalError("disco cheio")
    monkeypatch.setattr(marcados, "marcar", quebra)
    with pytest.raises(sqlite3.OperationalError):
        mudar(con, e, "nao_contatar")
    assert ver(con, e)["etapa"] == "abordado" and len(abertos(con, e)) == 3
    monkeypatch.setattr(marcados, "marcar", real)
    mudar(con, e, "nao_contatar")
    assert ver(con, e)["etapa"] == "nao_contatar" and abertos(con, e) == [] and marcados.situacao(con, "+5516900000001", SEGREDO) == "nao_contatar"
    assert repositorio.listar(con, {})["total"] == 0 and repositorio.listar(con, {"etapa": "nao_contatar"})["total"] == 1


def test_FUN2_amostra_no_ar_fica_na_fila_para_tirar(con):
    e = empresa(con)
    s = inserir(con, "sites", empresa_id=e, nome="s", modelo="simples", provedor_imagem="cloudflare", criado_em=N, atualizado_em=N)
    inserir(con, "amostras", site_id=s, codigo="x" * 22, versao=1, publicada_em=N, expira_em="2026-12-26T17:00:00Z")
    r = mudar(con, e, "nao_contatar")
    assert r["amostras_para_tirar"] == ["x" * 22]


def test_nao_contatar_pode_voltar_so_por_ajustes(con):
    e = empresa(con)
    mudar(con, e, "nao_contatar")
    with pytest.raises(ErroApp):
        mudar(con, e, "base")
    funil.voltar_a_contatar(con, e, N, SEGREDO)
    assert ver(con, e)["etapa"] == "base" and marcados.situacao(con, "+5516900000001", SEGREDO) is None


def test_desfazer_volta_tudo(con):
    e = empresa(con)
    antes = {k: v for k, v in ver(con, e).items() if k != "versao"}
    r = mudar(con, e, "abordado")
    funil.desfazer(con, r["desfazer"], N)
    assert {k: v for k, v in ver(con, e).items() if k != "versao"} == antes and abertos(con, e) == [] and eventos(con, e)[-1][1:] == ("abordado", "base")
    with pytest.raises(ErroApp):
        funil.desfazer(con, r["desfazer"], N)
    mudar(con, e, "abordado")
    assert len(abertos(con, e)) == 3


def test_mudou_em_outro_lugar(con):
    e = empresa(con)
    mudar(con, e, "abordado")
    with pytest.raises(ErroApp) as erro:
        funil.mudar_etapa(con, e, 1, "follow_up", N, segredo=SEGREDO)
    assert erro.value.codigo == "mudou" and "atualizei" in erro.value.mensagem
    for ruim in ({"nova": "inventada"}, {"empresa_id": 999}):
        with pytest.raises(ErroApp):
            funil.mudar_etapa(con, **{"empresa_id": e, "versao": 2, "nova": "base", "agora": N, "segredo": SEGREDO, **ruim})


def test_FUN3_posicao_segue_o_filtro(con):
    ids = [empresa(con, nome=f"Empresa {n}", pontuacao=n, telefone_e164=None, cidade="A" if n % 2 else "B") for n in range(1, 13)]
    v = repositorio.vizinhos(con, {"cidade": "A"}, ids[8])
    assert (v["posicao"], v["total"], v["anterior"], v["proxima"]) == (2, 6, ids[10], ids[6])
    fora = repositorio.vizinhos(con, {"cidade": "B"}, ids[8])
    assert fora["posicao"] is None and fora["total"] == 6 and fora["proxima"] in ids


def test_FUN4_whatsapp_so_monta_o_endereco(con):
    e = empresa(con, nome="Pão & Cia #1")
    antes = ver(con, e)
    url = funil.whatsapp(con, e, "Oi, aqui é a Pessoa. Fiz uma amostra & um link?")
    p = urlsplit(url)
    assert (p.scheme, p.netloc, p.path) == ("https", "wa.me", "/5516900000001") and parse_qs(p.query)["text"] == ["Oi, aqui é a Pessoa. Fiz uma amostra & um link?"]
    assert ver(con, e) == antes
    texto = funil.mensagem_inicial(ver(con, e))
    assert "Pão & Cia #1" in texto and "R$" not in texto and "Olá! Espero" not in texto and len(texto) < 400


def test_primeira_mensagem_diz_quem_fala_e_so_cita_o_google_de_quem_veio_de_la(con):
    e = {**dict(ver(con, empresa(con, nome="Padaria Inventada"))), "etapa": "base", "respondeu_em": None}
    t = funil.mensagem({**e, "origem": "busca"}, " Pessoa ", "Vila Exemplo")
    assert "Sou o Pessoa, de Vila Exemplo." in t and "Faço sites" in t and "Google" in t and "é só avisar" in t
    assert "Google" not in funil.mensagem({**e, "origem": "manual"}, "Pessoa", "") and "Sou o" not in funil.mensagem(e)
    assert "Aqui é o Pessoa, falei com vocês" in funil.mensagem({**e, "etapa": "abordado"}, "Pessoa", "")


@pytest.mark.parametrize("campos", [{"etapa": "nao_contatar"}, {"telefone_e164": None, "tipo_telefone": "nenhum"}])
def test_BUS6_sem_whatsapp_quando_nao_pode(con, campos):
    with pytest.raises(ErroApp):
        funil.whatsapp(con, empresa(con, **campos), "oi")


def test_FUN5_nota_com_data_e_edicao(con):
    e = empresa(con)
    n = notas.criar(con, e, "  Falar com a dona  ", N)
    notas.editar(con, n, "Falar à tarde", "2026-12-26T10:00:00Z")
    assert notas.listar(con, e) == [{"id": n, "texto": "Falar à tarde", "criado_em": N, "atualizado_em": "2026-12-26T10:00:00Z"}]
    for ruim in ("", "   ", "x" * 4001):
        with pytest.raises(ErroApp):
            notas.criar(con, e, ruim, N)
    notas.apagar(con, n)
    assert notas.listar(con, e) == []


def test_guardar_no_funil_e_editar_a_mao(con):
    e = empresa(con, no_funil=0)
    assert repositorio.listar(con, {})["total"] == 0
    repositorio.guardar_no_funil(con, [e], N)
    repositorio.editar(con, e, 2, {"nome": "Nome certo", "telefone": "(16) 3333-0001"}, N, SEGREDO)
    v = ver(con, e)
    assert (v["nome"], v["telefone_e164"], v["tipo_telefone"]) == ("Nome certo", "+551633330001", "fixo") and set(json.loads(v["campos_editados"])) == {"nome", "telefone"}
    for ruim in ({"etapa": "perdido"}, {"nome": ""}, {"telefone": "12"}, {"inventado": 1}, {"site": "javascript:1"}):
        with pytest.raises(ErroApp):
            repositorio.editar(con, e, v["versao"], ruim, N, SEGREDO)


def test_cadastro_a_mao(con):
    e = repositorio.cadastrar(con, {"nome": "Oficina Inventada", "ramo": "Oficina", "telefone": "16 90000-0009", "cidade": "Vila Exemplo", "uf": "SP"}, N, SEGREDO)
    assert ver(con, e)["origem"] == "manual" and ver(con, e)["no_funil"] == 1 and ver(con, e)["telefone_e164"] == "+5516900000009"
    with pytest.raises(ErroApp) as erro:
        repositorio.cadastrar(con, {"nome": "Outra", "telefone": "16 90000-0009"}, N, SEGREDO)
    assert erro.value.codigo == "repetida"
    marcados.marcar(con, "+5516900000010", "nao_contatar", "radar2", N, SEGREDO)
    with pytest.raises(ErroApp) as erro:
        repositorio.cadastrar(con, {"nome": "Outra", "telefone": "16 90000-0010"}, N, SEGREDO)
    assert erro.value.codigo == "nao_contatar"


def test_filtros_e_ordem(con):
    empresa(con, nome="Ótica A", ramo="Ótica", pontuacao=80, situacao_site="sem_site", telefone_e164="+5516900000021")
    empresa(con, nome="Bar B", ramo="Bar", pontuacao=40, situacao_site="bom", telefone_e164="+5516900000022", etapa="abordado")
    nomes = lambda **f: [x["nome"] for x in repositorio.listar(con, f)["linhas"]]  # noqa: E731
    assert nomes() == ["Ótica A", "Bar B"] and nomes(texto="otica") == ["Ótica A"] and nomes(nota_minima=50) == ["Ótica A"] and nomes(situacao="sem_site_ou_ruim") == ["Ótica A"]
    assert nomes(etapa="abordado") == ["Bar B"] and nomes(ordem="nome") == ["Bar B", "Ótica A"] and nomes(texto="100%") == [] and nomes(lugar="vila") == nomes() and nomes(lugar="outra") == [] and nomes(ramo="Bar") == ["Bar B"]
    for ruim in ({"ordem": "nome; DROP TABLE empresas"}, {"inventado": 1}, {"nota_minima": "x"}):
        with pytest.raises(ErroApp):
            repositorio.listar(con, ruim)


def test_FUN6_QUA2_5000_empresas_em_300_ms(con):
    con.execute("BEGIN")
    for n in range(5000):
        empresa(con, nome=f"Empresa Inventada {n}", pontuacao=n % 101, telefone_e164=f"+55169{n:08}", ramo=f"Ramo {n % 30}", etapa=("base", "abordado", "agendado", "follow_up")[n % 4])
    con.execute("COMMIT")
    for f in (lambda: repositorio.listar(con, {}), lambda: repositorio.listar(con, {"texto": "inventada 49"}), lambda: repositorio.colunas(con, {}), lambda: repositorio.vizinhos(con, {}, 2500)):
        inicio = time.perf_counter()
        f()
        assert time.perf_counter() - inicio < 0.3


def test_colunas_do_quadro(con):
    empresa(con, etapa="abordado", valor_venda_centavos=15000)
    empresa(con, etapa="abordado", valor_venda_centavos=25000, telefone_e164=None)
    c = {x["etapa"]: x for x in repositorio.colunas(con, {})}
    assert list(c) == ["base", "abordado", "agendado", "follow_up", "convertido", "perdido", "nao_contatar"] and c["abordado"]["total"] == 2 and c["abordado"]["soma_centavos"] == 40000
    empresa(con, etapa="nao_contatar", telefone_e164=None)
    assert {x["etapa"]: x["total"] for x in repositorio.colunas(con, {})}["nao_contatar"] == 1


def test_LGP4_segredo_some_e_o_app_nao_cria_outro(con, monkeypatch):
    guardado = {}
    monkeypatch.setattr(marcados.segredos, "ler", lambda: dict(guardado))
    monkeypatch.setattr(marcados.segredos, "gravar", lambda n, v: guardado.__setitem__(n, v))
    s = marcados.segredo(con)
    assert len(s) >= 32 and marcados.segredo(con) == s
    marcados.marcar(con, "+5516900000001", "nao_contatar", "radar2", N, s)
    guardado.clear()
    with pytest.raises(ErroApp) as e:
        marcados.segredo(con)
    assert e.value.codigo == "falta_segredo_marcados" and guardado == {}
