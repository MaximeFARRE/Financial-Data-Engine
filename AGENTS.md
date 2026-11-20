# AGENTS.md — Financial Data Engine

## Mission
Construire une **bibliothèque Python locale**, réutilisable par Portfolio Engine et d'autres projets, qui collecte, valide, historise et sert des données financières via DuckDB. Le critère n°1 est la **simplicité durable** : facile à lire, tester, maintenir et étendre à ~30 fournisseurs et des centaines de séries.

## Avant de coder
1. Lire `README.md`, puis `docs/SPEC.md` (source de vérité) et `docs/CODEX_TASKS.md` (ordre de réalisation).
2. Réaliser **uniquement la phase demandée** ; ne pas anticiper les phases suivantes avec une infrastructure spéculative.
3. Examiner le code existant avant de créer un fichier, une fonction ou une dépendance.

## Règles non négociables
- **Python + DuckDB + pandas**, package installable avec `pip`. Pas de serveur, Docker, FastAPI, UI, microservices, ORM ou framework de plugins en V1.
- **Une responsabilité, un endroit** : fournisseurs = récupération/normalisation ; `database.py` = persistance ; `sync.py` = orchestration ; `validate.py` = contrôles ; `indicators/` = calculs ; `api.py` = interface publique.
- Chaque fournisseur est un **module isolé** dans `providers/` ; même contrat de sortie. Ne pas lui laisser créer ses tables, écrire en base ou implémenter ses propres systèmes de retry/logging.
- Éviter les classes, couches d'abstraction, fichiers et paramètres inutiles. Préférer de petites fonctions explicites. Extraire du code commun **après un vrai doublon**, pas par anticipation.
- Aucune donnée inventée : pas de remplissage implicite des jours non cotés, pas de fausse date de publication, pas de total return supposé à partir d'un prix ajusté.
- Pour les indicateurs macro : **préserver les révisions** et séparer date de période, date de publication/vintage si connue et date de collecte. `as_of` ne doit jamais présenter une donnée comme historiquement disponible sans preuve.
- Provenance explicite : source, code source, fréquence, unité, devise, méthode d'ajustement et qualité/limites lorsque disponibles.
- Les données et clés API sont **hors Git**. Configuration minimale par variable d'environnement ; chemin de stockage personnalisable.
- Toute modification de schéma passe par une migration simple et testée ; ne pas recréer silencieusement la base ni migrer sur une simple lecture.
- Respecter les limites d'API et conditions d'usage. Ne pas prétendre que toutes les données ou tous les droits sont gratuits.
- Si une décision n'est pas définie, choisir la solution la plus simple **sans sacrifier l'exactitude financière**, puis la documenter en quelques lignes.

## Qualité et livraison
- Tester les contrats métier et les cas limites (révisions, doublons, calendriers, données manquantes, changements d'ajustements, idempotence de synchronisation, absence de look-ahead).
- Préférer les tests avec petits jeux de données fictifs, déterministes, sans réseau. Tests d'intégration réseau séparés/optionnels.
- À chaque tâche : fournir un résumé des changements, tests réellement lancés, limites connues et prochaine étape. **Ne pas déclarer une fonctionnalité opérationnelle sans l'avoir vérifiée.**
- Garder `README.md` et `docs/SPEC.md` alignés sur les fonctionnalités effectivement disponibles.
