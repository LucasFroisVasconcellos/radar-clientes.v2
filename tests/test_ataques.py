"""O que os outros testes ainda nao provavam de A2 e A8, e o caminho principal so com o teclado (QUA8)."""
import re

from radar2 import chaves, registro
from radar2.config import pasta_dados, recurso
from radar2.dados import copia, db
from radar2.erros import ErroApp
from radar2.sites import pacote, projetos, versoes
from tests.apoio import N, empresa
from tests.test_janela import rodar
from tests.test_tela_agenda import INICIO
from tests.test_tela_editor import FIM

MAU = "<img src=x onerror=alert(1)><script>alert(2)</script>"


def test_A2_todo_texto_do_app_e_texto_puro():
    """So estes tipos desenham texto. Cada uso direto diz PlainText; o resto passa por componentes que ja dizem."""
    faltam = []
    for arquivo in recurso("telas", "qml").rglob("*.qml"):
        corpo = re.sub(r"//.*", "", arquivo.read_text(encoding="utf-8"))
        assert "RichText" not in corpo and "MarkdownText" not in corpo and "StyledText" not in corpo and "AutoText" not in corpo, arquivo.name
        for m in re.finditer(r"(?<![\w.])(Text|Label|TextEdit|TextArea)\s*\{", corpo):
            if "PlainText" not in corpo[m.start():m.start() + 700]:
                faltam.append(f"{arquivo.name}: {m[1]}")
    assert faltam == []


def test_A2_nome_malicioso_no_site_e_na_tela(tmp_path):
    con = db.migrar(pasta_dados() / "dados.db")
    e = empresa(con, nome=MAU, ramo=MAU[:40], endereco=MAU)
    html = pacote.montar(versoes.ler(con, projetos.criar(con, e, "completo", "barbearia", "cloudflare", N))).html.decode()
    con.close()
    assert "<img src=x" not in html and "alert(2)</script>" not in html and "&lt;img" in html
    rodar(INICIO + f"""
con.execute("UPDATE empresas SET nome=?, ramo=?, cidade=? WHERE id=7", ({MAU!r},) * 3); ponte.empresas.atualizar(); f = na_ficha(0)
achados = [o for o in f.findChildren(QObject) if o.property("text") == {MAU!r}]; assert achados and all(o.property("implicitWidth") > 150 for o in achados), "as marcas aparecem escritas, sem virar formato"
""" + FIM)


def test_A8_chave_nao_aparece_em_nenhum_arquivo(tmp_path):
    con = db.migrar(pasta_dados() / "dados.db")
    segredos = {"serper": {"chave": "a1b2c3d4" * 5}, "gemini": {"chave": "AIzaSyInventada" + "x" * 24}, "cloudflare": {"conta": "c" * 32, "token": "token-inventado-bem-comprido-1234567890", "kv": "d" * 32}}
    for servico, campos in segredos.items():
        chaves.guardar(servico, campos)
    log = registro.iniciar()
    for campos in segredos.values():
        for valor in campos.values():
            try:
                raise ErroApp("servico_fora", valor)
            except ErroApp:
                log.exception("falhou")
    for h in log.handlers:
        h.flush()
    copia.fazer(con, str(tmp_path), N)
    con.close()
    import zipfile
    guardado = {a.name: a.read_bytes() for a in tmp_path.rglob("*") if a.is_file()}
    with zipfile.ZipFile(next(tmp_path.glob("radar-copia-*.zip"))) as z:
        guardado |= {f"zip/{n}": z.read(n) for n in z.namelist()}
    assert "segredos.bin" in guardado and any(n.endswith(".log") or "registro" in n for n in guardado)
    assert [(n, v[:6]) for n, d in guardado.items() for c in segredos.values() for v in c.values() if v.encode() in d] == []


def test_QUA8_da_busca_ao_envio_so_com_teclado():
    rodar(INICIO + """
from PySide6.QtTest import QTest
def tecla(k, m=Qt.KeyboardModifier.NoModifier): QTest.keyClick(raiz, k, m); gira(0.05)
def nome_do_foco():
    o = raiz.activeFocusItem()
    while o is not None and not o.objectName(): o = o.parentItem()
    return o.objectName() if o else ""
def ate(nome, vezes=120):
    vistos = []
    for _ in range(vezes):
        if nome_do_foco() == nome: return
        vistos.append(nome_do_foco()); tecla(Qt.Key.Key_Tab)
    raise AssertionError((nome, vistos))
def vai(letras):
    tecla(Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier); gira(0.3)
    for x in letras: QTest.keyClick(raiz, x)
    gira(0.1); tecla(Qt.Key.Key_Return); gira(0.4)
ponte.empresas.atualizar(); vai("buscar"); ate("listaEmpresas"); 
while (tecla(Qt.Key.Key_Down), tecla(Qt.Key.Key_Return), gira(0.1), ponte.empresas.escolhida["etapa"])[-1] != "base": pass
gira(0.3); ident = ponte.empresas.escolhida["id"]; assert not ponte.empresas.escolhida["temAmostra"]
ate("criarAmostra"); tecla(Qt.Key.Key_Space); gira(0.4); assert jan("novoSite").property("visible")
ate("novo-criar"); tecla(Qt.Key.Key_Space); espera(lambda: con.execute("SELECT 1 FROM sites WHERE empresa_id=?", (ident,)).fetchone()); gira(0.6)
ate("aprovar"); tecla(Qt.Key.Key_Space); gira(0.4); assert falhas[-1][0] == "tem_exemplo", "o teclado chega e a regra vale: com texto de exemplo nao aprova"
ate("enviar"); tecla(Qt.Key.Key_Space); gira(0.4); assert jan("enviarSite").property("visible"); tecla(Qt.Key.Key_Escape); gira(0.4); assert not jan("enviarSite").property("visible")
""" + FIM)
