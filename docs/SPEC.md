# Spécification — Financial Data Engine

Ce document est la **référence fonctionnelle et technique** du projet. Il définit les invariants, pas une obligation de construire tout immédiatement. Pour la séquence d'implémentation, voir `CODEX_TASKS.md`. La phase 4 ajoute les connecteurs Yahoo Finance (OHLCV split-adjusted, `adjusted_close`, dividendes et splits dans `corporate_actions`), DBnomics, Stooq, Cboe, Banque mondiale, Treasury Fiscal Data, Eurostat, Fed de New York, Frankfurter, BIS, INSEE et EIA ainsi que les indicateurs drawdown et z-score et le diagnostic `health()` ; la phase 3 fournit une migration explicite, des clichés FRED à date exacte pour `as_of`, les prix quotidiens bruts Alpha Vantage et des indicateurs rétrospectifs. Voir le README pour les garanties et limites effectives ; FRED (`search_fred`, `sync`, `sync_vintage` ALFRED, `fred_public`), EIA, Alpha Vantage (`compact`), Yahoo Finance, Cboe, Frankfurter, NY Fed, Treasury Yields et SSGA ont été vérifiés en ligne.

## 1. Périmètre et principes

- **Public** : Portfolio Engine, outils de gestion de patrimoine, recherche macro, scripts Python et futurs projets.
- **Cible** : quelques centaines puis des milliers de séries, 20 à 30 ans d'historique (voire davantage), au maximum quelques dizaines de fournisseurs.
- **Priorités** : justesse, traçabilité, API simple, synchronisations reproductibles, peu de code.
- **Non-objectifs V1** : tick-by-tick, streaming haute fréquence, serveur multiutilisateurs, API HTTP, UI, redistribution publique de données protégées.
- **Contrainte métier** : une série ne change pas silencieusement de définition, devise, fournisseur, unité ni de convention d'ajustement au cours du temps.

## 2. Contrat de la bibliothèque

API publique cible (à implémenter progressivement) :

```python
import financial_data as fd

fd.get("US_CPI", start="2000-01-01", end="2026-01-01")
fd.get(["SP500", "US_10Y"], start="2010-01-01")
fd.get("US_CPI", as_of="2020-06-15")
fd.get_prices("LQQ", start="2015-01-01")  # OHLCV avec champs explicites
fd.search("taux 10 ans")
fd.metadata("SP500")
fd.sma("SP500", window=200)
fd.spread("US_10Y", "US_2Y")
fd.sync(series=["US_CPI", "SP500"])
fd.status()
```

- Retours par défaut : `pandas.Series` pour une série, `pandas.DataFrame` pour plusieurs séries et OHLCV.
- Dates triées, types cohérents, identifiant de série explicite ; le multicourbe fait une **union de dates sans forward-fill** par défaut.
- Le `get()` de marché choisit un **champ documenté** (par défaut `close`), jamais un total return inventé. `get_prices()` permet de choisir OHLCV et de connaître l'ajustement réel.
- La fréquence native reste intacte : une série mensuelle n'est pas « quotidienne » par interpolation automatique.
- `as_of` = **état publiquement connaissable à la date** seulement si les métadonnées de publication/versions le permettent. Si non, lever une erreur explicite ou indiquer l'absence de garantie : jamais de faux historique point-in-time.
- Une interface publique courte et stable ; pas d'obligation pour l'appelant de connaître DuckDB, FRED ou les chemins internes.
- La découverte distante FRED est exposée séparément par `search_fred` ; `search` recherche uniquement les séries locales. `sync()` sans argument synchronise les séries enregistrées, sans sélectionner automatiquement des séries du catalogue distant.
- `search_catalog` consulte un catalogue embarqué de séries candidates BCE ; `register_catalog` enregistre une série choisie sans télécharger d'observations. La date de dernière observation indiquée est celle constatée lors de la constitution du catalogue.
- `search_ecb` découvre des clés SDMX à distance en demandant une observation récente par série ; cette recherche n'enregistre rien dans la base locale.
- `search_dbnomics` parcourt les métadonnées d'un jeu de données précis sans observations ; l'unité reste à vérifier à la source.
- Les connecteurs BIS, EIA et INSEE acceptent des identifiants de série ou des dimensions explicites. Ils refusent les réponses ambiguës et vérifient fréquence et unité ; EIA et INSEE comparent aussi la définition. Le catalogue embarqué comprend des métadonnées BCE, Banque mondiale, BIS, EIA et Cboe, sans observations.
- Le Trésor américain fournit des taux au pair nominaux et réels par maturité ; l'archive 1990–2024 et les flux annuels sont vérifiés avant écriture. Les indices actions BCE dans le catalogue sont des moyennes mensuelles de clôtures, à convention de rendement non confirmée.
- Les fichiers quotidiens Kenneth French fournissent des rendements en pourcentage, non des niveaux d'indices : facteurs long-short et portefeuilles pondérés par capitalisation sont identifiés séparément. Les données courantes ne constituent pas un historique point-in-time.
- Les NAV quotidiennes State Street sont stockées dans le champ `close` avec le type `fund NAV` et la convention `unadjusted NAV`. Elles ne sont ni des cours négociés ni des rendements totaux ; les NAV nulles ou absentes ne sont pas écrites et sont comptées dans le journal qualité.
- CNN Fear & Greed est fourni par un miroir tiers dont la provenance change en 2021 ; les ratios put/call Cboe concernent les volumes. Les archives Cboe sont figées en 2019 et les jours ultérieurs doivent être collectés ou demandés explicitement ; aucun historique point-in-time n'est supposé.
- Le catalogue inclut courbes BCE, taux et volumes de crédit, macro Eurostat, spreads FRED et prix mensuels de matières premières de la Banque mondiale. Les spreads FRED sont accessibles via le CSV public ; leur accès par l’API avec clé reste à vérifier ; le connecteur Pink Sheet refuse une colonne signalée incohérente par le classeur source.

- Les indices Total Return quotidiens MSCI, STOXX, Euronext et le S&P 500 via StockQuote conservent leur source, leur devise et leur variante nette ou brute lorsqu’elle est connue. Euronext ne fournit que deux ans glissants ; StockQuote est un miroir tiers. Les périodes avant la première observation ne sont pas reconstruites.

- `ensure` résout un identifiant exact, enregistre si nécessaire, synchronise et indique les observations effectivement stockées. OpenFIGI sert à vérifier les identifiants et les ambiguïtés ; la découverte de nouveaux ETF est limitée aux NAV State Street non ajustées. Une ambiguïté, une donnée absente ou une erreur de fournisseur n’est jamais présentée comme un téléchargement réussi.

## 3. Stockage — 5 tables initiales (DuckDB)

L'objectif est **cinq tables**, pas une table par indicateur ou fournisseur. Un modèle relationnel minimal suffit ; les colonnes listées sont des **champs conceptuels**, Codex doit fixer des types et contraintes cohérents.

### A. `series` — registre des séries

Une ligne par série source logique **et par définition immuable** :

| Champ | Sens |
|---|---|
| `series_id` | Identifiant interne stable (`US_CPI`, `SP500`, `LQQ`...) |
| `name`, `kind` | Nom lisible ; `macro` / `market` / autre |
| `provider`, `provider_code` | Fournisseur et identifiant d'origine |
| `frequency`, `unit`, `currency` | Fréquence, unité, devise si pertinent |
| `calendar`, `timezone` | Calendrier de marché et fuseau si pertinents |
| `value_kind`, `adjustment` | Niveau de prix, rendement total, prix ajusté, etc. |
| `metadata` | JSON pour les propriétés rares : saisonnalité, licence, méthodologie, lien de source, note de qualité... |

**Choix de simplicité** : `series_id` pointe vers **une source et une définition précises**. Deux fournisseurs pour le même indicateur = deux identifiants distincts (ou un alias explicite résolu en amont). Ne pas fusionner silencieusement des séries « équivalentes ». Les aliases et tables de correspondance ne seront ajoutés que lorsqu'un besoin réel le justifiera.

### B. `observations` — données temporelles non OHLCV

- `series_id`, `observation_date`/période, `value` numérique ; statut éventuel (`provisoire`, etc.).
- `vintage_date` / date de version **si la source la donne**.
- `published_at` / `available_at` **uniquement si connu avec une fiabilité documentée**, éventuellement date sans heure selon la source.
- `fetched_at` : horodatage de notre collecte (distinct de la date de publication).
- Provenance rattachée à `series_id`, et métadonnées additionnelles limitées si nécessaires.
- En cas de **révision de valeur**, conserver l'ancienne et la nouvelle version ; l'ingestion idempotente ne crée pas de duplicata pour une valeur identique.

**Différences fondamentales** :
1. `observation_date` = date/période à laquelle l'indicateur s'applique (ex. CPI de janvier).
2. `published_at` / `vintage_date` = quand le marché a pu connaître la donnée, **si connu**.
3. `fetched_at` = quand notre moteur a constaté la donnée.

L'historique « observé depuis que nous collectons » **ne remplace pas** un historique officiel des publications. Pour une reconstitution point-in-time, utiliser par priorité les vintages officiels (ex. ALFRED), documenter leur précision temporelle et ne pas extrapoler des horodatages absents. Un simple `fetched_at` ne garantit pas qu'une donnée était publiquement disponible plus tôt.

### C. `prices` — données quotidiennes de marché

- `series_id`, `session_date`, `open`, `high`, `low`, `close`, `volume` (nullable), éventuellement `adjusted_close` selon sens attesté ; `fetched_at` et statut qualité.
- Les champs impossibles pour un indice (ex. volume) restent **NULL**, pas 0 inventé.
- Une séance inexistante n'est pas une ligne manquante à remplir. Aucun week-end créé artificiellement.
- Si un fournisseur corrige ses cours, conserver une trace exploitable de la correction (version/changement constaté) sans dupliquer les rechargements identiques. Le choix SQL le plus simple et les coûts associés doivent être explicités.
- **Pas de confusion** `close` / `split-adjusted` / `dividend-adjusted` / `total-return index` : méthodologie et source visibles dans `series`.

### D. `corporate_actions`

Dividendes et splits vérifiés : `series_id`, type d'événement, date ex-dividende / date effective, montant ou ratio, devise, source et date de récupération. Ne jamais déduire arbitrairement un dividende d'une colonne `adj_close`. Éviter de recalculer un indice TR tant que les entrées et conventions ne sont pas vérifiées.

### E. `sync_logs`

Pour chaque exécution : source/séries, début/fin, état, nombres de lignes nouvelles/modifiées/ignorées, dernière période couverte, erreurs résumées, contrôles qualité. Logs utiles au diagnostic sans système de monitoring démesuré.

### Évolution du schéma

- Une version de schéma simple (ex. `PRAGMA user_version` si supporté et vérifié ou table minimale dédiée en cas de besoin). **Pas de migration lourde au lancement**.
- Toute migration doit être **explicite et testée**, jamais déclenchée par une lecture ordinaire.
- DuckDB sert à l'analyse ; ne pas supposer des écritures simultanées depuis plusieurs processus. Un seul processus responsable des écritures.

Les séries FRED accessibles par page et CSV publics peuvent être enregistrées avec `register_fred_public`. Les métadonnées source, fréquence, unité et désaisonnalisation sont contrôlées à chaque synchronisation ; ces données révisées ne constituent pas des vintages utilisables avec `as_of`.

## 4. Calendriers, fréquences et trous de données

Les indices Betashares de rendement total des fonds sont calculés par l'émetteur en AUD sur la NAV, après frais de gestion et avec distributions réinvesties. Ils ne sont ni des prix cotés ni des indices de référence ; l'éventuelle couverture de change est indiquée en métadonnées. La date courante à Sydney est exclue et `as_of` n'est pas disponible. Les conditions du fournisseur limitent l'usage à la référence personnelle et le site indique s'adresser aux résidents australiens ; vérifier les droits applicables.

Les portefeuilles de recherche Kenneth French taille/value comprennent les zones développées hors États-Unis, Japon et Asie-Pacifique hors Japon. Ils sont exprimés en rendement quotidien simple en pourcentage et en USD, dividendes inclus ; ils ne sont pas des ETF ou des niveaux d'indices négociables.

Dix portefeuilles industriels américains Kenneth French sont disponibles en rendements quotidiens simples pondérés par capitalisation. Les secteurs suivent les codes SIC de la source, pas GICS ; ces portefeuilles de recherche ne modélisent pas les frais de transaction réels et ne sont pas des fonds cotés.

Les indices de stratégie Cboe pris en charge sont des niveaux Total Return de stratégies hypothétiques ; leur date de lancement et le caractère rétrospectif de l'historique antérieur figurent dans les métadonnées. Le CSV peut offrir une couverture plus courte que l'historique annoncé par Cboe.

- Marchés : séries cotées uniquement sur les séances pertinentes ; week-ends et jours fériés absents normalement.
- Macro : observation mensuelle/trimestrielle avec date/période de référence, pas de duplication quotidienne implicite.
- Distinguer **jour non coté**, **séance manquante**, **suspension**, **absence légitime d'une valeur** et **erreur de récupération**.
- Contrôler la continuité seulement avec un calendrier fiable pour l'actif (échange, zone, instrument) ; à défaut, rapporter une incertitude et ne pas inventer des jours ouvrés.
- Fusionner des fréquences à la demande avec une politique explicite (`intersection`, `union`, `ffill` choisi par le client), **jamais de remplissage par défaut**.
- Horaires/fuseaux : sessions journalières identifiées par la **date de séance locale** ; timestamps UTC avec timezone seulement pour les données intrajournalières ou les publications horodatées.

## 5. Fournisseurs : extensibilité sans framework

Chaque provider dans `providers/<nom>.py` :
1. Télécharger via API/bibliothèque/format autorisé, avec paramètres clairs (séries, dates).
2. Transformer vers un format commun **sans écrire dans DuckDB**.
3. Remonter métadonnées, valeurs manquantes, erreurs et précision disponible des dates.
4. Respecter quotas, pagination, retry simple à backoff (mutualisé seulement si plusieurs fournisseurs en ont vraiment besoin).

**Ne pas** créer d'interface abstraite avancée ou de registre dynamique en V1. Une petite correspondance explicite `provider_name -> fetch_function` dans `sync.py` suffit pour une trentaine de modules. Regrouper les helpers uniquement en cas de duplication prouvée.

Ordre de priorité suggéré : **FRED** (avec vintages ALFRED lorsque l'accès le permet), **BCE/ECB**, puis DBnomics, Eurostat, OCDE, Stooq et Yahoo via une intégration non officielle si autorisée. Développer **deux connecteurs seulement** pour valider le contrat avant d'élargir.

## 6. Synchronisation et qualité

- Actualisation **incrémentale et idempotente** : répétée à données identiques = pas de lignes en double.
- Une récupération doit pouvoir échouer sans corrompre l'ensemble de la base (validation et écriture transactionnelle par lot lorsque pertinent).
- Contrôles initiaux : types, dates triables, absence de doublons de clé logique, valeurs nulles/absentes, sauts extrêmes signalés mais pas effacés, fréquence et unité cohérentes.
- On **signale** une anomalie ; on ne corrige ni n'interpole silencieusement des prix ou chiffres macro.
- Valeurs zéro, négatives ou non disponibles ne signifient pas la même chose selon l'indicateur.
- Stocker la provenance et le résultat des contrôles ; garder les réponses brutes en fichiers séparés **seulement si nécessaire** à l'audit ou à un format difficile à reconstruire.
- Respecter secrets, quotas, ToS, licences et éventuelles interdictions de partage ou réutilisation commerciale.

## 7. Indicateurs dérivés

- 19 fonctions calculent à la demande dans `indicators/`. Les 18 indicateurs de prix acceptent un identifiant local ou une `pandas.Series` numérique à index unique et croissant ; `compound_overnight_index` exige une Series et un calendrier explicite. Le résultat est une `pandas.Series`, sauf pour `macd` (`macd`, `signal`, `histogram`) et `bollinger_bands` (`lower`, `middle`, `upper`), qui renvoient un `DataFrame` sur le même index.
- Les docstrings portent les formules, paramètres, unités et conventions. `help(fd.ema)` les affiche en Python, `fd.indicator_help("ema")` expose la signature et la documentation sous forme de dictionnaire, et `financial-data indicators ema` les expose en JSON. Sans nom, les deux interfaces de référence renvoient le catalogue complet.
- Les fenêtres glissantes et les décalages se comptent en lignes. Le span de l'EMA fixe son lissage et le nombre d'observations valides requis avant le premier résultat. Elle est initialisée à la première valeur valide et conserve son état sur un trou, avec une sortie manquante à cette date. La volatilité utilise des rendements simples et un facteur d'annualisation explicite, 252 par défaut.
- Le bêta, la corrélation et le tracking error calculent les rendements après alignement des niveaux sur l'union triée des index, sans remplissage. Le Sharpe et le Sortino utilisent un taux constant par période en décimal (zéro par défaut) et un facteur d'annualisation en périodes par an (252 par défaut). Le Sortino mesure l'écart à l'objectif sur l'ensemble de la fenêtre, en comptant zéro lorsque le rendement atteint ou dépasse l'objectif.
- Les calculs à la date t utilisent les lignes jusqu'à t. Une lecture par identifiant utilise les dernières versions collectées. Pour une analyse point-in-time, sélectionner les versions disponibles à chaque date en amont et passer la série correspondante au calcul.
- **V1 = calcul à la demande**, sans cache persistent. Un cache de résultats peut être ajouté ensuite, indexé au minimum par série(s), paramètres, version de formule et version/fraîcheur des données sources ; invalider si les sources changent.

## 8. Installation, configuration et synchronisation

- Package `src/` installable par `pip install -e .` en développement et ensuite via Git.
- Par défaut, base utilisateur `~/.financial_data/financial_data.duckdb`; surcharge `FINANCIAL_DATA_HOME`. Pas de données dans le package ni sur Git.
- Variables d'environnement pour les secrets (`FRED_API_KEY`, autres seulement lorsque nécessaires) ; `.env` facultatif et exclu de Git.
- Interface CLI visée, développée progressivement : `financial-data init`, `financial-data sync`, `financial-data status`.
- **Init explicite**, lecture pure sans création/migration implicite. Un seul writer ; sauvegardes cohérentes via fonctionnalité compatible DuckDB ou copie hors écriture.
- `financial-data sync` et `fd.sync()` actualisent toutes les séries enregistrées par défaut. Un planificateur externe appelle `financial-data sync --due` chaque jour. Le dernier passage journalisé détermine l'éligibilité selon la fréquence, avec une cadence de sept jours pour les séries mensuelles, trimestrielles, semestrielles et annuelles. Un verrou local évite le chevauchement entre deux appels de synchronisation.

## 9. Critères d'acceptation métier

1. Installer/importer le package depuis une autre application Python ne requiert pas le repo dans son chemin d'exécution.
2. Initialiser et relire une base DuckDB locale fonctionne, avec un chemin de stockage configurable.
3. Deux synchronisations identiques sont idempotentes ; un téléchargement en erreur n'altère pas les données valides.
4. Conserver plusieurs versions d'une statistique révisée et sélectionner la version la plus récente ; une requête historique strictement PIT n'utilise pas une révision future.
5. Une série financière n'affiche pas des cours inventés le week-end ; une absence en séance peut être signalée.
6. Les utilisateurs distinguent prix brut, ajusté, total return et devise d'une série.
7. Un calcul SMA simple produit le résultat attendu sur un jeu de données de test et n'utilise pas de date postérieure.
8. Ajouter un troisième fournisseur ne nécessite pas de retoucher le schéma de stockage ni l'API publique (sauf fonctionnalité réellement nouvelle).
9. Les lectures ne déclenchent aucune migration ni synchronisation réseau.
10. Le code reste **très lisible** ; chaque nouveau module doit être justifié par une responsabilité concrète.

## 10. Choix à valider au fil de l'implémentation

- Convention exacte `as_of` (date vs timestamp) selon granularité réellement disponible par source.
- Politique d'historisation des **corrections de prix** (vs snapshots bruts).
- Liste exacte des séries prioritaires / identifiants alias à exposer à Portfolio Engine.
- Conditions de licence et disponibilité réelle des endpoints pour chaque provider.
- Stratégie de backups une fois les premiers utilisateurs multiples.

**Principe de décision** : le plus petit dispositif correct et testable, sans masquer une limite de données ou de licence.

## Données multi-actifs ajoutées

Le catalogue inclut des indices MSCI quotidiens net total return par zone, secteur, capitalisation et facteur, ainsi que des indices couverts en EUR. Ils représentent des indices, non les performances de fonds, et leur éventuel historique antérieur au lancement est rétrospectif. L'inscription au catalogue ne garantit pas la disponibilité effective ; la profondeur téléchargée et les droits restent à vérifier auprès de la source.

La variante MSCI `DHED` est limitée aux indices World et Japon couverts à 100 % en EUR, codes 124086 et 124066 ; les [identifiants officiels MSCI](https://app2.msci.com/eqb/custom_indexes/custom_performance.html) précisent pour ces deux codes la variante nette. L'identité de l'indice, la variante et la devise retournées sont contrôlées avant stockage.

Les graphiques Amundi supplémentaires sont identifiés par ISIN, champ et devise attendue de la part ; la réponse doit confirmer le produit et cette devise. La devise de l'indice ajusté affiché n'est pas déduite de celle de la part. La méthode d'ajustement, les changements d'indice et les raccords éventuels restent à vérifier ; une valeur non positive provoque une erreur et n'est pas supprimée silencieusement.

Les [mentions légales Amundi](https://www.amundietf.fr/fr/particuliers/mentions-legales) interdisent notamment l'usage excessif et ne constituent pas une licence générale de redistribution. L'accès à BlackRock doit être étudié séparément : ses [conditions](https://www.blackrock.com/corporate/compliance/terms-and-conditions) restreignent la collecte automatisée sans autorisation.

Les entrées Yahoo identifiées par ISIN utilisent un rapprochement ponctuel entre une recherche Yahoo et les symboles et places fournis par OpenFIGI ; la provenance du rapprochement est enregistrée. Ce n'est pas une garantie permanente d'identité après changement ou réutilisation d'un symbole. Le cours ajusté demeure à valider indépendamment ; `get()` utilise le cours de clôture et ne doit pas être interprété comme un rendement total.

Le catalogue distingue prix Yahoo et actions sur titres, indices Treasury Total Return Safe Rate, prix composite GoldPrice.com et taux ou indices monétaires. La qualité et les licences, notamment attribution Safe Rate et GoldPrice.com, sont précisées dans `docs/RECHERCHE_MULTI_ACTIFS.md`. Les anomalies de `adjusted_close` sont signalées indépendamment des splits ; elles ne sont pas corrigées. Le CSV BCE accepte le code source `UNIT` ou `UNIT_MEASURE` et conserve la fréquence et l'unité source. Aucun raccord automatique de taux, indice synthétique à levier ou garantie point-in-time n'est ajouté.

`compound_overnight_index` reçoit une Series de taux annualisés en pourcentage et un calendrier explicite de bornes, incluant la date finale ; elle calcule les intérêts simples par intervalle en jours calendaires avant capitalisation. Le calendrier, la convention de source et les dates de disponibilité restent à vérifier par l'appelant. Elle ne reconstruit pas automatiquement un historique PIT ni un rendement de T-bill.

Le catalogue `AMUNDI_*` expose les niveaux de graphiques NAV ajustée et benchmark fournis par Amundi, sans fusion avec Yahoo ni garantie de méthode d'ajustement complète. `EUR_OVERNIGHT_EONIA_ESTR` est calculé à la lecture depuis EONIA, €STR et le calendrier de référence BCE ; `sync` ou `ensure` de cet identifiant actualise les sources. Aucun historique dérivé n'est écrit en base. `health` expose profondeur, fraîcheur et anomalies des journaux successifs ; ces alertes ne constituent pas une certification ni un calendrier de séances.

Les connecteurs `cftc_cot` (positionnement futures hebdomadaire TFF/Disaggregated via Socrata), `damodaran` (valorisation S&P 500 et primes de risque implicites annuelles depuis `histimpl.xlsx`), `cleveland_fed` (anticipations d'inflation, primes de risque et taux réels mensuels depuis `inflation-expectations.xlsx`) et `sec_edgar` (fondamentaux XBRL `companyconcept` par entreprise US) suivent le contrat macro commun, partagent leurs requêtes HTTP au sein d'un appel `sync` et conservent les unités exactes des sources. `sec_edgar` sépare strictement les durées (exercice complet 330–395 j en annuel, trimestre isolé 70–110 j en trimestriel, hors YTD) des instantanés de bilan, et conserve la date de dépôt SEC (`filed`) dans `vintage_date` sans horodatage intrajournalier inventé.

Les connecteurs `bundesbank` (rendements souverains allemands quotidiens via l'API SDMX CSV publique de la Deutsche Bundesbank), `boe` (Bank Rate, SONIA et courbe Gilt britannique quotidienne via l'export CSV IADB de la Bank of England), `japan_mof` (courbe souveraine JGB quotidienne depuis 1974 via les CSV officiels du Ministère des Finances du Japon) et `aqr` (facteurs académiques mensuels QMJ et BAB en rendement décimal depuis les classeurs XLSX publics d'AQR, avec partage HTTP par fichier et attribution *AQR Capital Management, LLC*) complètent le contrat macro commun sans garantie point-in-time `as_of`. `bis` accepte l'absence de `UNIT_MULT` pour les séries sans multiplicateur (`WS_EER`) et `eurostat` accepte les jeux d'enquêtes sans dimension `unit` (`ei_bssi_m_r2`). Les connecteurs `shiller` (CAPE, TR CAPE, ECY et S&P 500 mensuels depuis 1871 via `ie_data.xls` sur `shillerdata.com`), `ny_fed_gscpi` (Global Supply Chain Pressure Index mensuel de la Fed de New York), `ny_fed_acm` (primes de terme Treasuries US quotidiennes Adrian-Crump-Moench depuis 1961 via `ACMTermPremium.xls`) et `gpr` (Geopolitical Risk Index mensuel depuis 1900 et quotidien depuis 1985 de Caldara & Iacoviello) lisent les classeurs `.xls` officiels via `xlrd`, partagent leurs téléchargements HTTP par fichier et ne fournissent pas de garantie point-in-time `as_of`. `cboe` inclut également `VIX1D`, `VIX6M` et `SKEW`, et `stoxx` expose `v2tx` (VSTOXX quotidien depuis 1999 via `h_v2tx.txt`).
