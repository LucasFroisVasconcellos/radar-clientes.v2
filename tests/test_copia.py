"""Copia diaria e a volta (D1): LGP1, LGP2, LGP7, zip ruim, 14 copias, pasta sumida, queda no meio. Dados inventados."""
import io
import json
import os
import zipfile

import pytest

from radar2 import segredos
from radar2.busca import servico
from radar2.config import pasta_dados
from radar2.dados import ajustes, copia, db
from radar2.empresas import funil, marcados
from radar2.erros import ErroApp
from tests.apoio import N, empresa

FONE, CHAVE = "+5516900000001", "chave-inventada-do-serper"


@pytest.fixture
def cheio(tmp_path):
    """Um app em uso: empresa, outra que pediu para nao ser contatada, uma imagem, um recibo e a base da Receita."""
    con = db.migrar(pasta_dados() / "dados.db")
    empresa(con, nome="Padaria Inventada", telefone_e164="+5516900000002")
    e = empresa(con, nome="Oficina Exemplo", telefone_e164=FONE)
    funil.mudar_etapa(con, e, 1, "nao_contatar", N, segredo=marcados.segredo(con))
    segredos.gravar("serper", CHAVE)
    for nome, texto in {"imagens/ab.png": b"figura", "recibos/recibo-1.pdf": b"pdf", "entregas/padaria/index.html": b"site"}.items():
        (pasta_dados() / nome).parent.mkdir(parents=True, exist_ok=True)
        (pasta_dados() / nome).write_bytes(texto)
    (pasta_dados() / "receita.db").write_bytes(b"base da receita")
    destino = tmp_path / "Cópias do João"
    destino.mkdir()
    yield con, destino
    con.close()


def outro_pc(tmp_path, monkeypatch, nome="outro"):
    monkeypatch.setenv("RADAR2_DADOS", str(tmp_path / nome))
    return pasta_dados()


def zipar(destino, muda):
    """Refaz o zip mexendo nas pecas."""
    with zipfile.ZipFile(destino) as z:
        pecas = {i: z.read(i) for i in z.namelist()}
    pecas = muda(pecas)
    ruim = destino.with_name("mexido.zip")
    with zipfile.ZipFile(ruim, "w") as z:
        for nome, dados in pecas.items():
            z.writestr(nome, dados)
    return ruim


def test_LGP2_o_zip_nao_tem_chave_nem_receita(cheio):
    con, destino = cheio
    arquivo = copia.fazer(con, str(destino), N)
    assert arquivo.name == "radar-copia-2026-12-25.zip" and [a.name for a in destino.iterdir()] == [arquivo.name]
    with zipfile.ZipFile(arquivo) as z:
        assert set(z.namelist()) == {"dados.db", "segredo-da-lista.json", "manifesto.json", "imagens/ab.png", "recibos/recibo-1.pdf", "entregas/padaria/index.html"}
        assert all(CHAVE.encode() not in z.read(n) and b"base da receita" not in z.read(n) for n in z.namelist())
    assert not (pasta_dados() / "copia-em-andamento.db").exists()


def test_LGP1_LGP7_voltar_em_pc_novo_devolve_tudo_menos_chaves(cheio, tmp_path, monkeypatch):
    con, destino = cheio
    arquivo = copia.fazer(con, str(destino), N)
    base = outro_pc(tmp_path, monkeypatch)
    assert copia.preparar_volta(arquivo, N) == "25/12/2026" and copia.volta_pendente() and not (base / "dados.db").exists(), "so troca na abertura"
    assert copia.terminar_volta() and not copia.volta_pendente() and not (base / "volta-pronta").exists()
    assert set(segredos.ler()) == {"hmac"} and (base / "imagens/ab.png").read_bytes() == b"figura" and (base / "recibos/recibo-1.pdf").exists() and (base / "entregas/padaria/index.html").exists()
    novo = db.migrar(base / "dados.db")
    try:
        assert [r[0] for r in novo.execute("SELECT nome FROM empresas ORDER BY id")] == ["Padaria Inventada", "Oficina Exemplo"]
        assert marcados.situacao(novo, FONE, marcados.segredo(novo)) == "nao_contatar", "o segredo voltou: a marca continua valendo"
        servico.ao_abrir(novo)
    finally:
        novo.close()


def test_voltar_guarda_o_estado_de_antes_e_continua_depois_de_uma_queda(cheio, monkeypatch):
    con, destino = cheio
    arquivo = copia.fazer(con, str(destino), N)
    con.execute("UPDATE empresas SET nome='Mudou depois' WHERE id=1")
    (pasta_dados() / "imagens/cd.png").write_bytes(b"nova")
    copia.preparar_volta(arquivo, N)
    con.close()
    trocar, vezes = os.replace, []

    def cai(de, para):
        vezes.append(de)
        if len(vezes) == quando:
            raise OSError("faltou luz")
        trocar(de, para)
    for quando in range(1, 8):
        vezes.clear()
        monkeypatch.setattr(copia.os, "replace", cai)
        try:
            copia.terminar_volta()
        except ErroApp as erro:
            assert erro.codigo == "volta_falhou" and copia.volta_pendente()
    monkeypatch.setattr(copia.os, "replace", trocar)
    copia.terminar_volta()
    base = pasta_dados()
    novo = db.migrar(base / "dados.db")
    assert novo.execute("SELECT nome FROM empresas WHERE id=1").fetchone()[0] == "Padaria Inventada"
    novo.close()
    assert (base / "imagens/ab.png").exists() and not (base / "imagens/cd.png").exists() and segredos.ler()["serper"] == CHAVE, "a chave deste PC fica"
    guarda, = base.glob("antes-da-volta-*")
    assert (guarda / "imagens/cd.png").exists()
    velho = db.abrir(guarda / "dados.db")
    assert velho.execute("SELECT nome FROM empresas WHERE id=1").fetchone()[0] == "Mudou depois"
    velho.close()


def test_zip_ruim_nao_muda_nada(cheio, tmp_path):
    con, destino = cheio
    bom = copia.fazer(con, str(destino), N)

    def manifesto(p, **muda):
        m = json.loads(p["manifesto.json"])
        return p | {"manifesto.json": json.dumps(m | muda).encode()}

    def com(p, nome, dados=b"x"):
        import hashlib
        m = json.loads(p["manifesto.json"])
        m["somas"][nome] = hashlib.sha256(dados).hexdigest()
        return p | {nome: dados, "manifesto.json": json.dumps(m).encode()}
    casos = [lambda p: p | {"dados.db": p["dados.db"][:-10] + b"0123456789"}, lambda p: com(p, "../fora.txt"), lambda p: com(p, "imagens/../../fora.txt"), lambda p: com(p, "C:/fora.txt"),
             lambda p: com(p, "imagens\\..\\..\\fora.txt"), lambda p: com(p, "segredos.bin"), lambda p: com(p, "imagens/a.png:oculto"), lambda p: com(p, "dados.db", b"nao e banco"),
             lambda p: com(p, "segredo-da-lista.json", b'{"hmac": "curto"}'), lambda p: p | {"solto.txt": b"x"}, lambda p: {k: v for k, v in p.items() if k != "manifesto.json"},
             lambda p: manifesto(p, feita_em="ontem"), lambda p: manifesto(p, somas=[]), lambda p: p | {"manifesto.json": b"[]"}, lambda p: p | {"manifesto.json": b"\xff"}]
    for n, caso in enumerate(casos):
        with pytest.raises(ErroApp) as erro:
            copia.preparar_volta(zipar(bom, caso), N)
        assert erro.value.codigo == "copia_ruim", n
    solto = tmp_path / "foto.zip"
    solto.write_bytes(b"nao sou zip")
    with pytest.raises(ErroApp):
        copia.preparar_volta(solto, N)
    assert not copia.volta_pendente() and not list(tmp_path.rglob("fora.txt")) and not (pasta_dados() / "volta-nova").exists()
    assert con.execute("SELECT count(*) FROM empresas").fetchone()[0] == 2


def test_copia_de_versao_mais_nova_diz_para_atualizar(cheio):
    con, destino = cheio
    con.execute("INSERT INTO schema_migrations VALUES(9999,'futuro','x',?)", (N,))
    with pytest.raises(ErroApp) as erro:
        copia.preparar_volta(copia.fazer(con, str(destino), N), N)
    assert erro.value.codigo != "copia_ruim" and not copia.volta_pendente()


def test_diaria_uma_por_dia_guarda_14_e_avisa_sem_a_pasta(cheio, monkeypatch):
    con, destino = cheio
    d = copia.Diaria()
    d(con, N)
    assert list(destino.iterdir()) == [], "sem pasta escolhida, nada"
    ajustes.gravar(con, "pasta_copia", copia.conferir_pasta(destino), N)
    (destino / "minhas-fotos.zip").write_bytes(b"dele")
    for n in range(1, 17):
        copia.Diaria()(con, f"2027-01-{n:02}T15:00:00Z")
    nomes = sorted(a.name for a in destino.iterdir())
    assert len(nomes) == 15 and "minhas-fotos.zip" in nomes and nomes[1] == "radar-copia-2027-01-03.zip", "so apaga copia do proprio app"
    antes = (destino / nomes[-1]).stat().st_mtime_ns
    copia.Diaria()(con, "2027-01-16T20:00:00Z")
    assert (destino / nomes[-1]).stat().st_mtime_ns == antes
    destino.rename(destino.with_name("pendrive guardado"))
    d(con, "2027-01-17T12:00:00Z")
    assert "pendrive" in d.erro
    destino.with_name("pendrive guardado").rename(destino)
    d(con, "2027-01-17T12:01:00Z")
    assert d.erro, "tenta na proxima abertura, nao a cada minuto"
    outra = copia.Diaria()
    outra(con, "2027-01-17T12:02:00Z")
    assert not outra.erro and (destino / "radar-copia-2027-01-17.zip").exists()


def test_disco_cheio_nao_estraga_a_copia_de_hoje(cheio, monkeypatch):
    con, destino = cheio
    arquivo = copia.fazer(con, str(destino), N)
    inteira = arquivo.read_bytes()

    def cheio_de_verdade(*_a):
        raise OSError(28, "disco cheio")
    monkeypatch.setattr(copia, "_passar", cheio_de_verdade)
    with pytest.raises(ErroApp) as erro:
        copia.fazer(con, str(destino), N)
    assert erro.value.codigo == "copia_falhou" and arquivo.read_bytes() == inteira and len(list(destino.iterdir())) == 1
    assert zipfile.is_zipfile(io.BytesIO(inteira))


def test_pasta_da_copia_fica_fora_da_pasta_de_dados(cheio):
    for dentro in (pasta_dados(), pasta_dados() / "imagens", pasta_dados() / "nao-existe"):
        with pytest.raises(ErroApp):
            copia.conferir_pasta(dentro)


def test_sem_o_segredo_da_lista_nao_faz_copia_que_engana(cheio):
    con, destino = cheio
    segredos.apagar(["hmac"])
    with pytest.raises(ErroApp) as erro:
        copia.fazer(con, str(destino), N)
    assert erro.value.codigo == "falta_segredo_marcados" and list(destino.iterdir()) == []
