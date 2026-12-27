"""Regras de copia, exclusao, mensalidade e 'Nao contatar'."""
import json
import shutil

import pytest

from radar2.busca import servico
from radar2.config import pasta_dados
from radar2.dados import copia, datas, db
from radar2.empresas import busca_segura, exclusao, funil, marcados, repositorio
from radar2.erros import ErroApp
from radar2.ia import textos
from radar2.receita import leitura
from radar2.sites import projetos, versoes
from radar2.vendas import cobrancas
from tests.apoio import SEGREDO, N, banco, empresa, inserir

FONE = "+5516999990001"
LUGAR = {**dict.fromkeys(servico._CAMPOS, ""), "nome": "Oficina Inventada", "chave_externa": "g:1", "tipo_telefone": "celular", "cidade": "Vila Exemplo", "uf": "SP", "nota": 4.5, "avaliacoes": 3, "site": None, "link_google": None}


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


def bloquear(con, segredo=SEGREDO):
    e = empresa(con, telefone_e164=FONE, nome="Pediu para parar")
    funil.mudar_etapa(con, e, 1, "nao_contatar", N, segredo=segredo)
    return e


def versao(con, e):
    return con.execute("SELECT versao FROM empresas WHERE id=?", (e,)).fetchone()[0]


# ---- LGP4: o pedido vale para o telefone, tambem em ficha que ja existe
def test_LGP4_editar_nao_poe_telefone_bloqueado_em_ficha_existente(con):
    parou = bloquear(con)
    e = empresa(con, telefone_e164="+5516999990002")
    with pytest.raises(ErroApp) as erro:
        repositorio.editar(con, e, versao(con, e), {"telefone": "16 99999-0001"}, N, SEGREDO)
    assert erro.value.codigo == "nao_contatar" and con.execute("SELECT telefone_e164 FROM empresas WHERE id=?", (e,)).fetchone()[0] == "+5516999990002"
    repositorio.editar(con, parou, versao(con, parou), {"nome": "Nome certo"}, N, SEGREDO)      # os outros campos seguem livres


def test_LGP4_busca_que_traz_telefone_bloqueado_bloqueia_a_ficha_existente(con):
    p = servico.Pedido("SP", "Vila Exemplo", "", "oficina", 20)
    e = servico._guardar_lugar(con, {**LUGAR, "telefone_e164": "+5516999990003"}, p, N, SEGREDO)
    inserir(con, "compromissos", empresa_id=e, tipo="retorno", titulo="Retornar", inicio="2027-01-28T17:00:00Z", criado_em=N)
    bloquear(con)
    assert servico._guardar_lugar(con, {**LUGAR, "telefone_e164": FONE}, p, N, SEGREDO) == e
    with pytest.raises(ErroApp) as erro:
        funil.whatsapp(con, e, "oi")
    assert erro.value.codigo == "nao_contatar" and con.execute("SELECT count(*) FROM compromissos WHERE empresa_id=? AND situacao='aberto'", (e,)).fetchone()[0] == 0


def test_LGP4_voltar_copia_antiga_nao_solta_quem_pediu_depois_dela(tmp_path):
    base = pasta_dados()
    base.mkdir(parents=True, exist_ok=True)
    con = db.migrar(base / "dados.db")
    segredo = marcados.segredo(con)
    e = empresa(con, telefone_e164=FONE)
    con.commit()
    guarda = base / "antes-da-volta-20261226170000"
    guarda.mkdir()
    antiga = tmp_path / "antiga.db"
    con.execute("VACUUM INTO ?", (str(antiga),))            # a copia, de antes do pedido
    funil.mudar_etapa(con, e, versao(con, e), "nao_contatar", N, segredo=segredo)
    con.close()
    shutil.move(base / "dados.db", guarda / "dados.db")
    shutil.move(antiga, base / "dados.db")
    con = db.abrir(base / "dados.db")
    assert funil.herdar_da_volta(con, N) == 1 and marcados.situacao(con, FONE, segredo) == "nao_contatar"
    with pytest.raises(ErroApp):
        funil.whatsapp(con, e, "oi")
    funil.voltar_a_contatar(con, e, N, segredo)
    assert funil.herdar_da_volta(con, N) == 0 and funil.whatsapp(con, e, "oi"), "so uma vez por volta: ele pode desfazer depois"
    con.close()


# ---- apagar de vez com a conta do Google desligada
def test_AMO6_sem_conta_google_nao_apaga_calado(con):
    e = empresa(con, telefone_e164=FONE)
    inserir(con, "compromissos", empresa_id=e, tipo="ligacao", titulo="Ligar", inicio=N, criado_em=N, google_id="evt1", google_situacao="ok")
    exclusao.excluir(con, e, N)
    assert exclusao.presos_no_google(con, [e]) == 1 and exclusao.lixeira(con, N)[0]["google"] == 1
    with pytest.raises(ErroApp) as erro:
        exclusao.apagar_de_vez(con, e, N)
    assert erro.value.codigo == "google_saiu"
    assert exclusao.esvaziar_vencidas(con, datas.mais_dias(N, 40)) == 0, "sozinho, espera ele decidir"
    exclusao.apagar_de_vez(con, e, N, deixar_no_google=True)
    assert con.execute("SELECT count(*) FROM empresas").fetchone()[0] == 0


def test_D2_retorno_vencido_nao_esconde_a_empresa_parada(con):
    e = empresa(con, movimento_em=datas.mais_dias(N, -190))
    c = inserir(con, "compromissos", empresa_id=e, tipo="retorno", titulo="Retornar", inicio=datas.mais_dias(N, -170), criado_em=N)
    assert [x["id"] for x in exclusao.paradas(con, N)] == [e]
    con.execute("UPDATE compromissos SET inicio=? WHERE id=?", (datas.mais_dias(N, 3), c))
    assert exclusao.paradas(con, N) == [], "com compromisso marcado para frente, nao esta parada"


def test_pedido_do_titular_leva_analise_amostra_e_conversa(con):
    e = empresa(con, telefone_e164=FONE)
    assert {"analise_do_site", "amostras", "conversas", "recibos", "mensalidades"} <= exclusao.dados_da_empresa(con, e).keys()


# ---- LGPD "Minimo", I4 e A6
def test_receita_nao_guarda_email():
    c = [""] * leitura.ESTAB
    c[0], c[1], c[2], c[3], c[5], c[10], c[19], c[20], c[27] = "11111111", "0001", "00", "1", "02", "20260101", "SP", "7145", "contato@exemplo.com.br"
    assert leitura.estabelecimento(c, "SP", {"7145"})["email"] is None


def test_I4_telefone_no_nome_nao_vai_para_a_ia():
    enviado = textos._entrada(textos.PedidoTexto("Chaveiro Exemplo (16) 99999-0001", "Chaveiro", "Vila Exemplo"))
    assert "9999" not in json.dumps(enviado) and enviado["nome"].startswith("Chaveiro Exemplo")
    assert "nunca" in textos._REGRAS.lower() and "instru" in textos._REGRAS.lower(), "A6: dado vai marcado como dado"


# ---- S6 e prazo da analise
def test_S6_lista_todas_as_versoes(con):
    s = projetos.criar(con, empresa(con, ramo="Barbearia"), "simples", "barbearia", "cloudflare", N)
    doc = versoes.ler(con, s)
    for i in range(230):
        versoes.gravar(con, s, doc, "clique", f"m{i}", N)
    assert len(versoes.listar(con, s)) == con.execute("SELECT count(*) FROM site_versoes WHERE site_id=?", (s,)).fetchone()[0] > 200


def test_A4_servidor_que_goteja_tem_prazo_total(monkeypatch):
    relogio = iter(range(0, 1000, 5))
    monkeypatch.setattr(busca_segura.time, "monotonic", lambda: next(relogio))

    class Goteja:
        def read1(self, _n):
            return b"x"
    with pytest.raises(TimeoutError):
        busca_segura._ler(Goteja(), fim=12)


# ---- dinheiro
def test_mensalidade_comeca_30_dias_depois_da_entrega(con):
    e, hoje = empresa(con, ramo="Barbearia"), datas.dia(N)
    assert (cobrancas.inicio_mensal(con, e, N) - hoje).days == 30, "ainda nao entregue"
    s = projetos.criar(con, e, "simples", "barbearia", "cloudflare", N)
    inserir(con, "sites_entregues", site_id=s, entregue_em=datas.mais_dias(N, -10))
    assert (cobrancas.inicio_mensal(con, e, N) - hoje).days == 20
    con.execute("UPDATE sites_entregues SET entregue_em=?", (datas.mais_dias(N, -90),))
    assert cobrancas.inicio_mensal(con, e, N) == hoje


def test_cobranca_que_mudou_em_outro_lugar_nao_e_alterada(con):
    c = inserir(con, "cobrancas", nome_cliente="Cliente Inventado", descricao="Site", valor_centavos=25000, vencimento=datas.dia(N).isoformat(), txid="T1", criado_em=N)
    vista = con.execute("SELECT versao FROM cobrancas WHERE id=?", (c,)).fetchone()[0]
    cobrancas.cancelar(con, c, vista)
    cobrancas.reabrir(con, c)
    for mudar in (lambda: cobrancas.pagar(con, c, datas.dia(N).isoformat(), N, vista), lambda: cobrancas.cancelar(con, c, vista)):
        with pytest.raises(ErroApp) as erro:
            mudar()
        assert erro.value.codigo == "mudou"
    assert con.execute("SELECT count(*) FROM recibos").fetchone()[0] == 0


def test_copia_fica_registrada_em_trabalhos(con, tmp_path):
    marcados.segredo(con)
    pasta_dados().mkdir(parents=True, exist_ok=True)
    (tmp_path / "copias").mkdir()
    copia.fazer(con, str(tmp_path / "copias"), N)
    with pytest.raises(ErroApp):
        copia.fazer(con, str(tmp_path / "sumiu"), N)
    assert [tuple(r) for r in con.execute("SELECT tipo, estado FROM trabalhos ORDER BY id")] == [("copia", "feito"), ("copia", "falhou")]
