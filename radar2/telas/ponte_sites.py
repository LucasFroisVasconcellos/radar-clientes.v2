"""Ponte da lista de sites, da criacao e dos modelos dele. `PonteEditor` continua daqui."""
from PySide6.QtCore import Property, QObject, Signal, Slot

from radar2.dados import ajustes, datas, db
from radar2.dados.textos import normal
from radar2.erros import ErroApp
from radar2.sites import amostra, geracao, projetos
from radar2.sites.documento import MODELOS
from radar2.telas.modelo_lista import ListaViva
from radar2.telas.ponte import Ponte, protegido

PROVEDORES = {"cloudflare": "Cloudflare, grátis", "gemini": "Gemini, pago"}
_RESUMO = {"simples": "Capa, serviços, endereço e contato", "completo": "Todas as seções", "animado": "Completo, com movimento forte", "sistema": "Completo, com demonstração de agenda e de pedidos"}


def pares(d: dict) -> list[dict]:
    return [{"id": k, "nome": v} for k, v in d.items()]


def _amostra(ate, agora: str) -> str:
    return {"no_ar": lambda: f"No ar até {datas.falada(ate, agora)}", "venceu": lambda: "Venceu"}.get(amostra.prazo(ate, agora), str)()


class PonteSites(Ponte):
    sitesMudou = Signal()
    abriu = Signal()
    pedirNovo = Signal(int)

    def __init__(self, pai=None):
        super().__init__(pai)
        self._modelo_sites = ListaViva(lambda: self.sites, self.sitesMudou, self)

    modeloSites = Property(QObject, lambda s: s._modelo_sites.ler(), constant=True)

    @property
    def sites(self) -> list[dict]:
        agora = db.agora()
        return [{**s, "modelo": MODELOS[s["modelo"]], "situacaoNome": projetos.SITUACOES[s["situacao"]], "mudou": datas.falada(s["atualizado_em"], agora), "amostra": _amostra(s["amostra_ate"], agora)} for s in projetos.listar(self.con)]

    @Property("QVariantList", notify=sitesMudou)
    def modelosProprios(self) -> list[dict]:
        hoje = datas.dia(db.agora())
        return [{**m, "criado": datas.dia_curto(datas.dia(m["criado_em"]), hoje)} for m in projetos.modelos_proprios(self.con)]

    @Property("QVariantList", constant=True)
    def modelos(self) -> list[dict]:
        return [{"id": k, "nome": v, "resumo": _RESUMO[k]} for k, v in MODELOS.items()]

    provedores = Property("QVariantList", lambda s: pares(PROVEDORES), constant=True)

    @Slot(int)
    def comecar(self, empresa: int) -> None:
        """0 = a janela pergunta de qual empresa."""
        self.pedirNovo.emit(empresa)

    @Slot(str, result="QVariantList")
    def procurarEmpresas(self, texto: str) -> list[dict]:
        self.con.create_function("normal", 1, normal, deterministic=True)
        achadas = self.con.execute("SELECT id, nome, ramo, cidade FROM empresas WHERE excluido_em IS NULL AND etapa<>'nao_contatar' AND instr(normal(nome), ?) > 0 ORDER BY no_funil DESC, movimento_em DESC, id DESC LIMIT 6", (normal(texto)[:80],))
        return [{"id": e["id"], "nome": e["nome"], "onde": " em ".join(x for x in (e["ramo"], e["cidade"]) if x)} for e in achadas]

    @Slot(int, result="QVariantMap")
    def novoSite(self, empresa: int) -> dict:
        """O que a janela de criar precisa saber da empresa. Pergunta o visual so quando o ramo tem um proprio (S3)."""
        e = self.con.execute("SELECT nome, ramo, cidade FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa,)).fetchone()
        if e is None:
            return {}
        visual = geracao.visual_do_ramo(e["ramo"] or "")
        return {"id": empresa, "nome": e["nome"], "onde": " em ".join(x for x in (e["ramo"], e["cidade"]) if x), "visual": visual, "visualNome": geracao.visuais()[visual]["nome"], "jaTem": projetos.da_empresa(self.con, empresa) or 0, "provedor": ajustes.ler(self.con, "provedor_imagem")}

    @Slot("QVariantMap", result=bool)
    @protegido
    def criar(self, d: dict):
        empresa, proprio = int(d.get("empresa") or 0), int(d.get("proprio") or 0)
        provedor = str(d.get("provedor", ""))
        ident = projetos.criar(self.con, empresa, str(d.get("modelo", "")), str(d.get("visual", "")), provedor, db.agora(), descricao=str(d.get("descricao", ""))[:1500], proprio=proprio or None)
        ajustes.gravar(self.con, "provedor_imagem", provedor, db.agora())
        self.sitesMudou.emit()
        if self._app:
            self._app.empresas.atualizar()
        self.abrirSite(ident)
        self._nasceu()

    @Slot(int, result=bool)
    @protegido
    def abrirDaEmpresa(self, empresa: int):
        """Abre o site mais novo da empresa. False: ela ainda nao tem."""
        ident = projetos.da_empresa(self.con, empresa)
        if ident is None:
            return False
        return self.abrirSite(ident)

    @Slot(str, result=bool)
    @protegido
    def salvarModelo(self, nome: str):
        if not self._id:
            raise ErroApp("nao_achei", "Abra um site antes.")
        self.guardar_ja()
        projetos.salvar_modelo(self.con, self._id, nome, db.agora())
        self.sitesMudou.emit()
        self.avisar("Modelo guardado, sem contato, nome nem foto da empresa.")

    @Slot(int, str)
    def apagarModelo(self, ident: int, nome: str) -> None:
        def feito():
            projetos.apagar_modelo(self.con, ident)
            self.sitesMudou.emit()
            self.avisar("Modelo apagado.")
        self.confirmar(f"Apagar o modelo {nome}", "Os sites já feitos com ele não mudam.", "Apagar modelo", feito)
