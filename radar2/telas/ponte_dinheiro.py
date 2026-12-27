"""Ponte do dinheiro: Pix, cobrancas, mensalidades, recibos, metas, indicacoes e precos."""
import base64
import hashlib
import hmac
import json
import secrets
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage

from radar2 import chaves
from radar2.config import pasta_dados
from radar2.dados import ajustes, datas, db, dinheiro
from radar2.documentos import pdf
from radar2.empresas import marcados
from radar2.erros import ErroApp
from radar2.sites import projetos
from radar2.telas.modelo_lista import ListaViva
from radar2.telas.ponte import Ponte, arquivo_local, protegido
from radar2.vendas import cobrancas, indicacoes, metas, pix, precos, propostas, qr

_LISTAS = ("abertas", "pagas", "canceladas", "mensais")
_PAGAR = {"metade": "Metade agora e metade na entrega", "vista": "Tudo de uma vez", "mensal": "Mensalidade"}
_MENSAL = {"simples": 3000, "completo": 3000, "animado": 3000, "sistema": 5000}      # C1


def _hoje() -> date:
    return datas.dia(db.agora())


def _reais(texto) -> int:
    if not (valor := dinheiro.ler(str(texto))):
        raise ErroApp("falta_dado", "Confira o valor. Exemplo: 250,00.")
    return valor


def _so_numero(centavos: int) -> str:
    return dinheiro.escrever(centavos).removeprefix("R$").strip()


def _dia(texto, passado: bool = False) -> str:
    if (quando := datas.do_texto(str(texto), _hoje(), passado)) is None:
        raise ErroApp("falta_dado", "Confira o dia. Exemplo: 28/12.")
    return quando.isoformat()


def completar(con, agora: str) -> None:
    """Item do relogio: as mensalidades que venceram enquanto o app estava fechado."""
    cobrancas.completar(con, agora)


class PonteDinheiro(Ponte):
    mudou = Signal()
    clientesMudou = Signal()
    pedirCobranca = Signal("QVariantMap")
    mostrar = Signal("QVariantMap")
    pedirIndicacao = Signal("QVariantMap")

    def __init__(self, pai=None):
        super().__init__(pai)
        self._lista, self._codigo, self._vistas, self._indicada = "abertas", "", {}, 0
        self._modelo_cobrancas = ListaViva(lambda: self.linhas, self.mudou, self)
        self._modelo_indicacoes = ListaViva(lambda: self.indicacoes, self.mudou, self)
        self._modelo_clientes = ListaViva(self._clientes, self.clientesMudou, self)

    def atualizar(self) -> None:
        self.mudou.emit()

    def _mudou_tudo(self) -> None:
        self.mudou.emit()
        if self._app:
            self._app.inicio.atualizar()

    # ---- Pix
    def _marca(self) -> str:
        """Muda quando a chave muda: ai o Pix de teste tem de ser feito de novo. Nao revela a chave."""
        dados = json.dumps(chaves.ler_pix(), sort_keys=True).encode()
        return hmac.new(marcados.segredo(self.con), dados, hashlib.sha256).hexdigest()

    @Property(str, notify=mudou)
    def pix(self) -> str:
        try:
            if chaves.ler_pix() is None:
                return "sem_chave"
            return "pronto" if hmac.compare_digest(ajustes.ler(self.con, "pix_testado"), self._marca()) else "sem_teste"
        except ErroApp:
            return "sem_chave"

    def _exigir_pix(self) -> None:
        if (estado := self.pix) != "pronto":
            raise ErroApp("falta_pix", "Guarde a sua chave Pix em Ajustes, aba Chaves." if estado == "sem_chave" else "Faça antes o Pix de teste, em Cobranças.")

    def _pagavel(self, centavos: int, txid: str) -> dict:
        p = chaves.ler_pix()
        if p is None:
            raise ErroApp("falta_pix", "Guarde a sua chave Pix em Ajustes, aba Chaves.")
        self._codigo = pix.copia_e_cola(p["chave"], p["nome"], p["cidade"], centavos, txid)
        return {"codigo": self._codigo, "qr": "data:image/png;base64," + base64.b64encode(qr.png(self._codigo, 6)).decode(), "quemRecebe": p["nome"]}

    @Slot()
    @protegido
    def testarPix(self) -> None:
        self.mostrar.emit({"id": 0, "titulo": "Pix de teste", "valor": dinheiro.escrever(1), "situacao": "teste", **self._pagavel(1, "TESTE")})

    @Slot()
    @protegido
    def pixCaiu(self) -> None:
        """So ele sabe se o dinheiro caiu: o app nao tem como ver."""
        ajustes.gravar(self.con, "pix_testado", self._marca(), db.agora())
        self.mudou.emit()
        self.avisar("Pix conferido. As cobranças estão liberadas.")

    @Slot()
    def copiarCodigo(self) -> None:
        QGuiApplication.clipboard().setText(self._codigo)
        self.avisar("Código Pix copiado.")

    @Slot()
    @protegido
    def copiarQr(self) -> None:
        QGuiApplication.clipboard().setImage(QImage.fromData(qr.png(self._codigo)))
        self.avisar("QR Code copiado. Cole na conversa.")

    # ---- listas
    lista = Property(str, lambda s: s._lista, notify=mudou)

    @Slot(str)
    def ver(self, lista: str) -> None:
        if lista in _LISTAS:
            self._lista = lista
            self.mudou.emit()

    def _linha(self, c: dict) -> dict:
        hoje = _hoje()
        if c["situacao"] == "paga":
            quando = f"Paga {datas.dia_curto(date.fromisoformat(c['paga_em']), hoje)}, recibo {c['recibo_numero']}"
        else:
            dia = datas.dia_curto(date.fromisoformat(c["vencimento"]), hoje)
            quando = f"Venceu {dia}" if c["atrasada"] else "Cancelada" if c["situacao"] == "cancelada" else f"Vence {dia}"
        return {"id": c["id"], "nome": c["nome_cliente"], "detalhe": c["descricao"], "valor": dinheiro.escrever(c["valor_centavos"]), "quando": quando, "alerta": c["atrasada"], "situacao": c["situacao"]}

    modeloCobrancas = Property(QObject, lambda s: s._modelo_cobrancas.ler(), constant=True)
    modeloIndicacoes = Property(QObject, lambda s: s._modelo_indicacoes.ler(), constant=True)
    modeloClientes = Property(QObject, lambda s: s._modelo_clientes.ler(), notify=clientesMudou)

    @property
    def linhas(self) -> list[dict]:
        if self._lista == "mensais":
            return [{"id": m["id"], "nome": m["nome_cliente"], "detalhe": f"Todo dia {m['dia']}", "valor": dinheiro.escrever(m["valor_centavos"]), "quando": "por mês", "alerta": False, "situacao": "mensal"} for m in cobrancas.mensais(self.con)]
        return [self._linha(c) for c in cobrancas.listar(self.con, self._lista, db.agora())]

    @Property(str, notify=mudou)
    def total(self) -> str:
        if self._lista == "mensais":
            soma = sum(m["valor_centavos"] for m in cobrancas.mensais(self.con))
            return f"{dinheiro.escrever(soma)} por mês" if soma else ""
        soma = sum(c["valor_centavos"] for c in cobrancas.listar(self.con, self._lista, db.agora()))
        return f"Total: {dinheiro.escrever(soma)}" if soma and self._lista != "canceladas" else ""

    @Slot(int, result="QVariantList")
    def daEmpresa(self, empresa: int) -> list[dict]:
        return [self._linha(c) for c in cobrancas.da_empresa(self.con, empresa, db.agora())]

    # ---- criar
    formas = Property("QVariantList", lambda _s: [{"id": k, "nome": v} for k, v in _PAGAR.items()], constant=True)

    def _modelo(self, empresa: int) -> str:
        site = projetos.da_empresa(self.con, empresa) if empresa else None
        return projetos.ficha(self.con, site)["modelo"] if site else ""

    @Slot(int, str)
    @protegido
    def nova(self, empresa: int, valor: str = "") -> None:
        """empresa 0: cliente escrito a mao."""
        self._exigir_pix()
        e = self.con.execute("SELECT nome FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa,)).fetchone() if empresa else None
        modelo, hoje = self._modelo(empresa if e else 0), _hoje()
        proposta = next(iter(propostas.listar(self.con, empresa)), None) if e else None
        valor = valor or (_so_numero(proposta["total"]) if proposta else "")
        nome = precos.PADRAO[modelo]["nome"] if modelo else ""
        prazo = precos.tabela(self.con)[modelo or "completo"]["prazo_dias"]
        self.pedirCobranca.emit({"pedido": secrets.token_hex(16), "empresa": empresa if e else 0, "nome": e["nome"] if e else "", "valor": valor, "descricao": f"Site {nome}".strip(),
                                 "mensal": _so_numero(_MENSAL[modelo or "completo"]), "dia1": f"{hoje:%d/%m}", "dia2": f"{hoje + timedelta(days=prazo):%d/%m}", "comeca": f"{(comeca := cobrancas.inicio_mensal(self.con, empresa if e else None, db.agora())):%d/%m/%Y}", "diaMes": str(min(comeca.day, 28))})

    @Slot("QVariantMap", result=bool)
    @protegido
    def criar(self, d: dict):
        """Devolve se a janela pode fechar."""
        self._exigir_pix()
        texto = lambda c: str(d.get(c, "")).strip()      # noqa: E731
        empresa, valor = int(d.get("empresa") or 0) or None, _reais(texto("valor"))
        if texto("forma") == "mensal":
            if not texto("diaMes").isdecimal():
                raise ErroApp("falta_dado", "O dia do vencimento vai de 1 a 28.")
            cobrancas.criar_mensal(self.con, db.agora(), valor=valor, dia=int(texto("diaMes")[:3]), inicio=_dia(texto("comeca")), empresa_id=empresa, nome_cliente=texto("nome"))
            cobrancas.completar(self.con, db.agora())
            self._feita("Mensalidade criada. A cobrança aparece no dia do vencimento.")
            return
        dias = [_dia(texto("dia1"))] + ([_dia(texto("dia2"))] if texto("forma") == "metade" else [])
        extra = {"pedido": texto("pedido"), "total": valor, "pagamento": texto("forma"), "vencimentos": dias, "descricao": texto("descricao"), "empresa_id": empresa, "nome_cliente": texto("nome")}
        if piso := precos.abaixo_do_piso(self.con, self._modelo(empresa or 0), valor):
            self.confirmar("Preço abaixo do seu mínimo", f"Seu mínimo para este modelo é {dinheiro.escrever(piso)}. A cobrança está com {dinheiro.escrever(valor)}.", "Cobrar assim mesmo", lambda: self._criar(extra))
            return
        if not self._criar(extra):
            return False

    @protegido
    def _criar(self, extra: dict) -> None:
        ids = cobrancas.criar(self.con, db.agora(), **extra)
        self._feita("Cobrança criada." if len(ids) == 1 else "As duas cobranças foram criadas.")
        self.abrir(ids[0])

    def _feita(self, texto: str) -> None:
        self._mudou_tudo()
        if self._app:
            self._app.empresas.atualizar()
        self.avisar(texto)

    # ---- uma cobranca
    @Slot(int)
    @protegido
    def abrir(self, ident: int) -> None:
        agora = db.agora()
        c = cobrancas.ler(self.con, ident, agora)
        self._vistas[ident], extra = c["versao"], {}
        if c["situacao"] == "aberta":
            self._exigir_pix()
            extra = {**self._pagavel(c["valor_centavos"], c["txid"]), "mensagem": cobrancas.mensagem(c, ajustes.ler(self.con, "meu_nome"), _hoje()), "hoje": f"{_hoje():%d/%m}"}
        self.mostrar.emit({**self._linha(c), "titulo": f"{dinheiro.escrever(c['valor_centavos'])} de {c['nome_cliente']}", "empresa": c["empresa_id"] or 0, "recibo": c["recibo_numero"] or 0, **extra})

    @Slot(int, str, result=bool)
    @protegido
    def pagar(self, ident: int, dia: str):
        numero = cobrancas.pagar(self.con, ident, _dia(dia, passado=True), db.agora(), self._vistas.pop(ident, None))
        self._feita(f"Marcada como paga. Recibo {numero}.")
        self._pdf(ident)

    @Slot(int, str, result=bool)
    @protegido
    def desmarcar(self, ident: int, motivo: str):
        numero = cobrancas.ler(self.con, ident, db.agora())["recibo_numero"]
        cobrancas.desmarcar(self.con, ident, motivo, db.agora(), self._vistas.pop(ident, None))
        if numero:
            self._arquivo(numero).unlink(missing_ok=True)
        self._feita(f"Voltou para em aberto. O recibo {numero} foi cancelado, e o número não se repete.")

    @Slot(int)
    @protegido
    def cancelar(self, ident: int) -> None:
        cobrancas.cancelar(self.con, ident, self._vistas.pop(ident, None))
        self._mudou_tudo()
        self.avisar("Cobrança cancelada.", lambda: (cobrancas.reabrir(self.con, ident), self._mudou_tudo()))

    @Slot(int)
    @protegido
    def reabrir(self, ident: int) -> None:
        cobrancas.reabrir(self.con, ident, self._vistas.pop(ident, None))
        self._mudou_tudo()

    @Slot(int, str)
    def encerrarMensal(self, ident: int, nome: str) -> None:
        def ja():
            cobrancas.encerrar_mensal(self.con, ident, db.agora())
            self._mudou_tudo()
        self.confirmar("Encerrar a mensalidade", f"{nome} não recebe cobranças novas. As que já existem continuam na lista.", "Encerrar", ja)

    # ---- recibo
    @staticmethod
    def _arquivo(numero: int) -> Path:
        return pasta_dados() / "recibos" / f"recibo-{numero:04d}.pdf"

    def _pdf(self, ident: int) -> Path:
        """Falhou o PDF: o pagamento continua marcado, e o proximo clique tenta de novo."""
        c = cobrancas.ler(self.con, ident, db.agora())
        if not c["recibo_numero"]:
            raise ErroApp("nao_achei", "Essa cobrança não tem recibo.")
        destino = self._arquivo(c["recibo_numero"])
        if not destino.is_file():
            destino.parent.mkdir(exist_ok=True)
            pdf.recibo(destino, c["recibo_numero"], c["nome_cliente"], c["descricao"], c["valor_centavos"], f"{date.fromisoformat(c['paga_em']):%d/%m/%Y}", ajustes.ler(self.con, "meu_nome"))
        return destino

    @Slot(int)
    @protegido
    def abrirRecibos(self, ident: int) -> None:
        self.abrir_pasta(self._pdf(ident).parent)

    @Slot(int, QUrl)
    @protegido
    def salvarRecibo(self, ident: int, url: QUrl) -> None:
        try:
            arquivo_local(url, ".pdf").write_bytes(self._pdf(ident).read_bytes())
        except OSError:
            raise ErroApp("nao_salvou", "Não consegui salvar aí. Escolha outra pasta.") from None
        self.avisar("Recibo salvo.")

    # ---- metas
    @Property("QVariantList", notify=mudou)
    def metas(self) -> list[dict]:
        def escrito(m, valor):
            return dinheiro.escrever(valor) if m["dinheiro"] else str(valor)
        return [{**m, "feitoTexto": escrito(m, m["feito"]), "alvoTexto": (_so_numero(m["alvo"]) if m["dinheiro"] else str(m["alvo"])) if m["alvo"] else "",
                 "parte": min(1.0, m["feito"] / m["alvo"]) if m["alvo"] else 0.0, "falta": "" if not m["alvo"] else "Meta batida" if m["feito"] >= m["alvo"] else f"Faltam {escrito(m, m['alvo'] - m['feito'])}"} for m in metas.resumo(self.con, db.agora())]

    @Slot(str, str, result=bool)
    @protegido
    def guardarMeta(self, tipo: str, texto: str):
        texto = texto.strip()
        if tipo == "faturamento":
            alvo = _reais(texto) if texto not in ("", "0") else 0
        elif not texto or texto.isdecimal():
            alvo = int(texto[:9] or 0)
        else:
            raise ErroApp("falta_dado", "Escreva a meta só com números.")
        metas.gravar(self.con, tipo, alvo, db.agora())
        self._mudou_tudo()

    # ---- indicacoes
    @property
    def indicacoes(self) -> list[dict]:
        saida = []
        for i in indicacoes.listar(self.con):
            regra = f"{i['valor'] / 100:g}%".replace(".", ",") if i["tipo"] == "percentual" else dinheiro.escrever(i["valor"])
            devido = i["devido_centavos"]
            situacao = f"Paga {datas.dia_curto(date.fromisoformat(i['pago_em']), _hoje())}" if i["pago_em"] else "O cliente ainda não pagou" if not devido else "Falta receber uma parte" if i["falta_receber"] else "A pagar"
            saida.append({"id": i["id"], "quem": i["quem"], "contato": i["contato"], "tipo": i["tipo"], "valor": _so_numero(i["valor"]), "empresa": i["empresa_id"] or 0, "nomeEmpresa": i["empresa"] or "Sem empresa",
                          "regra": regra, "devido": dinheiro.escrever(devido) if devido else "", "situacao": situacao, "paga": bool(i["pago_em"]), "podePagar": bool(devido) and not i["pago_em"] and not i["falta_receber"]})
        return saida

    @Slot(int)
    @protegido
    def novaIndicacao(self, ident: int) -> None:
        """0 cria. A lista de empresas traz quem esta no funil."""
        atual = next((i for i in self.indicacoes if i["id"] == ident), {"id": 0, "quem": "", "contato": "", "tipo": "percentual", "valor": "10", "empresa": 0})
        self._indicada = atual["empresa"]
        self.clientesMudou.emit()
        self.pedirIndicacao.emit({**atual, "linha": next((n for n, c in enumerate(self._modelo_clientes.ler().linhas()) if c["id"] == self._indicada), 0)})

    def _clientes(self) -> list[dict]:
        return [{"id": 0, "nome": "Escolher depois"}] + [dict(r) for r in self.con.execute("SELECT id, nome FROM empresas WHERE excluido_em IS NULL AND (no_funil=1 OR id=?) ORDER BY nome", (self._indicada,))]

    @Slot("QVariantMap", result=bool)
    @protegido
    def guardarIndicacao(self, d: dict):
        # 10% vira 1000 centesimos: a mesma conta de reais para centavos
        dados = {"quem": str(d.get("quem", "")), "contato": str(d.get("contato", "")), "tipo": str(d.get("tipo", "")), "valor": _reais(d.get("valor", "")), "empresa_id": int(d.get("empresa") or 0) or None}
        if d.get("id"):
            indicacoes.editar(self.con, int(d["id"]), **dados)
        else:
            indicacoes.criar(self.con, db.agora(), **dados)
        self.mudou.emit()
        self.avisar("Indicação guardada.")

    @Slot(int)
    @protegido
    def pagarComissao(self, ident: int) -> None:
        indicacoes.marcar_paga(self.con, ident, _hoje().isoformat(), db.agora())
        self.mudou.emit()
        self.avisar("Comissão marcada como paga.", lambda: (indicacoes.desfazer_paga(self.con, ident), self.mudou.emit()))

    @Slot(int, str)
    def apagarIndicacao(self, ident: int, quem: str) -> None:
        @protegido
        def ja(ponte):
            indicacoes.apagar(ponte.con, ident)
            ponte.mudou.emit()
        self.confirmar("Apagar a indicação", f"A indicação de {quem} some da lista.", "Apagar", lambda: ja(self))

    # ---- precos
    @Slot(result="QVariantList")
    def precos(self) -> list[dict]:
        return [{"id": k, "nome": p["nome"], "preco": _so_numero(p["preco"]), "piso": _so_numero(p["piso"]), "prazo": str(p["prazo_dias"]), "ajustes": str(p["ajustes"]), "incluso": "\n".join(p["incluso"])} for k, p in precos.tabela(self.con).items()]

    @Slot("QVariantMap", result=bool)
    @protegido
    def guardarPreco(self, d: dict):
        if not all(str(d.get(c, "")).strip().isdecimal() for c in ("prazo", "ajustes")):
            raise ErroApp("preco_invalido", "Escreva o prazo e os ajustes só com números.")
        precos.gravar(self.con, str(d.get("id", "")), preco=_reais(d.get("preco", "")), piso=_reais(d.get("piso", "")), incluso=[x.strip() for x in str(d.get("incluso", "")).splitlines() if x.strip()], prazo_dias=int(str(d["prazo"])[:4]), ajustes=int(str(d["ajustes"])[:4]))
        self.mudou.emit()
        self.avisar("Preço guardado. Vale para as próximas propostas.")
