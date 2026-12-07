# SUIVI du projet — où est quoi, et pourquoi

But : pouvoir répondre vite à « explique-moi ce fichier / cette ligne » (HTML, CSS, Python, ORM).
Le code est commenté en français ; ce fichier donne la carte.

## Carte des fichiers

| Fichier | Rôle | Séance |
|---|---|---|
| `config/settings/base.py, dev.py, prod.py` | réglages communs / poste / serveur | 10 |
| `config/urls.py` | adresses racine : admin, comptes, expériences, graphe | 2, 9 |
| `graphe/models.py` | TypeEntite, Entite, Relation, VersionGraphe, Fait, Regle + contraintes | 3, 6 |
| `graphe/management/commands/importer_graphe.py` | importe le CSV (transaction, bulk_create, empreinte) | 4 |
| `graphe/services.py` | empreinte SHA-256, `valider()`, données du graphe, export Turtle | 4, 6 |
| `graphe/stats.py` | statistiques de l'accueil (values + annotate + Count) | consigne prof |
| `graphe/requetes_orm.py` | 16 requêtes ORM commentées (page `/orm/`) | 4, 8 |
| `graphe/forms.py` | `RegleForm` (ModelForm + `clean()`) | 6 |
| `graphe/views.py`, `graphe/urls.py` | pages : accueil, entités, fiche, stats, règles, rapport | 2, 4, 5, 6, 9 |
| `graphe/templates/graphe/*.html` | gabarits HTML (base, menu, accueil, entites...) | 2, 5, 6 |
| `graphe/static/graphe/style.css` | mise en forme (variables, flex, grid, media query) | 2 |
| `graphe/static/graphe/graphe.js` | dessin du graphe complet (vis-network) | accueil |
| `experiences/models.py` | Experience, Execution, Strategie | 7 |
| `experiences/moteur.py` | fonctions pures : masquer, candidats, 4 stratégies, mesures | 7 |
| `experiences/services.py` | file d'attente, `lancer()`, `creer_campagne()` | 7 |
| `experiences/analyse.py` | paires, bootstrap, permutation, Holm | 8 |
| `experiences/views.py` | `resume()` (Avg), tableau SVG, conclusions, CSV, JSON | 8, 9 |
| `graphe/management/commands/creer_roles.py` | groupes et permissions + comptes démo | 9 |
| `*/tests.py` | 41 tests (modèles, vues, droits, moteur, campagne) | 9 |
| `deploy/` | Gunicorn, Nginx, minuteries, sauvegarde | 10 |

## Comment une page est construite (à savoir expliquer)

`adresse (urls.py) -> vue (views.py) -> requête ORM -> contexte -> gabarit (.html) -> page`

Exemple : `/entites/?q=mbou` -> `urls.py` -> `views.entites` lit `request.GET`, filtre avec
`Entite.objects.filter(nom__icontains=q)`, pagine, appelle `render(request, "graphe/entites.html", contexte)`.

## Pour mercredi : requêtes ORM

Voir la page `/orm/` (code + résultat réel) et `graphe/requetes_orm.py`. Modèle de réponse :
1. « Quelle table ? » -> le modèle (`Entite`, `Fait`...). 2. « Quelle condition ? » -> `filter(...)`,
`__` pour suivre une clé étrangère. 3. « Que veut-on ? » -> `count()`, `values_list()`, `get()`.
4. « Par groupe ? » -> `values("x").annotate(n=Count("id"))`.
Piège classique : deux conditions dans le MÊME `filter()` = même fait.

## Fait / à faire

- Fait : séances 3 à 9 intégrées, accueil avec statistiques et graphe, 41 tests, 93 % de couverture.
- Fait en fichiers, non exécuté sur serveur : séance 10 (`deploy/`).
- Non fait : rapport de 5 pages et soutenance (séance 10), mise en ligne réelle.
- Remarque : l'historique Git contient encore l'ancienne SECRET_KEY de test (`django-insecure...`) ;
  la liste de contrôle S10 demande qu'aucun résultat n'apparaisse (`git log -p | grep django-insecure`).
  Le projet n'utilise plus cette clé (dev.py : clé de développement ; prod : variable d'environnement).


## Ajouts de la dernière version (graphiques, exports, pages)
- **Statistiques en graphiques** (`graphe/static/graphe/charts.js`, SVG sans bibliothèque) : barres, barres horizontales, camembert, courbe ; pour les 4 statistiques croisées « [Cluster] » : barres groupées, empilées. Le menu de l'accueil charge la statistique par `fetch` (`/stats/fragment/`).
- **Exports d'images** : PNG/SVG du graphique, PNG haute définition (3000 x 2000) du graphe de connaissances, PNG/SVG du graphique des résultats ; CSV du tableau (`/export/stats/<code>.csv`).
- **Nouvelles pages** : `/projet/`, `/http/` (+ `/http/code/<n>/`), `/faits/`, `/versions/`, `/versions/<code>/`, modification/suppression d'une règle, `/export/regles.ttl` (SHACL), création/détail/lancement d'une expérience, changement de mot de passe.
- **API** : `/api/stats/<code>/` (JSON). **Commande** : `rejouer_campagne`.
- Tests : 59, couverture 91 %. Le rôle `chercheur` a maintenant 11 permissions (ajout de `delete_regle`).

- Correctif couleurs du graphe : `group` retiré de graphe.js (la palette automatique de vis-network écrasait les couleurs de la légende).
