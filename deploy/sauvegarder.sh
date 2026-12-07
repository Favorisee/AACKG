#!/bin/sh
# /srv/grapheco/sauvegarder.sh : sauvegarde nocturne de PostgreSQL, 14 copies gardées
# mot de passe : ~/.pgpass (chmod 600) ; copie hors du serveur (scp, rsync) chaque semaine
set -e
D=/srv/grapheco/sauvegardes
mkdir -p "$D"
pg_dump -Fc -h 127.0.0.1 -U grapheco grapheco > "$D/grapheco_$(date +%F).dump"
ls -1t "$D"/*.dump | tail -n +15 | xargs -r rm
