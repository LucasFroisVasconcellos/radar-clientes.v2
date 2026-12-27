# Segurança e privacidade

Os testes daqui foram feitos por quem construiu o programa. **Ainda não houve auditoria independente.** A parte de privacidade é orientação técnica, não parecer de advogado.

## Regras

1. Texto de fora é sempre texto: puro na tela, escapado no HTML, parâmetro no SQL.
2. "Não deu para conferir" é um estado próprio. Na dúvida, o programa não faz.
3. Nada sai do computador sem um clique, menos o que a pessoa liga em Ajustes.
4. A IA não tem ferramenta, rede nem banco. O que ela devolve passa pela mesma conferência de um clique.

## Ataques pensados e onde estão os testes

| Nº | Ataque | Defesa | Teste |
|---|---|---|---|
| A1 | outro site chama a página local do editor | porta e código sorteados, `Host` e `Origin` conferidos | `test_previa.py` |
| A2 | nome de empresa com código | escape no HTML, CSP e texto puro na tela | `test_ataques.py`, `test_sites.py` |
| A3 | clique falso no editor | a página só manda o identificador; quem muda é o programa | `test_tela_editor.py` |
| A4 | análise de site alcança a rede de casa | IP conferido, também a cada redirecionamento | `test_busca_segura.py` |
| A5 | imagem maliciosa ou com localização | limite de pixels, regravada sem metadados | `test_imagens.py` |
| A6 | instrução escondida num nome | vai marcada como dado; a saída é conferida | `test_ia.py` |
| A7 | IA inventa preço, telefone ou promessa | filtro da saída | `test_ia.py` |
| A8 | chave vaza em tela, registro ou cópia | cifra do Windows e registro mascarado | `test_ataques.py`, `test_chaves.py` |
| A9 | fórmula escondida em planilha | prefixo no CSV | `test_exportar.py` |
| A10 | link de amostra adivinhado ou eterno | 22 caracteres sorteados e prazo conferido no Worker | `publicador/testar.mjs` |
| A11 | foto publicada sem autorização | publicação bloqueada até o sim | `test_amostra.py` |
| A12 | cobrança com chave Pix errada | formato conferido e Pix de teste antes da primeira | `test_pix.py`, `test_tela_dinheiro.py` |
| A13 | pacote contaminado | versão exata com hash | `scripts/preparar.bat` |
| A14 | arquivo zip que estraga o disco | tamanho e espaço conferidos, nome interno nunca vira caminho | `test_importar_receita.py` |
| A15 | login do Google desviado | navegador padrão, PKCE e `state` | `test_google.py` |
| A16 | site em edição tenta sair para a internet | barreira de pedidos | `test_painel.py` |

## O que é guardado

| Dado | De onde vem | Até quando |
|---|---|---|
| nome, telefone, endereço, site e nota da empresa | busca no Google, base da Receita ou digitado | até apagar; com 6 meses parada, o programa pergunta |
| provável dono | base pública da Receita, CNPJá ou digitado, só quando pedido | igual à empresa |
| notas, etapa, compromissos, site e proposta | feitos no programa | igual à empresa |
| amostra na internet | feita no programa | 24 horas, se não for renovada |
| cobrança paga e recibo | registrado por quem usa | fica nome, valor e data, para as contas |
| quem pediu para não ser chamado | pedido da pessoa | sempre, como um código do telefone, não o número |

A ficha mostra de onde veio cada dado e quando. CPF, telefone pessoal e data de nascimento não são guardados.

## O que sai do computador

| Para | Vai | Nunca vai |
|---|---|---|
| Serper (busca) | cidade, bairro e ramo, ou o nome de uma empresa a conferir | notas, valores |
| Gemini (textos) | nome, ramo, cidade e o trecho a mudar | telefone, dono, notas |
| Cloudflare | a amostra por 24 horas; a descrição da imagem | dono, notas, valores da proposta |
| Google Agenda, se ligado | título, hora e o que fazer | notas, valores |
| CNPJá, se pedido | o CNPJ | o resto da ficha |

## Pedidos da pessoa

| Pedido | O que o programa faz |
|---|---|
| "O que você tem sobre mim?" | exporta os dados da ficha |
| "Está errado" | edita |
| "Apague" | apaga a ficha e tira a amostra do ar. Se houve cobrança paga, ficam nome, valor e data, para as contas. As cópias antigas somem quando são trocadas pelas 14 mais novas |
| "Não me chame mais" | etapa "Não contatar": some das buscas e resiste a apagar, cadastrar e importar de novo |

## Canal

O pedido é feito no mesmo lugar onde a mensagem chegou, sem formulário nem motivo. Dizer se há dados é na hora; a resposta completa sai em até 15 dias. "Não me chame mais" vale na hora.

## Dados fora do Brasil

Serper, Google e Cloudflare podem tratar os dados da tabela acima em servidores fora do Brasil. Por isso vai só o mínimo, e só quando a função é usada. Serviço sem chave não recebe nada.
