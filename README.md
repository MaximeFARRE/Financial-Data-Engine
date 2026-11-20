# Financial Data Engine

Bibliothèque Python **simple, locale et réutilisable** pour collecter, stocker, contrôler et exploiter des données financières. Elle doit servir à Portfolio Engine et à d'autres applications, sans les coupler aux API des fournisseurs.

> **État : phase 4 en cours.** Lectures locales, synchronisation macro FRED/BCE/DBnomics, clichés historiques FRED à date exacte, cours Alpha Vantage et Stooq, indices Cboe et indicateurs simples. Les intégrations réseau FRED et Alpha Vantage restent à vérifier avec une clé personnelle.

## Objectifs
- Centraliser des **séries macro** (inflation, taux, emploi, crédit, etc.) et des **marchés** (indices, ETF, actions, obligations, changes, matières premières, etc.).
- Ajouter progressivement ~30 fournisseurs sans complexifier le cœur de la bibliothèque.
- Conserver les **historiques, métadonnées, provenances**, corrections et révisions économiques disponibles.
- Actualiser les données **de manière incrémentale**, avec vérifications et suivi d'erreurs.
- Produire des **indicateurs calculés** (moyennes mobiles, momentum, volatilité, spreads) sans recopier systématiquement tous les résultats en base.
- Offrir aux applications une **API Python courte** retournant des objets pandas.

## Interface cible (partiellement implémentée)

```python
import financial_data as fd

sp500 = fd.get("SP500", start="2010-01-01")
cpi = fd.get("US_CPI", as_of="2020-06-15")  # si historique de publication fiable
portfolio_data = fd.get(["SP500", "US_10Y"], start="2015-01-01")
mm200 = fd.sma("SP500", window=200)
series = fd.search("inflation")
fd.sync(series=["SP500", "US_CPI"])
```

**Conventions souhaitées** : `get("X")` retourne une `pandas.Series`; `get(["X", "Y"])` retourne un `pandas.DataFrame` indexé par date, sans remplissage automatique. Pour les actifs, `get()` renvoie par défaut la **clôture du type explicitement décrit par la série** ; un accès OHLCV distinct ou `fields=` est prévu. Les indicateurs reçoivent les mêmes séries.

## Architecture prévue

```text
financial-data-engine/
├── AGENTS.md                 # règles pour Codex (à garder court)
├── README.md                 # présentation et mode d'emploi
├── docs/
│   ├── SPEC.md              # schéma, contrats et conventions
│   └── CODEX_TASKS.md       # plan de développement vérifiable
├── pyproject.toml
├── src/financial_data/
│   ├── __init__.py           # API publique réexportée au fil des phases
│   ├── api.py                # get, search, accès aux données
│   ├── database.py           # DuckDB, schéma, migrations, requêtes
│   ├── models.py             # conventions/types de données utiles
│   ├── sync.py               # orchestrateur d'actualisation
│   ├── validate.py           # contrôles de qualité
│   ├── providers/            # un module Python par fournisseur
│   │   ├── fred.py           # exemple futur
│   │   ├── ecb.py            # exemple futur
│   │   └── yahoo.py          # exemple futur, accès non officiel
│   └── indicators/           # indicateurs calculés
│       ├── trend.py          # exemple futur
│       └── risk.py           # exemple futur
└── tests/
```

**Important :** l'arborescence est une **cible**. On n'ajoute les modules que lorsqu'ils contiennent du code utile. Un fournisseur = un module tant que c'est raisonnable.

## Stockage local et distribution
- Le code se distribue par `pip`, notamment depuis GitHub.
- La base est **distincte du package**, hors du dépôt Git : emplacement configurable avec `FINANCIAL_DATA_HOME`, par défaut `~/.financial_data/financial_data.duckdb` (dossier utilisateur).
- Un seul processus est responsable des écritures ; les applications consommatrices doivent être compatibles avec les limites de concurrence de DuckDB. **Ne pas promettre lecture concurrente pendant une écriture depuis un autre processus.**
- Aucun serveur ni synchronisation entre machines en V1. Sur un nouvel ordinateur : installer le package et initialiser/synchroniser une base locale, ou copier une sauvegarde cohérente.

## Installation et utilisation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
python -m pytest -q
```

Initialiser une seule fois la base vide :

```python
import financial_data as fd
fd.init()  # refuse d'écraser une base existante
print(fd.search("inflation"))
```

Définir `FINANCIAL_DATA_HOME` avant l'appel pour changer le dossier de stockage ; sinon `~/.financial_data` est utilisé. La lecture d'une base absente échoue sans créer de fichier. Les fonctions `get`, `get_prices`, `metadata` et `search` lisent uniquement la base locale. `get` renvoie la dernière version constatée de chaque date, une Series pour un identifiant, un DataFrame pour une liste ; les dates sont alignées par union sans remplissage. Les bornes `start` et `end` sont inclusives. `get_prices` renvoie les colonnes OHLCV et `adjusted_close` telles que stockées ; leurs conventions sont à consulter dans `metadata`. Une série inconnue provoque `KeyError` et `get_prices` refuse une série macro.

Les fonctions internes `financial_data.database.write_series`, `write_observations` et `write_prices` permettent les essais hors réseau avec des dictionnaires. Une définition de série existante ne peut pas être modifiée ; les changements d'observation ou de prix sont conservés comme nouvelles versions, tandis qu'une répétition de la dernière version identique est ignorée. Chaque changement doit avoir un `fetched_at` postérieur à la version précédente. Les écritures d'un lot sont transactionnelles. Ce stockage augmente avec les corrections ; aucune suppression ou compression d'historique n'est encore prévue.

Pour enregistrer et synchroniser deux séries, avec leurs définitions vérifiées auprès des fournisseurs :

```python
import financial_data as fd

fd.register_series("EURUSD", "Taux de référence USD par EUR", "ecb",
                   "EXR/M.USD.EUR.SP00.A", "M", "USD")
fd.register_series("US_CPI", "Indice des prix américain", "fred",
                   "CPIAUCSL", "M", "Index 1982-1984=100")
print(fd.sync(["EURUSD", "US_CPI"]))
print(fd.get(["EURUSD", "US_CPI"]))
print(fd.status())
```

Définir `FRED_API_KEY` dans l'environnement avant la synchronisation FRED ; une clé est requise par FRED. Les valeurs de fréquence et unité sont les codes et libellés exacts renvoyés par chaque source ; une différence bloque la synchronisation. Pour la BCE, le code prend la forme `DATASET/cle.complete`, sans joker. Les dates mensuelles, trimestrielles et annuelles BCE sont représentées par le premier jour de la période, et non par une date de publication. Le multiplicateur d'unité BCE est appliqué aux valeurs. Les formats de période non reconnus sont refusés. Le statut source BCE est conservé en base.

La commande `financial-data init` crée la base, `financial-data sync EURUSD US_CPI` actualise des séries déjà enregistrées et `financial-data status` affiche l'historique ; `financial-data sync --full EURUSD` relit tout l'historique. En Python, utiliser `fd.sync(["EURUSD"], full=True)`. Chaque série est traitée indépendamment : une erreur est renvoyée et journalisée sans annuler les séries réussies. Vérifier le statut de chaque résultat. Les requêtes sont espacées et les erreurs temporaires retentées de façon bornée.

La synchronisation reprend 90 jours avant la dernière période enregistrée : elle détecte les corrections récentes seulement dans cette fenêtre. Utiliser régulièrement `full=True` pour comparer également les observations anciennes ; les corrections intermédiaires entre deux collectes restent inconnues. Les contrôles vérifient les dates, doublons, valeurs finies, fréquence et unité et comptent les valeurs absentes ; la continuité de calendrier et les sauts extrêmes ne sont pas vérifiés. Les conditions d’utilisation et droits des fournisseurs restent à vérifier pour chaque série ; voir les [conditions de l’API FRED](https://fred.stlouisfed.org/docs/api/terms_of_use.html) et la [documentation API de la BCE](https://data.ecb.europa.eu/help/api/data-examples). Les contrôles ne détectent pas tous les changements de méthodologie ou de désaisonnalisation : vérifier les métadonnées de la source. L’espacement des requêtes est local au processus ; les autres applications utilisant la même clé doivent partager le quota.

### Stooq et indices Cboe

```python
fd.register_stooq_series("AAPL_STOOQ", "Apple — Stooq", "aapl.us", "USD")
fd.register_cboe_series("CBOE_VIX", "VIX")
print(fd.sync(["AAPL_STOOQ", "CBOE_VIX"]))
print(fd.get("CBOE_VIX"))
```

Stooq fournit des séries quotidiennes OHLCV. Utiliser le symbole source complet et vérifier la devise. La convention d'ajustement n'a pas été confirmée : elle est enregistrée comme `unknown`, et ne doit pas être interprétée comme un rendement total ou un prix nécessairement brut. Les volumes absents restent manquants. Si Stooq renvoie une page de vérification ou une réponse invalide, la synchronisation échoue et conserve les données existantes. Dans notre environnement, l'accès réel renvoie actuellement une vérification navigateur ; seul le format est testé hors ligne.

Les indices `VIX`, `VIX3M`, `VIX9D` et `VVIX` de Cboe sont stockés en points d'indice, sans devise, sous forme de clôtures quotidiennes. Les autres colonnes OHLCV restent vides ; aucune heure de publication n'est déduite du jour. Une synchronisation ordinaire compare les 90 derniers jours, `full=True` compare tout l'historique. Pour Cboe, le fichier complet est téléchargé puis filtré localement. `as_of` ne s'applique pas à ces séries de marché. Le niveau d'un indice de volatilité n'est pas un prix d'actif négociable.

### Séries macro DBnomics

```python
fd.register_dbnomics_series("US_CPI_IMF_DBNOMICS", "CPI américain — FMI via DBnomics",
                            "IMF/CPI/M.US.PCPI_IX", "Index, 2010=100")
print(fd.sync("US_CPI_IMF_DBNOMICS", full=True))
print(fd.metadata("US_CPI_IMF_DBNOMICS"))
```

L'enregistrement interroge la source et conserve les dimensions et attributs reçus. Une modification de cette définition bloque la synchronisation ; elle doit être examinée avant de créer une nouvelle série. Le code inclut le fournisseur d'origine et son jeu de données : DBnomics reste un intermédiaire. L'unité est fournie et vérifiée par l'appelant, non par le connecteur. Les fréquences quotidienne, mensuelle, trimestrielle et annuelle sont prises en charge quand les périodes correspondent aux formats reconnus ; les autres sont refusées. Les valeurs manquantes restent manquantes et aucune séance n'est inventée. Les éventuels attributs source sont enregistrés dans les métadonnées mais ne sont pas interprétés comme des dates de publication ni comme des statuts d'observation individuels.

Le connecteur télécharge actuellement toute la série puis applique localement la fenêtre de 90 jours ; `full=True` compare tout l'historique. Les corrections antérieures ne sont détectées que lors d'un `full=True`. `as_of` n'est pas disponible pour DBnomics. La fraîcheur et les conditions d'utilisation doivent être vérifiées pour chaque série auprès du fournisseur d'origine et de [DBnomics](https://docs.db.nomics.world/faq/). À titre indicatif, lors du contrôle du 20 novembre 2026, l'exemple IMF ci-dessus ne contenait des observations que jusqu'en juillet 2025 ; il ne constitue pas une source d'inflation courante.

### Clichés historiques FRED

Les bases créées en phase 1 ou 2 nécessitent une migration **explicite**, après sauvegarde : `fd.migrate()`. Les lectures ne migrent jamais une base. Les nouvelles bases sont directement en version 2.

```python
fd.sync_vintage("US_CPI", "2020-06-15")  # télécharge le cliché complet FRED de cette date
cpi_connu = fd.get("US_CPI", as_of="2020-06-15")
```

`as_of` accepte une date complète, au niveau du jour seulement. Il ne prend en charge que les clichés FRED téléchargés pour cette date exacte ; une date absente ou une série BCE/de marché provoque une erreur. Le cliché représente l’état selon FRED pour la journée, pas une disponibilité à une heure donnée. ALFRED peut utiliser la date de son fournisseur ou sa propre date de première disponibilité quand la date de publication originale manque ; cette provenance n’est pas vérifiable individuellement ici. La lecture émet donc un avertissement : elle ne garantit pas indépendamment la disponibilité publique historique. Ne pas l'utiliser pour simuler une transaction intrajournalière ou au début de cette journée. Les dates de collecte et de publication ne sont pas confondues. Un cliché déjà stocké ne peut pas être écrasé s'il change côté source. La lecture courante reste distincte des clichés historiques. Les réponses FRED réelles et l'exhaustivité historique dépendent de la source et n'ont pas encore été vérifiées avec une clé valide.

### Cours de marché et calculs

```python
fd.register_price_series("IBM", "IBM", "IBM", "USD")
print(fd.sync(["IBM"]))
close = fd.get("IBM")
prices = fd.get_prices("IBM")
mm20 = fd.sma("IBM", window=20)
perf20 = fd.momentum("IBM", periods=20)
vol = fd.volatility("IBM", window=20, annualization=252)
```

Définir `ALPHA_VANTAGE_API_KEY`. L'endpoint quotidien fournit les prix OHLCV bruts, sans ajustement des splits ou dividendes ; `adjusted_close` reste vide. La devise doit être vérifiée par l'utilisateur car cet endpoint ne la confirme pas. Aucune action sur titre n'est déduite des prix. La réponse compacte ne couvre que les 100 dernières observations ; `full=True` demande l'historique complet mais peut nécessiter une offre payante. Des interruptions longues peuvent créer des trous. Le fournisseur impose des quotas et des conditions propres aux données ; consulter sa [documentation](https://www.alphavantage.co/documentation/) et ses [conditions](https://www.alphavantage.co/terms_of_service/).

La SMA utilise une fenêtre complète en nombre d'observations ; le momentum est un rendement simple sur `periods` observations. La volatilité est l'écart-type échantillon de rendements simples sur une fenêtre complète, annualisé par la racine du facteur fourni. `fd.spread("A", "B")` soustrait les deux séries sur l'union de leurs dates, sans remplissage. L'appelant vérifie la compatibilité des unités et devises. Les calculs sont rétrospectifs sur les **dernières données collectées** : ils ne constituent pas un backtest point-in-time, notamment pour les révisions macro, et les prix bruts ne sont pas des rendements totaux. Une valeur nulle au dénominateur produit une valeur manquante. `fd.drawdown("IBM")` mesure le recul depuis le plus haut historique observé ; des niveaux nuls ou négatifs ne produisent pas de valeur. `fd.zscore("IBM", window=20)` mesure l'écart à la moyenne sur une fenêtre complète, divisé par l'écart-type échantillon ; un écart-type nul donne une valeur manquante.

Exemple d'intégration dans un script Portfolio Engine, après installation du package et configuration du même `FINANCIAL_DATA_HOME` :

```python
import financial_data as fd

inputs = fd.get(["US_CPI", "IBM"], start="2020-01-01")
ibm_sma = fd.sma("IBM", 20)
# inputs garde les fréquences natives et les trous : toute politique d'alignement
# ou de disponibilité historique relève explicitement du projet consommateur.
```

**Limites :** la base initialisée est vide ; aucun calendrier fiable ou contrôle de continuité n'est fourni. La table des actions n'est pas alimentée. Les métadonnées et droits doivent être vérifiés par l'appelant ; un seul processus doit écrire. Les lectures courantes choisissent la dernière version collectée. La synchronisation ne détecte pas les corrections antérieures à la fenêtre demandée et les prix Alpha Vantage n'ont été testés qu'avec des réponses fictives.

## Portée volontairement exclue en V1
Interface web, microservices, PostgreSQL, authentification, cloud de synchronisation, moteur de jobs complexe, ingestion de ticks temps réel, data lake distribué, package de 100 classes.

Les données de sources tierces restent soumises à leurs conditions d'utilisation, quotas, licences et éventuelles restrictions de redistribution.
