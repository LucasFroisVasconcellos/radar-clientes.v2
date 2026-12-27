"""Textos para o usuário conferir e enviar à mão."""
from datetime import date

from radar2.dados import datas, dinheiro
from radar2.dados.textos import normal

_VER = {"A imagem mostra como fica no celular, e o site inteiro está aqui:": "O site inteiro está aqui:",
        "A imagem mostra como fica no celular, e dá para ver inteira aqui:": "Dá para ver inteira aqui:"}


def _saudacao(agora) -> str:
    hora = datas.ler(agora).astimezone(datas.BRASILIA).hour
    return "Bom dia" if 5 <= hora < 12 else "Boa tarde" if 12 <= hora < 18 else "Boa noite"


def _prazo(expira_em, agora) -> str:
    """Hora cheia para baixo: o link nunca sai do ar antes do que a mensagem diz."""
    fim = datas.ler(expira_em).replace(minute=0, second=0, microsecond=0)
    return datas.falada(datas.escrever(fim), agora).replace(", ", " às ")


def com_amostra(meu_nome, minha_cidade, empresa, cidade, link, expira_em, agora, *, liberou_fotos=False, do_google=False) -> str:
    """Texto de exemplo (E12). Sem o nome de quem envia nao ha mensagem: o cliente nao saberia quem fala."""
    nome, minha = meu_nome.strip(), minha_cidade.strip()
    if not nome:
        return ""
    oi, vale = f"{_saudacao(agora)}, tudo bem?", f"O link é temporário, de 1 dia, e vale até {_prazo(expira_em, agora)}."
    com_fotos, primeira = _VER
    if liberou_fotos:
        return (f"{oi} Aqui é o {nome}{f', de {minha}' if minha else ''}. A amostra do site com as fotos que vocês autorizaram está pronta.\n\n"
                f"{com_fotos}\n{link}\n\n{vale}\n\nO que gostariam de mudar?")
    de_onde = f", {'daqui de' if normal(minha) == normal(cidade or '') else 'de'} {minha}" if minha else ""
    achei = " Encontrei o contato de vocês no Google." if do_google else ""
    return (f"{oi} Sou o {nome}{de_onde}. Faço sites.{achei}\n\n"
            f"Preparei uma amostra de site com o nome {empresa}. {primeira}\n{link}\n\n"
            f"{vale} As fotos e informações são de exemplo.\n\n"
            "Se preferirem não receber mensagens, é só avisar.")


def sem_imagem(texto: str) -> str:
    """A foto nao saiu: o texto nao pode falar dela."""
    for com, sem in _VER.items():
        texto = texto.replace(com, sem)
    return texto


def com_proposta(meu_nome, empresa, total, validade) -> str:
    inicio = f"Oi, tudo bem? Aqui é o {meu_nome.strip()}." if meu_nome and meu_nome.strip() else "Oi, tudo bem?"
    dia = date.fromisoformat(validade).strftime("%d/%m/%Y")
    return (f"{inicio} A proposta de site para {empresa} vai em PDF aqui na conversa.\n\n"
            f"O valor é {dinheiro.escrever(total)}, e a proposta vale até {dia}. No PDF está o que entra, o que fica de fora, o prazo e como pagar. "
            "O domínio, que é o endereço .com.br, é à parte: cerca de R$ 40 por ano, no nome de vocês.\n\n"
            "Fica bom assim para vocês?")
