"""Ponte da entrega do site vendido e da renovacao de dominio e hospedagem."""
from datetime import date
from pathlib import Path

from PySide6.QtCore import Property, Signal, Slot

from radar2 import tarefas
from radar2.agenda import renovacoes
from radar2.config import pasta_dados
from radar2.dados import ajustes, datas, db, dinheiro
from radar2.erros import ErroApp
from radar2.sites import entrega
from radar2.telas.ponte import Ponte, protegido


def _fazer(site: int, assinatura: str) -> str:
    con = db.abrir(pasta_dados() / "dados.db")
    try:
        return str(entrega.fazer(con, site, pasta_dados() / "entregas", db.agora(), assinatura=assinatura))
    finally:
        con.close()


class PonteEntrega(Ponte):
    mudou = Signal()
    abriu = Signal()

    def __init__(self, pai=None):
        super().__init__(pai)
        self._site, self._ocupado, self._pastas = 0, False, {}


    def trabalhando(self) -> bool:
        return self._ocupado

    @Slot()
    @protegido
    def abrir(self) -> None:
        ed = self._app.editor
        if ed._doc is None:
            raise ErroApp("nao_achei", "Abra um site antes.")
        ed.guardar_ja()
        self._site = ed._id
        self.mudou.emit()
        self.abriu.emit()

    @Property("QVariantMap", notify=mudou)
    def dados(self) -> dict:
        if not self._site:
            return {"itens": []}
        r = renovacoes.ler(self.con, self._site)
        falta = self.con.execute("SELECT coalesce(sum(c.valor_centavos),0) FROM cobrancas c JOIN sites s ON s.empresa_id=c.empresa_id WHERE s.id=? AND c.situacao='aberta' AND c.contrato_id IS NULL", (self._site,)).fetchone()[0]
        escrito = lambda d: f"{date.fromisoformat(d):%d/%m/%Y}" if d else ""      # noqa: E731
        return {"itens": [{**x, "ok": "sim" if x["ok"] else "nao" if x["ok"] is False else "ele"} for x in entrega.conferir(self.con, self._site)],
                "falta": f"Ainda falta receber {dinheiro.escrever(falta)} dessa venda." if falta else "", "entregue": f"Entregue {datas.dia_curto(datas.dia(r['entregue_em']), datas.dia(db.agora()))}." if r else "",
                **({"dominio": r["dominio"], "hospedagem": r["hospedagem"], "renovaDominio": escrito(r["renova_dominio"]), "renovaHospedagem": escrito(r["renova_hospedagem"])} if r else {})}

    @Slot(bool)
    @protegido
    def fazer(self, contato_certo: bool) -> None:
        if self._ocupado:
            raise ErroApp("ja_rodando")
        if not contato_certo:
            raise ErroApp("falta_conferir", "Confira o contato do cliente e marque a caixa.")
        site = self._site
        self._ocupado = True
        self.mudou.emit()

        def fim(pasta="", codigo="", mensagem=""):
            self._ocupado = False
            if codigo:
                self.falhou.emit(codigo, mensagem)
            else:
                self._pastas[site] = Path(pasta)
                self._app.editor.reler_ficha()
                self.avisar("A pasta do site está pronta.")
            self.mudou.emit()
        tarefas.rodar(_fazer, site, ajustes.ler(self.con, "meu_nome"), pronto=fim, falhou=lambda c, m: fim("", c, m))

    @Slot()
    @protegido
    def abrirPasta(self) -> None:
        self.abrir_pasta(self._pastas.get(self._site, pasta_dados() / "entregas"))

    @Slot("QVariantMap", result=bool)
    @protegido
    def guardarRenovacao(self, d: dict):
        def dia(campo):
            if not (texto := str(d.get(campo, "")).strip()):
                return None
            if (quando := datas.do_texto(texto, datas.dia(db.agora()))) is None:
                raise ErroApp("falta_dado", "Confira o dia da renovação. Exemplo: 28/12/2027.")
            return quando.isoformat()
        renovacoes.gravar(self.con, self._site, db.agora(), dominio=str(d.get("dominio", "")), hospedagem=str(d.get("hospedagem", "")), renova_dominio=dia("renovaDominio"), renova_hospedagem=dia("renovaHospedagem"))
        self.mudou.emit()
        self._app.agenda.atualizar()
        self._app.cutucar()
        self.avisar("Guardado. O aviso entra na Agenda 30 e 7 dias antes.")
