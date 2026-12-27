"""Lista grande para o QML: so as linhas visiveis sao desenhadas, e so elas sao escritas em portugues."""
from PySide6.QtCore import Property, QAbstractListModel, QByteArray, QMetaMethod, QModelIndex, Qt, Signal


class ModeloLista(QAbstractListModel):
    def __init__(self, campos: tuple[str, ...], parent=None, mostrar=None):
        """`mostrar(linha)` vira o dicionario pronto, na primeira vez que a linha aparece."""
        super().__init__(parent)
        self._campos = {Qt.ItemDataRole.UserRole + n: c for n, c in enumerate(campos, 1)}
        self._linhas: list[dict] = []
        self._prontas: dict[int, dict] = {}
        self._mostrar = mostrar or (lambda linha: linha)

    def rowCount(self, pai=None):
        return 0 if pai is not None and pai.isValid() else len(self._linhas)

    def roleNames(self):
        return {papel: QByteArray(campo.encode()) for papel, campo in self._campos.items()}

    def data(self, indice: QModelIndex, papel: int):
        if not indice.isValid() or papel not in self._campos:
            return None
        n = indice.row()
        if n not in self._prontas:
            self._prontas[n] = self._mostrar(self._linhas[n])
        return self._prontas[n][self._campos[papel]]

    def linhas(self) -> list[dict]:
        return self._linhas

    def refazer(self) -> None:
        """O dado e o mesmo; mudou como ele aparece."""
        self._prontas.clear()
        if self._linhas:
            self.dataChanged.emit(self.index(0), self.index(len(self._linhas) - 1))

    def trocar(self, linhas: list[dict]) -> None:
        """Troca so o miolo que mudou: a lista nao pula e o foco do teclado fica onde estava."""
        velhas, comeco, fim = self._linhas, 0, 0
        curto = min(len(velhas), len(linhas))
        while comeco < curto and velhas[comeco]["id"] == linhas[comeco]["id"]:
            comeco += 1
        while fim < curto - comeco and velhas[-1 - fim]["id"] == linhas[-1 - fim]["id"]:
            fim += 1
        self._prontas.clear()
        if len(velhas) - fim > comeco:
            self.beginRemoveRows(QModelIndex(), comeco, len(velhas) - fim - 1)
            self._linhas = velhas[:comeco] + velhas[len(velhas) - fim:]
            self.endRemoveRows()
        if len(linhas) - fim > comeco:
            self.beginInsertRows(QModelIndex(), comeco, len(linhas) - fim - 1)
            self._prontas.clear()
            self._linhas = linhas
            self.endInsertRows()
        self._linhas = linhas
        self.refazer()


class ListaViva(ModeloLista):
    """Lista que a tela mostra inteira e pode passar de 200 linhas. Cada linha chega ao QML como `modelData`.
    Le a fonte quando a tela abre e a cada `sinal`, mas so enquanto alguem olha."""
    quantasMudou = Signal()
    quantas = Property(int, lambda s: len(s._linhas), notify=quantasMudou)

    def __init__(self, fonte, sinal, pai):
        super().__init__(("modelData", "nome", "id", "grupo"), pai, lambda linha: {"modelData": linha, "grupo": linha.get("grupo", ""), "nome": linha.get("nome", ""), "id": linha["id"]})
        self._fonte = fonte
        sinal.connect(self._mudou)

    def _mudou(self) -> None:
        if self.isSignalConnected(QMetaMethod.fromSignal(self.rowsInserted)):
            self.ler()

    def ler(self) -> "ListaViva":
        antes, novas = len(self._linhas), list(self._fonte())
        if novas != self._linhas:
            self.trocar(novas)
        if len(novas) != antes:
            self.quantasMudou.emit()
        return self
