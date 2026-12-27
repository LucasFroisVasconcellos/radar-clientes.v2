"""Enviar ao cliente pelo QML de verdade: amostra, foto e proposta. Nuvem falsa; o Chromium fica em test_painel.py."""
from tests.test_janela import rodar
from tests.test_tela_editor import COM, FIM

INICIO = COM + """
import tests.test_amostra as T
from radar2.dados import ajustes, datas
from radar2.sites import amostra
from radar2.telas import ponte_envio
env, nuvem = ponte.envio, T.Nuvem()
env.falhou.connect(lambda c, m: falhas.append((c, m)))
ponte_envio.acesso = lambda: T.ACESSO
for f in (amostra.publicar, amostra.tirar, amostra.tirar_bloqueadas, amostra.aberturas): f.__kwdefaults__["pedir"] = nuvem
amostra.publicar.__kwdefaults__["dormir"] = lambda s: None
recados = []; ponte.aviso.connect(lambda t, d: recados.append(t))
pedidos = []; env.fotografar.connect(lambda p: pedidos.append(p))
def fotografa(certo=True):
    if certo: open(pedidos[-1]["destino"], "wb").write(T.foto())
    env.fotografada(certo, False)
def espera(como, s=6):
    fim = time.monotonic() + s
    while not como() and time.monotonic() < fim: gira(0.05)
    assert como(), (falhas, recados)
def sim(): gira(0.2); acha(raiz.findChild(QObject, "confirmar").property("contentItem"), "sim").acionado.emit(); gira(0.1)
cria()
"""


def test_publicar_copiar_e_tirar_do_ar():
    rodar(INICIO + """
acha(raiz.contentItem(), "enviar").acionado.emit(); gira(0.4)
janela_envio = raiz.findChild(QObject, "enviarSite"); assert janela_envio.property("visible"); dentro = janela_envio.property("contentItem")
assert not acha(dentro, "copiarLink").property("visible") and "Ainda não" in acha(dentro, "textoAmostra").property("text")
acha(dentro, "publicar").acionado.emit(); gira(0.1); assert falhas[-1][0] == "falta_ajuste"
ajustes.gravar(con, "meu_worker", T.WORKER, db.agora()); ajustes.gravar(con, "meu_nome", "Pessoa", db.agora())
acha(dentro, "publicar").acionado.emit(); assert not nuvem.pedidos, "publicou sem confirmar"
sim(); assert pedidos[-1]["endereco"].endswith("amostra?foto=1") and pedidos[-1]["alturaMaxima"] == 630 and not nuvem.pedidos
env.publicar(); assert falhas[-1][0] == "ja_rodando"
fotografa(); espera(lambda: env.amostra["estado"] == "no_ar")
assert len(nuvem.kv) == 2 and [p[0] for p in nuvem.pedidos] == ["PUT", "PUT"], "AMO8"
link = env.amostra["link"]; codigo = link.rsplit("/", 1)[1]; assert link.startswith(f"https://{T.WORKER}/") and link.split("/")[3] not in ("", "a") and len(codigo) == 22, link
assert acha(dentro, "copiarLink").property("visible") and link in acha(dentro, "mensagemAmostra").property("text") and "amanhã às" in acha(dentro, "mensagemAmostra").property("text")
acha(dentro, "copiarLink").acionado.emit(); assert app.clipboard().text() == link
aberto = []; ponte.empresas.abrir_fora = lambda u, **k: aberto.append(u)
zap = lambda: (acha(dentro, "whatsappAmostra").acionado.emit(), gira(0.1))
con.execute("UPDATE empresas SET telefone_e164=NULL WHERE id=7"); antes = len(pedidos); zap(); assert falhas[-1][0] == "sem_telefone" and len(pedidos) == antes and not env.ocupado
con.execute("UPDATE empresas SET telefone_e164='+5516900000000' WHERE id=7")
acha(dentro, "mensagemAmostra").setProperty("text", acha(dentro, "mensagemAmostra").property("text") + " Do meu jeito")
app.clipboard().clear(); zap(); assert pedidos[-1]["escala"] == 2 and pedidos[-1]["largura"] == 390 and pedidos[-1]["endereco"].endswith("amostra?foto=1") and not aberto, "abre so com a imagem pronta"
env.abrirWhatsapp("de novo"); assert falhas[-1][0] == "ja_rodando"
fotografa(); assert len(aberto) == 1 and codigo in aberto[0] and "imagem" in aberto[0] and "jeito" in aberto[0] and app.clipboard().image().width() == 1280 and "Ctrl+V" in recados[-1] and not env.ocupado
assert "Do meu jeito" in acha(dentro, "mensagemAmostra").property("text"), "perdeu o texto dele"
zap(); fotografa(False); assert len(aberto) == 2 and codigo in aberto[1] and "imagem" not in aberto[1] and "só com o texto" in recados[-1]
ajustes.gravar(con, "meu_nome", "", db.agora()); env.atualizar(); gira(0.1)
assert acha(dentro, "faltaNome").property("visible") and not acha(dentro, "mensagemAmostra").property("visible") and not acha(dentro, "whatsappAmostra").property("visible")
env.abrirWhatsapp("oi"); assert falhas[-1][0] == "falta_ajuste" and len(aberto) == 2
ajustes.gravar(con, "meu_nome", "Pessoa", db.agora()); env.atualizar(); gira(0.1)
assert any(s["amostra"].startswith("No ar até amanhã") for s in ed.sites)
# renovar, com a foto que falhou: publica mesmo assim e diz (FOT2)
env.publicar(); sim(); fotografa(False); espera(lambda: not env.ocupado)
assert env.amostra["link"] == link and "sem a foto" in recados[-1] and "print" in recados[-1] and con.execute("SELECT renovacoes FROM amostras").fetchone()[0] == 1
nuvem.kv["c:" + codigo] = {"valor": b"3"}; ponte_envio.cuidar(con, db.agora()); env.atualizar(); assert "Cerca de 3 aberturas" in env.amostra["texto"]
con.execute("UPDATE amostras SET aberturas=99"); env.atualizar(); assert "99 aberturas ou mais" in env.amostra["texto"], env.amostra["texto"]
env.tirar(); sim(); espera(lambda: env.amostra["estado"] == "nenhuma"); assert not nuvem.kv
# o erro fica escrito na janela, e some na proxima tentativa
nuvem.falha, nuvem.erro = ("PUT", "a:"), "sem_internet"
env.publicar(); sim(); fotografa(); espera(lambda: not env.ocupado and env.erro)
assert acha(dentro, "erroAmostra").property("visible") and env.erro in acha(dentro, "erroAmostra").property("text") and env.amostra["estado"] == "nenhuma"
nuvem.falha = None; env.publicar(); sim(); assert not env.erro; fotografa(); espera(lambda: env.amostra["estado"] == "no_ar"); assert not acha(dentro, "erroAmostra").property("visible")
""" + FIM)


def test_nao_contatar_tira_do_ar_na_hora_e_o_relogio_repete():
    rodar(INICIO + """
ajustes.gravar(con, "meu_worker", T.WORKER, db.agora())
env.publicar(); sim(); fotografa(); espera(lambda: env.amostra["estado"] == "no_ar")
nuvem.falha, nuvem.erro = ("DELETE", "a:"), "sem_internet"
ponte.empresas.mudarEtapa(7, "nao_contatar"); sim(); espera(lambda: any("ainda está no ar" in m for _, m in falhas))
nuvem.falha = None
ponte.ligar_relogio(); espera(lambda: not nuvem.kv); ponte._relogio.parar(); gira(0.3)
assert con.execute("SELECT count(*) FROM amostras WHERE retirada_em IS NULL").fetchone()[0] == 0
env.publicar(); assert falhas[-1][0] == "nao_contatar"
""" + FIM)


def test_foto_uma_so_e_copiar():
    rodar(INICIO + """
env.tirarFoto("celular"); env.tirarFoto("celular"); assert len(pedidos) == 1 and pedidos[0]["largura"] == 390, "FOT3"
fotografa(); assert [f["tem"] for f in env.fotos] == [False, True] and not env.ocupado
env.copiarFoto("celular"); assert app.clipboard().image().width() == 1280
env.copiarFoto("computador"); assert falhas[-1][1] == "Tire a foto antes."
from PySide6.QtCore import QUrl
env.salvarFoto("celular", QUrl.fromLocalFile(str(pasta_dados() / "copia.png"))); assert (pasta_dados() / "copia.png").is_file()
env.salvarFoto("celular", QUrl("https://x.com/a.png")); assert falhas[-1][0] == "arquivo_invalido"
env.tirarFoto("computador"); fotografa(False); assert "Não consegui" in recados[-1] and [f["tem"] for f in env.fotos] == [False, True]
env.tirarFoto("computador"); raiz.setProperty("atual", 0); gira(0.3); assert not env.ocupado, "sair no meio solta"
""" + FIM)


def test_E5_previa_do_link_sem_foto_nao_autorizada():
    rodar(INICIO + """
import urllib.request
from radar2.sites import imagens
sha = imagens.guardar(con, T.foto(cor="#aa1122"), "foto_empresa", db.agora())
ed.mudar([{"op": "imagem", "id": parte("capa")["id"], "sha256": sha}])
ajustes.gravar(con, "meu_worker", T.WORKER, db.agora())
assert env.amostra["fotosDaEmpresa"] == 1 and not env.amostra["autorizadas"]
env.publicar(); sim(); pagina = lambda: urllib.request.urlopen(pedidos[-1]["endereco"]).read().decode()
assert sha not in pagina(); fotografa(); espera(lambda: not env.ocupado); assert "sem o ok do dono" in recados[-1].lower()
env.autorizarFotos(True); assert env.amostra["autorizadas"]
env.publicar(); sim(); assert sha in pagina(); fotografa(); espera(lambda: not env.ocupado); assert "autoriza" not in recados[-1]
""" + FIM)


def test_proposta_pela_ficha():
    rodar(INICIO + """
raiz.setProperty("atual", 1); gira(0.3); ponte.empresas.escolher(7); gira(0.2)
acha(raiz.contentItem(), "novaProposta").acionado.emit(); gira(0.4)
jan = raiz.findChild(QObject, "proposta"); assert jan.property("visible"); dentro = jan.property("contentItem")
assert acha(dentro, "proposta-total").property("texto") == "2.000,00"
criar = lambda: (acha(dentro, "proposta-criar").acionado.emit(), gira(0.3))
criar(); assert falhas[-1][0] == "falta_ajuste"
ajustes.gravar(con, "meu_nome", "Pessoa Inventada", db.agora())
acha(dentro, "proposta-total").setProperty("texto", "1.500,00"); criar()
assert con.execute("SELECT count(*) FROM propostas").fetchone()[0] == 0, "abaixo do piso pergunta"
sim(); espera(lambda: jan.property("pronta")); assert "1.500,00" in jan.property("title") and "1.500,00" in acha(dentro, "mensagemProposta").property("text")
arquivo = pasta_dados() / "propostas" / "proposta-1.pdf"; assert arquivo.read_bytes().startswith(b"%PDF")
antes = arquivo.read_bytes(); env.verProposta(1); assert arquivo.read_bytes() == antes
jan.close(); gira(0.3); assert ponte.empresas.escolhida["proposta"] == "R$ 1.500,00" and len(env.propostas(7)) == 1
""" + FIM)
