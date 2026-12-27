# Arquitetura

Um processo Python com janela em Qt (QML), regras em Python puro e SQLite no disco. Uma pessoa, um computador. Nada fica rodando com o programa fechado.

## Camadas

```mermaid
flowchart TD
    T["Telas: QML e pontes<br>documentos em PDF"] --> R["Regras: empresas, busca, receita,<br>sites, ia, vendas, agenda"]
    R --> F["Saída: rede, busca segura,<br>prévia local, publicação"]
    F --> B["Base: dados, segredos,<br>registro, tarefas, ajustes"]
```

A seta é a única direção. `tests/test_camadas.py` lê os imports do código e recusa três coisas: import no sentido contrário, Qt dentro das regras e Chromium fora da tela do editor. O mesmo teste prova que pega um import errado.

## Como uma tela conversa com o resto

Cada área tem uma ponte em `radar2/telas/ponte_*.py`. A tela mostra e pede; a ponte repassa; quem decide é a regra. Um teste recusa comparação de preço, etapa ou prazo dentro das pontes.

- **Trabalho curto:** `tarefas.rodar` executa fora da tela, com conexão própria ao banco.
- **Trabalho longo** (busca, base da Receita, imagens, publicação, cópia): guarda o progresso na tabela `trabalhos`. Se o programa fechar no meio, ao abrir aparece "Continuar".
- **Limite:** 50 ms por chamada na tela. Acima disso, um vigia anota no registro.
- Rede nunca acontece dentro de uma escrita no banco.

## O site é um documento, não um texto solto

O site fica guardado em seções e campos com formato fechado (`radar2/sites/documento.py`). O programa monta o HTML a partir dele.

- Toda mudança, por clique ou pela IA, passa por `radar2/sites/operacoes.py`, com a mesma conferência.
- A IA devolve operações sobre campos que existem. Ela nunca escreve HTML, CSS ou script.
- Cada mudança vira uma versão, e dá para voltar a qualquer uma.

## O editor

O site em edição é servido só em `127.0.0.1`, com porta e código sorteados, e aparece num Chromium embutido que só carrega nessa tela. Ele não alcança a internet: uma barreira recusa todo pedido que não seja da página local daquele site. As outras telas não carregam o Chromium, e um teste confere.

## Rede

Só duas portas saem do programa:

| Porta | Para quê | Limites |
|---|---|---|
| `radar2/rede.py` | serviços: busca, IA, Cloudflare, Google Agenda, base pública de CNPJ | só HTTPS, lista fechada de endereços, tempo e tamanho máximos; o que gasta crédito não se repete sozinho |
| `radar2/empresas/busca_segura.py` | abrir o site de uma empresa para analisar | recusa rede interna, conecta no IP conferido e confere de novo a cada redirecionamento |

## A amostra na internet

`publicador/worker.js` é um Cloudflare Worker pequeno. Ele só lê e conta aberturas; quem grava é o programa. Cada amostra tem um código sorteado de 22 caracteres e prazo de 24 horas, conferido a cada abertura. Depois do prazo, a página responde que saiu do ar.

O programa não tem poder de trocar o Worker: a chave guardada nele só mexe no armazenamento das amostras e na geração de imagens.

## Dados no disco

Tudo em `%LOCALAPPDATA%\RadarDoCliente2`, fora da pasta do programa. A base da Receita fica num banco separado, para poder ser apagada sem tocar nas empresas guardadas. A variável `RADAR2_DADOS` troca essa pasta nos testes.

As mudanças de banco são arquivos numerados em `radar2/dados/migrations`. Se uma falha, o banco volta ao estado anterior.
