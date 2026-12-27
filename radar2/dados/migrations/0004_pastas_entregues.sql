-- De quem e cada pasta em entregas\: apagar uma empresa de vez leva so as pastas dela.
CREATE TABLE pastas_entregues (nome TEXT PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id) ON DELETE CASCADE) STRICT;
