-- Motivo de "Perdido" e campos mudados a mao: busca nova nao troca campo que esta na lista.
ALTER TABLE empresas ADD COLUMN motivo_perdido TEXT;
ALTER TABLE empresas ADD COLUMN campos_editados TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(campos_editados));
