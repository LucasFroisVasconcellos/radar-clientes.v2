"""Ponte do Inicio: hoje, numeros do mes e o que cada numero esconde (INI1)."""
from PySide6.QtCore import Property, Signal, Slot

from radar2.dados import datas, db, dinheiro
from radar2.empresas import inicio
from radar2.ia import imagens
from radar2.telas.ponte import Ponte, protegido
from radar2.vendas import metas


class PonteInicio(Ponte):
    mudou = Signal()

    def __init__(self, pai=None):
        super().__init__(pai)
        self._resumo, self._aberto = None, ""

    @Slot()
    def atualizar(self) -> None:
        self._resumo = inicio.resumo(self.con, db.agora())
        self.mudou.emit()

    def _ler(self) -> dict:
        if self._resumo is None:
            self._resumo = inicio.resumo(self.con, db.agora())
        return self._resumo

    def _cota_imagens(self) -> str:
        restam = imagens.restam_gratis(self.con, db.agora())
        return f"Cabem cerca de {restam} imagens grátis hoje." if restam else "A cota grátis de imagens acabou por hoje. Volta às 21h."

    @Property("QVariantMap", notify=mudou)
    def resumo(self) -> dict:
        r = self._ler()
        return {**r, "mes": [{**x, "escrito": dinheiro.escrever(x["valor"]) if x["dinheiro"] else str(x["valor"])} for x in r["mes"]], "metas": [f"{m['nome']}: {dinheiro.escrever(m['feito']) if m['dinheiro'] else m['feito']} de {dinheiro.escrever(m['alvo']) if m['dinheiro'] else m['alvo']}" for m in metas.resumo(self.con, db.agora()) if m["alvo"]], "imagens": self._cota_imagens(), "saldo": "" if r["saldo_buscas"] is None else f"{r['saldo_buscas']:,}".replace(",", ".")}

    @Property("QVariantMap", notify=mudou)
    def contadores(self) -> dict:
        """Os dois numeros do menu: o que ha para hoje e o que esta atrasado para receber."""
        agora = db.agora()
        atrasadas = self.con.execute("SELECT count(*) FROM cobrancas WHERE situacao='aberta' AND vencimento<?", (datas.dia(agora).isoformat(),)).fetchone()[0]
        return {"Agenda": len(inicio.hoje(self.con, agora)), "Cobrancas": atrasadas}

    @Property("QVariantMap", notify=mudou)
    def aberto(self) -> dict:
        if not self._aberto:
            return {}
        linhas = inicio.lista(self.con, self._aberto, db.agora())
        return {"id": self._aberto, "nome": inicio.NUMEROS[self._aberto], "linhas": [{**x, "empresa_id": x["empresa_id"] or 0, "valor": dinheiro.escrever(x["centavos"]) if x["centavos"] else ""} for x in linhas]}

    @Slot(str)
    @protegido
    def abrirNumero(self, ident: str) -> None:
        if ident:
            inicio.lista(self.con, ident, db.agora())
        self._aberto = ident
        self.mudou.emit()
