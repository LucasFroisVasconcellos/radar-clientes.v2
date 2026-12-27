"""Precos, proposta em PDF e a mensagem que acompanha."""
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

from radar2.erros import ErroApp
from radar2.vendas import mensagem, precos, propostas
from tests.apoio import N, banco, empresa


@pytest.fixture
def con(tmp_path):
    c = banco(tmp_path)
    yield c
    c.close()


def nova(con, ident, **k):
    t = precos.tabela(con)["completo"]
    return propostas.criar(con, ident, N, **{"site_id": None, "modelo": "completo", "total": t["preco"], "incluso": t["incluso"], "prazo_dias": t["prazo_dias"], "ajustes": t["ajustes"], "pagamento": "metade", "meu_nome": "Pessoa Inventada", "meu_contato": "(16) 90000-0000", **k})


def test_C1_tabela_inicial_e_editavel(con):
    t = precos.tabela(con)
    assert {k: (v["preco"], v["piso"], v["prazo_dias"], v["ajustes"]) for k, v in t.items()} == {"simples": (100000, 90000, 2, 1), "completo": (200000, 180000, 3, 2), "animado": (300000, 270000, 4, 2), "sistema": (400000, 360000, 10, 2)}
    assert all(1 <= len(v["incluso"]) <= 12 for v in t.values()) and con.execute("SELECT count(*) FROM tabela_precos").fetchone()[0] == 0
    precos.gravar(con, "simples", preco=20000, piso=15000, incluso=["Só isto"], prazo_dias=5, ajustes=0)
    assert precos.tabela(con)["simples"]["preco"] == 20000 and precos.tabela(con)["completo"]["preco"] == 200000
    for ruim in ({"preco": 0}, {"piso": 20001}, {"incluso": []}, {"incluso": ["x"] * 13}, {"incluso": ["x" * 161]}, {"prazo_dias": 0}, {"ajustes": 11}, {"preco": 2.5}, {"preco": True}):
        with pytest.raises(ErroApp):
            precos.gravar(con, "simples", **{"preco": 20000, "piso": 15000, "incluso": ["a"], "prazo_dias": 5, "ajustes": 0, **ruim})
    with pytest.raises(ErroApp):
        precos.gravar(con, "outro", preco=1, piso=0, incluso=["a"], prazo_dias=1, ajustes=0)


def test_E7_proposta_antiga_nao_muda(con):
    ident = empresa(con)
    um = nova(con, ident)
    antes = propostas.ler(con, um)
    assert antes["total"] == 200000 and antes["validade"] == "2027-01-01" and "Padaria Inventada" in str(antes) and antes["nao_incluso"]
    precos.gravar(con, "completo", preco=99900, piso=1, incluso=["Outra coisa"], prazo_dias=9, ajustes=9)
    con.execute("UPDATE empresas SET nome='Nome Trocado' WHERE id=?", (ident,))
    dois = nova(con, ident)
    assert propostas.ler(con, um) == antes and [p["id"] for p in propostas.listar(con, ident)] == [dois, um]
    assert con.execute("SELECT count(*) FROM eventos_empresa WHERE tipo='proposta' AND para='criada'").fetchone()[0] == 2


def test_proposta_recusa(con):
    ident = empresa(con)
    for ruim in ({"total": 0}, {"incluso": []}, {"pagamento": "fiado"}, {"meu_nome": " "}, {"modelo": "outro"}):
        with pytest.raises(ErroApp):
            nova(con, ident, **ruim)
    with pytest.raises(ErroApp):
        nova(con, 999)
    con.execute("UPDATE empresas SET etapa='nao_contatar' WHERE id=?", (ident,))
    with pytest.raises(ErroApp):
        nova(con, ident)
    assert con.execute("SELECT count(*) FROM propostas").fetchone()[0] == 0


def test_partes_nao_perdem_centavo():
    assert propostas.partes(25000, "metade") == [12500, 12500] and propostas.partes(25001, "metade") == [12501, 12500] and propostas.partes(99, "vista") == [99]


def test_E12_mensagem_da_amostra():
    link, fim = "https://x.workers.dev/barbearia-exemplo/abc", "2026-12-26T18:30:00Z"
    fazer = lambda agora=N, nome="Pessoa", minha="São Carlos", cidade="SAO CARLOS", **k: mensagem.com_amostra(nome, minha, "Barbearia Exemplo", cidade, link, fim, agora, **k)      # noqa: E731
    t = fazer(do_google=True)
    assert "Sou o Pessoa, daqui de São Carlos. Faço sites" in t and "no Google." in t and "Barbearia Exemplo" in t and f"\n{link}\n" in t
    assert "amanhã às 15h." in t and "são de exemplo" in t and "é só avisar" in t and "R$" not in t and "!" not in t
    assert "Google" not in fazer() and "Sou o Pessoa, de São Carlos." in fazer(cidade="Araraquara") and "Sou o Pessoa. Faço" in fazer(minha="")
    dono = fazer(liberou_fotos=True, do_google=True)
    assert "vocês autorizaram" in dono and "gostariam de mudar" in dono and "Google" not in dono and "de exemplo" not in dono and link in dono
    assert fazer(nome="  ") == ""
    for hora, oi in (("08:00", "Bom dia"), ("03:00", "Boa noite"), ("11:00", "Bom dia"), ("15:00", "Boa tarde"), ("21:00", "Boa noite")):      # UTC; Brasilia tem 3 horas a menos
        assert fazer(agora=f"2026-12-26T{hora}:00Z").startswith(oi), hora
    for texto in (t, dono):
        so = mensagem.sem_imagem(texto)
        assert "A imagem" in texto and "A imagem" not in so and link in so


def test_mensagem_da_proposta():
    p = mensagem.com_proposta("Pessoa", "Barbearia Exemplo", 25000, "2027-01-01")
    assert "R$ 250,00" in p and "01/01" in p


CODIGO = """
import json, sys
from pathlib import Path
from PySide6.QtGui import QGuiApplication, QImage
app = QGuiApplication([])
from radar2.documentos import pdf
pasta, p, grande = Path(sys.argv[1]), json.loads(sys.argv[2]), json.loads(sys.argv[3])
foto = pasta / "foto.png"; img = QImage(1280, 4000, QImage.Format.Format_RGB32); img.fill(0xff2255aa); img.save(str(foto))
pdf.proposta(pasta / "a.pdf", p, foto)
pdf.proposta(pasta / "b.pdf", grande, pasta / "naoexiste.png")
print("ok")
"""


def ler_pdf(arquivo):
    """Texto pelo pdftotext que vem com o Git. Lido sem as margens tem de dar o mesmo: nada saiu da area de texto."""
    programa = next(p for p in (Path(shutil.which("git")).parents[1] / "mingw64" / "bin" / "pdftotext.exe", Path(shutil.which("pdftotext") or "nao-achei")) if p.is_file())

    def texto(*margem):
        saida = subprocess.run([str(programa), *margem, "-enc", "UTF-8", str(arquivo), "-"], capture_output=True, encoding="utf-8", timeout=30, check=True).stdout
        return " ".join(unicodedata.normalize("NFKC", saida.replace("\f", " ")).split())
    folhas = re.findall(rb"/MediaBox \[\s*0 0 ([\d.]+) ([\d.]+)", arquivo.read_bytes())
    assert folhas and all(abs(float(a) - 595) < 2 and abs(float(b) - 842) < 2 for a, b in folhas)
    tudo = texto()
    assert tudo and tudo == texto("-marginl", "50", "-marginr", "50", "-margint", "50", "-marginb", "50")
    return len(folhas), tudo


def test_PDF1_PDF2(con, tmp_path):
    p = propostas.ler(con, nova(con, empresa(con)))
    grande = {**p, "empresa": "Ação Inconstitucional " * 7 + "Fim &<b>", "incluso": [f"item comprido número {n} " * 6 for n in range(12)], "total": 10_000_000}
    amb = {**os.environ, "QT_QPA_PLATFORM": "windows", "PYTHONUTF8": "1"}
    saida = subprocess.run([sys.executable, "-c", CODIGO, str(tmp_path), json.dumps(p), json.dumps(grande)], env=amb, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert saida.stdout.strip().endswith("ok"), saida.stderr[-2500:]
    paginas, texto = ler_pdf(tmp_path / "a.pdf")
    assert paginas == 1, texto
    for x in ("Proposta de site", "R$ 2.000,00", "R$ 1.000,00", "01/01/2027", "3 dias", "Pessoa Inventada", "Registro.br", *p["incluso"], *p["nao_incluso"]):
        assert " ".join(x.split()) in texto, (x, texto)
    assert b"/Subtype /Image" in (tmp_path / "a.pdf").read_bytes() and b"/Subtype /Image" not in (tmp_path / "b.pdf").read_bytes()
    _, texto = ler_pdf(tmp_path / "b.pdf")
    assert "número 11" in texto and "&<b>" in texto and "R$ 100.000,00" in texto and not list(tmp_path.glob("*.novo"))
