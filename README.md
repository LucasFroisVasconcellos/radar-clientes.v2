# Radar do Cliente 2.0

Um programa de Windows que junta num lugar só os clientes, os retornos, os sites, as propostas e as cobranças de quem trabalha sozinho.

![Tela do editor do Radar do Cliente 2.0, com o site de uma empresa inventada aberto ao lado das opções de edição](docs/img/editor.png)

*O editor, com o site ao lado enquanto ele é mudado. As empresas de todas as imagens desta página são inventadas.*

Sou Lucas Frois, de São Carlos (SP). Fiz este programa para o meu próprio trabalho. Para outras pessoas, faço sites, planilhas, automações e sistemas sob medida. Veja [meu site](https://lucasfrois.pages.dev) e [meu LinkedIn](https://www.linkedin.com/in/lucas-frois1/).

**Qual tarefa vocês ainda repetem na mão toda semana?** Me conta no LinkedIn como ela é feita hoje, e eu digo se dá para resolver.

## Da primeira conversa ao recibo

### Quem está esperando um retorno

O funil mostra em que etapa está cada empresa. O programa também busca empresas por cidade, bairro e ramo, em resultados públicos do Google. Negócios recentes e o provável dono vêm da base pública de CNPJ da Receita.

![Funil em colunas no tema escuro, com um retorno atrasado marcado em vermelho](docs/img/funil.png)

*Cada coluna é uma etapa, e o retorno atrasado aparece em vermelho.*

Os compromissos ficam na agenda do programa e podem ir também para o Google Agenda.

![Agenda do programa com os compromissos marcados](docs/img/agenda.png)

*A agenda reúne os retornos e os compromissos.*

### O site que o cliente vê antes de decidir

O programa monta um site de amostra em 4 modelos. Dá para mudar o site com cliques ou com um pedido escrito à IA, e todas as versões ficam guardadas. A amostra vai por um link com faixa de amostra, fora do Google, que sai do ar em 24 horas se não for renovado.

<img src="docs/img/site-celular.png" width="280" alt="Site de exemplo de uma lanchonete inventada, visto na tela de um celular">

*Site de exemplo de uma lanchonete, na largura do celular.*

### O que falta receber

A proposta e o recibo saem em PDF. A cobrança sai com Pix e QR code, e quem usa o programa marca quando foi paga. Uma vez por dia, o programa faz uma cópia dos dados.

![Lista de cobranças em aberto, com uma cobrança vencida marcada em vermelho](docs/img/cobrancas.png)

*As cobranças em aberto, com a vencida em vermelho.*

## Recebeu uma mensagem minha?

Cheguei até você por um contato comercial público. O programa abre a conversa com um texto sugerido, mas não envia nada: eu reviso e mando uma mensagem por vez.

Se você pedir para parar, não chamo mais. Também pode pedir para ver ou apagar os dados que guardei: é só responder na própria conversa. As cópias de segurança antigas somem conforme são trocadas pelas novas. Se já houve um pagamento, ficam nome, valor e data, para as contas.

## Como é por dentro

Python 3.13, Qt/QML (PySide6) e SQLite. É feito para uma pessoa, em um computador. O código segue uma direção só:

```mermaid
flowchart LR
    A["Telas"] --> B["Regras"] --> C["Saída para fora"] --> D["Dados"]
```

Uma camada pode usar as que estão à direita dela, nunca as da esquerda. O [teste das camadas](tests/test_camadas.py) confere isso e também prova que pega um import errado.

**Por que a IA do programa não escreve o HTML.** Cada site é um [documento com campos conferidos](radar2/sites/documento.py), e o HTML é montado pelo programa. A IA devolve só dados. Assim, o pedido à IA e o clique passam pela mesma conferência, e os dois podem ser desfeitos.

**Como foi feito.** As decisões são minhas. A especificação e o código foram escritos com IA (Claude Code e Codex) e conferidos por testes automáticos.

As pastas: `radar2/` é o programa, `publicador/` é o Worker da Cloudflare que mostra as amostras, e `tests/`, `scripts/` e `docs/` são o que o nome diz. Para ir mais fundo, leia [a arquitetura](docs/arquitetura.md) e [as decisões](docs/decisoes.md).

## O que sai do computador e o que fica nele

- Os dados ficam no computador. Sai o que a função usada precisa mandar, como a amostra publicada ou o texto que a IA vai mudar.
- Só dois arquivos abrem conexão com a internet. [Um](radar2/rede.py) fala com os serviços de uma lista fechada de endereços. [O outro](radar2/empresas/busca_segura.py) lê o site de uma empresa e recusa endereços da rede interna.
- O site em edição aparece num Chromium embutido, que só carrega na tela do editor e não tem acesso à internet.
- As chaves dos serviços são cifradas pelo Windows (DPAPI).
- "Não contatar" continua valendo depois de apagar a empresa e buscar de novo. Para isso fica guardado um código do telefone, não o número.

Os detalhes estão em [segurança e privacidade](docs/seguranca-e-privacidade.md).

## O que foi testado e o que falta

A bateria tem 611 testes de Python, com 0 falhas, e mais as [verificações do Worker](publicador/testar.mjs). Em todos os testes de Python, a função que abre conexão com a internet é trocada por uma que falha.

Com 5.000 empresas inventadas, a lista responde em até 300 ms. Com o processo morto no meio de uma escrita, o banco continua inteiro.

| Parte | O que os testes provam | O que não foi testado |
|---|---|---|
| Pix | Código igual ao exemplo do Banco Central e QR lido de volta | Um Pix pago de verdade |
| Base da Receita | Importação com arquivos inventados | A carga completa, de 7,9 GB, com dado real |
| Google Agenda | Envio e cancelamento com um Google simulado | Uma conta real |
| IA | Pedidos e recusas com respostas simuladas | Um site inteiro criado com o serviço real |
| Ataques | 16 ataques listados, 15 deles com teste automático, feito por quem construiu | Auditoria de segurança independente |
| Computador | Windows 10 | Windows 11 e computador sem Python |

## Para conferir no seu computador

Precisa de Windows e Python 3.13. O Node só é usado para testar o Worker.

```bat
scripts\preparar.bat
scripts\abrir.bat
scripts\testar.bat
```

Para ver sites de exemplo sem chave nenhuma, rode a linha abaixo e abra `exemplos\index.html`:

```bat
.venv\Scripts\python -m scripts.exemplos
```

As chaves (Serper, Gemini e Cloudflare) são digitadas em Ajustes. Sem elas, o programa abre e os sites usam textos prontos, mas a busca de empresas não funciona.

## Licença

O código está publicado para leitura e avaliação, com todos os direitos reservados. Veja [LICENSE](LICENSE). As fontes de terceiros seguem a licença OFL delas. Os preços e os textos de venda deste repositório são de exemplo.
