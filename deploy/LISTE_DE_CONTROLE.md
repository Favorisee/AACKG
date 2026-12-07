# Liste de contrôle avant la remise (à cocher soi-même)

## Lancer le projet
- [ ] `python manage.py migrate` puis `python manage.py installer_demo`
- [ ] `python manage.py runserver` -> http://127.0.0.1:8000/
- [ ] Comptes de démonstration : lecteur1 / analyste1 / chercheur1 (mots de passe dans `README.md`)

## Consignes du professeur
- [ ] Accueil : tableau de fréquences + **choix de la statistique** (15 statistiques)
- [ ] Accueil : la statistique s'affiche aussi en **graphique** (barres, barres horizontales, camembert, courbe, et pour les statistiques croisées : barres groupées/« cluster », empilées)
- [ ] Accueil : **graphe de toute la base** (160 entités, 422 faits)
- [ ] Export en image : PNG/SVG du graphique statistique, PNG haute définition du graphe de connaissances, PNG/SVG du graphique de la page Résultats
- [ ] Fiche ORM `/orm/` (16 requêtes) + requête ORM visible sous chaque statistique

## Pages par séance (voir aussi /projet/)
- [ ] S2 `/http/` (requête, réponse, codes, fetch) · S3 `/faits/`, `/versions/`
- [ ] S4 `/statistiques/` · S5 `/entites/`, fiche, `/versions/<code>/`
- [ ] S6 `/regles/` (créer, modifier, supprimer), rapport de validation
- [ ] S7 `/experiences/` (filtres, création, détail, lancement) · S8 résultats, conclusions
- [ ] S9 connexion, changement de mot de passe, 403 · S10 `deploy/`, exports Turtle/SHACL

## Vérifications automatiques
- [ ] `python manage.py test` -> 59 tests OK
- [ ] `python manage.py check --deploy --settings=config.settings.prod` (avec les variables de `deploy/env.exemple`)
- [ ] `python manage.py rejouer_campagne` -> mesures identiques
