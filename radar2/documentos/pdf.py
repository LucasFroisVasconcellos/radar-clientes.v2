"""Proposta e recibo em PDF, desenhados pelo Qt. Nao usa Chromium."""
from datetime import date
from pathlib import Path

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QTextLayout,
    QTextOption,
)

from radar2.dados import datas
from radar2.erros import ErroApp
from radar2.vendas.propostas import partes


def reais(centavos: int) -> str:
    inteiro = f"{centavos // 100:,}".replace(",", ".")
    return f"R$ {inteiro},{centavos % 100:02d}"


def recibo(destino: Path, numero: int, cliente: str, descricao: str, centavos: int, data: str, meu_nome: str = "") -> None:
    novo = destino.with_suffix(".novo")
    escritor = QPdfWriter(str(novo))
    escritor.setResolution(144)
    escritor.setTitle(f"Recibo {numero}")
    escritor.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait, QMarginsF(20, 20, 20, 20), QPageLayout.Unit.Millimeter))
    pintor = QPainter()
    if not pintor.begin(escritor):
        raise OSError("nao consegui criar o PDF")
    try:
        largura, y = escritor.width(), 0.0
        linhas = [(f"Recibo nº {numero}", 22, True), (reais(centavos), 30, True), (f"Recebi de {cliente}", 12, False),
                  (f"Referente a {descricao}", 12, False), (f"Data do pagamento: {data}", 12, False), *([(meu_nome, 12, True)] if meu_nome else []), ("Não substitui nota fiscal.", 9, False)]
        for texto, corpo, forte in linhas:
            fonte = QFont("Segoe UI", corpo)
            fonte.setBold(forte)
            pintor.setFont(fonte)
            pintor.setPen(QColor("#13203C"))
            caixa = pintor.boundingRect(QRectF(0, y, largura, 4000), Qt.TextFlag.TextWordWrap, texto)
            pintor.drawText(caixa, Qt.TextFlag.TextWordWrap, texto)     # texto puro: nunca vira HTML
            y += caixa.height() + 24
    finally:
        pintor.end()
    novo.replace(destino)


def proposta(destino: Path, p: dict, foto: Path | None = None) -> None:
    """Desenha linhas inteiras e publica o arquivo só depois de fechar o PDF."""
    novo = destino.with_suffix(".novo")
    escritor = None
    pintor = QPainter()
    try:
        escritor = QPdfWriter(str(novo))
        escritor.setResolution(144)
        escritor.setTitle("Proposta de site")
        escritor.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                          QMarginsF(20, 20, 20, 20), QPageLayout.Unit.Millimeter))
        if not pintor.begin(escritor):
            raise OSError("Não foi possível abrir o PDF.")
        largura, altura = escritor.width(), escritor.height()
        y = 0.0
        limite = altura - 65

        def rodape():
            pintor.setFont(QFont("Segoe UI", 8))
            pintor.setPen(QColor("#55637F"))
            pintor.drawText(QRectF(0, altura - 50, largura, 50), Qt.TextFlag.TextWordWrap,
                           "Domínio .com.br: cerca de R$ 40 por ano, pago por você direto ao Registro.br, no seu nome.")

        def caber(altura_linha):
            nonlocal y
            if y + altura_linha > limite:
                rodape()
                if not escritor.newPage():
                    raise OSError("Não foi possível criar outra página.")
                y = 0.0

        def texto(conteudo, corpo=9, forte=False, cor="#13203C", espaco=4):
            nonlocal y
            fonte = QFont("Segoe UI", corpo)
            fonte.setBold(forte)
            pintor.setPen(QColor(cor))
            opcao = QTextOption()
            opcao.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
            for paragrafo in str(conteudo).split("\n"):
                layout = QTextLayout(paragrafo, fonte, escritor)
                layout.setTextOption(opcao)
                layout.beginLayout()
                linhas = []
                while True:
                    linha = layout.createLine()
                    if not linha.isValid():
                        break
                    linha.setLineWidth(largura)
                    linhas.append(linha)
                layout.endLayout()
                for linha in linhas:
                    caber(linha.height())
                    linha.draw(pintor, QPointF(0, y))
                    y += linha.height()
            y += espaco

        texto("Proposta de site", 22, True, "#1B4FBF", 8)
        texto(p["empresa"], 14, True, espaco=6)
        criada = datas.dia(p["criado_em"]).strftime("%d/%m/%Y")
        validade = date.fromisoformat(p["validade"]).strftime("%d/%m/%Y")
        texto(f"Data: {criada} · Vale até {validade}", cor="#55637F", espaco=10)
        imagem = QImage(str(foto)) if foto is not None else QImage()
        if not imagem.isNull():
            altura_foto = min(65 * escritor.resolution() / 25.4, largura * imagem.height() / imagem.width())
            caber(altura_foto)
            origem = QRectF(0, 0, imagem.width(), altura_foto * imagem.width() / largura)
            pintor.drawImage(QRectF(0, y, largura, altura_foto), imagem, origem)
            y += altura_foto + 10
        texto("O que está incluso", 11, True, espaco=6)
        for item in p["incluso"]:
            texto(f"• {item}", espaco=2)
        y += 6
        texto("O que não está incluso", 11, True, espaco=6)
        for item in p["nao_incluso"]:
            texto(f"• {item}", espaco=2)
        y += 8
        texto(reais(p["total"]), 24, True, "#1B4FBF", 6)
        texto(p["forma_pagamento"])
        parcelas = partes(p["total"], p["pagamento"])
        if p["pagamento"] == "metade":
            texto(f"Entrada: {reais(parcelas[0])}. Com o site pronto e aprovado: {reais(parcelas[1])}.")
        inicio = "do pagamento da entrada" if p["pagamento"] == "metade" else "do pagamento"
        texto(f"Pronto em até {p['prazo_dias']} dia{'s' if p['prazo_dias'] != 1 else ''}, a contar {inicio} e da chegada do material: fotos, textos e contatos")
        texto(f"Rodadas de ajuste: {p['ajustes']}{'. Em cada uma, você manda de uma vez tudo o que quer mudar' if p['ajustes'] else ''}", espaco=8)
        texto(p["meu_nome"], forte=True)
        texto(p["meu_contato"], cor="#55637F")
        rodape()
        if not pintor.end():
            raise OSError("Não foi possível terminar o PDF.")
        escritor = None
        novo.replace(destino)
    except Exception as erro:
        if pintor.isActive():
            pintor.end()
        escritor = None
        novo.unlink(missing_ok=True)
        raise ErroApp("pdf_falhou", "Não foi possível salvar a proposta. Confira a pasta e tente novamente.") from erro
