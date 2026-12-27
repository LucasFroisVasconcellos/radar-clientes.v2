-- A carga nova entra em tabelas a parte e troca com a que vale no fim, de uma vez.
CREATE TABLE pedido (id INTEGER PRIMARY KEY CHECK (id=1), mes TEXT NOT NULL, cidades TEXT NOT NULL CHECK (json_valid(cidades)), dono INTEGER NOT NULL, criado_em TEXT NOT NULL) STRICT;
CREATE TABLE base (id INTEGER PRIMARY KEY CHECK (id=1), mes TEXT NOT NULL, cidades TEXT NOT NULL CHECK (json_valid(cidades)), dono INTEGER NOT NULL, rejeitadas INTEGER NOT NULL, pronta_em TEXT NOT NULL) STRICT;
CREATE TABLE conferencia (id INTEGER PRIMARY KEY CHECK (id=1), mes TEXT NOT NULL, conferido_em TEXT NOT NULL) STRICT;
CREATE TABLE novos_estabelecimentos (cnpj TEXT PRIMARY KEY CHECK (length(cnpj)=14), raiz TEXT NOT NULL, matriz INTEGER NOT NULL, fantasia TEXT NOT NULL, razao TEXT NOT NULL DEFAULT '',
  situacao TEXT NOT NULL, abertura TEXT, cnae TEXT NOT NULL, uf TEXT NOT NULL, municipio TEXT NOT NULL, logradouro TEXT NOT NULL, numero TEXT NOT NULL, bairro TEXT NOT NULL, cep TEXT NOT NULL,
  telefone TEXT, email TEXT, mei INTEGER, mes TEXT NOT NULL) STRICT;
CREATE INDEX idx_novos_raiz ON novos_estabelecimentos(raiz);
CREATE TABLE novos_socios (raiz TEXT NOT NULL, nome TEXT NOT NULL, qualificacao TEXT NOT NULL, entrada TEXT, PRIMARY KEY (raiz, nome, qualificacao)) STRICT;
CREATE INDEX idx_est_numero ON estabelecimentos(uf, municipio, numero);
