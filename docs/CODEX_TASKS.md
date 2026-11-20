# Plan d'exécution pour Codex

**Règle** : traiter une phase à la fois, créer seulement les fichiers qui servent réellement. `AGENTS.md` et `SPEC.md` priment sur toute suggestion architecturale par défaut. Les appels externes et données live ne sont pas requis pour les premiers tests.

## Phase 1 — Fondations fiables (à faire en premier)

**Mission à donner à Codex :**

> Implémente uniquement la phase 1 de `docs/CODEX_TASKS.md` en respectant `AGENTS.md` et `docs/SPEC.md`. Fais les choix techniques les plus simples et explicites. Ne crée ni connecteurs supplémentaires, ni cache, ni serveur, ni infrastructure future. Exécute les tests et documente les fonctionnalités réellement terminées.

Livrables :
- [ ] Installation locale avec `pip install -e '.[dev]'`, import `financial_data` sans erreur.
- [ ] Création **explicite** d'une base DuckDB dans le dossier utilisateur configurable (`FINANCIAL_DATA_HOME`), avec schéma initial minimal.
- [ ] `series`, `observations`, `prices`, `corporate_actions`, `sync_logs` et métadonnées de série utiles.
- [ ] Fonctions d'écriture/lecture internes **testables avec données fictives**, sans connexion réseau.
- [ ] API publique initiale : `get()`, `get_prices()`, `metadata()`, `search()` ; comportement clair pour les séries absentes.
- [ ] `get()` multi-séries sans forward-fill ; dates ordonnées ; distinction macro/market.
- [ ] Un test d'idempotence ; un test de révisions ; un test jours sans cotation ; un test install/import ; un test d'erreur d'accès.
- [ ] `README.md` actualisé avec instructions réellement testées et limites de la phase 1.

Critère d'arrêt : le package s'installe ; les tests passent ; la lecture d'une base d'exemple fonctionne sans réseau. **Ne pas créer 30 modules vides.**

## Phase 2 — Deux connecteurs et sync

- [ ] FRED et BCE/ECB : vérifier la documentation actuelle et la structure réelle des réponses avant de coder.
- [ ] Chaque provider renvoie un format commun sans écrire en base.
- [ ] Sync incrémentale, journal, validations, idempotence, erreurs propres.
- [ ] Respect de quotas et configuration des identifiants API hors Git.
- [ ] Tests hors-ligne avec échantillons de réponses ; tests réseau optionnels.
- [ ] CLI `financial-data init/sync/status` (uniquement la partie utile).

Critère d'arrêt : deux sources hétérogènes synchronisées sans adaptation du cœur et lisibles depuis la même API.

## Phase 3 — Finance quantitative

- [ ] Révisions/vintages officiels lorsqu'ils sont disponibles et `as_of` explicitement strict.
- [ ] Première source de prix (examiner ses limites et licences), OHLCV/ajustements et corporate actions seulement si les données sont attestées.
- [ ] `indicators/` : SMA, momentum, volatilité et spread, avec conventions et tests d'absence de look-ahead.
- [ ] Exemple d'intégration depuis Portfolio Engine (dans documentation ou script court, sans dépendance circulaire).

Critère d'arrêt : Portfolio Engine lit, aligne et calcule sur les données locales sans connaître les providers.

## Phase 4 — Extension maîtrisée

- [ ] Ajouter progressivement les autres fournisseurs, un à un, en s'appuyant sur le contrat éprouvé.
- [ ] Renforcer les tests de couverture des calendriers, révisions, corporate actions.
- [ ] Étudier cache de calculs **uniquement si un profilage montre un bénéfice**.
- [ ] Ajouter planification externe et sauvegardes si nécessaire.

## À chaque livraison

Rapporter en quelques lignes :
1. Fichiers ajoutés/modifiés et justification.
2. Fonctionnalités réellement disponibles ; ce qui reste à faire.
3. Commandes de tests lancées et résultat exact.
4. Risques financiers / qualité / limitations de données connus.

Ne pas modifier le périmètre de la tâche sans raison explicite. Ne pas inventer de dates de publication ni de performances.
