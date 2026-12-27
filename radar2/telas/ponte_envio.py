"""Ponte do que sai para o cliente: amostra no ar, foto do site, mensagem e proposta em PDF."""
import shutil
import time
from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage

from radar2 import chaves, tarefas
from radar2.config import pasta_dados
from radar2.dados import ajustes, datas, db, dinheiro, trabalhos
from radar2.documentos import pdf
from radar2.empresas import funil
from radar2.erros import ErroApp
from radar2.publicar.kv import Acesso
from radar2.sites import amostra, documento, imagens, pacote, projetos, versoes
from radar2.sites.documento import MODELOS
from radar2.telas.ponte import Ponte, arquivo_local, protegido
from radar2.telas.ponte_sites import pares
from radar2.vendas import mensagem, precos, propostas

CONTAR_A_CADA = 600       # segundos entre uma leitura de aberturas e outra
_FOTOS = {"computador": (1280, 12000), "celular": (390, 12000), "previa": (1200, 630), "conversa": (390, 800)}
_NOMES = {"computador": "Computador", "celular": "Celular"}
_PAGAR = {"metade": "Metade no começo, metade no fim", "vista": "Tudo antes de começar"}
_contagem = {"em": 0.0}


def acesso() -> Acesso:
    return Acesso(*(chaves.segredo(f"cloudflare_{x}") for x in ("conta", "token", "kv")))


def _publicar(controle, site: int, worker: str, assinatura: str, foto: str) -> dict:
    controle.passo({"site": site})
    dados = None
    if foto:
        try:
            dados = Path(foto).read_bytes()
        except OSError:
            dados = None          # sem a foto a amostra sai do mesmo jeito (FOT2)
    return {**amostra.publicar(controle.con, site, db.agora(), acesso=acesso(), worker=worker, foto=dados, assinatura=assinatura), "com_foto": bool(dados)}


def _tirar(ident: int) -> None:
    con = db.abrir(pasta_dados() / "dados.db")
    try:
        amostra.tirar(con, ident, db.agora(), acesso=acesso())
    finally:
        con.close()


def cuidar(con, agora: str) -> None:
    """Item do relogio: tira do ar a amostra de quem pediu para nao ser contatado e le as aberturas."""
    if not con.execute("SELECT 1 FROM amostras WHERE retirada_em IS NULL AND expira_em>? LIMIT 1", (agora,)).fetchone():
        return
    amostra.tirar_bloqueadas(con, agora, acesso=acesso())
    if time.monotonic() - _contagem["em"] >= CONTAR_A_CADA or not _contagem["em"]:
        amostra.aberturas(con, agora, acesso=acesso())
        _contagem["em"] = time.monotonic()


class PonteEnvio(Ponte):
    mudou = Signal()
    fotografar = Signal("QVariantMap")
    pedirProposta = Signal("QVariantMap")

    def __init__(self, pai):
        super().__init__(pai)
        self._ocupado, self._foto, self._fotos, self._versao, self._erro, self._texto = "", "", {}, 0, "", ""
        self._editor.mudou.connect(self.mudou)
        self._editor.abriu.connect(self._trocou_de_site)

    def trabalhando(self) -> bool:
        return bool(self._ocupado)

    @property
    def _editor(self):
        return self._app.editor

    def _trocou_de_site(self) -> None:
        self._erro = ""
        self._fotos = {t: str(c) for t in _NOMES if (c := self._arquivo(t)).is_file()}
        self.mudou.emit()

    def atualizar(self) -> None:
        self.mudou.emit()

    erro = Property(str, lambda s: s._erro, notify=mudou)       # fica escrito na janela; o aviso some em segundos
    andamento = Property(str, lambda s: s._ocupado, notify=mudou)

    @Property(str, notify=mudou)
    def publicacaoParada(self) -> str:
        """O app fechou no meio de uma publicacao deste site."""
        p = trabalhos.parado(self.con, "amostra") if self._editor._id and not self._ocupado else None
        return "A publicação parou no meio." if p and p["progresso"].get("site") == self._editor._id else ""

    def _site(self) -> int:
        if self._editor._doc is None:
            raise ErroApp("nao_achei", "Abra um site antes.")
        return self._editor._id

    # ---- amostra
    @Property("QVariantMap", notify=mudou)
    def amostra(self) -> dict:
        ed = self._editor
        if ed._doc is None:
            return {}
        agora, a = db.agora(), amostra.atual(self.con, ed._id)
        ficha = projetos.ficha(self.con, ed._id)
        estado = amostra.estado(a, agora)
        fotos = sum(imagens.origem(self.con, sha) == "foto_empresa" for sha in documento.imagens(ed._doc))
        link = amostra.endereco(ajustes.ler(self.con, "meu_worker"), a["codigo"], ficha["nome"]) if estado == "no_ar" else ""
        vezes = a["aberturas"] if a else 0
        texto = {"nenhuma": "Ainda não está no ar.", "vencida": "Saiu do ar. Se renovar, volta no mesmo endereço.", "sem_prova": "Não consegui conferir se o link abre. Publique de novo ou tire do ar.",
                 "no_ar": f"No ar até {datas.falada(a['expira_em'], agora)}. " + ("Ninguém abriu ainda." if not vezes else "Cerca de 1 abertura." if vezes == 1 else "99 aberturas ou mais." if vezes >= 99 else f"Cerca de {vezes} aberturas.") if a else ""}[estado]
        return {"estado": estado, "id": a["id"] if a else 0, "texto": texto, "link": link, "fotosDaEmpresa": fotos, "autorizadas": bool(ficha["fotos_autorizadas_em"]), "entregue": ficha["situacao"] == "entregue",
                "faltaNome": not ajustes.ler(self.con, "meu_nome").strip(), "mensagem": self._mensagem(ficha, link, a["expira_em"], agora, fotos) if link else ""}

    def _mensagem(self, ficha: dict, link: str, expira_em: str, agora: str, fotos: int) -> str:
        e = self.con.execute("SELECT nome, cidade, origem FROM empresas WHERE id=?", (ficha["empresa_id"],)).fetchone() or {"nome": ficha["nome"], "cidade": "", "origem": ""}
        return mensagem.com_amostra(ajustes.ler(self.con, "meu_nome"), ajustes.ler(self.con, "minha_cidade"), e["nome"], e["cidade"], link, expira_em, agora,
                                    liberou_fotos=bool(ficha["fotos_autorizadas_em"]) and fotos > 0, do_google=e["origem"] in ("busca", "link_google"))

    @Slot(bool)
    @protegido
    def autorizarFotos(self, sim: bool) -> None:
        """O ok do dono da empresa para usar as fotos dela (E5)."""
        projetos.autorizar_fotos(self.con, self._site(), db.agora(), sim)
        self._editor._site = projetos.ficha(self.con, self._site())
        self.mudou.emit()

    @Slot()
    @protegido
    def publicar(self) -> None:
        if self._ocupado:
            raise ErroApp("ja_rodando")
        site, ed = self._site(), self._editor
        ed.guardar_ja()
        amostra.conferir(self.con, site)
        if not ajustes.ler(self.con, "meu_worker"):
            raise ErroApp("falta_ajuste", "Falta o endereço da página da amostra. Preencha em Ajustes, Limites e serviços.")
        acesso()
        a = self.amostra
        fora = "" if a["autorizadas"] or not a["fotosDaEmpresa"] else " As fotos da empresa ficam de fora, porque o dono ainda não autorizou."
        titulo, botao = ("Publicar a amostra", "Publicar por 1 dia") if a["estado"] == "nenhuma" else ("Publicar de novo", "Renovar por 1 dia")
        self.confirmar(titulo, f"O site de {ed.nome} fica na internet por 24 horas, com a faixa de amostra. Quem tiver o link consegue abrir.{fora}", botao, self._comecar)

    @protegido
    def _comecar(self) -> None:
        if self._ocupado or self._foto:
            raise ErroApp("ja_rodando")
        self._ocupado, self._erro = "Preparando a amostra", ""
        self.mudou.emit()
        self._pedir_foto("previa")

    def _enviar(self, foto: str) -> None:
        self._ocupado = "Publicando e conferindo o link"
        self.mudou.emit()
        tarefas.rodar_longo("amostra", _publicar, self._site(), ajustes.ler(self.con, "meu_worker"), ajustes.ler(self.con, "meu_nome"), foto, pronto=self._publicada, falhou=self._nao_deu)

    def _publicada(self, r: dict) -> None:
        self._ocupado = ""
        self.mudou.emit()
        self._app.empresas.atualizar()
        partes = ["A amostra está no ar por 24 horas."]
        if r["fotos_tiradas"]:
            partes.append("As fotos sem o ok do dono ficaram de fora: no lugar vai a imagem de IA que já existia ou o fundo.")
        if r["reduziu"]:
            partes.append("Diminuí as imagens para caber.")
        if not r["com_foto"]:
            partes.append("Foi sem a foto do site. Se quiser, anexe na conversa um print tirado por você.")
        self.avisar(" ".join(partes))

    def _nao_deu(self, codigo: str, texto: str) -> None:
        self._ocupado, self._erro = "", texto
        self.mudou.emit()
        self.falhou.emit(codigo, texto)

    @Slot()
    @protegido
    def tirar(self) -> None:
        ident = self.amostra.get("id")
        if not ident or self._ocupado:
            return

        def ja():
            self._ocupado, self._erro = "Tirando do ar", ""
            self.mudou.emit()
            tarefas.rodar(_tirar, ident, pronto=lambda _r: self._saiu(), falhou=self._nao_deu)
        self.confirmar("Tirar a amostra do ar", "O link para de abrir. Se publicar de novo, o endereço será outro.", "Tirar do ar", ja)

    def _saiu(self) -> None:
        self._ocupado = ""
        self.mudou.emit()
        self._app.empresas.atualizar()
        self.avisar("A amostra está saindo do ar. Pode levar cerca de 1 minuto.")

    def tirar_de_quem_pediu(self) -> None:
        """A empresa virou 'nao contatar': sai agora; sem internet, o relogio tenta de novo a cada minuto."""
        def ja():
            con = db.abrir(pasta_dados() / "dados.db")
            try:
                return amostra.tirar_bloqueadas(con, db.agora(), acesso=acesso())
            finally:
                con.close()
        tarefas.rodar(ja, pronto=lambda n: self.avisar("A amostra dela está saindo do ar.") if n else None,
                      falhou=lambda c, m: self.falhou.emit(c, f"A amostra dela ainda está no ar. {m} Enquanto o app estiver aberto, tento de novo a cada minuto."))

    # ---- copiar e enviar
    @Slot(str)
    def copiarTexto(self, texto: str) -> None:
        QGuiApplication.clipboard().setText(documento.limpar(texto)[:4000])
        self.avisar("Copiado.")

    @Slot(str)
    @protegido
    def abrirWhatsapp(self, texto: str) -> None:
        """Fotografa a amostra no celular, copia a imagem e abre a conversa. Colar e enviar e com ele (V4, E12)."""
        if self._ocupado:
            raise ErroApp("ja_rodando")
        if not ajustes.ler(self.con, "meu_nome").strip():
            raise ErroApp("falta_ajuste", "Falta o seu nome. Preencha em Ajustes, Limites e serviços.")
        empresa = projetos.ficha(self.con, self._site())["empresa_id"]
        if not empresa:
            raise ErroApp("sem_telefone", "Este site não está ligado a uma empresa.")
        funil.whatsapp(self.con, empresa, texto)          # sem telefone ou "nao contatar" para aqui, antes da foto
        self._ocupado, self._texto = "Preparando a imagem para a conversa", texto
        self.mudou.emit()
        self._pedir_foto("conversa")

    @protegido
    def _conversar(self, arquivo: Path | None) -> None:
        imagem = QImage(str(arquivo)) if arquivo else QImage()
        texto = self._texto if not imagem.isNull() else mensagem.sem_imagem(self._texto)
        empresa = projetos.ficha(self.con, self._site())["empresa_id"]
        if not imagem.isNull():
            QGuiApplication.clipboard().setImage(imagem)
        self._app.empresas.conversar(empresa, texto)
        self.avisar("Imagem copiada. Na conversa, aperte Ctrl+V para colar." if not imagem.isNull() else "A imagem não saiu. Abri a conversa só com o texto.")

    # ---- foto do site
    @Property("QVariantList", notify=mudou)
    def fotos(self) -> list[dict]:
        return [{"id": t, "nome": n, "tem": t in self._fotos} for t, n in _NOMES.items()]

    def _arquivo(self, tipo: str) -> Path:
        return pasta_dados() / "fotos" / f"site-{self._editor._id}-{tipo}.png"

    @Slot(str)
    @protegido
    def tirarFoto(self, tipo: str) -> None:
        if tipo not in _NOMES:
            raise ErroApp("nao_achei", "Escolha computador ou celular.")
        self._site()
        if self._foto:             # dois cliques dao uma foto so (FOT3)
            return
        self._ocupado = "Tirando a foto"
        self.mudou.emit()
        self._pedir_foto(tipo)

    def _pedir_foto(self, tipo: str) -> None:
        ed, destino = self._editor, self._arquivo(tipo)
        destino.parent.mkdir(exist_ok=True)
        destino.unlink(missing_ok=True)
        ed.guardar_ja()
        ed.limpo = pacote.sem_fotos(self.con, ed._doc, bool(projetos.ficha(self.con, ed._id)["fotos_autorizadas_em"]), ed._id)[0] if tipo in ("previa", "conversa") else None
        self._foto, self._versao = tipo, projetos.ficha(self.con, ed._id)["versao_atual"]
        largura, maxima = _FOTOS[tipo]
        self.fotografar.emit({"endereco": ed.iniciar_previa().endereco + ("amostra" if tipo in ("previa", "conversa") else "pronto") + "?foto=1", "profile": ed.perfil, "largura": largura, "alturaMaxima": maxima, "escala": 2 if tipo == "conversa" else 1, "destino": str(destino)})

    @Slot(bool, bool)
    def fotografada(self, certo: bool, cortada: bool) -> None:
        tipo, self._foto = self._foto, ""
        if not tipo:
            return
        arquivo = self._arquivo(tipo)
        certo = certo and arquivo.is_file()
        if certo and tipo != "conversa":           # a miniatura da versao; lida antes, para nao prender o arquivo. Se nao der, a lista fica so com o texto
            tarefas.rodar(imagens.miniatura, arquivo.read_bytes(), arquivo.parent, self._editor._id, self._versao, pronto=lambda _r: self._editor.mudou.emit(), falhou=lambda _c, _m: None)
        if tipo == "previa":
            self._enviar(str(arquivo) if certo else "")
            return
        self._ocupado = ""
        if tipo == "conversa":
            self.mudou.emit()
            self._conversar(arquivo if certo else None)
            return
        self._fotos = {**self._fotos, tipo: str(arquivo)} if certo else {k: v for k, v in self._fotos.items() if k != tipo}
        self.mudou.emit()
        self.avisar("O site é muito comprido. A foto pega só o começo." if certo and cortada else "Foto pronta." if certo else "Não consegui tirar a foto. Tente de novo. A amostra pode ir sem ela.")

    @Slot()
    def sair(self) -> None:
        """Ele saiu do editor no meio da foto."""
        if self._foto:
            self._foto = self._ocupado = ""
            self.mudou.emit()

    def _a_foto(self, tipo: str) -> Path:
        if tipo not in self._fotos or not Path(self._fotos[tipo]).is_file():
            raise ErroApp("nao_achei", "Tire a foto antes.")
        return Path(self._fotos[tipo])

    @Slot(str)
    @protegido
    def copiarFoto(self, tipo: str) -> None:
        QGuiApplication.clipboard().setImage(QImage(str(self._a_foto(tipo))))
        self.avisar("Imagem copiada. Cole na conversa com Ctrl+V.")

    @Slot(str, QUrl)
    @protegido
    def salvarFoto(self, tipo: str, url: QUrl) -> None:
        self._copiar(self._a_foto(tipo), arquivo_local(url, ".png"))

    @Slot()
    @protegido
    def abrirFotos(self) -> None:
        self.abrir_pasta(pasta_dados() / "fotos")

    def _copiar(self, de: Path, para: Path) -> None:
        try:
            shutil.copyfile(de, para)
        except OSError:
            raise ErroApp("arquivo_invalido", "Não consegui salvar aí. Escolha outra pasta.") from None
        self.avisar(f"Salvo em {para}")

    # ---- proposta
    pagamentos = Property("QVariantList", lambda s: pares(_PAGAR), constant=True)

    @Slot(int)
    @protegido
    def novaProposta(self, empresa: int) -> None:
        """0 = a empresa do site aberto."""
        site = 0
        if not empresa:
            site = self._site()
            empresa = projetos.ficha(self.con, site)["empresa_id"] or 0
        e = self.con.execute("SELECT nome FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa,)).fetchone()
        if e is None:
            raise ErroApp("nao_achei", "Escolha uma empresa antes.")
        site = site or projetos.da_empresa(self.con, empresa) or 0
        modelo = versoes.ler(self.con, site)["modelo"] if site else "completo"
        self.pedirProposta.emit({"empresa": empresa, "nome": e["nome"], "site": site, "modelo": modelo, "temFoto": self._foto_da_proposta(site) is not None})

    @Slot(result="QVariantList")
    def precos(self) -> list[dict]:
        return [{"id": k, "nome": MODELOS[k], "preco": dinheiro.escrever(p["preco"]).removeprefix("R$").strip(), "prazo": str(p["prazo_dias"]), "ajustes": str(p["ajustes"]), "incluso": "\n".join(p["incluso"])} for k, p in precos.tabela(self.con).items()]

    @Slot("QVariantMap")
    @protegido
    def criarProposta(self, d: dict) -> None:
        texto = lambda c: str(d.get(c, "")).strip()      # noqa: E731
        if not texto("prazo").isdecimal() or not texto("ajustes").isdecimal():
            raise ErroApp("preco_invalido", "Escreva o prazo e os ajustes só com números.")
        modelo, empresa, total = texto("modelo"), int(d.get("empresa") or 0), dinheiro.ler(texto("total"))
        site = int(d.get("site") or 0) or None
        extra = {"site_id": site, "modelo": modelo, "total": total, "incluso": [x.strip() for x in str(d.get("incluso", "")).splitlines() if x.strip()], "prazo_dias": int(texto("prazo")[:4]), "ajustes": int(texto("ajustes")[:4]), "pagamento": texto("pagamento")}

        def criar():
            self._guardar_proposta(empresa, extra)
        if piso := precos.abaixo_do_piso(self.con, modelo, total):
            self.confirmar("Preço abaixo do seu mínimo", f"Seu mínimo para este modelo é {dinheiro.escrever(piso)}. A proposta está com {dinheiro.escrever(total)}.", "Fazer assim mesmo", criar)
        else:
            criar()

    @protegido
    def _guardar_proposta(self, empresa: int, extra: dict) -> None:
        ident = propostas.criar(self.con, empresa, db.agora(), meu_nome=ajustes.ler(self.con, "meu_nome"), meu_contato=ajustes.ler(self.con, "meu_contato"), **extra)
        self._pdf(ident)
        self._app.empresas.atualizar()
        self.mudou.emit()
        self.verProposta(ident)

    def _foto_da_proposta(self, site: int | None) -> Path | None:
        foto = pasta_dados() / "fotos" / f"site-{site}-computador.png"
        return foto if site and foto.is_file() else None

    def _pdf(self, ident: int) -> Path:
        """Feito uma vez. Depois e sempre o mesmo arquivo; se ele apagar, sai de novo com os mesmos dados (E7)."""
        destino = pasta_dados() / "propostas" / f"proposta-{ident}.pdf"
        if not destino.is_file():
            p = propostas.ler(self.con, ident)
            destino.parent.mkdir(exist_ok=True)
            pdf.proposta(destino, p, self._foto_da_proposta(p["site_id"]))
        return destino

    @Slot(int, result="QVariantList")
    def propostas(self, empresa: int) -> list[dict]:
        hoje = datas.dia(db.agora())
        return [{"id": p["id"], "total": dinheiro.escrever(p["total"]), "dia": datas.dia_curto(datas.dia(p["criado_em"]), hoje), "validade": _validade(p["validade"], hoje)} for p in propostas.listar(self.con, empresa)]

    @Slot(int)
    @protegido
    def verProposta(self, ident: int) -> None:
        p = propostas.ler(self.con, ident)
        self.pedirProposta.emit({"id": ident, "empresa": p["empresa_id"], "nome": p["empresa"], "total": dinheiro.escrever(p["total"]), "validade": _validade(p["validade"], datas.dia(db.agora())),
                                 "mensagem": mensagem.com_proposta(ajustes.ler(self.con, "meu_nome"), p["empresa"], p["total"], p["validade"])})

    @Slot(int, QUrl)
    @protegido
    def salvarProposta(self, ident: int, url: QUrl) -> None:
        self._copiar(self._pdf(ident), arquivo_local(url, ".pdf"))

    @Slot(int)
    @protegido
    def abrirPropostas(self, ident: int) -> None:
        self.abrir_pasta(self._pdf(ident).parent)

    @Slot(int, str)
    @protegido
    def conversarSobre(self, empresa: int, texto: str) -> None:
        self._app.empresas.conversar(empresa, texto)


def _validade(iso: str, hoje) -> str:
    dia = type(hoje).fromisoformat(iso)
    return ("Venceu " if dia < hoje else "Vale até ") + datas.dia_curto(dia, hoje)
