"""Navegador padrao do Windows. So abre quando a pessoa pede para ver o site pronto."""
import webbrowser

from radar2.erros import ErroApp


def abrir(endereco: str) -> None:
    if not webbrowser.open(endereco):
        raise ErroApp("sem_navegador", "Não consegui abrir o navegador. Confira qual é o navegador padrão do Windows e tente de novo.")
