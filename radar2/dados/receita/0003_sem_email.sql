-- O e-mail nao e usado por nada: sai do que ja foi baixado (LGPD, "Minimo").
UPDATE estabelecimentos SET email=NULL WHERE email IS NOT NULL;
UPDATE novos_estabelecimentos SET email=NULL WHERE email IS NOT NULL;
