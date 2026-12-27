"""Ponte da lista, do funil e da ficha."""
from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from radar2 import rede, tarefas
from radar2.config import pasta_dados
from radar2.dados import ajustes, datas, db, dinheiro
from radar2.empresas import analise, exportacao, funil, marcados, notas, repositorio, telefones
from radar2.empresas.etapas import ETAPAS
from radar2.erros import ErroApp
from radar2.telas.modelo_lista import ModeloLista
from radar2.telas.ponte import Ponte, arquivo_local, protegido

CAMPOS = ("id", "nome", "ramo", "cidade", "situacao", "nota", "etapa", "etapaNome", "passo", "atrasado", "valor", "selo", "marcada", "noFunil")
_CAMPOS = {"nome": "nome", "telefone": "telefone", "endereco": "endereço", "bairro": "bairro", "cidade": "cidade", "ramo": "ramo", "site": "site", "rede_social": "rede social", "nota": "nota no Google"}
_ITENS = {"abre": "Abre", "ssl": "Conexão segura", "celular": "Bom no celular", "contato": "Mostra contato", "meta": "Título e descrição"}
_RESPOSTAS = {"sim": "Sim", "nao": "Não", "nao_deu": "Não deu para conferir"}
_ESPERADOS = {"cidade": str, "ramo": str, "situacao": str, "etapa": str, "texto": str, "lugar": str, "ordem": str, "passo": str, "nota_minima": int}


class Coluna(QObject):
    mudou = Signal()

    def __init__(self, etapa, pai):
        super().__init__(pai)
        self._etapa, self._total, self._soma = etapa, 0, 0
        self._cartoes = ModeloLista(("empresa",), self, lambda linha: {"empresa": pai.linha(linha)})

    def trabalhando(self) -> bool:
        return self._conferindo

    def trocar(self, c: dict):
        self._total, self._soma = c["total"], c["soma_centavos"]
        self._cartoes.trocar(c["linhas"])
        self.mudou.emit()

    etapa = Property(str, lambda s: s._etapa, constant=True)
    nome = Property(str, lambda s: ETAPAS[s._etapa], constant=True)
    total = Property(int, lambda s: s._total, notify=mudou)
    soma = Property(str, lambda s: dinheiro.escrever(s._soma) if s._soma else "Sem proposta", notify=mudou)
    cartoes = Property(QObject, lambda s: s._cartoes, constant=True)


class PonteEmpresas(Ponte):
    mudou = Signal()
    escolhaMudou = Signal()
    perguntar = Signal(str, int)        # etapa que pede um dado, empresa

    def __init__(self, pai=None):
        super().__init__(pai)
        self._filtros, self._tela, self._id = {"Buscar": {"ordem": "nota"}, "Funil": {"ordem": "passo"}}, "Buscar", 0
        self._marcadas, self._marcas, self._segredo, self._agora, self._total = set(), set(), b"", db.agora(), 0
        self._conferindo, self._titulo_busca = False, ""
        self._lista = ModeloLista(CAMPOS, self, self.linha)
        self._colunas = [Coluna(e, self) for e in ETAPAS]
        self._ficha = {}

    # ---- como uma linha aparece
    def linha(self, e: dict) -> dict:
        proximo = e["proximo"]
        return {"id": e["id"], "nome": e["nome"], "ramo": e["ramo"], "cidade": e["cidade"], "situacao": analise.SITUACOES[e["situacao_site"]], "nota": e["pontuacao"], "etapa": e["etapa"], "etapaNome": ETAPAS[e["etapa"]],
                "passo": datas.falada(proximo, self._agora) if proximo else "", "atrasado": datas.passou(proximo, self._agora), "valor": dinheiro.escrever(e["valor_venda_centavos"]) if e["valor_venda_centavos"] else "",
                "selo": "Já abordada" if funil.ja_abordada(e, self._marcas, self._segredo) else "", "marcada": e["id"] in self._marcadas, "noFunil": bool(e["no_funil"])}

    def atualizar(self) -> None:
        """Le de novo do banco: chamada depois de toda mudanca."""
        self._agora = db.agora()
        self._marcas = {r[0] for r in self.con.execute("SELECT hmac_telefone FROM telefones_marcados WHERE motivo='ja_abordado'")}
        if self._marcas and not self._segredo:
            try:
                self._segredo = marcados.segredo(self.con)
            except ErroApp:
                self._marcas = set()
        filtro = self._filtros[self._tela]
        if self._tela == "Funil":
            quadro = repositorio.colunas(self.con, filtro, self._agora)
            for coluna, c in zip(self._colunas, quadro):
                coluna.trocar(c)
            self._total = sum(c["total"] for c in quadro)
        else:
            linhas = repositorio.listar(self.con, filtro, self._agora)["linhas"]
            self._marcadas &= {x["id"] for x in linhas}
            self._lista.trocar(linhas)
            self._total = len(linhas)
            if not self._id and linhas:
                self._id = linhas[0]["id"]
        self._reler_ficha()
        self.mudou.emit()

    def _reler_ficha(self) -> None:
        self._ficha = {}
        if self._id:
            try:
                self._ficha = self._montar_ficha(repositorio.ficha(self.con, self._id))
            except ErroApp:
                self._id = 0
        self.escolhaMudou.emit()

    def _montar_ficha(self, e: dict) -> dict:
        v = repositorio.vizinhos(self.con, self._filtros[self._tela], e["id"], self._agora)
        hoje = datas.dia(self._agora)
        registros = [{"dia": datas.dia_curto(datas.dia(x["criado_em"]), hoje), "texto": _evento(x)} for x in e["eventos"]]
        if e["origem"] == "busca":
            registros.append({"dia": datas.dia_curto(datas.dia(e["criado_em"]), hoje), "texto": "Encontrada na busca"})
        a = self.con.execute("SELECT * FROM analises_site WHERE empresa_id=?", (e["id"],)).fetchone()
        itens = [{"nome": nome, "valor": _RESPOSTAS[a[c]], "resposta": a[c]} for c, nome in _ITENS.items()] if a and e["site"] else []
        return {**self.linha(e), "versao": e["versao"], "telefone": telefones.mostrar(e["telefone_e164"]), "endereco": e["endereco"], "bairro": e["bairro"], "uf": e["uf"], "site": e["site"] or "", "rede_social": e["rede_social"] or "",
                "temMapa": bool(e["link_google"]), "temAmostra": self.con.execute("SELECT 1 FROM sites WHERE empresa_id=?", (e["id"],)).fetchone() is not None, "porque": e["porque"], "dica": e["dica"], "registros": registros, "respondeu": bool(e["respondeu_em"]), "abordada": bool(e["abordado_em"]), "motivo": funil.MOTIVOS_PERDIDO.get(e["motivo_perdido"], ""),
                "analise": itens, "cnpj": e["cnpj"] or "", "dono": e["dono_nome"] or "", "donoCerteza": e["dono_certeza"] or "", "donoFonte": f"Fonte: {e['dono_fonte']}. {datas.dia_curto(datas.dia(e['dono_em']), hoje).capitalize()}." if e["dono_em"] else "",
                "semResposta": e["situacao_site"] == "desconhecida" and not e["site"] and bool(e["cnpj"]), "origens": self._origens(e["id"], hoje), "motivoAnalise": a["motivo"] if a else "", "analisadoEm": datas.falada(a["analisado_em"], self._agora) if a else "",
                "proposta": dinheiro.escrever(p[0]) if (p := self.con.execute("SELECT total_centavos FROM propostas WHERE empresa_id=? ORDER BY id DESC LIMIT 1", (e["id"],)).fetchone()) else "",
                "notas": [{"id": n["id"], "texto": n["texto"], "dia": datas.falada(n["criado_em"], self._agora), "editada": n["atualizado_em"] != n["criado_em"]} for n in notas.listar(self.con, e["id"])],
                "posicao": f"{v['posicao']} de {v['total']}" if v["posicao"] else "fora do filtro", "anterior": v["anterior"] or 0, "proxima": v["proxima"] or 0}

    def _origens(self, ident: int, hoje) -> str:
        """Uma linha por fonte e dia: "Nome, telefone: Google, 20/12"."""
        grupos = {}
        for o in repositorio.origens(self.con, ident):
            grupos.setdefault((o["fonte"], datas.dia(o["quando"])), []).append(_CAMPOS[o["campo"]])
        return "\n".join(f"{campos[0][:1].upper()}{', '.join(campos)[1:]}: {fonte}, {datas.dia_curto(dia, hoje).lower()}." for (fonte, dia), campos in grupos.items())

    # ---- lista, quadro e filtros
    lista = Property(QObject, lambda s: s._lista, constant=True)
    colunas = Property("QVariantList", lambda s: s._colunas, constant=True)
    total = Property(int, lambda s: s._total, notify=mudou)
    marcadas = Property(int, lambda s: len(s._marcadas), notify=mudou)
    conferindo = Property(bool, lambda s: s._conferindo, notify=mudou)
    tituloBusca = Property(str, lambda s: s._titulo_busca, notify=mudou)
    filtro = Property("QVariantMap", lambda s: dict(s._filtros[s._tela]), notify=mudou)
    escolhida = Property("QVariantMap", lambda s: s._ficha, notify=escolhaMudou)

    @Property("QVariantList", constant=True)
    def etapas(self) -> list[dict]:
        return [{"id": k, "nome": v} for k, v in ETAPAS.items()]

    @Property("QVariantList", constant=True)
    def situacoes(self) -> list[dict]:
        """As opcoes do filtro "Site", iguais na lista e no quadro."""
        return [{"id": "", "nome": "todos"}, {"id": "sem_site_ou_ruim", "nome": "sem site ou ruim"}, *({"id": k, "nome": v[0].lower() + v[1:]} for k, v in analise.SITUACOES.items())]

    @Property("QVariantList", constant=True)
    def motivos(self) -> list[dict]:
        return [{"id": k, "nome": v} for k, v in funil.MOTIVOS_PERDIDO.items()]

    @Property("QVariantList", notify=mudou)
    def cidades(self) -> list[dict]:
        return [{"id": "", "nome": "todas"}, *({"id": x, "nome": x} for x in repositorio.opcoes(self.con)["cidade"])]

    @Property("QVariantList", notify=mudou)
    def ramos(self) -> list[dict]:
        return [{"id": "", "nome": "todos"}, *({"id": x, "nome": x} for x in repositorio.opcoes(self.con)["ramo"])]

    @Slot(str)
    def abrirTela(self, nome: str) -> None:
        if nome in self._filtros:
            self._tela = nome
            self.atualizar()

    @Slot(str, "QVariant")
    @protegido
    def filtrar(self, campo: str, valor) -> None:
        tipo = _ESPERADOS.get(campo)
        if isinstance(valor, float) and valor.is_integer():
            valor = int(valor)
        if tipo is None or type(valor) is not tipo or (tipo is str and len(valor) > 80):
            raise ErroApp("filtro_invalido", "Esse filtro não existe.")
        filtro = self._filtros[self._tela]
        filtro.pop(campo, None)
        if valor or campo == "ordem":
            filtro[campo] = valor
        self.atualizar()

    @Slot()
    def verTodas(self) -> None:
        self._filtros["Buscar"], self._titulo_busca = {"ordem": "nota"}, ""
        self._marcadas.clear()
        self.atualizar()

    def mostrar_busca(self, busca: int, titulo: str) -> None:
        self._filtros["Buscar"], self._titulo_busca, self._id = {"ordem": "nota", "busca": busca}, titulo, 0
        self._marcadas.clear()
        self.atualizar()

    @Slot(int)
    def escolher(self, ident: int) -> None:
        self._id = ident
        self._reler_ficha()

    @Slot(int, bool)
    def marcar(self, ident: int, sim: bool) -> None:
        (self._marcadas.add if sim else self._marcadas.discard)(ident)
        self._lista.refazer()
        self.mudou.emit()

    @Slot(bool)
    def marcarTodas(self, sim: bool) -> None:
        self._marcadas = {x["id"] for x in self._lista.linhas()} if sim else set()
        self._lista.refazer()
        self.mudou.emit()

    @Slot(result=bool)
    @protegido
    def guardarMarcadas(self):
        n = repositorio.guardar_no_funil(self.con, sorted(self._marcadas), db.agora())
        self._marcadas.clear()
        self.atualizar()
        self.avisar("Nenhuma nova: elas já estavam no funil." if not n else "1 empresa foi para o funil." if n == 1 else f"{n} empresas foram para o funil.")

    @Slot(int, result=bool)
    @protegido
    def guardar(self, ident: int):
        repositorio.guardar_no_funil(self.con, [ident], db.agora())
        self.atualizar()
        self.avisar(f"{self._nome(ident)} foi para o funil.")

    def _nome(self, ident: int) -> str:
        return repositorio.ficha(self.con, ident)["nome"]

    # ---- etapas
    @Slot(int, str)
    @protegido
    def mudarEtapa(self, ident: int, etapa: str) -> None:
        e = repositorio.ficha(self.con, ident)
        pede = funil.o_que_pede(e["etapa"], etapa)
        if pede == "dado":
            self.perguntar.emit(etapa, ident)
        elif pede == "confirmar":
            self.confirmar(f"Não contatar: {e['nome']}", "Ela some das listas, os lembretes são cancelados e o telefone fica marcado para sempre, mesmo em buscas novas. Dá para voltar atrás em Ajustes.", "Não contatar", lambda: self._mudar(e, etapa))
        elif pede == "muda":
            self._mudar(e, etapa)

    @Slot(int, str, "QVariantMap", result=bool)
    @protegido
    def mudarComDado(self, ident: int, etapa: str, dado: dict):
        """O que cada etapa pede: dia e hora, valor ou motivo."""
        certo = self._mudar(repositorio.ficha(self.con, ident), etapa, **funil.do_formulario(etapa, dado, db.agora()))
        if certo and funil.oferece_cobranca(etapa) and self._app and self._app.dinheiro.pix == "pronto":
            self._app.dinheiro.nova(ident, str(dado.get("valor", "")).strip())      # oferece criar a cobranca
        return certo

    @protegido
    def _mudar(self, e: dict, etapa: str, **extra):
        try:
            r = funil.mudar_etapa(self.con, e["id"], e["versao"], etapa, db.agora(), segredo=funil.segredo_para(self.con, etapa), **extra)
        finally:
            self.atualizar()
        if r["amostras_para_tirar"] and self._app:
            self._app.envio.tirar_de_quem_pediu()
        volta = r["desfazer"]
        self.avisar(f"{e['nome']} foi para {ETAPAS[etapa]}.", (lambda: self._desfazer(volta)) if volta else None)

    @protegido
    def _desfazer(self, volta: dict):
        try:
            funil.desfazer(self.con, volta, db.agora())
        finally:
            self.atualizar()
        self.avisar("Desfeito.")

    @Slot()
    @protegido
    def respondeu(self) -> None:
        e = repositorio.ficha(self.con, self._id)
        volta = funil.respondeu(self.con, e["id"], e["versao"], db.agora())["desfazer"]
        self.atualizar()
        self.avisar(f"{e['nome']} respondeu. Os lembretes foram cancelados.", lambda: self._desfazer(volta))

    # ---- conversa e enderecos de fora
    @Slot()
    @protegido
    def abrirWhatsapp(self) -> None:
        self.conversar(self._id)

    def conversar(self, ident: int, texto: str | None = None) -> None:
        """Abre a conversa com o texto pronto. Quem envia e ele."""
        e = repositorio.ficha(self.con, ident)
        self.abrir_fora(funil.whatsapp(self.con, e["id"], funil.mensagem(e, ajustes.ler(self.con, "meu_nome"), ajustes.ler(self.con, "minha_cidade")) if texto is None else texto))
        if funil.pergunta_se_enviou(e):
            self.confirmar("Você enviou a mensagem?", f"Se enviou, {e['nome']} vai para Abordado e eu lembro você em 2, 7 e 14 dias.", "Sim, enviei", lambda: self._mudar(repositorio.ficha(self.con, e["id"]), "abordado"))

    @Slot(str)
    @protegido
    def abrirFora(self, tipo: str) -> None:
        e = repositorio.ficha(self.con, self._id)
        url = {"site": e["site"], "mapa": e["link_google"]}.get(tipo)
        if not url:
            raise ErroApp("sem_endereco", "Essa ficha não tem esse endereço.")
        self.abrir_fora(url, da_empresa=url)

    @Slot(int)
    def amostra(self, ident: int) -> None:
        """Abre o site mais novo da empresa; sem site, a janela de criar."""
        editor = self._app.editor
        if not editor.abrirDaEmpresa(ident):
            editor.comecar(ident)

    # ---- cadastro, notas e site
    @Slot("QVariantMap", result=bool)
    @protegido
    def cadastrar(self, dados: dict):
        ident = repositorio.cadastrar(self.con, dados, db.agora(), marcados.segredo(self.con))
        self._id = ident
        self.atualizar()
        self.avisar(f"{self._nome(ident)} foi cadastrada.")

    @Slot(int, "QVariantMap", result=bool)
    @protegido
    def editar(self, versao: int, dados: dict):
        """So entra na lista de 'mudados a mao' o campo que mudou de verdade."""
        atual = {**self._ficha}
        mudou = {k: v for k, v in dados.items() if v != atual.get(k, "")}
        if mudou:
            try:
                repositorio.editar(self.con, self._id, versao, mudou, db.agora(), marcados.segredo(self.con))
            finally:
                self.atualizar()
            self.avisar("Ficha guardada.")

    @Slot(str, result=bool)
    @protegido
    def criarNota(self, texto: str):
        notas.criar(self.con, self._id, texto, db.agora())
        self._reler_ficha()

    @Slot(int, str, result=bool)
    @protegido
    def editarNota(self, ident: int, texto: str):
        notas.editar(self.con, ident, texto, db.agora())
        self._reler_ficha()

    @Slot(int)
    def apagarNota(self, ident: int) -> None:
        def feito():
            notas.apagar(self.con, ident)
            self._reler_ficha()
        self.confirmar("Apagar a nota", "Ela sai da ficha e não volta.", "Apagar nota", feito)

    @Slot()
    @protegido
    def conferirSite(self) -> None:
        if self._conferindo:
            return
        e = repositorio.ficha(self.con, self._id)
        self._conferindo = True
        self.mudou.emit()
        tarefas.rodar(_conferir_um, e["id"], e["site"], e["rede_social"], pronto=lambda _r: self._conferido(), falhou=lambda _c, m: self._conferido(m))

    def _conferido(self, erro=""):
        self._conferindo = False
        self.atualizar()
        self.avisar(erro or "Site conferido.")

    @Slot(QUrl, result=bool)
    @protegido
    def exportar(self, url: QUrl):
        n = exportacao.gravar(self.con, self._filtros[self._tela], arquivo_local(url, ".csv"), db.agora())
        self.avisar("1 empresa no arquivo." if n == 1 else f"{n} empresas no arquivo.")


def _conferir_um(ident: int, site, rede_social) -> None:
    if site and not rede.tem_internet():
        raise ErroApp("sem_internet", "Sem internet para conferir o site.")
    r = analise.analisar(site, rede_social)
    con = db.abrir(pasta_dados() / "dados.db")
    try:
        analise.gravar(con, ident, r, db.agora())
    finally:
        con.close()


def _evento(x: dict) -> str:
    if x["tipo"] == "etapa":
        return f"{ETAPAS[x['de']]} para {ETAPAS[x['para']]}"
    if x["tipo"] == "desfeito":
        return f"Desfeito: voltou para {ETAPAS[x['para']]}"
    if x["tipo"] == "amostra":
        return {"publicada": "Amostra no ar", "renovada": "Amostra renovada", "retirada": "Amostra fora do ar"}.get(x["para"], "Amostra")
    return {"proposta": "Proposta criada", "respondeu": "Respondeu", "cadastro": "Cadastrada à mão", "editou": "Dados mudados à mão", "google": "Dados atualizados pelo Google", "da_receita": "Guardada da base da Receita", "site": "Site criado"}.get(x["tipo"], x["tipo"])
