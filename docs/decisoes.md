# Decisões

O código cita estas decisões pelo número, por exemplo `(I4)`. Aqui está o que cada uma diz e o motivo. Nos comentários, "ele" é quem usa o programa. Códigos com três letras, como `QUA5` ou `FUN4`, são critérios de aceite, e cada um aparece no nome ou no texto do teste que o confere.

## Produto

| Nº | Decisão | Por quê |
|---|---|---|
| P6 | O navegador nunca abre sozinho, só com um clique | quem usa precisa saber quando algo sai do programa |
| P11 | O banco começa vazio e pode receber só telefone, etapa e data de uma versão antiga | trazer o mínimo |
| X1, X2 | Tema claro e escuro, com contraste conferido em teste | leitura confortável nos dois |

## Empresas

| Nº | Decisão | Por quê |
|---|---|---|
| B1 | A busca mostra o saldo de créditos e reaproveita o que já foi buscado | não gastar duas vezes |
| B2 | Previsão de créditos antes de buscar | sem surpresa |
| B4 | A situação do site tem estados separados, inclusive "não deu para conferir" | na dúvida, o programa não afirma |
| B7 | O dono aparece como "provável" quando não há certeza; no empate, a pessoa escolhe | a base pública não prova quem é o dono |
| B8 | CPF que vem no nome de MEI é cortado antes de gravar | dado que não é preciso não se guarda |
| B9 | A foto que veio na busca entra na capa da amostra, só no computador | no link, vale a E5 |

## Venda e agenda

| Nº | Decisão | Por quê |
|---|---|---|
| V1 | Etapas do funil; o programa não muda a etapa sozinho | quem conhece a conversa é a pessoa |
| V3 | Respostas prontas e as que a pessoa criar | neste repositório, os textos são de exemplo |
| V4 | A mensagem é sempre enviada à mão | nada de disparo em massa |
| V5 | Lembrete para quem não respondeu | cancelado quando a pessoa responde ou pede para parar |
| V6 | Agenda no programa e no Google Agenda, se for ligada | o aviso chega ao celular |
| V7, V8 | Metas, indicações e números do mês saem dos dados; cada número abre a lista que o explica | número sem origem não ajuda |

## Site e IA

| Nº | Decisão | Por quê |
|---|---|---|
| S1 | O site é guardado em campos, e o programa monta o HTML | a IA do programa só sugere textos e imagens, não escreve o HTML |
| S3 | Visual próprio do ramo ou geral, escolhido a cada site | |
| S6 | Todas as versões ficam guardadas | dá para voltar |
| S7, S10, S11 | Salvar como modelo, assinatura opcional e várias fotos de uma vez | |
| S12 | O movimento segue a opção escolhida no site | |
| I1, I7 | IA nos textos, nas imagens e na descrição de cada cena | |
| I3 | Imagem paga só depois de mostrar o valor e ter o sim | custo zero por padrão |
| I4 | Para a IA vão nome, ramo, cidade e o trecho a mudar; nunca telefone nem dono | mínimo necessário |
| I5 | Preço, depoimento e contato só entram digitados; serviço sugerido sai marcado como exemplo | não inventar em nome de ninguém |
| I6 | Acabou a cota grátis: avisa e usa textos prontos | |

## Amostra, entrega e cobrança

| Nº | Decisão | Por quê |
|---|---|---|
| E5 | Foto da empresa só vai ao ar com a autorização do dono | |
| E7 | Proposta em PDF, que não muda depois de criada | o combinado fica guardado |
| E8, E10 | O site entregue sai em pasta pronta para hospedar, com lembrete de renovação | |
| E11 | O link leva o nome da loja, mas quem abre a página é o código sorteado | |
| E12 | A mensagem da amostra diz quem fala e que o link é temporário | |
| C1 | Tabela de preços editável | neste repositório, os valores são de exemplo |
| C2, C3 | Pix com a chave de quem usa, sem intermediário; a pessoa marca o que foi pago | o programa não vê a conta do banco |

## Dados

| Nº | Decisão | Por quê |
|---|---|---|
| D1 | Cópia diária na pasta escolhida, sem as chaves dos serviços | |
| D2 | Empresa parada há 6 meses: o programa pergunta se apaga | |
| D3 | Só contato público do negócio; apagar a pedido | |
| D4, D5 | Chave só se digita no programa; dado de cliente nunca entra no Git | `tests/test_git.py` confere |

## Técnicas

| Escolha | Por quê | Deixado de lado |
|---|---|---|
| Qt com QML | janela própria, sem navegador | Electron, janela de navegador |
| `urllib` da biblioteca padrão | menos pacotes para vigiar | requests, httpx |
| Chaves cifradas pelo Windows (DPAPI) | presas ao usuário do computador | arquivo `.env` |
| PDF feito pelo Qt | não precisa abrir o Chromium | imprimir HTML |
| Programa em pasta, não em arquivo único | abre mais rápido e deixa as bibliotecas do Qt trocáveis, como a LGPL pede | um `.exe` só |
