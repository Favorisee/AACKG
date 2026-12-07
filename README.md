# GraphÉco / AACKG — projet Django (ISE L3, ISSEA)

Plateforme Django qui stocke un graphe de connaissances (422 faits, 160 entités),
le valide par des règles, conduit une étude de 120 expériences reproductibles et
publie les résultats (tableau de bord, tests Holm, exports).

## Reconstruction pas à pas (poste de développement)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py installer_demo        # import v1.0 + règle + rôles + 120 expériences
python manage.py createsuperuser       # (facultatif) compte pour /admin/
python manage.py runserver
```

`installer_demo` enchaîne : `importer_graphe donnees/graphe_v1.csv --graphe v1.0 --geler`,
`creer_regles`, `creer_roles --demo`, `creer_campagne --graphe v1.0`, `executer_experiences --max 200`.

## Résultats attendus (preuves de reproductibilité)

| Contrôle | Attendu |
|---|---|
| Empreinte de v1.0 | `def5c646e62f` (SHA-256 complet affiché sur l'accueil) |
| Faits / entités / fictives | 422 / 160 / 44 |
| Exécutions terminées | 120 |
| Hits@10 moyen sans règle (25, 50, 75 %) | 0,973 / 0,867 / 0,658 |
| Hits@10 moyen avec filtrage | 0,993 / 0,930 / 0,820 |
| Écart filtrage - référence, p Holm | +0,020 (0,510) / +0,063 (0,014) / +0,162 (0,009) |
| `python manage.py test` | 41 tests OK |
| Couverture (`coverage run --source=graphe,experiences manage.py test`) | 93 % |

## Comptes de démonstration (créés par `creer_roles --demo`)

| Compte | Mot de passe | Droits |
|---|---|---|
| lecteur1 | Lecteur-2026-demo | règles, tableau de bord |
| analyste1 | Analyste-2026-demo | + export CSV |
| chercheur1 | Chercheur-2026-demo | + créer une règle, lancer la campagne |

## Pages

| Adresse | Contenu | Accès |
|---|---|---|
| `/` | statistique au choix + graphe complet | public |
| `/entites/`, `/entites/<id>/` | recherche, filtre, pagination, fiche | public |
| `/statistiques/` | faits par relation, degrés, empreinte | public |
| `/orm/` | fiche de requêtes ORM exécutées | public |
| `/export/graphe.ttl`, `/api/graphe/` | export Turtle, JSON du graphe | public |
| `/regles/`, `/regles/nouvelle/`, `/versions/<code>/rapport/` | règles, validation | connecté (création : chercheur) |
| `/experiences/`, `/experiences/tableau/`, `/experiences/conclusions/` | campagne, résultats | connecté |
| `/experiences/export/executions.csv`, `/experiences/api/resume/` | exports | analyste (CSV), connecté (JSON) |

## Mise en ligne (séance 10)

Fichiers prêts dans `deploy/` : `grapheco.service` (Gunicorn), `nginx-grapheco.conf`,
minuteries des campagnes et de la sauvegarde, `sauvegarder.sh`, `env.exemple`.
Réglages : `config/settings/{base,dev,prod}.py` ; `prod.py` lit ses secrets dans l'environnement
(`python manage.py check --deploy` : *no issues* avec les variables de `env.exemple`).
Ces fichiers n'ont pas pu être exécutés sur un vrai serveur depuis ce dépôt : la liste de contrôle
de mise en ligne (HTTPS, pare-feu, restauration testée) reste à cocher sur le serveur.


## Ajouts de la dernière version (graphiques, exports, pages)
- **Statistiques en graphiques** (`graphe/static/graphe/charts.js`, SVG sans bibliothèque) : barres, barres horizontales, camembert, courbe ; pour les 4 statistiques croisées « [Cluster] » : barres groupées, empilées. Le menu de l'accueil charge la statistique par `fetch` (`/stats/fragment/`).
- **Exports d'images** : PNG/SVG du graphique, PNG haute définition (3000 x 2000) du graphe de connaissances, PNG/SVG du graphique des résultats ; CSV du tableau (`/export/stats/<code>.csv`).
- **Nouvelles pages** : `/projet/`, `/http/` (+ `/http/code/<n>/`), `/faits/`, `/versions/`, `/versions/<code>/`, modification/suppression d'une règle, `/export/regles.ttl` (SHACL), création/détail/lancement d'une expérience, changement de mot de passe.
- **API** : `/api/stats/<code>/` (JSON). **Commande** : `rejouer_campagne`.
- Tests : 59, couverture 91 %. Le rôle `chercheur` a maintenant 11 permissions (ajout de `delete_regle`).
