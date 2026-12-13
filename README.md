# Financial Data Engine

Bibliothèque Python **simple, locale et réutilisable** pour collecter, stocker, contrôler et exploiter des données financières. Elle doit servir à Portfolio Engine et à d'autres applications, sans les coupler aux API des fournisseurs.

> **État : consolidation phase 4.** Lectures locales, synchronisation macro FRED (API v1 + clichés ALFRED + public)/BCE/Bundesbank/Bank of England/Japan MoF/DBnomics/Banque mondiale/Trésor américain/Eurostat/Fed de New York (taux + GSCPI + ACM Term Premia)/Frankfurter/BIS/INSEE/EIA/CFTC COT/Damodaran/Shiller/Cleveland Fed/GPR/SEC EDGAR/AQR, cours Yahoo Finance (OHLCV, `adjusted_close`, dividendes et splits dans `corporate_actions`), Alpha Vantage (mode `compact` vérifié en ligne ; `full` réservé aux offres payantes), Stooq, indices Cboe et STOXX (y compris VSTOXX), diagnostic `health()` et indicateurs simples.

## Providers connectés et séries récupérées

État de la base locale au 13 décembre 2026 : **1 470 séries actives** (dont 1 468 synchronisées à distance, 1 manuelle et 1 calculée à la lecture) + 236 séries archivées (`discontinued`), réparties sur **44 connecteurs / sources** (41 avec séries actives + 3 connecteurs prêts) :

| Provider | Type | Séries actives | Archivées (`discontinued`) | Données principales |
|---|---|---:|---:|---|
| `ecb` | macro | 283 | 231 | HICP, taux de change EUR, courbe des taux BCE, agrégats monétaires, crédit, €STR |
| `amundi` | macro | 158 | 0 | NAV ajustées et benchmarks d'ETF UCITS Amundi |
| `world_bank` | macro | 144 | 0 | Indicateurs macro annuels WDI (12 économies majeures) |
| `fred_public` | macro | 130 | 0 | Macro US, liquidité Fed, spreads crédit (US HY/IG/CCC + EUR HY), fiscal/PIB/CBO, CPI Shelter/Services/Median/Trimmed, récession, volatilité |
| `yahoo` | market | 130 | 0 | ETF US/UCITS (dont `XLK`/`XLE`/`XLU`/`SPYG`/`SPYV`), futures, `^MOVE`, `DX-Y.NYB`, crypto (OHLCV + `adjusted_close` + corporate actions) |
| `msci` | macro | 97 | 0 | Indices actions Net Total Return quotidiens (zones, pays, secteurs, facteurs, EUR & EUR hedged) |
| `ken_french` | macro | 67 | 0 | Facteurs Fama-French et portefeuilles de recherche quotidiens |
| `sec_edgar` | macro | 60 | 0 | Fondamentaux XBRL US (revenus, résultat opérationnel/net, OCF, bilan, dette, actions) |
| `eurostat` | macro | 56 | 0 | HICP, PIB, chômage, production industrielle, enquêtes ESI, immobilier (HPI), ventes détail, dette publique (`EA21`/`FR`/`DE`/`IT`/`ES`) |
| `cftc_cot` | macro | 49 | 0 | Positionnement futures hebdomadaire TFF & Disaggregated (indices, taux, FX, matières premières, VIX, BTC) |
| `bis` | macro | 40 | 0 | Taux directeurs, crédit privé/PIB, Debt Service Ratios (`WS_DSR`), immobilier réel (`WS_SPP`), REER (`WS_EER`) |
| `ny_fed` | macro | 36 | 3 | Taux de référence USD (SOFR, EFFR, OBFR, TGCR, BGCR, percentiles, volumes, moyennes/indice SOFR) |
| `ssga` | market | 31 | 0 | Valeurs liquidatives quotidiennes non ajustées d'ETF US State Street |
| `pink_sheet` | macro | 28 | 0 | Prix mensuels de matières premières Banque mondiale (énergie, métaux, agriculture) |
| `cboe` | market | 20 | 0 | Volatilité (`VIX`, `VIX1D`, `VIX9D`, `VIX3M`, `VIX6M`, `VVIX`, `SKEW`) et 13 indices de stratégies options (`BXM`, `PUTR`, etc.) |
| `treasury_yields` | macro | 18 | 0 | Courbe nominale (1M–30Y) et réelle (5Y–30Y) quotidienne du Trésor américain |
| `safe_rate` | macro | 11 | 0 | Indices Total Return quotidiens Treasuries US par maturité |
| `gpr` | macro | 10 | 0 | Geopolitical Risk Index Caldara & Iacoviello (mensuel depuis 1900 + quotidien depuis 1985) |
| `betashares` | macro | 9 | 0 | Indices de performance totale NAV (AUD) de fonds ASX Betashares |
| `cleveland_fed` | macro | 9 | 0 | Anticipations d'inflation, primes de risque et taux réels modélisés mensuels |
| `shiller` | macro | 9 | 0 | Robert Shiller : CAPE (P/E10), TR CAPE, Excess CAPE Yield, S&P 500 réel TR & GS10 depuis 1871 |
| `aqr` | macro | 8 | 0 | Facteurs mensuels académiques QMJ (*Quality Minus Junk*) et BAB (*Betting Against Beta*) |
| `boe` | macro | 8 | 0 | Bank of England : Bank Rate, SONIA et rendements Gilts UK 5Y/10Y/20Y (par & zéro-coupon) |
| `damodaran` | macro | 8 | 0 | Valorisations annuelles S&P 500 et primes de risque implicites (FCFE/DDM) NYU Stern |
| `fred` | macro | 8 | 0 | Séries macro US API v1 éligibles aux clichés point-in-time ALFRED (`sync_vintage`) |
| `dbnomics` | macro | 6 | 1 | Agrégateur macro DBnomics (OECD CLI `FRA`, `USA`, `G7`, `DEU`, `JPN`, `CHN`) |
| `bundesbank` | macro | 5 | 0 | Rendements quotidiens des Bunds allemands (benchmark 10Y `BBSSY` + courbe 2Y/5Y/10Y/30Y `BBSIS`) |
| `japan_mof` | macro | 5 | 0 | Rendements quotidiens des JGB japonais (2Y/5Y/10Y/20Y/30Y, Ministère des Finances du Japon) |
| `cboe_put_call` | macro | 4 | 1 | Ratios volume put/call Cboe (Total, Index, Equity, ETP) |
| `eia` | macro | 4 | 0 | Pétrole WTI/Brent, gaz Henry Hub quotidiens et stocks hebdomadaires de brut US |
| `ny_fed_acm` | macro | 3 | 0 | NY Fed Adrian-Crump-Moench (ACM) Treasury Term Premia quotidiens (`2Y`, `5Y`, `10Y`, depuis 1961) |
| `stoxx` | macro | 3 | 0 | EURO STOXX 50, STOXX Europe 600 Net Return EUR et volatilité implicite VSTOXX (`v2tx`) |
| `treasury_fiscal` | macro | 3 | 0 | Dette publique américaine *Debt to the Penny* |
| `euronext` | macro | 2 | 0 | Indices CAC 40 Gross & Net Total Return (fenêtre glissante 2 ans) |
| `frankfurter` | macro | 2 | 0 | Taux de change de référence BCE via Frankfurter v2 |
| `cnn_mirror` | macro | 1 | 0 | Score CNN Fear & Greed (via miroir tiers) |
| `goldprice` | macro | 1 | 0 | Prix de référence quotidien de l'or en USD |
| `ny_fed_gscpi` | macro | 1 | 0 | NY Fed Global Supply Chain Pressure Index (mensuel depuis 1998) |
| `stockquote` | macro | 1 | 0 | S&P 500 Total Return quotidien depuis 1988 (miroir tiers) |
| `manual` | macro | 1 | 0 | Import CSV local (`import_manual_csv`, exclu de la synchro distante) |
| `computed` | macro | 1 | 0 | `EUR_OVERNIGHT_EONIA_ESTR` (calculé à la lecture depuis les taux BCE) |
| `alpha_vantage` | market | 0 | 0 | Connecteur prêt (`compact` vérifié ; `full` payant) |
| `insee` | macro | 0 | 0 | Connecteur Melodi prêt (`insee_dimensions`, `register_insee_series`) |
| `stooq` | market | 0 | 0 | Connecteur prêt (vérification navigateur active sur l'hôte) |
| **Total** | | **1 470** | **236** | **1 706 séries enregistrées / exposées** |

## Démarrage pour un autre projet Python

Installer la version publiée, puis choisir un dossier de données hors du dépôt :

```bash
python -m pip install 'git+https://github.com/MaximeFARRE/Financial-Data-Engine.git@v0.1.0'
export FINANCIAL_DATA_HOME="$HOME/.financial_data"
# Initialise seulement si nécessaire, enregistre ces séries et les synchronise.
financial-data setup AMUNDI_LQQ_ADJUSTED_NAV SAFE_RATE_0710 GOLDPRICE_GOLD_USD EUR_OVERNIGHT_EONIA_ESTR YAHOO_VUSTX
```

Dans Python :

```python
import financial_data as fd

print(fd.search_catalog('treasury'))          # catalogue, sans accès réseau
print(fd.search('SAFE_RATE'))                 # séries enregistrées localement
print(fd.sync(['SAFE_RATE_0710', 'AMUNDI_LQQ_ADJUSTED_NAV']))
levels = fd.get(['SAFE_RATE_0710', 'AMUNDI_LQQ_ADJUSTED_NAV'])
prices = fd.get_prices('YAHOO_VUSTX')['adjusted_close']  # prix ajusté, à contrôler
print(fd.metadata('SAFE_RATE_0710'))
print(fd.health())                             # bornes, fraîcheur et anomalies connues
```

La commande `setup` exige des identifiants exacts : elle ne charge pas tout le catalogue. Les échecs sont rapportés individuellement et produisent un code de sortie non nul. Le téléchargement initial peut être long ; les clés et droits propres aux fournisseurs restent nécessaires. La base doit être initialisée séparément sur chaque machine.

Pour une tâche externe quotidienne, utiliser `financial-data sync --due`. Pour examiner périodiquement les corrections anciennes, utiliser par petits lots ciblés `financial-data sync --full SAFE_RATE_0710 AMUNDI_LQQ_ADJUSTED_NAV` ; `--full` relit seulement l'historique que chaque fournisseur expose et ne garantit ni vintages, ni absence de trous. La planification et la sélection de la fréquence relèvent d'un outil externe. `FINANCIAL_DATA_REQUEST_INTERVAL=2` augmente l'intervalle minimal entre requêtes **par hôte** à deux secondes (défaut 0,55 ; minimum fournisseur INSEE 2,1), et `FINANCIAL_DATA_SYNC_WORKERS` règle le nombre de fournisseurs synchronisés en parallèle (défaut 6, de 1 à 12 ; les écritures DuckDB restent sérialisées). Ce délai ne garantit pas les quotas journaliers ou ceux partagés avec d'autres applications : limiter les lots et consulter les conditions de chaque source.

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

Pour découvrir des séries FRED sans télécharger leurs historiques, `fd.search_fred("inflation", limit=100, offset=0)` renvoie une page de métadonnées et le nombre total de résultats. Choisir une série et vérifier sa définition et ses droits, puis l'enregistrer avec `fd.register_series(id_local, item["title"], "fred", item["id"], item["frequency_short"], item["units"])`. `fd.search()` reste une recherche exclusivement locale. L'enregistrement ne télécharge pas l'historique ; `fd.sync()` synchronise toutes les séries enregistrées, et `fd.sync([id_local])` uniquement la sélection. Les quotas s'appliquent à chaque appel fournisseur.

Une application peut demander une série et sa synchronisation en un appel :

```python
result = fd.ensure("US78462F1030")  # ISIN du fonds SPY
prices = fd.get_prices(result["series_id"])
# Pour un ticker dont le fournisseur est connu : fd.ensure("DIA", provider="ssga")
```

`ensure` accepte un identifiant de série local, un code fournisseur ou un ISIN. Il cherche dans la base et le catalogue, enregistre au besoin, synchronise et retourne la source, les bornes de données et le détail du résultat. Pour un ISIN ou un ticker non qualifié, OpenFIGI vérifie la correspondance ; un résultat ambigu ou introuvable est refusé. La découverte automatique d’un ETF hors catalogue est actuellement limitée aux NAV USD de State Street, non ajustées des distributions. La cotation, les prix ajustés et le Total Return ne sont pas déduits de cette NAV. La base doit déjà être initialisée avec `init()` ; un échec de synchronisation peut laisser la série enregistrée sans observations.

Pour les séries publiques, `fd.register_fred_public("FRED_PUBLIC_DCOILWTICO", "DCOILWTICO")` puis `fd.sync("FRED_PUBLIC_DCOILWTICO", full=True)` utilisent les métadonnées de la page FRED et le fichier CSV public, sans clé. La source, l’unité, la fréquence et la désaisonnalisation sont vérifiées à chaque synchronisation. Le flux fournit les valeurs courantes révisées, sans vintages ni garantie point-in-time ; les champs manquants restent nuls. Certaines séries ICE BofA ne publient qu’environ trois ans d’historique. L’API FRED classique et `sync_vintage` nécessitent toujours leur clé.

Un catalogue embarqué, consultable sans base ni réseau, propose des séries identifiées au 28 novembre 2026 : BCE, Banque mondiale, BIS, Trésor américain, EIA, Cboe, CNN via un miroir tiers, Kenneth French, State Street et Betashares. Il couvre notamment PIB et croissance, consommation, emploi, production, crédit, monnaie, dette, indices boursiers, facteurs, taux, pétrole, gaz, volatilité, inflation et changes. Il inclut des séries arrêtées ; `latest_observation` indique la dernière période renvoyée lors de sa constitution, pas une garantie de fraîcheur, et peut être vide. Les unités et fréquences sont celles de la source ou, si le champ unité Banque mondiale est vide, explicitées depuis le nom de l'indicateur et marquées comme non vérifiées automatiquement. Les séries ne sont ni enregistrées ni téléchargées automatiquement.

```python
candidates = fd.search_catalog("HICP")
identifier = candidates.iloc[0]["series_id"]
fd.register_catalog(identifier)  # sélection locale, sans téléchargement
print(fd.metadata(identifier))
print(fd.sync(identifier, full=True))  # contrôler le statut retourné
print(fd.get(identifier))
```

`search_catalog` cherche dans le catalogue livré, `search` dans la liste enregistrée ; `get` retourne seulement les observations effectivement synchronisées. Pour ajouter d'autres séries BCE ou BIS, utiliser `register_series` avec les métadonnées vérifiées à la source. Les actions individuelles ne sont pas encore couvertes par ce catalogue.

Indices Total Return quotidiens : `fd.register_stoxx_index("STOXX_EURO50_NET_EUR", "sx5t")` charge l’EURO STOXX 50 Net Return en EUR depuis la page officielle STOXX (`sxxr` désigne le STOXX Europe 600 Net Return). `fd.register_msci_index("MSCI_WORLD_NET_USD", "MSCI World Net Total Return USD", "990100")`, `fd.register_euronext_index("EURONEXT_CAC40_GR", "QS0011131834-XPAR")` et `fd.register_sp500_total_return()` enregistrent respectivement MSCI World net en USD, CAC 40 brut en EUR et S&P 500 Total Return en USD ; lancer ensuite `fd.sync(..., full=True)`. MSCI fournit ses niveaux quotidiens depuis fin 2000 pour les indices testés, y compris certaines journées fériées selon son calendrier. Euronext ne livre que deux années glissantes : une interruption de collecte supérieure à cette fenêtre est signalée. Le S&P 500 vient du miroir tiers StockQuote, disponible depuis 1988 ; une coupure de plus de 14 jours est refusée. Les valeurs de la séance américaine en cours sont exclues jusqu’à 16 h à New York. Le Nasdaq-100 Total Return est accessible via `fd.register_fred_public("FRED_PUBLIC_NASDAQXNDX", "NASDAQXNDX")`. La source doit être consultée pour la devise et la variante nette ou brute lorsqu’elles ne sont pas précisées dans ses métadonnées.

Les 14 séries d'indices actions de la BCE sont des **moyennes mensuelles de clôtures**, pas des clôtures de fin de mois. Leur variante Price/Net/Total Return n'est pas attestée dans les métadonnées reçues et reste `unknown` ; elles ne permettent pas de reconstituer un rendement total. La devise est indiquée dans les métadonnées. Les droits associés à DataStream et aux indices doivent être vérifiés pour l'usage envisagé.

Le catalogue propose également des indices MSCI par zone, pays, secteur, capitalisation et facteur, dont des indices World et Japon couverts en EUR. Leur disponibilité doit être contrôlée lors de l'enregistrement et de la synchronisation ; l'inscription au catalogue ne garantit ni téléchargement ni durée minimale. Les séries en USD ne sont pas couvertes en EUR. Les niveaux d'indices excluent les frais des fonds et ne reproduisent pas la gestion active. Les données antérieures au lancement éventuel d'un indice sont rétrospectives ; vérifier les dates de lancement et les droits d'utilisation auprès de MSCI. Voir l'[inventaire des actifs demandés](docs/INVENTAIRE_ALLOCATION.md) pour les rapprochements déjà étudiés et les recherches restantes.

`FRED_PUBLIC_BAMLHE00EHYITRIV` est l'indice ICE BofA Euro High Yield Total Return diffusé par FRED. Depuis avril 2026, FRED limite son historique accessible à trois ans ; cette série ne permet donc pas, à elle seule, de reconstituer 15 à 20 ans. Elle ne représente pas les résultats d'un fonds actif ni nécessairement ceux d'un autre indice high yield.

Le catalogue inclut aussi des graphiques Amundi identifiés par ISIN, par exemple `AMUNDI_LU1681047236_ADJUSTED_NAV` et `AMUNDI_LU1681047236_BENCHMARK`. La première série est la NAV ajustée affichée par l'émetteur ; la seconde est son indice ajusté affiché. Elles ne sont ni raccordées aux indices longs ni garanties être la performance du fonds sous son ISIN actuel pendant toute la période : fusions et changements de référence sont possibles, et la méthode d'ajustement n'est pas entièrement vérifiée. Le code source enregistre la devise déclarée de la part et la contrôle à chaque collecte ; celle de l'indice affiché reste indéterminée. Les valeurs non positives sont refusées pour les NAV ; pour les séries `benchmark`, les points à zéro renvoyés par Amundi sont exclus sans remplissage et comptés dans `quality.zero_benchmark_rows_excluded`. Les 78 produits dont les graphiques ont été examinés le 3 décembre 2026 commencent après le 3 décembre 2011 : ils ne remplissent donc pas seuls le seuil de 15 ans. Vérifier également les droits d'utilisation auprès d'Amundi.

Les 18 séries du Trésor américain couvrent les taux nominaux interpolés à maturité constante de 1 mois à 30 ans et les taux réels de 5 à 30 ans : `fd.register_catalog("UST_NOMINAL_10Y")` ou `fd.register_treasury_yield("US_REAL_10Y", "real/10Y")`, puis `fd.sync(..., full=True)`. Les archives nominales commencent en 1990 et les réelles en 2003 ; chaque maturité peut débuter plus tard ou contenir des valeurs absentes. Ces taux au pair sont des rendements annuels en pourcentage, pas des prix ni des rendements totaux obligataires. Les archives 1990–2024 sont rapprochées du flux XML annuel ; depuis 2025 les années nécessaires sont relues et, lors d'un même `sync`, partagées entre maturités.

Le catalogue comprend aussi des courbes BCE AAA et toutes notations, taux spot et au pair à différentes maturités, ainsi que des taux de crédit et dépôts, les prêts bancaires et le bilan de la BCE. Eurostat fournit des séries sélectionnées de PIB réel, chômage et production industrielle. Les quatre spreads IG/HY ICE BofA de FRED sont catalogués d'après leurs fiches officielles ; leur synchronisation via l’API FRED nécessite `FRED_API_KEY` ; les séries équivalentes peuvent aussi être chargées sans clé via `register_fred_public`. FRED indique environ trois ans d'historique pour ces spreads.

Les 28 séries **World Bank Pink Sheet** couvrent énergie, métaux, agriculture et engrais : par exemple `fd.register_catalog("PINK_GOLD")`, puis `fd.sync("PINK_GOLD", full=True)`. Ce sont des prix mensuels en dollars nominaux, avec unité indiquée par la source, et non des cours quotidiens ou contrats futures. Le classeur officiel est téléchargé intégralement ; les valeurs manquantes restent nulles. Si le classeur signale une incohérence pour une matière, sa synchronisation échoue ; les colonnes signalées lors de la sélection ont été exclues du catalogue. Les données historiques révisées ne sont pas des vintages point-in-time.

### Facteurs et portefeuilles de recherche quotidiens

Le catalogue comprend 67 séries Kenneth French. Les premières couvrent les États-Unis, l'Europe et les marchés développés : marché moins sans risque, taille SMB, value HML, profitabilité RMW, investissement CMA, momentum et taux sans risque, ainsi que six portefeuilles taille / book-to-market par région. Par exemple :

```python
fd.register_catalog("FRENCH_US_HML")
fd.register_catalog("FRENCH_EUROPE_BIG_HIBM")
print(fd.sync(["FRENCH_US_HML", "FRENCH_EUROPE_BIG_HIBM"], full=True))
returns = fd.get("FRENCH_US_HML")  # pourcentage par jour, pas niveau d'indice
```

HML est un écart de rendements value moins croissance ; SMB, RMW, CMA et momentum sont aussi des facteurs long-short, pas des indices investissables. `LoBM` et `HiBM` désignent des portefeuilles croissance et value, pondérés par capitalisation, dont les rendements incluent les dividendes ; ils ne sont pas des indices commerciaux MSCI. Les séries internationales sont en USD et les développés ne représentent pas l'ensemble des marchés mondiaux. Les fichiers US de trois et cinq facteurs ont des définitions SMB distinctes : le catalogue utilise la version trois facteurs pour SMB, et cinq facteurs pour RMW/CMA. L'historique US commence en 1926 pour plusieurs séries ; les séries internationales en 1990. Les fichiers complets sont rechargés puis filtrés localement ; leurs révisions ne constituent pas une base point-in-time. Aucun secteur GICS quotidien n'est encore intégré : ne pas confondre les secteurs ICB des indices BCE avec GICS.

Les six portefeuilles taille/value sont aussi disponibles pour les marchés développés hors États-Unis, le Japon et l'Asie-Pacifique hors Japon, avec les préfixes de catalogue `FRENCH_DEVELOPED_EX_US_`, `FRENCH_JAPAN_` et `FRENCH_ASIA_PACIFIC_EX_JAPAN_`. Il s'agit de rendements quotidiens simples en pourcentage et en USD, dividendes inclus, issus de portefeuilles de recherche : ce ne sont ni des ETF, ni des niveaux d'indice directement négociables ; frais et contraintes réels ne sont pas représentés.

Dix portefeuilles de recherche sectoriels américains pondérés par capitalisation sont référencés sous `FRENCH_US_INDUSTRY_`, par exemple `FRENCH_US_INDUSTRY_HEALTH`. Ils sont classés selon les codes SIC et non selon GICS, et expriment des rendements quotidiens simples en pourcentage, non des niveaux d'indice ou des ETF ; les frais et contraintes de transaction réels ne sont pas modélisés. Les catégories financières et résiduelles ne sont pas sélectionnées dans le catalogue. Les droits de réutilisation au-delà de la recherche personnelle restent à vérifier auprès des titulaires.

### ETF State Street : valeurs liquidatives

Le catalogue contient 19 ETF américains, dont les onze fonds Select Sector, des fonds value, croissance et des fonds géographiques. Par exemple `fd.register_catalog("SSGA_XLF_NAV")`, puis `fd.sync("SSGA_XLF_NAV", full=True)` et `fd.get("SSGA_XLF_NAV")`. `fd.register_ssga_nav(id, ticker)` permet de vérifier et enregistrer d'autres ETF US couverts par les fichiers de l'émetteur. Le champ `close` contient la **valeur liquidative du fonds**, pas le cours coté ; les autres champs OHLCV et `adjusted_close` sont absents. La NAV est non ajustée des distributions et splits et ne doit pas servir de série Total Return. Les dates à NAV nulle ou absente sont exclues et comptées dans `quality.missing_nav_rows`. Les portefeuilles ETF ne sont pas les indices eux-mêmes ; l'historique disponible et les changements de composition dépendent du fonds. Les fichiers sont téléchargés intégralement et filtrés localement lors de chaque synchronisation.

Les fonds Betashares ASX sélectionnés exposent un indice de performance du fonds fourni par l'émetteur : `fd.register_catalog("BETASHARES_NDQ_TOTAL_RETURN")`, puis `fd.sync("BETASHARES_NDQ_TOTAL_RETURN", full=True)` et `fd.get("BETASHARES_NDQ_TOTAL_RETURN")`. La série est en AUD, fondée sur la NAV après frais de gestion avec distributions réinvesties ; ce n'est pas un cours de bourse et elle exclut courtage, écart achat-vente et fiscalité de l'investisseur. Le registre précise la couverture de change ; GGUS est un fonds à gestion active et à levier variable, et OOO donne une exposition synthétique aux contrats à terme pétroliers. Les fichiers complets sont rechargés puis filtrés localement ; la date courante à Sydney est exclue. `as_of` n'est pas disponible. Les [conditions Betashares](https://www.betashares.com.au/terms-conditions/) réservent l'information à la référence personnelle et indiquent que le site s'adresse aux résidents australiens ; vérifier les droits applicables avant usage ou partage.

Les séries de spreads ICE BofA dans FRED sont soumises à des droits et, selon la fiche du spread high yield `BAMLH0A0HYM2`, l'historique distribué est limité à trois ans depuis avril 2026. Une clé FRED est nécessaire pour notre connecteur. Stooq renvoie ici une vérification navigateur ; les historiques ETF ajustés, dividendes et splits ne sont pas validés ni alimentés.

`fd.search_ecb("EXR", "D..EUR.SP00.A")` interroge la BCE pour découvrir les séries correspondant à une clé SDMX, avec une seule observation récente par série. La clé peut contenir des dimensions vides ; préciser des filtres suffisamment ciblés pour éviter une réponse volumineuse. Le résultat fournit les codes complets, les unités et les fréquences à utiliser avec `register_series`. Cette opération est distante et ne modifie pas la base.

`fd.search_dbnomics("IMF", "CPI", query="", limit=100, offset=0)` parcourt un jeu de données DBnomics sans télécharger ses observations. Chaque résultat contient les trois éléments `provider_code`, `dataset_code` et `series_code` à joindre par `/` pour `register_dbnomics_series`. Les unités doivent encore être vérifiées auprès de la source : elles ne sont pas déduites de la recherche.

La BIS utilise des clés de série complètes et des codes d'unité SDMX : par exemple `fd.register_catalog("BIS_POLICY_US")`, puis `fd.sync("BIS_POLICY_US", full=True)`. Le code d'unité `368` désigne ici des pourcentages annuels. Les multiplicateurs sont appliqués ; seuls les formats de date quotidiens, mensuels, trimestriels et annuels reconnus sont acceptés.

Pour l'énergie, définir `EIA_API_KEY`, puis sélectionner par exemple `fd.register_catalog("EIA_PET_RWTC_D")`. Le connecteur utilise l'endpoint API v2 `seriesid` pour les identifiants compatibles dont les observations comportent les champs `value` et `units`. Les définitions, fréquences et unités sont contrôlées, et les pages sont parcourues. L'endpoint ignore le début demandé : l'historique est donc téléchargé entièrement puis filtré localement à chaque actualisation. Les quotas s'appliquent ; un accès avec une clé personnelle reste à vérifier.

Pour l'INSEE, `fd.insee_dimensions("DS_IPC_IND_CAT")` expose les dimensions et mesures du jeu. `fd.register_insee_series(id, nom, dataset, mesure, dimensions)` exige toutes les dimensions hors temps pour identifier une seule série ; le multiplicateur d'unité et les statuts transmis par la source sont conservés. Melodi est limité à 30 requêtes par minute sans identification ; les appels INSEE de ce processus sont espacés d'au moins 2,1 secondes. Le téléchargement porte sur l'historique complet puis filtre localement.

BIS, EIA et INSEE diffusent les données courantes : seules les corrections constatées lors de collectes sont historisées. Aucune disponibilité historique `as_of` n'est déduite de la date d'observation.

### Actualiser les séries enregistrées

```bash
financial-data sync                 # toutes les séries enregistrées
financial-data sync EURUSD US_CPI   # seulement ces séries
financial-data sync --due           # seulement les séries dont la vérification est due
financial-data sync --full EURUSD   # historique disponible de cette série
financial-data status              # journal des synchronisations
financial-data health              # état, fraîcheur et anomalies détectées par série
```

Depuis un autre projet, appeler `financial_data.sync()` avec le même `FINANCIAL_DATA_HOME` (ou le même emplacement par défaut). Pour un bouton « Actualiser les données », lancer cet appel en arrière-plan et afficher les résultats retournés par série. La CLI renvoie ces résultats en JSON et sort avec le code 1 si une série échoue. Les séries réussies restent enregistrées. Un verrou empêche deux appels à `sync()` de tourner simultanément sur la même base. Pour archiver une série définitivement arrêtée à la source sans perdre son historique local, utiliser `fd.set_series_discontinued(series_id, reason=..., replacement=...)` : elle reste lisible via `get()`, est exclue du `sync()` global et n'est plus signalée en retard dans `health()`.

La reprise part de la dernière date renseignée en base, **date incluse**, et s'arrête à la date du jour. Une série vide démarre avec l'historique que le connecteur peut fournir. Une valeur identique est ignorée et une correction crée une nouvelle version. Utiliser `--full` pour vérifier également les corrections antérieures. Certains fournisseurs livrent un fichier complet, auquel cas le filtre de dates est appliqué localement. Les indicateurs dérivés utilisent les nouvelles observations au prochain calcul.

Pour planifier sur macOS, faire exécuter par un LaunchAgent la commande `financial-data sync --due` avec le chemin absolu de l'exécutable. Installer le package dans un environnement hors de `Documents` avec `pip install .`, puis réinstaller lors des mises à jour du code. Une exécution quotidienne suffit. La dernière exécution réussie du jour couvre les fréquences quotidiennes, hebdomadaires et irrégulières. Les fréquences mensuelles, trimestrielles, semestrielles et annuelles sont vérifiées tous les sept jours. Une série nouvellement enregistrée ou dont le dernier passage a échoué est vérifiée au prochain passage. Les variables de stockage et les éventuelles clés des fournisseurs doivent être disponibles dans l'environnement du service.

Les paramètres de fréquence et d'unité restent ceux de la série enregistrée. La validation contrôle les dates, doublons et valeurs non finies. La continuité de calendrier, les sauts extrêmes et certains changements de méthode peuvent échapper aux contrôles. L'espacement des requêtes est local au processus. Les applications qui utilisent la même clé partagent le quota du fournisseur. Les conditions d'utilisation et droits des fournisseurs restent à vérifier pour chaque série. Voir les [conditions de l'API FRED](https://fred.stlouisfed.org/docs/api/terms_of_use.html) et la [documentation API de la BCE](https://data.ecb.europa.eu/help/api/data-examples).

### Sentiment CNN et ratios put/call Cboe

`fd.register_catalog("CNN_FEAR_GREED")` enregistre le score CNN 0–100 ; `fd.sync("CNN_FEAR_GREED", full=True)` lit un [miroir tiers](https://github.com/whit3rabbit/fear-greed-data) depuis 2011. Avant le 1er février 2021, l'historique est une compilation de sources tierces : sa correspondance avec CNN n'est pas garantie. Après cette date, il s'agit d'un miroir non officiel de CNN ; les corrections ou changements de méthode à la source restent possibles. La provenance de chaque segment est conservée dans le statut des observations. Il ne s'agit ni d'un historique officiel de vintages ni d'une garantie de disponibilité intrajournalière.

### Positionnement futures CFTC COT, valorisations Damodaran et anticipations Cleveland Fed

```python
fd.register_cftc_cot("COT_SP500_LEV_NET", "CFTC E-mini S&P 500 Leveraged Money Net", "tff/13874A/lev_money_net")
fd.register_damodaran_series("DAMODARAN_IMPLIED_ERP_FCFE", "implied_erp_fcfe")
fd.register_cleveland_fed_series("CLEVFED_EXP_INF_10Y", "exp_inf_10y")
print(fd.sync(["COT_SP500_LEV_NET", "DAMODARAN_IMPLIED_ERP_FCFE", "CLEVFED_EXP_INF_10Y"], full=True))
```

* **CFTC COT (`cftc_cot`)** : API publique Socrata sans clé pour les rapports hebdomadaires *Traders in Financial Futures* (`tff`, ressource `gpe5-46if`) et *Disaggregated* (`disagg`, ressource `72hh-3qpy`) en futures uniquement. La date stockée est la **date de positionnement du mardi** (`report_date_as_yyyy_mm_dd`), distincte de la publication (habituellement le vendredi à 15h30 ET) ; `as_of` n'est pas disponible. Plusieurs champs d'un même contrat partagent la même requête réseau lors d'un `sync`.
* **Damodaran (`damodaran`)** : séries annuelles S&P 500 (prime de risque implicite FCFE/DDM, *earnings yield*, *dividend yield*, bénéfices et rachats d'actions depuis 1960) extraites du classeur public `histimpl.xlsx` de NYU Stern. Les ratios sont conservés en décimal (`ratio (decimal)`), sans remise à l'échelle implicite ni historique `as_of`.
* **Cleveland Fed (`cleveland_fed`)** : modèle mensuel d'anticipations d'inflation (1 à 30 ans), primes de risque réelle et d'inflation à 10 ans, et taux réels (1 mois, 1 an, 10 ans) depuis 1982, extraits du classeur public `inflation-expectations.xlsx`. Les unités propres à chaque feuille (`ratio (decimal)` ou `percent`) sont conservées telles quelles ; il s'agit d'estimations modélisées susceptibles d'être réestimées (`as_of` indisponible).
* **SEC EDGAR (`sec_edgar`)** : fondamentaux XBRL d'entreprises américaines via l'API publique `data.sec.gov/api/xbrl/companyconcept/` (sans clé ; `SEC_EDGAR_USER_AGENT` configurable pour l'en-tête *fair access*). Exemple : `fd.register_sec_edgar("SEC_AAPL_NI_A", "AAPL", "NetIncomeLoss", period="annual")`. Les faits de **durée** (compte de résultat / flux) sont filtrés strictement par durée de période (`330–395` jours en `annual` sur `10-K/20-F` ; `70–110` jours en `quarterly` sur `10-Q`, sans jamais mélanger les cumuls 6 ou 9 mois YTD), séparément des faits **instantanés** (bilan). Pour chaque date de fin de période (`observation_date`), la date de dépôt SEC (`filed`) est conservée dans `vintage_date` (sans inventer d'heure de publication) et le dépôt le plus récent prévaut en cas de retraitement (`10-K/A`).
* **Deutsche Bundesbank (`bundesbank`)** : API SDMX CSV publique sans clé pour les rendements quotidiens des Bunds allemands (`BBSSY` benchmark 10 ans, `BBSIS` courbe 2Y/5Y/10Y/30Y). Exemple : `fd.register_bundesbank_series("BBK_BUND_10Y", "German 10Y Bund Yield", "BBSIS/D.I.ZAR.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A")`. Les décimales allemandes et valeurs manquantes (`.`) sont normalisées, et la clé de série retournée est vérifiée à chaque synchronisation.
* **Bank of England (`boe`)** : export CSV public IADB sans clé pour les taux quotidiens britanniques (`IUDBEDR` Bank Rate, `IUDSOIA` SONIA, `IUDSNPY`/`IUDMNPY`/`IUDLNPY` Gilts par 5/10/20 ans, `IUDSNZC`/`IUDMNZC`/`IUDLNZC` Gilts zéro-coupon 5/10/20 ans). Exemple : `fd.register_boe_series("BOE_GILT_10Y_PAR", "IUDMNPY")`.
* **AQR Data Library (`aqr`)** : rendements mensuels en décimal des facteurs académiques **QMJ** (*Quality Minus Junk*) et **BAB** (*Betting Against Beta*) pour `USA`, `Global`, `Global Ex USA`, `Europe`, `North America` et `Pacific`, lus depuis les classeurs XLSX publics d'AQR (attribution requise : *AQR Capital Management, LLC* ; portefeuilles de recherche hypothétiques, non des performances de fonds réels). Les requêtes HTTP sont mutualisées par classeur au sein d'un appel `sync`. Exemple : `fd.register_aqr_factor("AQR_QMJ_GLOBAL", "qmj/Global")`.
* **Robert Shiller (`shiller`)** : données mensuelles longues du marché américain depuis 1871 (CAPE / P/E10, TR CAPE, Excess CAPE Yield, S&P 500 réel TR, dividendes, bénéfices, GS10, real total bond return) lues depuis le classeur officiel `ie_data.xls` découvert sur `shillerdata.com` (via `xlrd`, requêtes mutualisées). Les derniers mois peuvent contenir des estimations provisoires (`as_of` indisponible). Exemple : `fd.register_shiller_series("SHILLER_CAPE", "cape")`.
* **NY Fed GSCPI (`ny_fed_gscpi`)** : *Global Supply Chain Pressure Index* mensuel depuis 1998 (en écarts-types par rapport à la moyenne historique), lu depuis le classeur officiel de la Fed de New York (`fd.register_ny_fed_gscpi()`).
* **NY Fed ACM Term Premia (`ny_fed_acm`)** : primes de terme et rendements ajustés quotidiens des Treasuries américains du modèle Adrian-Crump-Moench (`ACMTP01`–`ACMTP10`, `ACMY01`–`ACMY10`, depuis 1961), lus depuis `ACMTermPremium.xls` avec mutualisation HTTP. Exemple : `fd.register_ny_fed_acm("NYFED_ACM_TP_10Y", "ACMTP10")`.
* **Japan MoF JGB (`japan_mof`)** : courbe quotidienne des rendements souverains japonais (`1Y` à `40Y`, depuis 1974 selon maturité) lue depuis les fichiers CSV officiels du Ministère des Finances du Japon (`jgbcme_all.csv` + `jgbcme.csv`), avec mutualisation HTTP. Exemple : `fd.register_japan_jgb("JGB_10Y", "10Y")`.
* **Geopolitical Risk Index (`gpr`)** : indices mensuels depuis 1900 (`gprh`, `gprht`, `gprha`) / 1985 (`gpr`, `gprt`, `gpra`) et quotidiens depuis 1985 (`gprd`, `gprd_act`, `gprd_threat`, `gprd_ma30`) de Dario Caldara et Matteo Iacoviello, lus depuis les classeurs `.xls` officiels avec mutualisation HTTP par fichier. Exemple : `fd.register_gpr_series("GPR_DAILY", "gprd")`.

`fd.register_catalog("CBOE_PUT_CALL_TOTAL")` et les variantes `INDEX`, `EQUITY`, `ETP` et `SPX` donnent le rapport **volume de puts / volume de calls**, pas l'open interest. Les archives Cboe sont figées au 4 octobre 2019 : TOTAL commence en 1995, INDEX et EQUITY en 2003, ETP en 2006 et SPX en 2010. Pour TOTAL, INDEX, EQUITY et ETP, le premier chargement ajoute la dernière séance américaine disponible aux archives. Les synchronisations incrémentales rattrapent ensuite les séances depuis la dernière date stockée. Le trou initial entre l’archive et la première séance collectée se comble par une opération explicite. Pour les récupérer explicitement, utiliser par exemple `fd.backfill_cboe_put_call("CBOE_PUT_CALL_TOTAL", "2026-11-01", "2026-11-20")` : une requête par jour ouvré est effectuée. Les jours fériés sont contrôlés auprès de Cboe. Le SPX archivé n'est pas raccordé à l'agrégat actuel SPX+SPXW+SPXO, de définition différente. Les observations manquantes et les changements de périmètre restent à examiner ; aucun calendrier complet n'est garanti.

### Stooq et indices Cboe

```python
fd.register_stooq_series("AAPL_STOOQ", "Apple — Stooq", "aapl.us", "USD")
fd.register_cboe_series("CBOE_VIX", "VIX")
print(fd.sync(["AAPL_STOOQ", "CBOE_VIX"]))
print(fd.get("CBOE_VIX"))
```

Stooq fournit des séries quotidiennes OHLCV. Utiliser le symbole source complet et vérifier la devise. La convention d'ajustement n'a pas été confirmée : elle est enregistrée comme `unknown`, et ne doit pas être interprétée comme un rendement total ou un prix nécessairement brut. Les volumes absents restent manquants. Si Stooq renvoie une page de vérification ou une réponse invalide, la synchronisation échoue et conserve les données existantes. Dans notre environnement, l'accès réel renvoie actuellement une vérification navigateur ; seul le format est testé hors ligne.

Le même connecteur Cboe accepte les indices de stratégie `BXM`, `BXY`, `BXMD`, `BXD`, `BXR`, `BXRD`, `PPUT`, `PUTR`, `PUTY`, `PTLT`, `WPTR`, `WPUT` et `PWT`, par exemple `fd.register_cboe_series("CBOE_BXY", "BXY")` puis `fd.sync("CBOE_BXY", full=True)`. Ce sont des indices de performance totale de stratégies hypothétiques, non des ETF ; frais et exécution réels peuvent différer. La date de lancement figure dans les métadonnées : l'historique antérieur est rétrospectif. La couverture est celle du CSV fourni et peut être plus courte que l'historique théorique annoncé par Cboe. Droits de réutilisation à vérifier auprès de Cboe.

Les indices `VIX`, `VIX1D`, `VIX9D`, `VIX3M`, `VIX6M`, `VVIX` et `SKEW` de Cboe sont stockés en points d'indice, sans devise, sous forme de clôtures quotidiennes (idem pour `STOXX_VSTOXX` via `fd.register_stoxx_index("STOXX_VSTOXX", "v2tx")`, lu depuis le CSV officiel STOXX `h_v2tx.txt` depuis 1999). Les autres colonnes OHLCV restent vides ; aucune heure de publication n'est déduite du jour. Une synchronisation ordinaire reprend à la dernière date renseignée, `full=True` compare tout l'historique. Pour Cboe, le fichier complet est téléchargé puis filtré localement. `as_of` ne s'applique pas à ces séries de marché. Le niveau d'un indice de volatilité n'est pas un prix d'actif négociable.

### Changes BCE via Frankfurter

```python
fd.register_frankfurter_ecb_rate("FRANKFURTER_ECB_EURUSD_D", "USD")
print(fd.sync("FRANKFURTER_ECB_EURUSD_D", full=True))
print(fd.get("FRANKFURTER_ECB_EURUSD_D"))
```

Le connecteur [Frankfurter v2](https://frankfurter.dev/) demande explicitement la source BCE et une cotation dont l'euro est la devise de base. Une valeur EUR/USD représente des **USD pour un EUR**. La source BCE et l'intermédiaire Frankfurter sont identifiés dans les métadonnées ; leurs séries restent distinctes de celles obtenues directement auprès de la BCE. Ce sont des taux de référence, pas des cours exécutables en continu.

La réponse peut inclure une observation antérieure au début demandé : elle est écartée. Aucun jour non publié n'est créé. La synchronisation ordinaire reprend à la dernière date renseignée et `full=True` l'historique depuis 1999 ; seules les révisions constatées sont conservées. `as_of` n'est pas disponible. La couverture, la fraîcheur et les conditions applicables varient selon les devises et la source ; une réponse vide ou mal formée est signalée.

### Taux de référence de la Fed de New York

```python
fd.register_ny_fed_rate("NYFED_SOFR", "SOFR")
fd.register_ny_fed_rate("NYFED_EFFR", "EFFR")
print(fd.sync(["NYFED_SOFR", "NYFED_EFFR"], full=True))
print(fd.get("NYFED_SOFR"))
```

L'[API Markets de la Fed de New York](https://markets.newyorkfed.org/static/docs/markets-api.html) est publique, sans clé. Les taux quotidiens pris en charge sont SOFR, EFFR, OBFR, TGCR et BGCR ; ils sont exprimés en pourcentage annuel, en USD. Pour chaque taux, les codes `<TAUX>.percentPercentile1`, `.percentPercentile25`, `.percentPercentile75`, `.percentPercentile99` et `.volumeInBillions` permettent de stocker les percentiles et le volume (milliards USD) lorsqu'ils sont publiés. Pour EFFR, les champs `targetRateFrom`, `targetRateTo`, `intraDayLow`, `intraDayHigh` et `stdDeviation` sont également accessibles avec le préfixe `EFFR.`. Les codes `SOFRAI.average30day`, `SOFRAI.average90day`, `SOFRAI.average180day` et `SOFRAI.index` donnent les moyennes composées et l'indice SOFR de la source ; l'indice est sans devise et n'est pas un taux en pourcentage. Les champs absents d'une réponse ne sont pas inventés. Plusieurs séries demandées dans un seul appel `sync` réutilisent la même réponse réseau lorsque leur URL est identique ; cette réutilisation ne dure que pendant l'appel. La date stockée est la **date d'effet**, distincte de la date de publication ; aucune heure de publication n'est inventée. Les indicateurs de révision et notes fournis par la source sont conservés dans le statut de l'observation. Les taux peuvent être révisés après leur publication : consulter les [informations méthodologiques](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates) et les [conditions de la Fed de New York](https://www.newyorkfed.org/privacy/termsofuse.html).

La synchronisation ordinaire reprend à la dernière date renseignée ; `full=True` recharge l'historique disponible. Seules les corrections observées depuis la collecte sont conservées, et `as_of` n'est pas disponible pour cette source. Les dates sans taux fourni ne sont pas remplies.

### Eurostat

```python
dimensions = {"freq": "M", "s_adj": "SA", "age": "TOTAL", "unit": "PC_ACT", "sex": "T", "geo": "FR"}
fd.register_eurostat_series("EUROSTAT_FR_UNEMPLOYMENT_M", "Chômage français", "une_rt_m", dimensions)
print(fd.sync("EUROSTAT_FR_UNEMPLOYMENT_M", full=True))
print(fd.get("EUROSTAT_FR_UNEMPLOYMENT_M"))
```

La [Statistics API d'Eurostat](https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-getting-started/api) est publique et sans clé. Toutes les dimensions hors temps doivent être précisées et ne sélectionner qu'une seule série. Les unités sont reprises depuis la source ; toute modification de la définition ou du libellé de l'unité bloque la synchronisation. Les valeurs et statuts JSON-stat sont conservés, y compris les valeurs absentes. Les périodes annuelles, trimestrielles et mensuelles sont représentées par leur premier jour civil, sans inventer de publication. Les autres formats sont refusés.

L'API retourne les données révisées courantes : seules les corrections observées lors de nos collectes sont historisées ; `as_of` n'est pas disponible. Le téléchargement porte sur la série complète, puis les observations sont filtrées à partir de la dernière date renseignée. Utiliser `full=True` pour examiner aussi les corrections plus anciennes. Le code et les dimensions doivent être choisis dans le catalogue Eurostat ; les agrégats changent avec leur périmètre géographique.

### Banque mondiale et dette du Trésor américain

```python
fd.register_world_bank_series("GDP_FR_WDI", "PIB français, dollars courants",
                              "FRA/NY.GDP.MKTP.CD", "current USD")
fd.register_treasury_debt_series("US_DEBT_TREASURY", "tot_pub_debt_out_amt")
print(fd.sync(["GDP_FR_WDI", "US_DEBT_TREASURY"], full=True))
print(fd.get("GDP_FR_WDI"))
```

L'API Indicators de la Banque mondiale est publique et ne nécessite pas de clé. L'identifiant associe un pays ISO3 et un indicateur. Les séries **annuelles** sont représentées au 1er janvier de l'année de référence ; aucune date de publication n'est supposée. L'unité est vérifiée par l'appelant lorsque la source ne la précise pas dans son champ `unit`, et les métadonnées de l'indicateur sont enregistrées. Certaines séries proviennent de tiers et peuvent avoir des conditions distinctes ; consulter les [conditions de la Banque mondiale](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets). Les données sont chargées page par page et une réponse incomplète est rejetée.

Le connecteur [Treasury Fiscal Data](https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/) utilise l'API publique sans clé. Il accepte les champs `tot_pub_debt_out_amt` (dette publique totale), `debt_held_public_amt` et `intragov_hold_amt`, en dollars US. La fréquence est indiquée `irregular` car l'historique alterne données annuelles, mensuelles et quotidiennes ; `record_date` reste la date déclarée par la source et aucune heure de publication n'est ajoutée. Ces séries ne sont pas des taux de marché.

Pour ces deux sources, la lecture courante sélectionne la dernière valeur collectée. `as_of` n'est pas disponible ; seules les corrections constatées depuis la collecte sont conservées. La synchronisation standard reprend à la dernière date renseignée ; `full=True` permet aussi de détecter les corrections plus anciennes. Pour la Banque mondiale, tout l'historique est téléchargé puis filtré localement. La disponibilité réseau peut varier ; une erreur ne remplace pas les valeurs déjà stockées.

### Séries macro DBnomics

```python
fd.register_dbnomics_series("US_CPI_IMF_DBNOMICS", "CPI américain — FMI via DBnomics",
                            "IMF/CPI/M.US.PCPI_IX", "Index, 2010=100")
print(fd.sync("US_CPI_IMF_DBNOMICS", full=True))
print(fd.metadata("US_CPI_IMF_DBNOMICS"))
```

L'enregistrement interroge la source et conserve les dimensions et attributs reçus. Une modification de cette définition bloque la synchronisation ; elle doit être examinée avant de créer une nouvelle série. Le code inclut le fournisseur d'origine et son jeu de données : DBnomics reste un intermédiaire. L'unité est fournie et vérifiée par l'appelant, non par le connecteur. Les fréquences quotidienne, mensuelle, trimestrielle et annuelle sont prises en charge quand les périodes correspondent aux formats reconnus ; les autres sont refusées. Les valeurs manquantes restent manquantes et aucune séance n'est inventée. Les éventuels attributs source sont enregistrés dans les métadonnées mais ne sont pas interprétés comme des dates de publication ni comme des statuts d'observation individuels.

Le connecteur télécharge actuellement toute la série puis filtre localement à partir de la dernière date renseignée ; `full=True` compare tout l'historique. Les corrections antérieures ne sont détectées que lors d'un `full=True`. `as_of` n'est pas disponible pour DBnomics. La fraîcheur et les conditions d'utilisation doivent être vérifiées pour chaque série auprès du fournisseur d'origine et de [DBnomics](https://docs.db.nomics.world/faq/). À titre indicatif, lors du contrôle du 20 novembre 2026, l'exemple IMF ci-dessus ne contenait des observations que jusqu'en juillet 2025 ; il ne constitue pas une source d'inflation courante.

### Clichés historiques FRED

Les bases créées en phase 1 ou 2 nécessitent une migration **explicite**, après sauvegarde : `fd.migrate()`. Les lectures ne migrent jamais une base. Les nouvelles bases sont directement en version 2.

```python
fd.sync_vintage("US_CPI", "2020-06-15")  # télécharge le cliché complet FRED de cette date
cpi_connu = fd.get("US_CPI", as_of="2020-06-15")
```

`as_of` accepte une date complète, au niveau du jour seulement. Il ne prend en charge que les clichés FRED téléchargés pour cette date exacte ; une date absente ou une série BCE/de marché provoque une erreur. Le cliché représente l’état selon FRED pour la journée, pas une disponibilité à une heure donnée. ALFRED peut utiliser la date de son fournisseur ou sa propre date de première disponibilité quand la date de publication originale manque ; cette provenance n’est pas vérifiable individuellement ici. La lecture émet donc un avertissement : elle ne garantit pas indépendamment la disponibilité publique historique. Ne pas l'utiliser pour simuler une transaction intrajournalière ou au début de cette journée. Les dates de collecte et de publication ne sont pas confondues. Un cliché déjà stocké ne peut pas être écrasé s'il change côté source. La lecture courante reste distincte des clichés historiques. Les réponses FRED réelles et l'exhaustivité historique dépendent de la source et n'ont pas encore été vérifiées avec une clé valide.

### Actions et ETF via Yahoo Finance

```python
fd.register_yahoo_series("IWDA_EUR", "IWDA.AS")
fd.sync("IWDA_EUR", full=True)
prices = fd.get_prices("IWDA_EUR")
actions = fd.get_corporate_actions("IWDA_EUR")
# ou en un appel : fd.ensure("SPY", provider="yahoo")
```

Pour les actions et ETF, Yahoo Finance fournit des cours quotidiens `open`, `high`, `low`, `close` **ajustés des splits** (`adjustment="split-adjusted"`), `adjusted_close` censé être ajusté des splits et dividendes, ainsi que les dividendes et splits dans `corporate_actions` (consultables via `fd.get_corporate_actions()`). Les séances intrajournalières non clôturées sont exclues et les éventuelles incohérences OHLC historiques sont signalées dans `quality` sans altérer les données sources. Les ajustements peuvent comporter des erreurs : consulter le rapport multi-actifs avant utilisation.

### Cours de marché Alpha Vantage et calculs

```python
fd.register_price_series("IBM", "IBM", "IBM", "USD")
print(fd.sync(["IBM"]))
close = fd.get("IBM")
prices = fd.get_prices("IBM")
mm20 = fd.sma("IBM", window=20)
perf20 = fd.momentum("IBM", periods=20)
vol = fd.volatility("IBM", window=20, annualization=252)
```

Définir `ALPHA_VANTAGE_API_KEY`. L'endpoint quotidien fournit les prix OHLCV bruts, sans ajustement des splits ou dividendes ; `adjusted_close` reste vide. La devise doit être vérifiée par l'utilisateur car cet endpoint ne la confirme pas. Aucune action sur titre n'est déduite des prix. La réponse compacte ne couvre que les 100 dernières observations ; `full=True` demande l'historique complet mais peut nécessiter une offre payante. Si la réponse compacte commence après la dernière date stockée, la synchronisation signale le manque de couverture et conserve les données locales. Le fournisseur impose des quotas et des conditions propres aux données ; consulter sa [documentation](https://www.alphavantage.co/documentation/) et ses [conditions](https://www.alphavantage.co/terms_of_service/).

### Indicateurs réutilisables

Les 18 indicateurs de prix et rendements acceptent un identifiant local ou directement une `pandas.Series` numérique à index croissant et unique. `compound_overnight_index` accepte uniquement une Series de taux et un calendrier explicite. Le calcul sur des séries fournies fonctionne sans base de données ni réseau. La sortie est une `pandas.Series`, sauf pour `macd` et `bollinger_bands`, qui renvoient un `DataFrame` de trois colonnes.

| Usage | Fonctions |
| --- | --- |
| Moyennes mobiles | `sma`, `ema`, `wma` (pondération linéaire) |
| Signaux et dispersion | `rsi` (Wilder), `macd`, `bollinger_bands`, `zscore` |
| Rendements et risque | `momentum`, `log_return`, `cumulative_return`, `volatility`, `drawdown`, `sharpe_ratio`, `sortino_ratio` |
| Comparaison de séries | `spread`, `correlation`, `beta`, `tracking_error` |

```python
import pandas as pd
import financial_data as fd

levels = pd.Series([100.0, 110.0, 105.0], name="portfolio")
fast = fd.ema(levels, window=2)
risk = fd.drawdown(levels)
help(fd.ema)  # signature, formule et traitement des données manquantes
print(fd.indicator_help("ema")["documentation"])
```

Depuis un terminal, un agent peut lire le même contenu en JSON. Le champ `documentation` contient la formule, les unités et les conventions de calcul. En Python, `fd.indicator_help()` donne le catalogue complet sous forme de dictionnaire.

```bash
financial-data indicators
financial-data indicators sharpe_ratio
```

Les fenêtres glissantes et les décalages se comptent en lignes. L'EMA utilise les observations valides, conserve son état pendant les trous et renvoie une valeur manquante à ces dates. Le facteur de volatilité vaut 252 par défaut pour des séances quotidiennes. Utiliser 12 pour des observations mensuelles ou 1 pour une volatilité par période. Momentum, volatilité et drawdown sont exprimés en décimal. `spread(left, right)` aligne les séries sur l'union des dates sans remplissage. L'appelant vérifie la compatibilité des unités et des devises.

`beta`, `correlation` et `tracking_error` prennent deux séries de **niveaux à la même fréquence**, alignent leurs dates, puis calculent les rendements simples sur des intervalles identiques. `sharpe_ratio` et `sortino_ratio` prennent aussi des niveaux et acceptent respectivement un taux sans risque ou un objectif **par période, en décimal**. Par exemple, avec des niveaux mensuels, `fd.sharpe_ratio(levels, window=12, risk_free=0.002, annualization=12)` utilise un taux sans risque de 0,2 % par mois. Les dénominateurs nuls produisent une valeur manquante. Les bandes de Bollinger utilisent l'écart-type de population. [Définition de John Bollinger](https://www.bollingerbands.com/bollinger-bands)

Un identifiant local lit les dernières données collectées. Pour un backtest d'une série révisée, fournir une série construite avec les données disponibles à la date considérée. Le type de rendement dépend des niveaux fournis. Par exemple, un prix brut donne un rendement de prix.

Exemple d'intégration dans un script Portfolio Engine, après installation du package et configuration du même `FINANCIAL_DATA_HOME` :

```python
import financial_data as fd

inputs = fd.get(["US_CPI", "IBM"], start="2020-01-01")
ibm_sma = fd.sma("IBM", 20)
# inputs garde les fréquences natives et les trous : toute politique d'alignement
# ou de disponibilité historique relève explicitement du projet consommateur.
```

**Limites :** la base initialisée est vide ; aucun calendrier fiable ou contrôle de continuité n'est fourni. La table des actions n'est alimentée que pour Yahoo Finance (`corporate_actions`), pas pour Alpha Vantage ni Stooq. Les métadonnées et droits doivent être vérifiés par l'appelant ; un seul processus doit écrire. Les lectures courantes choisissent la dernière version collectée. La synchronisation ne détecte pas les corrections antérieures à la fenêtre demandée.

## Portée volontairement exclue en V1
Interface web, microservices, PostgreSQL, authentification, cloud de synchronisation, moteur de jobs complexe, ingestion de ticks temps réel, data lake distribué, package de 100 classes.

Les données de sources tierces restent soumises à leurs conditions d'utilisation, quotas, licences et éventuelles restrictions de redistribution.

## Recherche multi-actifs

Le catalogue comprend des fonds et ETF obligataires, actions à levier, or et monétaires ; ces entrées ne garantissent pas la qualité des prix ajustés. `fd.get()` retourne le `close`, tandis que `fd.get_prices()` donne aussi `adjusted_close` et que `fd.get_corporate_actions()` donne les distributions et splits collectés. La comparaison avec les performances des émetteurs a révélé des écarts et des anomalies, notamment sur VBMFX, LQQ.PA et CL2.PA : voir [contrôles et recherches](docs/RECHERCHE_MULTI_ACTIFS.md).

Des entrées `YAHOO_<ISIN>` ont été rapprochées le 3 décembre 2026 à partir de la recherche Yahoo et d'une correspondance OpenFIGI vérifiant ISIN, symbole et place de cotation ; le FIGI et la méthode figurent en métadonnées. Une cotation peut changer et ce rapprochement doit être revérifié en cas de doute. `close` n'est pas un rendement total et `adjusted_close` est un ajustement Yahoo non certifié : valider les distributions, splits, devise de cotation et performances avant un backtest. Ces historiques peuvent être courts, incomplets ou incorrects ; ils ne sont pas raccordés automatiquement à un indice plus ancien.

Onze séries `SAFE_RATE_*` sont des indices Treasury Total Return en USD et partagent un CSV par synchronisation ; l'attribution Safe Rate est obligatoire. `GOLDPRICE_GOLD_USD` est un prix de référence tiers et composite, avec attribution obligatoire et divergences historiques à examiner. `ECB_ESTR_COMPOUNDED`, `FRED_PUBLIC_EONIARATE` et les séries monétaires FRED sont disponibles au catalogue. Pour les inscrire puis les collecter dans une base explicitement initialisée :

```python
fd.register_catalog("SAFE_RATE_0710")
fd.register_catalog("ECB_ESTR_COMPOUNDED")
fd.sync(["SAFE_RATE_0710", "ECB_ESTR_COMPOUNDED"], full=True)
```

Les périodes historiques de l'indice €STR antérieures à sa publication ne constituent pas une preuve de disponibilité historique. Vérifier les licences et les résultats de sync avant utilisation.

La fonction `compound_overnight_index(rates, accrual_dates, day_basis=360)` calcule une capitalisation réalisée sur les bornes de calendrier fournies explicitement ; elle ne prouve pas la disponibilité historique des taux. Voir `fd.eur_overnight_index` et le rapport de recherche pour le raccord EONIA/€STR, les comparaisons aux indices officiels et les limites PIT.

### Utilisation multi-actifs

Les séries `AMUNDI_LQQ_ADJUSTED_NAV` et `AMUNDI_CL2_ADJUSTED_NAV` sont issues des graphiques officiels de NAV ajustée Amundi, depuis octobre 2012 dans les réponses testées ; leurs benchmarks sont également au catalogue. Elles sont distinctes des cours Yahoo. L'usage des séries LQQ et CL2 Yahoo reste déconseillé sur les périodes signalées. Les conventions détaillées des niveaux Amundi ne sont pas entièrement attestées.

L'indice monétaire calculé `EUR_OVERNIGHT_EONIA_ESTR` est consultable depuis le catalogue et par l'API, sans table ou cache supplémentaire :

```python
import financial_data as fd
fd.register_catalog('EUR_OVERNIGHT_EONIA_ESTR')  # enregistre les trois sources BCE
print(fd.sync('EUR_OVERNIGHT_EONIA_ESTR', full=True))
monetaire_eur = fd.get('EUR_OVERNIGHT_EONIA_ESTR')  # calcul local sur les dernières données collectées
# Ou en une opération : fd.ensure('EUR_OVERNIGHT_EONIA_ESTR')
```

`fd.eur_overnight_index(refresh=True)` synchronise les sources, puis calcule l'indice ; sans `refresh`, cette fonction et `get` ne font pas de requête réseau. Le calcul refuse les trous de taux selon le calendrier BCE fourni, et la série est rétrospective, non PIT. Les métadonnées du résultat indiquent le raccord et les bornes. `fd.sync()` met à jour les sources déjà enregistrées ; l'indice est recalculé à la lecture.

`health()` expose premières et dernières dates, nombre d'observations, devise, nature, ajustement, ancienneté et alertes des journaux, y compris les anomalies historiques ; une ancienne alerte n'est pas effacée automatiquement par une synchronisation incrémentale. `ensure()` retourne également `quality_issues`. Une réussite de téléchargement n'équivaut pas à une validation financière. Voir [l'exemple de lecture multi-actifs](examples/portfolio_multi_asset.py) et le [rapport de validation](docs/RECHERCHE_MULTI_ACTIFS.md).

### Sauvegarde et actualisation sur macOS

La sauvegarde doit être créée hors synchronisation et avec une connexion DuckDB exclusive : effectuer `CHECKPOINT`, copier le fichier `.duckdb` alors que cette connexion est ouverte, puis fermer la connexion. Vérifier la copie par une ouverture en lecture seule et conserver une copie sur un autre support. Ne pas copier une base en cours d'écriture sans ces précautions. Les fichiers, clés et sauvegardes restent hors Git.

Un LaunchAgent utilisateur peut exécuter chaque jour le binaire installé `financial-data sync --due` avec `FINANCIAL_DATA_HOME` et les clés nécessaires dans son environnement. Contrôler `launchctl print gui/$(id -u)/com.financial-data-engine.sync` et `financial-data health`. Les historiques ne sont pas tous revérifiés chaque jour : effectuer périodiquement un `financial-data sync --full ID...` ciblé, par petits lots.
