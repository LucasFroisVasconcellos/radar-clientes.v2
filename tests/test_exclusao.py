"""Lixeira, apagar de vez (LGP3), nao contatar que resiste (LGP4), 6 meses (LGP6), amostra fora do ar (AMO6) e os dados do titular. Tudo inventado."""
import json
from contextlib import closing

import pytest

from radar2 import chaves, segredos
from radar2.agenda import compromissos, sincronia
from radar2.config import pasta_dados
from radar2.dados import datas, db
from radar2.empresas import exclusao, funil, marcados, notas, repositorio
from radar2.erros import ErroApp
from radar2.receita import importar
from radar2.sites import amostra, entrega, imagens, projetos
from tests.apoio import N, empresa, inserir
from tests.receita_falsa import Receita, carregar, estab, socio
from tests.test_amostra import WORKER, Nuvem, foto
from tests.test_google import Google

FONE, DIGITOS, NOME, OUTRO_NOME = "+5516933330001", "33330001", "Lanchonete Exemplo", "Padaria Que Fica"
TARDE = "2027-01-25T17:00:00Z"


@pytest.fixture
def con():
    c = db.migrar(pasta_dados() / "dados.db")
    chaves.guardar("cloudflare", {"conta": "a" * 32, "token": "token-inventado", "kv": "b" * 32})
    yield c
    c.close()


def cheia(con):
    """Uma empresa com tudo que pode ter, e outra ao lado que nao pode perder nada."""
    e, o = empresa(con, nome=NOME, telefone_e164=FONE, cnpj="11111111000100"), empresa(con, nome=OUTRO_NOME, telefone_e164="+5516900000009")
    site, outro = projetos.criar(con, e, "completo", "barbearia", "cloudflare", N), projetos.criar(con, o, "completo", "barbearia", "cloudflare", N)
    so_dela, das_duas = imagens.guardar(con, foto(cor="red"), "arquivo", N), imagens.guardar(con, foto(cor="blue"), "arquivo", N)
    for s, sha in ((site, so_dela), (site, das_duas), (outro, das_duas)):
        inserir(con, "site_imagens", site_id=s, sha256=sha)
    notas.criar(con, e, f"Ligar para {FONE}", N)
    inserir(con, "cobrancas", empresa_id=e, nome_cliente=NOME, descricao="Site", valor_centavos=25000, vencimento="2026-12-10", txid="PAGA1", situacao="paga", paga_em=N, criado_em=N)
    inserir(con, "cobrancas", empresa_id=e, nome_cliente=NOME, descricao="Mensal", valor_centavos=5000, vencimento="2027-01-10", txid="ABERTA1", criado_em=N)
    p = inserir(con, "propostas", empresa_id=e, dados=json.dumps({"cliente": NOME}), total_centavos=25000, validade="2027-01-10", criado_em=N)
    for nome in (f"propostas/proposta-{p}.pdf", f"fotos/site-{site}-celular.png", f"fotos/site-{outro}-celular.png", "dados.antes-da-0004.db", "antes-da-volta-1/dados.db"):
        (pasta_dados() / nome).parent.mkdir(parents=True, exist_ok=True)
        (pasta_dados() / nome).write_bytes(b"da outra" if f"site-{outro}-" in nome else FONE.encode())
    return e, o, site, outro, so_dela, das_duas


def onde_aparece(*textos):
    """Procura nos bytes de tudo que o app guarda."""
    return [(a.name, t) for a in pasta_dados().rglob("*") if a.is_file() for t in textos if t.encode() in a.read_bytes()]


def test_LGP3_apagar_de_vez_nao_deixa_rastro(con):
    carregar(con, Receita(Estabelecimentos0=[estab("11111111", fantasia=NOME, fone=DIGITOS), estab("22222222", fantasia=OUTRO_NOME, fone="99990005")], Socios0=[socio("11111111", "DONA INVENTADA"), socio("22222222", "OUTRA PESSOA")]))
    e, o, site, outro, so_dela, das_duas = cheia(con)
    assert onde_aparece(DIGITOS)
    exclusao.excluir(con, e, N)
    exclusao.apagar_de_vez(con, e, N)
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    assert onde_aparece(DIGITOS, "ABERTA1", "DONA INVENTADA") == []
    assert [tuple(r) for r in con.execute("SELECT empresa_id, nome_cliente, valor_centavos FROM cobrancas")] == [(None, NOME, 25000)], "a paga fica para as contas dele"
    assert not imagens.caminho(so_dela).exists() and imagens.caminho(das_duas).exists() and (pasta_dados() / f"fotos/site-{outro}-celular.png").exists()
    assert repositorio.ficha(con, o)["nome"] == OUTRO_NOME and con.execute("SELECT id FROM sites").fetchall()[0][0] == outro
    with closing(importar.abrir()) as r:
        assert r.execute("SELECT count(*) FROM estabelecimentos").fetchone()[0] == 1


def test_pasta_entregue_so_a_dela_mesmo_com_nome_igual(con, tmp_path):
    a, b = empresa(con, nome=NOME, telefone_e164=FONE), empresa(con, nome=NOME, telefone_e164="+5516900000009")
    pastas = {}
    for e in (a, b):
        site = projetos.criar(con, e, "completo", "barbearia", "cloudflare", N)
        nome = f"lanchonete-exemplo-{e}"
        (pasta_dados() / "entregas" / nome).mkdir(parents=True)
        con.execute("INSERT INTO pastas_entregues VALUES(?,?)", (nome, site))
        pastas[e] = pasta_dados() / "entregas" / nome
    exclusao.excluir(con, a, N)
    exclusao.apagar_de_vez(con, a, N)
    assert not pastas[a].exists() and pastas[b].exists() and entrega


def test_excluir_vai_para_a_lixeira_e_desfaz_com_os_compromissos(con):
    e = empresa(con, nome=NOME, telefone_e164=FONE)
    c = inserir(con, "compromissos", empresa_id=e, tipo="retorno", titulo="Retornar", inicio="2026-12-28T17:00:00Z", criado_em=N)
    cancelados = exclusao.excluir(con, e, N)
    assert repositorio.listar(con, {}, N)["linhas"] == [] and compromissos.ler(con, c)["situacao"] == "cancelado"
    assert exclusao.lixeira(con, N) == [{"id": e, "nome": NOME, "cidade": "Vila Exemplo", "google": 0, "faltam": 30}]
    with pytest.raises(ErroApp):
        exclusao.excluir(con, e, N)
    exclusao.voltar(con, e, N, cancelados)
    assert compromissos.ler(con, c)["situacao"] == "aberto" and len(repositorio.listar(con, {}, N)["linhas"]) == 1 and exclusao.lixeira(con, N) == []
    with pytest.raises(ErroApp) as erro:
        exclusao.apagar_de_vez(con, e, N)
    assert erro.value.codigo == "nao_achei", "so apaga de vez o que esta na lixeira"


def test_lixeira_esvazia_so_depois_de_30_dias(con):
    e, nova = empresa(con, nome=NOME, telefone_e164=FONE), empresa(con, nome="Nova", telefone_e164=None)
    exclusao.excluir(con, e, N)
    exclusao.excluir(con, nova, "2027-01-10T12:00:00Z")
    assert exclusao.esvaziar_vencidas(con, "2027-01-24T16:59:00Z") == 0
    assert exclusao.esvaziar_vencidas(con, TARDE) == 1 and [x["id"] for x in exclusao.lixeira(con, TARDE)] == [nova]


def test_AMO6_tira_do_ar_antes_e_sem_internet_espera(con):
    e = empresa(con, nome=NOME, telefone_e164=FONE, ramo="Barbearia")
    site, nuvem, g = projetos.criar(con, e, "completo", "barbearia", "cloudflare", N), Nuvem(), Google()
    amostra.publicar(con, site, N, acesso=exclusao._acesso(), worker=WORKER, pedir=nuvem, dormir=lambda _s: None)
    sincronia.guardar_conta({"id": "x.apps.googleusercontent.com", "segredo": "s", "renova": "renova-1", "agenda": "agenda@inventada"})
    g.eventos["radar00001"] = {"id": "radar00001", "status": "confirmed"}
    c = inserir(con, "compromissos", empresa_id=e, tipo="reuniao", titulo=f"Reunião: {NOME}", inicio="2026-12-28T17:00:00Z", criado_em=N, google_id="radar00001", google_situacao="ok")

    def internet(metodo, url, **k):
        return (nuvem if "cloudflare" in url else g)(metodo, url, **k)
    exclusao.excluir(con, e, N)
    g.falha = "sem_internet"
    with pytest.raises(ErroApp) as erro:
        exclusao.apagar_de_vez(con, e, N, pedir=internet)
    assert erro.value.codigo == "apagar_espera" and con.execute("SELECT 1 FROM empresas WHERE id=?", (e,)).fetchone() and exclusao.lixeira(con, N)[0]["faltam"] == 0
    assert exclusao.esvaziar_vencidas(con, N, pedir=internet) == 0 and compromissos.ler(con, c)["google_id"]
    g.falha = None
    assert exclusao.esvaziar_vencidas(con, N, pedir=internet) == 1
    assert nuvem.kv.keys() <= {k for k in nuvem.kv if not k.startswith(("a:", "i:"))} and g.eventos["radar00001"]["status"] == "cancelled" and con.execute("SELECT count(*) FROM empresas").fetchone()[0] == 0


def test_falha_no_meio_desfaz_o_banco_e_nao_apaga_arquivo(con):
    e, _o, _s, _t, so_dela, _d = cheia(con)
    exclusao.excluir(con, e, N)
    con.execute("CREATE TRIGGER trava BEFORE DELETE ON empresas BEGIN SELECT RAISE(ABORT,'trava'); END")
    with pytest.raises(Exception, match="trava"):
        exclusao.apagar_de_vez(con, e, N)
    assert con.execute("SELECT count(*) FROM cobrancas").fetchone()[0] == 2 and imagens.caminho(so_dela).exists()


def test_LGP4_nao_contatar_resiste_a_apagar_e_cadastrar_de_novo(con):
    segredo = marcados.segredo(con)
    e = empresa(con, nome=NOME, telefone_e164=FONE)
    funil.mudar_etapa(con, e, 1, "nao_contatar", N, segredo=segredo)
    exclusao.excluir(con, e, N)
    exclusao.apagar_de_vez(con, e, N)
    assert marcados.situacao(con, FONE, segredo) == "nao_contatar" and onde_aparece(DIGITOS) == []
    with pytest.raises(ErroApp):
        repositorio.cadastrar(con, {"nome": NOME, "telefone": "(16) 93333-0001", "cidade": "Vila Exemplo", "uf": "SP"}, N, segredo)
    assert segredos.ler()["hmac"]


def test_LGP6_pergunta_dos_6_meses(con):
    velho = datas.mais_dias(N, -190)
    parada = empresa(con, nome=NOME, telefone_e164=FONE, movimento_em=velho)
    empresa(con, nome="Cliente", telefone_e164=None, etapa="convertido", movimento_em=velho)
    empresa(con, nome="Recente", telefone_e164=None)
    com_reuniao = empresa(con, nome="Com reunião", telefone_e164=None, movimento_em=velho)
    inserir(con, "compromissos", empresa_id=com_reuniao, tipo="reuniao", titulo="Reunião", inicio="2026-12-28T17:00:00Z", criado_em=N)
    assert [x["id"] for x in exclusao.paradas(con, N)] == [parada]
    exclusao.manter(con, [parada], N)
    assert exclusao.paradas(con, N) == [] and con.execute("SELECT count(*) FROM empresas WHERE excluido_em IS NOT NULL").fetchone()[0] == 0
    assert parada in [x["id"] for x in exclusao.paradas(con, datas.mais_dias(N, 183))], "volta a perguntar"


def test_dados_do_titular(con):
    e, *_ = cheia(con)
    d = exclusao.dados_da_empresa(con, e)
    assert d["empresa"]["nome"] == NOME and d["empresa"]["de_onde_veio"] == "digitado" and len(d["cobrancas"]) == 2 and json.loads(json.dumps(d))
    texto = exclusao.em_texto(d)
    assert FONE in texto and f"Ligar para {FONE}" in texto and OUTRO_NOME not in texto and "NOTAS" in texto
