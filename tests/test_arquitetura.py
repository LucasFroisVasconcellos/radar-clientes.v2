"""O codigo segue a arquitetura escrita em docs/arquitetura.md."""
import ast
import inspect
import io
import re
from contextlib import closing
from pathlib import Path

import pytest
from PIL import Image

from radar2 import rede
from radar2.busca import servico
from radar2.config import pasta_dados
from radar2.dados import copia, db, trabalhos
from radar2.empresas import analise, funil, repositorio
from radar2.erros import ErroApp
from radar2.receita import importar
from radar2.sites import amostra, imagens
from radar2.vendas import precos
from tests.apoio import SEGREDO, N, banco, empresa
from tests.receita_falsa import BASE, Controle, Receita, carregar, linha_csv
from tests.test_conferencia import LUGAR

RAIZ = Path(__file__).parents[1]
DEPOIS = "2027-01-10T12:00:00Z"


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


# ---- a ficha mostra de onde veio cada dado e quando
def test_origem_de_cada_dado_e_quando(con):
    ident = servico._guardar_lugar(con, {**LUGAR, "telefone_e164": "+5516999990001", "endereco": "Rua A, 1"}, servico.Pedido("SP", "Vila Exemplo", "", "Oficina", 20), N, SEGREDO)
    origem = {o["campo"]: (o["fonte"], o["quando"]) for o in repositorio.origens(con, ident)}
    assert origem["telefone"] == origem["nome"] == ("Google", N) and "site" not in origem, "so o que a ficha tem"
    versao = con.execute("SELECT versao FROM empresas WHERE id=?", (ident,)).fetchone()[0]
    repositorio.editar(con, ident, versao, {"endereco": "Rua B, 2"}, DEPOIS, SEGREDO)
    servico._guardar_lugar(con, {**LUGAR, "telefone_e164": "+5516999990001", "endereco": "Rua A, 1", "nota": 4.9}, servico.Pedido("SP", "Vila Exemplo", "", "Oficina", 20), DEPOIS, SEGREDO)
    origem = {o["campo"]: (o["fonte"], o["quando"]) for o in repositorio.origens(con, ident)}
    assert origem["endereco"] == ("digitado por você", DEPOIS) and origem["nota"] == ("Google", DEPOIS) and origem["telefone"] == ("Google", N)
    mao = repositorio.cadastrar(con, {"nome": "Feita à mão", "cidade": "Vila Exemplo"}, N, SEGREDO)
    assert {o["fonte"] for o in repositorio.origens(con, mao)} == {"digitado por você"}


# ---- zero ou mais de um codigo, o app pergunta
def test_cidade_com_nome_repetido_na_receita_vira_pergunta():
    with closing(db.migrar(pasta_dados() / "dados.db")) as con:
        s = Receita(Municipios=[*BASE["Municipios"], linha_csv(("9999", "SAO CARLOS"))])
        duvida, = carregar(con, s)["perguntar"]
        assert [o["id"] for o in duvida["opcoes"]] == ["todas", "7079", "9999"], "a primeira resposta nao perde empresa: o estado de cada uma resolve"
        assert not [n for n, _ in s.baixados if n.startswith("Estab")], "pergunta antes de baixar os grandes"
        with closing(importar.abrir()) as r:
            importar.responder(r, "SP", "São Carlos", "todas")
            assert importar.pedido(r)["cidades"][0]["codigos"] == ["7079", "9999"]
        assert importar.executar(Controle(con), pedir=s) == {"pronta": 4}


# ---- a prova do link dura ate 60 s
def test_prova_do_link_nunca_passa_de_60_segundos():
    agora = [0.0]

    def lenta(*_a, prazo, **_k):
        agora[0] += 2 * prazo             # o pior caso: o tempo de conectar e o de responder, inteiros
        raise ErroApp("sem_internet")
    assert not amostra._provar("https://x/a/1", "x", b"", lenta, lambda s: agora.__setitem__(0, agora[0] + s), False, relogio=lambda: agora[0])
    assert 50 <= agora[0] <= 60


# ---- 10 s para conectar, 30 s para responder, 120 s para imagem; 3 repeticoes
def test_tempos_e_repeticoes_da_rede():
    prazos, repetir = [], []
    for p in (RAIZ / "radar2").rglob("*.py"):
        for no in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(no, ast.Call):
                for k in no.keywords:
                    if k.arg == "prazo" and isinstance(k.value, ast.Constant):
                        prazos.append((p.name, k.value.value))
                    if k.arg == "repetir":
                        repetir.append(p.name)
    assert {v for _, v in prazos} <= {30, 120}, prazos
    assert set(repetir) <= {"amostra.py"}, "so a prova do link repete por conta propria"
    assert inspect.signature(rede.pedir).parameters["repetir"].default == 3


def test_so_duas_portas_para_a_rede():
    """`rede.py` para os servicos, `busca_segura.py` para site de empresa. Os outros so escutam neste computador."""
    usa = {p.name for p in (RAIZ / "radar2").rglob("*.py") if re.search(r"^\s*(import socket|from socket)|getaddrinfo", p.read_text(encoding="utf-8"), re.M)}
    assert usa <= {"rede.py", "busca_segura.py"}, usa


# ---- o contrato das pontes
def pontes():
    import importlib

    from PySide6.QtCore import QObject
    for p in sorted((RAIZ / "radar2" / "telas").glob("ponte_*.py")):
        modulo = importlib.import_module(f"radar2.telas.{p.stem}")
        for nome, classe in vars(modulo).items():
            if nome.startswith("Ponte") and nome != "Ponte" and issubclass(classe, QObject) and classe.__module__ == modulo.__name__:
                yield nome, classe


def test_toda_ponte_tem_ocupado_aviso_e_falhou():
    vistas = 0
    for nome, classe in pontes():
        meta = classe.staticMetaObject
        assert meta.property(meta.indexOfProperty("ocupado")).typeName() == "bool", nome
        sinais = {bytes(meta.method(i).methodSignature()).decode() for i in range(meta.methodCount())}
        assert {"aviso(QString)", "falhou(QString,QString)"} <= sinais, nome
        vistas += 1
    assert vistas >= 13


def test_lista_que_pode_crescer_e_modelo():
    grandes = {"PonteReceita": ["modeloNovos"], "PonteDinheiro": ["modeloCobrancas", "modeloIndicacoes", "modeloClientes"], "PonteAgenda": ["modeloGrupos"], "PonteDados": ["modeloLixeira"],
               "PonteAjustes": ["modeloBloqueadas"], "PonteEditor": ["modeloSites", "modeloVersoes"]}
    classes = dict(pontes())
    for ponte, nomes in grandes.items():
        meta = classes[ponte].staticMetaObject
        for nome in nomes:
            i = meta.indexOfProperty(nome)
            assert i >= 0 and "QObject" in meta.property(i).typeName(), (ponte, nome)
        for velha in ("linhas", "indicacoes", "grupos", "lixeira", "bloqueadas", "sites", "versoes", "paradas"):
            assert meta.indexOfProperty(velha) < 0, (ponte, velha)


def test_ponte_nao_decide_sobre_preco_etapa_ou_prazo():
    proibidos = {"etapa", "piso", "expira_em", "amostra_ate", "inicio", "proximo"}
    achados = []
    for p in (RAIZ / "radar2" / "telas").glob("ponte*.py"):
        for no in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            for parte in ast.walk(no.test) if isinstance(no, ast.If | ast.IfExp) else ast.walk(no) if isinstance(no, ast.Compare) else ():
                if isinstance(parte, ast.Compare):
                    nomes = {x.id for x in ast.walk(parte) if isinstance(x, ast.Name)} | {x.slice.value for x in ast.walk(parte) if isinstance(x, ast.Subscript) and isinstance(x.slice, ast.Constant)}
                    if nomes & proibidos:
                        achados.append(f"{p.name}:{parte.lineno}")
    assert not achados, sorted(set(achados))


def test_as_regras_que_sairam_das_pontes(con):
    assert [funil.o_que_pede("base", x) for x in ("base", "agendado", "convertido", "perdido", "nao_contatar", "abordado")] == ["nada", "dado", "dado", "dado", "confirmar", "muda"]
    assert precos.abaixo_do_piso(con, "simples", 89999) == 90000 and precos.abaixo_do_piso(con, "simples", 90000) == 0 and precos.abaixo_do_piso(con, "", 1) == 0


# ---- trabalho longo guarda o progresso, para a cada lote e tem "Continuar"
def test_copia_para_no_meio_e_nao_deixa_resto(con, tmp_path):
    destino = tmp_path / "copias"
    destino.mkdir()

    class Para(Exception):
        pass

    def passo(p):
        assert p["total"] >= 1
        raise Para
    with pytest.raises(Para):
        copia.gravar(con, str(destino), N, passo)
    assert list(destino.iterdir()) == [] and not (pasta_dados() / "copia-em-andamento.db").exists()
    copia.fazer(con, str(destino), N)
    assert '"total"' in con.execute("SELECT progresso FROM trabalhos WHERE tipo='copia'").fetchone()[0]


def test_conferencia_de_sites_continua_so_com_os_que_faltam(con):
    ids = [empresa(con, nome=f"Loja {n}", site=f"https://loja{n}.exemplo.com", telefone_e164=f"+551699999000{n}") for n in range(1, 4)]
    t = trabalhos.comecar(con, "analise", N)

    class C:
        def passo(self, p):
            trabalhos.anotar(con, t, p, N)
            if p["feitos"] == 1:
                raise InterruptedError
    with pytest.raises(InterruptedError):
        analise.varias(C(), con, ids, olhar=lambda *_a, **_k: analise._resposta("bom", abre="sim"), internet=lambda: True, agora=lambda: N, juntos=1)
    trabalhos.ao_abrir(con, N)
    assert len(analise.continuavel(con)) == 2 and set(analise.continuavel(con)) < set(ids)


# ---- textos
def test_privacidade_tem_canal_prazos_e_dados_fora_do_brasil():
    texto = (RAIZ / "docs" / "seguranca-e-privacidade.md").read_text(encoding="utf-8")
    assert all(x in texto for x in ("## Canal", "15 dias", "## Dados fora do Brasil"))


# ---- disco cheio mantem a versao anterior e avisa
def test_disco_cheio_mantem_a_versao_e_avisa(con):
    con.execute("CREATE TABLE cheia(x)")
    con.execute("INSERT INTO cheia VALUES('antes')")
    con.execute(f"PRAGMA max_page_count={con.execute('PRAGMA page_count').fetchone()[0]}")
    with pytest.raises(ErroApp) as erro, db.escrita(con):
        con.execute("UPDATE cheia SET x='depois'")
        con.execute("INSERT INTO cheia VALUES(zeroblob(5000000))")
    assert erro.value.codigo == "sem_espaco" and "disco" in erro.value.mensagem
    assert not con.in_transaction and [r[0] for r in con.execute("SELECT x FROM cheia")] == ["antes"]


def test_disco_cheio_ao_guardar_imagem_avisa(con, monkeypatch):
    def cheio(*_a):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(Path, "write_bytes", cheio)
    b = io.BytesIO()
    Image.new("RGB", (40, 30)).save(b, "PNG")
    with pytest.raises(ErroApp) as erro:
        imagens.guardar(con, b.getvalue(), "cloudflare", N)
    assert erro.value.codigo == "sem_espaco" and not con.execute("SELECT 1 FROM imagens").fetchone()
