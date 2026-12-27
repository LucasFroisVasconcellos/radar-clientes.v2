"""Erro que pode ser mostrado na tela. O resto vira mensagem generica e vai para o registro."""


_MENSAGENS = {
    "endereco_proibido": "O app não abre esse endereço. Confira os endereços em Ajustes, Limites e serviços.",
    "resposta_ruim": "Não entendi a resposta do serviço. Tente de novo mais tarde.",
    "chave_recusada": "O serviço recusou a chave. Confira em Ajustes, aba Chaves.",
    "pedido_recusado": "O serviço recusou o pedido. Confira os dados enviados.",
    "cota": "O limite do serviço acabou por agora. Espere um pouco e tente de novo.",
    "servico_fora": "O serviço está fora do ar. Tente de novo mais tarde.",
    "sem_internet": "Não consegui falar com o serviço. Confira a internet e tente de novo.",
    "gasto_incerto": "Não sei se este pedido gastou. Veja o uso no site do serviço antes de repetir.",
    "resposta_grande": "A resposta é grande demais. Reduza o pedido e tente novamente.",
    "ajuste_invalido": "Ajuste inválido. Confira o campo e tente novamente.",
    "ja_rodando": "Isso já está em andamento. Espere terminar ou aperte Parar.",
    "interno": "Algo deu errado. Tente de novo. O detalhe está no arquivo registro.log, em Ajustes, Sobre, Pasta dos dados.",
}


class ErroApp(Exception):
    def __init__(self, codigo: str, mensagem: str | None = None):
        if mensagem is None:
            mensagem = _MENSAGENS.get(codigo, _MENSAGENS["interno"])
        super().__init__(mensagem)
        self.codigo, self.mensagem = codigo, mensagem
