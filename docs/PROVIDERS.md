# Catalogue technique des fournisseurs — Financial Data Engine

**État documentaire : 20 novembre 2026.** Destiné à Codex et aux développeurs de `financial_data`.

> **Important :** les points d'entrée ci-dessous sont tirés des documentations publiques consultées, **pas de tests d'intégration réseau réalisés avec de vraies clés**. Avant de déclarer un connecteur fonctionnel, Codex doit effectuer un appel réel autorisé, enregistrer un échantillon anonymisé de réponse et ajouter un test hors-ligne. Aucune API gratuite n'implique nécessairement le droit de stocker, redistribuer ou exploiter commercialement ses données.

## Légende et mode d'emploi

- **P1** = à intégrer tôt ; **P2** = utile après validation du contrat ; **P3** = optionnel / faible gratuité / juridique ou technique incertain.
- **✅** = chemin d'accès documenté par une source officielle actuelle (pas de test live) ; **⚠️** = intégration possible mais accès, chemin exact, quota, entitlement ou stabilité à revalider ; **⛔** = ne pas automatiser tant que licence ou autorisation insuffisante.
- Les URLs avec `<CODE>`, `<KEY>` ou paramètres `...` sont **des gabarits**, pas des requêtes directement exécutables. Les exemples HTTP sont en `GET` sauf si `POST` est indiqué.
- Certains agrégateurs fournissent la **même série sous plusieurs habillages**. Ne pas la stocker comme plusieurs séries « indépendantes » sans conserver la source et sans contrôler les droits.

## Sommaire express

| Provider | Type | Priorité | Type d'accès | Particularité |
|---|---|---|---|---|
| FRED / ALFRED | Macro US/global | P1 ✅ | REST JSON, clé gratuite | Vintages et révisions quand disponibles |
| BCE / ECB | Macro, FX, taux Europe | P1 ✅ | SDMX REST, sans clé usuelle | Métadonnées multidimensionnelles |
| DBnomics | Agrégateur macro | P1 ✅ | REST JSON, sans clé | Source agrégée et délai possibles |
| Eurostat | Statistique européenne | P1 ✅ | JSON-stat/SDMX | Pas de vintages historiques natifs |
| Banque mondiale WDI | Macro international | P1 ✅ | REST JSON, sans clé | API paginée ; nombreuses séries annuelles |
| OCDE | Macro avancée | P1 ✅ | SDMX CSV/JSON | Dimensions complexes / throttling |
| FRED US Treasury | Taux US | P1 ✅ | via FRED | Facile pour séries de rendement |
| US Treasury Rates | Courbe US | P1 ✅ | XML/CSV officiels | Rendement de marché ≠ intérêt moyen de dette |
| US Treasury Fiscal Data | Dette / budget | P1 ✅ | REST JSON | Ne remplace pas les taux du marché |
| SEC EDGAR | Fondamentaux US | P1 ✅ | REST JSON | `User-Agent` obligatoire et quotas |
| Frankfurter | FX référence | P1 ✅ | REST JSON / CSV | Agrégé, peut être fixé à ECB |
| BLS | Inflation/emploi US | P2 ✅ | API JSON | V1 sans clé, V2 enregistrée |
| BEA | PIB/comptes US | P2 ✅ | REST JSON, clé | Datasource/ligne/année |
| INSEE Melodi | Macro France | P2 ✅ | REST JSON/CSV | Jeu de données et dimensions à découvrir |
| Banque de France Webstat | Stat France | P2 ✅ | API Huwise v2.1 | Interface migrée ; compte parfois requis |
| BIS / BRI | Crédit/banques | P2 ✅ | SDMX REST | Structure statistique spécifique |
| Bundesbank | Stat Allemagne | P2 ✅ | SDMX REST | CSV SDMX / structure |
| Bank of England | Taux UK | P2 ✅ | export CSV IADB | Ancienne interface de téléchargement |
| FMI / IMF | Macro mondial | P2 ⚠️ | SDMX 2.1/3.0 | Portail et dataflows à valider avant URL |
| NY Fed Markets | SOFR / repo | P2 ✅ | REST JSON | Horaires de publication |
| EIA | Énergie | P2 ✅ | REST v2, clé gratuite | Navigation par catégorie/facette |
| CFTC | Positionnement futures | P2 ✅ | Socrata/SODA | Hebdomadaire, contrat ≠ cours |
| World Bank Pink Sheet | Commodities | P2 ✅ | XLSX téléchargeable | Mensuel, pas un flux spot quotidien |
| Cboe VIX | Volatilité | P2 ✅ | CSV/données publiques | Licence de benchmark à vérifier |
| Yahoo Finance / yfinance | Actions, ETF, indices | P2 ⚠️ | Python non officiel | TOS, splits, dividendes, ajustements |
| Stooq | Cours et indices | P2 ⚠️ | CSV / pandas-datareader | Anti-bot, symboles et droits |
| OpenFIGI | Référentiel instruments | P2 ✅ | POST JSON | Mapping ISIN, FIGI, ticker ; pas de prix |
| Damodaran | Primes de risque/valorisation | P2 ✅ | XLS/XLSX publics | Sources non homogènes, mises à jour peu fréquentes |
| Alpha Vantage | Market, fondamentaux, macro | P3 ✅ | REST, clé | Gratuit : 25 appels/jour ; historique complet souvent premium |
| Twelve Data | Actions/ETF/FX | P3 ✅ | REST, clé | Quotas de crédits, droits par marché |
| EODHD | Cours globaux | P3 ✅ | REST, clé | Gratuit : 1 an d'historique EOD |
| Tiingo | Marchés | P3 ✅ | REST, clé | Restrictions de plan/usage commercial |
| Financial Modeling Prep | Fondamentaux/prix | P3 ✅ | REST stable, clé | Anciennes API `api/v3` abandonnées |
| Finnhub | Fondamentaux/market | P3 ⚠️ | REST, clé | Couverture et accès historiques selon plan |
| Marketstack | Cours | P3 ⚠️ | REST, clé | Gratuit : 12 mois environ, quotas contradictoires sur site |
| Nasdaq Data Link | Jeux de données | P3 ✅ | REST JSON/CSV, clé selon dataset | Datasets très souvent payants |
| FINRA TRACE | Marché obligataire US | P3 ⚠️ | API OAuth2 | Accès aux datasets et redistribution à valider |
| Companies House | Comptes UK | P3 ✅ | REST, clé | Documents comptables non immédiatement séries normalisées |
| CoinGecko | Crypto | P3 ⚠️ | REST API, clé/plan | Profondeur historique par plan |
| Binance public | Crypto exchange | P3 ✅ | REST sans clé sur données publiques | Séries exchange uniquement |
| AAII | Sentiment investisseurs | P3 ⚠️ | historique / téléchargement | Historique complet membres |
| Atlanta Fed GDPNow | Nowcast GDP | P3 ⚠️ | feuilles/downloads | Vintages importantes, API non garantie |
| Cleveland Fed | Inflation anticipée | P3 ✅ | Excel public | Modèle et fréquence mensuelle |
| U.S. Census | Commerce/immobilier US | P2 ✅ | REST JSON | Schéma spécifique à chaque jeu |
| Investing.com | Marché/calendrier | P3 ⛔ | pas d'API publique stable vérifiée | Éviter scraping non autorisé |
| LBMA gold/silver benchmarks | Métaux précieux | P3 ⛔ | publication/licence | Benchmarks sous licence IBA |

---

## A. Macroéconomie, instituts statistiques et banques centrales

### 01 — FRED / ALFRED — P1 ✅
- **Récupérer :** inflation (`CPIAUCSL`), chômage (`UNRATE`), PIB (`GDP`), taux US (`DGS10`, `DGS2`), VIX (`VIXCLS`), spreads, indicateurs agrégés ; unités/fréquence par série.
- **Auth :** clé personnelle `FRED_API_KEY` gratuite ; `api_key=...`, `file_type=json`.
- **Endpoints :** `https://api.stlouisfed.org/fred/series/observations?series_id=UNRATE&observation_start=2000-01-01&file_type=json&api_key=<KEY>` ; `.../fred/series?series_id=UNRATE...` pour les métadonnées ; `.../fred/series/vintagedates?series_id=GDP...` pour les dates de révision ; `.../fred/series/search?search_text=...` pour la découverte.
- **Retour :** `observations[]` avec `date`, `value` (souvent texte, `.` = manquant), `realtime_start`, `realtime_end`. `vintage_dates` et `realtime_start/realtime_end` pour ALFRED. V1 simple recommandée pour démarrer ; l'API FRED V2 introduite en 2025 sera étudiée séparément si nécessaire.
- **Points critiques :** *date d'observation* différente de *vintage* ; granularité de vintage souvent **date**, pas heure de publication ; droits des séries tierces non uniformes ; les FRED observations peuvent être transformées (`units`, `frequency`), conserver les données sources sans transformation par défaut.
- **Docs :** https://fred.stlouisfed.org/docs/api/fred/series_observations.html ; https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html ; https://fred.stlouisfed.org/docs/api/fred/v2/index.html ; https://fred.stlouisfed.org/legal/

### 02 — Banque centrale européenne (BCE/ECB) — P1 ✅
- **Récupérer :** taux directeurs, séries monétaires, obligations, prêts, bilan BCE et cours de change de référence.
- **Auth :** accès SDMX REST public en principe sans clé.
- **Endpoints :** `https://data-api.ecb.europa.eu/service/dataflow` (catalogue) ; `https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod=2020-01-01&endPeriod=2026-01-01` ; `https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=csvdata`.
- **Retour :** CSV SDMX (en-têtes + dimensions + `TIME_PERIOD`, `OBS_VALUE`) ou SDMX XML/JSON suivant négociation de format. Les clés `.D.USD.EUR.SP00.A` sont ordonnées par dimensions du dataflow.
- **Points critiques :** préserver `DECIMALS`, unité, fréquence, indicateurs de statut `OBS_STATUS` ; pas de cotations les jours sans fixing. Le code de série doit venir du catalogue, jamais deviné en production.
- **Docs :** https://data.ecb.europa.eu/help/api/overview ; https://data.ecb.europa.eu/help/api/data ; https://data.ecb.europa.eu/help/api/data-examples

### 03 — DBnomics — P1 ✅
- **Récupérer :** agrégat de séries BCE, Eurostat, OCDE, FMI, Banque mondiale, BLS, BEA, etc. Pratique pour limiter les intégrations initiales.
- **Auth :** sans clé pour l'API publique.
- **Endpoints :** série avec trois composantes `https://api.db.nomics.world/v22/series/IMF/CPI/M.US.PCPI_IX?observations=1` ; catalogue `https://api.db.nomics.world/v22/providers` ; API Swagger `https://api.db.nomics.world/v22/apidocs`. Les codes à deux composantes ne sont pas acceptés par notre connecteur.
- **Retour :** JSON structuré, jeu `series/docs`, `period`, `value`, métadonnées de provider/dataset/série ; ou bibliothèque Python officielle `dbnomics.fetch_series("FRED/UNRATE")`.
- **Points critiques :** fraîcheur ≠ source primaire, transformations ou conventions distinctes, série déjà présente ailleurs ; conserver `provider=DBNOMICS` **et** origine `FRED/UNRATE`. Vintages point-in-time non garantis par le simple endpoint.
- **Docs :** https://docs.db.nomics.world/web-api/ ; https://api.db.nomics.world/v22/apidocs

### 04 — Eurostat — P1 ✅
- **Récupérer :** HICP/CPI, PIB, chômage, industrie, confiance, commerce, démographie de l'UE.
- **Auth :** public, sans clé.
- **Endpoint :** `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_midx?geo=FR&lang=en&sinceTimePeriod=2020-01` ; SDMX alternative décrite dans la doc.
- **Retour :** **JSON-stat 2.0**, pas simple tableau `[{date,value}]`. Lire `id`, `size`, `dimension`, `value` et `status` pour reconstituer les indices multidimensionnels.
- **Points critiques :** choisir explicitement COICOP, unité, saisonnalité, zone ; Eurostat indique que la base présente la **dernière version**, sans archive systématique des vintages précédents ; notre collecte peut enregistrer les changements observés, pas reconstruire l'historique de publications.
- **Docs :** https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-getting-started/api ; https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-introduction

### 05 — World Bank Indicators / WDI — P1 ✅
- **Récupérer :** ~16 000 séries : PIB, dette, commerce, population, inflation, système financier ; principalement annuelles.
- **Auth :** public, sans clé.
- **Endpoints :** `https://api.worldbank.org/v2/country/FRA/indicator/NY.GDP.MKTP.CD?format=json&per_page=1000` ; discovery `https://api.worldbank.org/v2/indicator?format=json&per_page=1000` ; pays `.../country?format=json`.
- **Retour :** **tableau JSON de deux éléments** : `[meta_pagination, observations]` ; champs `date` (année), `value`, `country`, `indicator` ; `page`, `pages`, `per_page`, `total`.
- **Points critiques :** attention agrégats pays/régions, unité et indicateurs dont la méthodologie évolue, révisions potentielles ; parcourir toutes les pages.
- **Docs :** https://datahelpdesk.worldbank.org/knowledgebase/articles/889392 ; https://datahelpdesk.worldbank.org/knowledgebase/articles/898581

### 06 — OCDE / OECD — P1 ✅
- **Essai depuis cet environnement :** endpoint SDMX bloqué par une vérification Cloudflare HTTP 403 ; aucune intégration directe déclarée opérationnelle.
- **Récupérer :** leading indicators (CLI), PIB, activité, inflation, emploi, comparaisons internationales.
- **Auth :** public, sans clé mais requêtes limitées/protégées ; ralentir les appels.
- **Endpoint officiel d'exemple :** `https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI/.M.LI...AA...H?startPeriod=2023-02&dimensionAtObservation=AllDimensions&format=csvfilewithlabels` ; découverte `https://sdmx.oecd.org/public/rest/dataflow/all`.
- **Retour :** CSV SDMX (préférable pour une V1) ou JSON SDMX `format=jsondata` ; clés multidimensionnelles basées sur le dataflow.
- **Points critiques :** ne pas requêter `all` sur des dataflows massifs ; les dimensions de série peuvent changer ; conserver code dataset, metadata, fréquence. L'API publique OECD indique des restrictions de volume/rate limit et peut bloquer les usages agressifs.
- **Docs :** https://www.oecd.org/en/data/insights/data-explainers/2024/09/api.html ; https://sdmx.oecd.org/public/swagger/index.html

### 07 — Bank for International Settlements (BIS/BRI) — P2 ✅
- **Récupérer :** dette/credit, property prices, banques transfrontières, marchés de dérivés, indicateurs globaux.
- **Auth :** service public SDMX REST ; vérifier conditions selon jeu.
- **Point d'entrée :** portail `https://data.bis.org/` ; documentation version 2 `https://stats.bis.org/api-doc/v2/` ; découverte du `dataflow` puis endpoint `data/{flowRef}/{key}` selon le Swagger.
- **Retour :** SDMX JSON/CSV/XML, clés de séries composées ; métadonnées essentielles pour unités/dimensions.
- **Points critiques :** ne pas construire un endpoint complet avant d'avoir choisi un flow identifié via discovery ; codes/versions des flows, droits de réutilisation et unité doivent être conservés.
- **Docs :** https://stats.bis.org/api-doc/v2/ ; https://data.bis.org/help/tools

### 08 — INSEE (Melodi et BDM SDMX) — P2 ✅
- **Récupérer :** inflation française, emploi, PIB, entreprises, prix, indicateurs conjoncturels.
- **Auth :** selon API et usage ; **Melodi** est la nouvelle voie pour le catalogue, BDM SDMX historique pour les idbanks.
- **Entrées :** `https://api.insee.fr/melodi` ; portail Swagger depuis https://www.insee.fr/fr/information/8184146 ; service BDM https://www.insee.fr/fr/information/2862759.
- **Retour :** jeux de données avec dimensions et code series ; le format/les filtres dépendent de l'API choisie. **Endpoint de données Melodi non figé dans ce guide : Codex doit le sélectionner via Swagger**, puis en stocker un appel validé.
- **Points critiques :** l'API `donnees-locales` est progressivement remplacée par Melodi ; ne pas construire sur une route historique sans vérifier sa durée de vie. Éviter de mélanger BDM identifiants `idbank` avec la nomenclature Melodi.
- **Docs :** https://www.insee.fr/fr/information/1302169?question=comment-utiliser-l-api-melodi ; https://www.insee.fr/fr/information/2862759

### 09 — Banque de France Webstat — P2 ✅
- **Essai depuis cet environnement :** endpoints `series` et `observations` renvoyant HTTP 404 sans authentification ; le guide Webstat indique qu'une clé personnelle est requise.
- **Récupérer :** crédit, taux, flux financiers, statistiques monétaires et internationales françaises.
- **Auth :** consulter les exigences de compte/clé selon l'export ; une FAQ signale un compte personnel pour certaines extractions automatisées.
- **Endpoint actuel de migration :** `https://webstat.banque-france.fr/api/explore/v2.1/catalog/datasets/series/exports/json?...` ; pour les observations `https://webstat.banque-france.fr/api/explore/v2.1/catalog/datasets/observations/exports/json?...`.
- **Retour :** JSON de plateforme Huwise/Opendatasoft ; structure « séries » / « observations » distinctes ; champs SDMX, date de référence et mesure.
- **Points critiques :** **ne pas copier les anciens scripts SDMX Webstat** : le portail explique la migration vers API Explore v2.1. Les filtres exacts (`where`, colonnes, pagination) doivent être confirmés sur un code de série réel, avec un test live avant activation.
- **Docs :** https://webstat.banque-france.fr/pages/guide-migration-api/?flg=fr-fr ; https://www.data.gouv.fr/dataservices/webstat

### 10 — Deutsche Bundesbank — P2 ✅
- **Récupérer :** séries allemandes, monétaires, changes, taux, marchés.
- **Auth :** généralement pas de clé pour l'API SDMX publique.
- **Endpoint :** `https://api.statistiken.bundesbank.de/rest/data/BBEX3/D.USD.EUR.BB.AC.000?startPeriod=2020-01-01` ; documentation Swagger pour `dataflow`, `data`.
- **Retour :** SDMX CSV/XML ; sélectionner le format documenté par header `Accept`.
- **Points critiques :** convention devise et type de taux, documenter dimensions ; ne pas considérer automatiquement les cotations de change comme temps réel.
- **Docs :** https://statistiken.bundesbank.de/statistiken-en/help-991452?article=bundesbank-sdmx-web-service-api-991448 ; https://api.statistiken.bundesbank.de/doc/index.html

### 11 — Bank of England IADB — P2 ✅
- **Récupérer :** Bank Rate officiel, GBP, crédit, monétaire ; codes de séries tels `IUDBEDR` (Bank Rate).
- **Auth :** téléchargement public CSV.
- **Endpoint d'export :** `https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?...` (généré par le formulaire de téléchargement). Utiliser la page de base `https://www.bankofengland.co.uk/boeapps/database/` pour construire les paramètres réels, dont `SeriesCodes`, dates et `CSVF`.
- **Retour :** CSV multi-séries, en-têtes propres à IADB.
- **Points critiques :** interface historique de téléchargement plutôt qu'API REST versionnée ; tester le téléchargement de `IUDBEDR` et conserver le modèle de paramètres exact après validation. Aucun timestamp de révision PIT garanti.
- **Docs :** https://www.bankofengland.co.uk/boeapps/database/ ; https://www.bankofengland.co.uk/boeapps/database/Help.asp

### 12 — IMF / FMI — P2 ⚠️
- **Récupérer :** WEO, IFS, balance des paiements, dette et finances publiques, réserves, comparaisons macro.
- **Auth :** portail officiel présente SDMX 2.1 **et** SDMX 3.0 ; la documentation Swagger peut demander une connexion au portail bêta.
- **Accès :** https://data.imf.org/en/Resource-Pages/IMF-API ; portail de structures/portail API lié depuis la page. Un ancien domaine `dataservices.imf.org/REST/SDMX_JSON.svc` circule sur internet : **ne pas le présumer actif**.
- **Retour :** SDMX ; dataflows/dimensions dépendant des jeux.
- **Points critiques :** impossible d'attester ici un endpoint dataflow universel exploitable anonymement ; Codex doit faire découverte et test autorisé. Alternative de phase initiale : exposer quelques séries via DBnomics avec provenance explicite.
- **Docs :** https://data.imf.org/en/Resource-Pages/IMF-API

### 13 — BEA (Bureau of Economic Analysis) — P2 ✅
- **Récupérer :** NIPA (PIB, consommation), comptes nationaux et régionaux US.
- **Auth :** clé `BEA_API_KEY`, passée dans `UserID`.
- **Endpoint :** `https://apps.bea.gov/api/data/?UserID=<KEY>&method=GetData&datasetname=NIPA&TableName=T10105&Frequency=Q&Year=2024&ResultFormat=JSON` ; découverte `method=GetDataSetList`, puis `GetParameterList` / `GetParameterValues`.
- **Retour :** JSON `BEAAPI.Results.Data[]` ; `TimePeriod`, `DataValue`, `LineNumber`, `GeoFIPS` etc. ; les chiffres peuvent contenir des virgules/annotations, convertir soigneusement.
- **Points critiques :** séries définies par `dataset + table + line + fréquence + unités` et non par un simple ticker ; révisions NIPA fréquentes. Série historique publiée ≠ vintages officiels automatiquement exposés.
- **Docs :** https://apps.bea.gov/API/swagger/index.htm

### 14 — BLS (Bureau of Labor Statistics) — P2 ✅
- **Récupérer :** CPI, PPI, chômage, salaires, emploi, productivité.
- **Auth :** API V1 publique sans clé (quotas bas) ; V2 avec enregistrement `BLS_API_KEY` et quotas supérieurs.
- **Endpoints :** `https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0` ; V2 `POST https://api.bls.gov/publicAPI/v2/timeseries/data/` body `{"seriesid":["CUUR0000SA0"],"startyear":"2020","endyear":"2025","registrationkey":"<KEY>"}`.
- **Retour :** JSON `Results.series[].data[]`, `year`, `period` (`M01`...`M12`, éviter `M13` moyenne annuelle), `value`, `footnotes`, indicateurs de statut.
- **Points critiques :** quotas/an selon version, plage d'années par requête, série ajustée SA vs non-SA ; la date de période mensuelle n'est pas la date de diffusion.
- **Docs :** https://www.bls.gov/developers/ ; https://www.bls.gov/developers/api_signature_v2.htm

### 15 — US Census Bureau — P2 ✅
- **Récupérer :** ventes de détail, immobilier, commerce, enquêtes mensuelles/trimestrielles.
- **Auth :** accès public, clé éventuellement utile selon volumes.
- **Entrées :** `https://api.census.gov/data/timeseries/eits/mrts.html` (découverte des variables de retail), API base `https://api.census.gov/data/timeseries/eits/mrts` avec paramètres `get=...&time=...&...` **à construire via les exemples officiels du dataset**.
- **Retour :** JSON de tableaux (première ligne = noms de colonnes) ; dimensions temporelles propres au dataset.
- **Points critiques :** schémas non uniformes entre enquêtes, codes et filtres spécifiques ; sélection de séries avant implémentation.
- **Docs :** https://www.census.gov/data/developers/data-sets/economic-indicators.html ; https://www.census.gov/data/developers/guidance/api-user-guide.Example_API_Queries.html

---

## B. Dette, taux, flux, matières premières et sentiment

### 16 — US Treasury : daily par yield curves — P1 ✅
- **Récupérer :** courbe nominale américaine du Treasury (tenors 1M–30Y selon dates) ; données quotidiennes depuis 1990 pour plusieurs tenors.
- **Auth :** téléchargement public sans clé.
- **Accès :** https://home.treasury.gov/treasury-daily-interest-rate-xml-feed ; fichier XML selon `type=daily_treasury_yield_curve` et année/pagination décrites par Treasury. La page https://home.treasury.gov/developer-notice-xml-changes documente des changements de flux.
- **Retour :** XML Atom, champs de rendements par maturité ; colonnes changent avec l'histoire.
- **Points critiques :** **ne pas confondre** avec Fiscal Data `avg_interest_rates` (intérêts moyens payés sur dette, pas rendement à 10 ans). Pour la V1, FRED `DGS10` et `DGS2` suffit ; source Treasury si besoin de courbe complète.
- **Docs :** https://home.treasury.gov/treasury-daily-interest-rate-xml-feed ; https://home.treasury.gov/developer-notice-xml-changes

### 17 — US Treasury Fiscal Data — P1 ✅
- **Récupérer :** dette publique quotidienne, comptes et dépenses fédéraux, intérêts de dette, rapports de trésorerie.
- **Auth :** REST publique sans clé.
- **Endpoints :** `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny?fields=record_date,tot_pub_debt_out_amt&filter=record_date:gte:2020-01-01&page[size]=1000` ; `.../v2/accounting/od/avg_interest_rates`.
- **Retour :** JSON `data[]`, `meta` pagination, `links`; formats CSV/XML disponibles ; `fields`, `filter`, `sort`, `page[number]`, `page[size]`.
- **Points critiques :** stocker période exacte, unités, version du dataset ; retourner toutes les pages ; dette et taux moyens de la dette **ne sont pas** cotations obligataires.
- **Docs :** https://fiscaldata.treasury.gov/api-documentation/

### 18 — New York Fed Markets — P2 ✅
- **Récupérer :** SOFR, EFFR, OBFR, TGCR, BGCR, opérations repo, indicateurs de liquidité, statistiques des primary dealers.
- **Auth :** API publique documentée, conditions spécifiques de réutilisation pour taux de référence.
- **Entrée :** `https://markets.newyorkfed.org/static/docs/markets-api.html` ; les chemins `/api/rates/...` / `/beta/api/...` dépendent du dataset ; sélectionner depuis la doc actuelle et tester.
- **Retour :** JSON avec date de référence et date/heure de publication parfois distinctes.
- **Points critiques :** pour une simple série SOFR, FRED peut suffire ; pour données repo détaillées, connecter NY Fed directement. Conserver disclaimers et politique de publication/retard.
- **Docs :** https://markets.newyorkfed.org/static/docs/markets-api.html

### 19 — EIA Energy Information Administration — P2 ✅
- **Récupérer :** pétrole WTI/Brent, gaz naturel, stocks, raffinage, électricité et données énergétiques US.
- **Auth :** clé `EIA_API_KEY` gratuite, passée en paramètre.
- **Endpoints :** découvrir via `https://api.eia.gov/v2/` et branches du catalogue ; exemple officiel `https://api.eia.gov/v2/electricity/retail-sales/data/?api_key=<KEY>&frequency=monthly&data[0]=price&start=2020-01` ; ajouter des `facets[...]`, `sort[0][column]`, `offset`, `length` selon le dataset.
- **Retour :** JSON `response.data[]`, dimensions de facettes, unité, période.
- **Points critiques :** API V1 abandonnée ; ne pas recycler `/series/?series_id=...` comme interface principale. Les séries oil/energy exactes dépendent de la branche : vérifier le catalogue avant d'ajouter un code.
- **Docs :** https://www.eia.gov/opendata/documentation.php ; https://www.eia.gov/opendata/

### 20 — CFTC Commitments of Traders — P2 ✅
- **Récupérer :** positionnements des intervenants futures : long/short, open interest, catégories traders, instrument et marchés ; hebdomadaire.
- **Auth :** Socrata/SODA lecture publique ; `X-App-Token` facultatif/recommandé en gros volumes.
- **Endpoints :** `https://publicreporting.cftc.gov/resource/udgc-27he.json?$limit=100` (TFF_All) ; `https://publicreporting.cftc.gov/resource/srt6-5q2f.json?$limit=100` (Legacy_All). Filtrer via `$where=...`, `$select=...`, `$order=...`, `$offset=...`.
- **Retour :** tableau JSON avec colonnes nommées en minuscules, `report_date_as_yyyy_mm_dd`, codes contrats, positions catégorielles.
- **Points critiques :** **date de positionnement mardi ≠ publication du rapport vendredi** : conserver les deux si attestées et ne jamais dévoiler la donnée au backtest le mardi par défaut. Les noms exacts de colonnes sont disponibles dans `about_data`.
- **Docs :** https://publicreporting.cftc.gov/Commitments-of-Traders/TFF_All/udgc-27he/about_data ; https://publicreporting.cftc.gov/stories/s/Public-Reporting-FAQ/inwp-fmhz/

### 21 — World Bank Commodity Markets / Pink Sheet — P2 ✅
- **Récupérer :** prix mensuels de l'or, pétrole, gaz, métaux, produits agricoles, fertilisants, indices commodités.
- **Auth :** XLSX/CSV disponibles sur le site Banque mondiale, sans clé.
- **Entrée :** https://www.worldbank.org/en/research/commodity-markets ; trouver la dernière pièce jointe **`CMO-Historical-Data-Monthly.xlsx`** sur la page officielle (URL de fichier susceptible de changer).
- **Retour :** feuilles Excel avec noms de commodités, unités et dates (souvent mois), tableaux historiques.
- **Points critiques :** prix mensuel de benchmark ≠ série spot journalière ; ne pas inventer une fréquence daily ; télécharger en version horodatée pour retracer les éventuelles révisions.
- **Docs :** https://www.worldbank.org/en/research/commodity-markets ; https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/world-bank-commodities-price-data-the-pink-sheet

### 22 — Cboe VIX et indices de volatilité — P2 ✅
- **Récupérer :** VIX historiques et, selon les fichiers, autres indices de volatilité (VVIX, VXN, etc.).
- **Auth :** séries et liens CSV accessibles publiquement ; la réutilisation commerciale des marques/indices peut être réglementée.
- **Entrée :** https://www.cboe.com/tradable_products/vix/vix_historical_data ; alternative simple via FRED `VIXCLS`.
- **Retour :** CSV avec Date, Open/High/Low/Close pour certaines séries, dates de négociation seulement.
- **Points critiques :** le VIX est un **indice de volatilité implicite**, pas un cours achetable ; `VIXCLS` n'est pas une série de performance de futures VIX.
- **Docs :** https://www.cboe.com/tradable_products/vix/vix_historical_data ; https://fred.stlouisfed.org/series/VIXCLS

### 23 — AAII Sentiment Survey — P3 ⚠️
- **Récupérer :** proportions hebdomadaires bullish / neutral / bearish depuis 1987 selon disponibilité.
- **Auth :** consultation libre de certaines pages ; AAII indique que le jeu historique complet est réservé aux membres.
- **Entrée :** https://www.aaii.com/sentimentsurvey/sent_results
- **Retour :** tableau ou téléchargement après authentification ; **pas d'API officielle gratuite stable validée**.
- **Points critiques :** ne pas coder scraping de page membres ; si un fichier est légalement obtenu, import manuel périodique à privilégier et conserver la date du sondage et sa publication.
- **Docs :** https://www.aaii.com/sentimentsurvey

### 24 — Atlanta Fed GDPNow — P3 ⚠️
- **Récupérer :** estimations GDPNow révisées au fil des publications conjoncturelles pour le trimestre courant.
- **Auth :** feuilles de calcul et téléchargement via site public ; API stable pour vintage non confirmée.
- **Entrée :** https://www.atlantafed.org/research-and-data/data/gdpnow
- **Retour :** tableaux/feuilles de calcul disponibles, avec dates d'estimations selon produit.
- **Points critiques :** GDPNow n'est pas le PIB final et change fréquemment **pendant le même trimestre** : conserver chaque vintage si une source le permet, sinon ne pas donner de garantie `as_of`.
- **Docs :** https://www.atlantafed.org/research-and-data/data/gdpnow

### 25 — Cleveland Fed Inflation Expectations — P3 ✅
- **Récupérer :** anticipations d'inflation modèle Cleveland Fed (divers horizons).
- **Auth :** fichier Excel officiel en téléchargement public.
- **Entrée :** https://www.clevelandfed.org/indicators-and-data/inflation-expectations (suivre le lien `Excel`).
- **Retour :** classeur XLSX/Excel dont les colonnes correspondent aux horizons et périodes.
- **Points critiques :** modélisation mensuelle et réestimations éventuelles ; ne pas confondre les dates de période avec les dates exactes d'annonce.
- **Docs :** https://www.clevelandfed.org/indicators-and-data/inflation-expectations

### 26 — Damodaran / NYU Stern — P2 ✅
- **Récupérer :** primes de risque actions US/pays, rendements historiques actions/obligations, beta par secteur, multiples de valorisation.
- **Auth :** téléchargements XLS/XLSX publics.
- **Entrée :** https://pages.stern.nyu.edu/adamodar/New_Home_Page/datacurrent.html ; archives `https://pages.stern.nyu.edu/adamodar/pc/archives/data.html` ; historique prime implicite `https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histimpl.html`.
- **Retour :** XLS(X) multi-feuilles ; structure change selon tables et millésimes.
- **Points critiques :** fréquence mensuelle/annuelle, pas un marché quotidien ; versionner le fichier téléchargé + date affichée de mise à jour ; ne pas supposer ses feuilles « point in time » pour tous les champs.
- **Docs :** https://pages.stern.nyu.edu/adamodar/New_Home_Page/datacurrent.html

---

## C. Prix et historiques de marchés

### 27 — Yahoo Finance / yfinance — P2 ⚠️ (non officiel)
- **Récupérer :** historiques OHLCV actions, ETF, indices, devises, dividendes, splits, métadonnées.
- **Auth :** package `yfinance`, sans clé API officielle, accès Yahoo non garanti.
- **Appel Python :** `import yfinance as yf; df = yf.Ticker("LQQ.PA").history(start="2010-01-01", auto_adjust=False, actions=True)` ; pour plusieurs instruments, `yf.download([...], start=..., auto_adjust=False)`.
- **Retour :** pandas DataFrame `Open, High, Low, Close, Adj Close, Volume` (colonnes exactes selon version et options), éventuelles `Dividends`, `Stock Splits`.
- **Points critiques :** **source non officielle destinée à un usage recherche/éducatif selon l'auteur** ; Yahoo peut changer/blocker l'accès ; interprétation `Adj Close` et conventions `auto_adjust` à tester ; un ETF à levier a une performance effective dépendant de la réplication quotidienne ; vérifier devise, place et historique de changement de symbole.
- **Docs :** https://github.com/ranaroussi/yfinance ; https://ranaroussi.github.io/yfinance/

### 28 — Stooq — P2 ⚠️ (CSV/bibliothèque non garantie)
- **Récupérer :** indices, actions, ETF selon places couvertes, cours journaliers historiques.
- **Auth :** accès pages/CSV non garanti ; éventuellement contrôles de trafic/accès au téléchargement.
- **Appel Python :** `from pandas_datareader import data as pdr; df = pdr.DataReader("^SPX", "stooq", start="2010-01-01", end="2026-01-01")` (symbole/connexion à confirmer) ; portail https://stooq.com/.
- **Retour :** DataFrame quotidien OHLCV, parfois trié **du plus récent au plus ancien** ; trier explicitement par date.
- **Points critiques :** pas de contrat API officiel stable attesté dans cette recherche, redirections/cookies possibles ; autorisation de collecte massive et droits de redistribution à vérifier.
- **Docs :** https://stooq.com/ ; https://pandas-datareader.readthedocs.io/en/latest/remote_data.html

### 29 — Alpha Vantage — P3 ✅
- **Récupérer :** séries marché quotidiennes, fondamentaux, FX, indicateurs de marché/macro selon endpoint.
- **Auth :** clé `ALPHAVANTAGE_API_KEY`; requête `https://www.alphavantage.co/query?function=TIME_SERIES_DAILY&symbol=IBM&apikey=<KEY>`.
- **Retour :** JSON `Time Series (Daily)` ou CSV via `datatype=csv` ; API renvoie parfois erreurs/quota **dans le JSON avec HTTP 200**.
- **Limites connues :** environ **25 appels/jour pour les clés gratuites** ; `outputsize=full` (historique complet) est indiqué **premium** pour `TIME_SERIES_DAILY` ; `TIME_SERIES_DAILY_ADJUSTED` **premium**. Ne pas annoncer 25+ ans de daily EOD gratuit sans vérifier.
- **Docs :** https://www.alphavantage.co/documentation/ ; https://www.alphavantage.co/support/

### 30 — Twelve Data — P3 ✅
- **Récupérer :** actions, ETF, fonds, Forex, indices et séries techniques.
- **Auth :** clé `TWELVEDATA_API_KEY` (`apikey`).
- **Endpoint :** `https://api.twelvedata.com/time_series?symbol=SPY&interval=1day&start_date=2020-01-01&end_date=2020-12-31&apikey=<KEY>` ; discovery `.../stocks?apikey=<KEY>`.
- **Retour :** JSON `meta` + `values[]` (`datetime`, `open`, `high`, `low`, `close`, `volume`), parfois réponses d'erreur JSON.
- **Limites connues :** Basic annonce **800 crédits/jour**, avec coût par endpoint et par symbole ; accès à un ticker précis, profondeur historique et licence varient selon marché/plan. Tester sur une série longue avant intégration.
- **Docs :** https://twelvedata.com/docs ; https://twelvedata.com/pricing

### 31 — Financial Modeling Prep (FMP) — P3 ✅
- **Récupérer :** cours EOD, bilans, comptes de résultats, ratios, ETF et références.
- **Auth :** clé `FMP_API_KEY`.
- **Endpoint nouveau format :** `https://financialmodelingprep.com/stable/historical-price-eod/full?symbol=AAPL&from=2020-01-01&to=2020-12-31&apikey=<KEY>` ; navigation depuis le portail `/developer/docs`.
- **Retour :** tableaux JSON avec `symbol`, `date`, `open/high/low/close`, `volume` selon endpoint.
- **Points critiques :** **nouvelles intégrations = `stable/*` ; anciennes routes `api/v3/*` devenues legacy et non disponibles avec les offres gratuites récentes**. Plans et droits varient ; ne pas affirmer un historique de 30 ans sur le gratuit.
- **Docs :** https://site.financialmodelingprep.com/developer/docs ; https://site.financialmodelingprep.com/faqs

### 32 — EODHD — P3 ✅
- **Récupérer :** actions, ETF, fonds, indices, Forex, historiques OHLCV, `adjusted_close`, splits/dividendes.
- **Auth :** clé `EODHD_API_KEY`.
- **Endpoint :** `https://eodhd.com/api/eod/AAPL.US?from=2025-01-01&to=2025-12-31&api_token=<KEY>&fmt=json` ; `api_token=demo` uniquement pour instruments de démonstration.
- **Retour :** JSON/CSV lignes journalières (`date`, `open`, `high`, `low`, `close`, `adjusted_close`, `volume`).
- **Limites connues :** gratuit : **20 appels/jour et 1 an d'historique EOD** ; payé pour historique long. Enquête utile comme fournisseur secondaire, pas source principale pour 30 ans gratuits.
- **Docs :** https://eodhd.com/financial-apis/api-for-historical-data-and-volumes ; https://eodhd.com/help/plans

### 33 — Finnhub — P3 ⚠️
- **Récupérer :** quotes, fondamentaux, estimations, résultats, calendriers, ETF, indicateurs économiques ; bougies selon entitlement.
- **Auth :** clé `FINNHUB_API_KEY` via paramètre `token` / client.
- **Appel :** `https://finnhub.io/api/v1/quote?symbol=AAPL&token=<KEY>` ; documentation/API explorer pour historiques, fonctions et éventuelles restrictions.
- **Retour :** JSON (`c`, `h`, `l`, `o`, `pc`, `t` pour quote).
- **Points critiques :** n'utiliser un endpoint historique qu'après validation dans le plan concret, car l'accès historique/endpoint peut changer ; pas de promesse de données complètes gratuites.
- **Docs :** https://finnhub.io/docs/api

### 34 — Tiingo — P3 ✅
- **Récupérer :** EOD actions/ETF US, prix ajustés (split/dividendes), corporate actions et certains autres marchés.
- **Auth :** clé `TIINGO_API_KEY` dans header `Authorization: Token <KEY>` ou paramètre selon doc.
- **Endpoint :** `https://api.tiingo.com/tiingo/daily/AAPL/prices?startDate=2020-01-01&endDate=2020-12-31` ; métadonnées `https://api.tiingo.com/tiingo/daily/AAPL`.
- **Retour :** liste JSON `date, open/high/low/close, adjOpen/.../adjClose, volume, divCash, splitFactor` selon données.
- **Points critiques :** vérifier conditions du plan gratuit et droits pour backtests/usage commercial ; prix ajustés ne sont pas automatiquement la série total return officielle d'un indice.
- **Docs :** https://www.tiingo.com/documentation/end-of-day ; https://www.tiingo.com/pricing

### 35 — Marketstack — P3 ⚠️
- **Récupérer :** EOD historique actions internationales ; intraday et fonctionnalités étendues selon plan.
- **Auth :** `MARKETSTACK_API_KEY` query `access_key`.
- **Endpoint :** famille `https://api.marketstack.com/v2/eod?access_key=<KEY>&symbols=AAPL&date_from=2025-01-01&date_to=2025-12-31` **à confirmer contre la documentation du plan** (site signale plusieurs versions/produits).
- **Retour :** JSON `data[]`, `pagination`.
- **Limites connues :** **12 mois d'historique gratuit** ; site public affiche **100 appels/mois** sur la page tarifs, tandis qu'une FAQ affiche parfois **1 000** : valeur contradictoire, Codex doit vérifier dans le compte avant de fixer un quota.
- **Docs :** https://marketstack.com/documentation ; https://marketstack.com/pricing ; https://marketstack.com/faq

### 36 — Nasdaq Data Link (ancien Quandl) — P3 ✅
- **Récupérer :** nombreux datasets macro, marchés, indicateurs alternatifs ; disponibilité gratuite **au niveau de chaque dataset**.
- **Auth :** `NASDAQ_DATA_LINK_API_KEY` selon dataset.
- **Endpoints :** `https://data.nasdaq.com/api/v3/datasets/<DATABASE_CODE>/<DATASET_CODE>.json?api_key=<KEY>` pour séries ; `https://data.nasdaq.com/api/v3/datatables/<TABLE_CODE>.json?api_key=<KEY>` pour tables, critères de filtre spécifiques.
- **Retour :** JSON `dataset` ou `datatable`, ou CSV, pagination notamment sur `datatables`.
- **Points critiques :** anciennes pages Quandl peuvent être obsolètes ; historique de prix d'ETF/actions institutionnels souvent payant ; ne jamais supposer qu'un code de base est gratuit.
- **Docs :** https://data.nasdaq.com/ ; https://data.nasdaq.com/databases/SEP/documentation

### 37 — Investing.com — P3 ⛔
- **Récupérer :** site affiche cours, indices, obligations, calendrier économique ; **aucune API publique générale stable et librement exploitable n'a été vérifiée**.
- **Accès :** https://www.investing.com/ ; des bibliothèques tierces/scrapers existent mais peuvent casser ou contrevenir aux conditions d'utilisation.
- **Recommandation :** **ne pas créer de connecteur automatique sans permission explicite / licence adaptée**. Pour taux macro utiliser FRED/BCE, pour marchés un fournisseur disposant d'une API clairement documentée.

---

## D. Entreprises, instruments et actifs numériques

### 38 — SEC EDGAR (US) — P1 ✅
- **Récupérer :** company facts XBRL, historiques de dépôts, états financiers et dates de publication.
- **Auth :** pas de clé ; **`User-Agent` descriptif avec contact** et respect du fair access (max affiché **10 requêtes/s**, préférer nettement moins).
- **Endpoints :** `https://data.sec.gov/submissions/CIK0000320193.json` ; `https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json` ; `https://data.sec.gov/api/xbrl/companyconcept/CIK0000320193/us-gaap/Assets.json` ; association ticker/CIK `https://www.sec.gov/files/company_tickers.json`.
- **Retour :** companyfacts `facts.us-gaap.<Concept>.units.USD[]` : `start`, `end`, `val`, `accn`, `fy`, `fp`, `form`, `filed` ; gérer **les durées vs instantanés**, et le fait qu'un même concept possède des mesures à différentes dates et éditions.
- **Points critiques :** pour PIT prendre `filed` **et la disponibilité précise quand elle est connue** ; le dépôt peut être corrigé/amendé ; unités USD / shares, taxonomies et segments ; ne jamais filtrer naïvement sur un seul `end` en écrasant les filings.
- **Docs :** https://www.sec.gov/search-filings/edgar-application-programming-interfaces ; https://www.sec.gov/about/developer-resources

### 39 — Companies House (UK) — P3 ✅
- **Récupérer :** registre des sociétés UK, filings et liens vers comptes déposés.
- **Auth :** clé `COMPANIES_HOUSE_API_KEY`, souvent **HTTP Basic** avec clé pour les GET publics (password vide) ; OAuth2 pour certains services.
- **Endpoints :** `https://api.company-information.service.gov.uk/company/00000006` ; `.../company/00000006/filing-history` ; documents via Document API séparée.
- **Retour :** JSON des sociétés et dépôts, images/comptes à récupérer et parser selon leur format.
- **Points critiques :** ce n'est pas un fournisseur direct de séries chronologiques propres ; IFRS/iXBRL/PDF peuvent nécessiter extraction spécifique. Quotas et licence à vérifier.
- **Docs :** https://developer.company-information.service.gov.uk/get-started ; https://developer.company-information.service.gov.uk/authentication/

### 40 — OpenFIGI — P2 ✅
- **Récupérer :** correspondances ISIN, FIGI, ticker, exchange, type d'instrument ; **pas de prix**.
- **Auth :** endpoint public avec quota réduit ; clé gratuite `OPENFIGI_API_KEY` dans header `X-OPENFIGI-APIKEY` pour débit supérieur.
- **Endpoint :** `POST https://api.openfigi.com/v3/mapping` body JSON `[ {"idType":"ID_ISIN", "idValue":"US0378331005"} ]` ; `GET https://api.openfigi.com/v3/mapping/values/idType` pour les possibilités.
- **Retour :** tableau `[{"data":[{"figi":..., "ticker":..., "exchCode":...}]}]` ou erreur par demande.
- **Points critiques :** une correspondance peut être ambiguë (places, part classes, tickers réutilisés) ; préserver source ID, exchange et date du mapping ; ne jamais assimiler FIGI = identifiant du prix sur Yahoo sans contrôle.
- **Docs :** https://www.openfigi.com/api/documentation

### 41 — CoinGecko — P3 ⚠️
- **Récupérer :** cotations et capitalisations crypto agrégées multi-exchanges, volumes et historiques.
- **Auth :** **Demo API key** / plan selon version, key header ou query ; certains endpoints nécessitent Pro.
- **Entrée :** https://docs.coingecko.com/reference/introduction ; `.../coins/{id}/market_chart` (ex. `bitcoin`, `vs_currency=usd`, `days=30`) sur hostname d'API correspondant au plan.
- **Retour :** timestamps Unix millisecondes, `prices`, `market_caps`, `total_volumes`.
- **Points critiques :** profondeur d'historique et granularité des données selon plan ; barres horaires/daily variables ; univers crypto ne doit pas être mélangé silencieusement aux OHLCV d'exchange.
- **Docs :** https://docs.coingecko.com/

### 42 — Binance Spot public market data — P3 ✅
- **Récupérer :** bougies, trades, carnets et pairs disponibles sur **Binance** uniquement.
- **Auth :** `NONE` pour public market-data ; endpoint public dédié `https://data-api.binance.vision`.
- **Endpoint :** `https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1d&startTime=<UNIX_MS>&endTime=<UNIX_MS>&limit=1000` ; `.../api/v3/exchangeInfo` pour pairs/décimales.
- **Retour :** tableau de tableaux JSON : timestamp ouverture, O/H/L/C, volume, timestamp fermeture, nombre de trades, etc. ; paginer par timestamps.
- **Points critiques :** 24/7, fuseau des bougies, delistings, stablecoins et prix échange-spécifique ; ne pas confondre `BTCUSDT` et USD bancaire.
- **Docs :** https://developers.binance.com/en/docs/products/spot/rest-api

### 43 — FINRA / TRACE — P3 ⚠️
- **Récupérer :** événements et statistiques d'obligations corporate US et données publiques TRACE selon habilitation.
- **Auth :** API Platform **OAuth2** avec `client_id`/`client_secret`, inscription développeur.
- **Entrée :** https://developer.finra.org/docs ; catalogue de datasets `traceCorporateBondDetail` / `traceCorporateBondDetailMock` selon droits.
- **Retour :** données paginées selon le modèle FINRA et le produit ; pas un endpoint public anonyme unique.
- **Points critiques :** certains datasets/restes d'historique, tailles de blocs, niveaux de détail ou redistribution sont soumis à restrictions ; ne pas encoder un appel avant création du compte, entitlement et doc du dataset.
- **Docs :** https://developer.finra.org/docs

### 44 — LBMA (or, argent, platine, palladium) — P3 ⛔
- **Récupérer :** benchmark LBMA Precious Metal Prices publiés par administrateurs ; **usage et redistribution soumis à licence** pour certaines utilisations, notamment valorisation/pricing.
- **Accès :** https://www.lbma.org.uk/prices-and-data/lbma-precious-metal-prices
- **Recommandation :** **ne pas brancher ni stocker/redistribuer massivement les historiques officiels sans validation des droits**. Pour tests exploratoires sur l'or : source ETF/indice autorisée ou Pink Sheet mensuelle, avec sa vraie nature documentée.

---

## E. Projets de bibliothèque utiles (ce ne sont PAS des fournisseurs d'origine)

- **OpenBB** : SDK/agrégateur Python, réutilisable comme référence d'architecture ; sa **V5 a supprimé certains providers** (Yahoo, FMP, Alpha Vantage, Tiingo, etc.), ne pas baser un connecteur sur une ancienne liste. Docs : https://github.com/OpenBB-finance/OpenBB ; https://github.com/OpenBB-finance/openbb-docs
- **pandas-datareader** : clients de FRED, Stooq et autres ; utile pour prototyper, tester les symboles et envelopper un fournisseur. https://github.com/pydata/pandas-datareader
- **AKShare** : grande bibliothèque de sources financières surtout Chine/Asie, non officielle pour de nombreux sites ; dépendances possibles au scraping. https://github.com/akfamily/akshare
- **FinanceToolkit** : bibliothèque d'analyse et récupération (plus calculs) ; ne pas faire de ses résultats une source primaire sans provenance. https://github.com/JerBouma/FinanceToolkit
- **FinanceDatabase** : répertoire d'instruments/tickers, **pas** une source de prix ni d'historique. https://github.com/JerBouma/FinanceDatabase
- **SimFin** : source potentielle de fondamentaux US/monde, mais **conditions de gratuité, conservation hors abonnement et licence à examiner** ; non prioritaire tant que SEC couvre le besoin. https://www.simfin.com/en/prices/

---

## Priorités concrètes pour Codex

1. **Commencer avec FRED + BCE**, comme prévu par `CODEX_TASKS.md`, car API officielle, vérifiable et contrats différents (JSON vs SDMX CSV).
2. **Puis DBnomics + Eurostat + World Bank + Frankfurter + Treasury Fiscal Data** : excellent ratio couverture / effort.
3. **SEC** et **OpenFIGI** demandent une normalisation distincte (faits comptables, référentiel instrument) : ne pas les forcer dans une observation unique sans préserver le sens des champs.
4. Pour les historiques **ETF/indices quotidiens 20–30 ans** : tester Yahoo/Stooq à usage de recherche uniquement et vérifier les conditions d'emploi ; **aucun fournisseur d'indices MSCI / S&P / Nasdaq TR libre de droits et complet n'a été confirmé ici**. Les offres freemium testées ne résolvent pas automatiquement ce besoin.
5. Implémenter un connecteur **uniquement après** : `(a)` échantillon live autorisé ; `(b)` schéma de réponse confirmé ; `(c)` fréquence, devise, statut d'ajustement et métadonnées documentées ; `(d)` limites et licence notées ; `(e)` test offline + synchro idempotente.

## Notes juridiques et temporelles transversales

- **Gratuit à lire ≠ gratuit à conserver/redistribuer.** Usage personnel, recherche, entreprise et SaaS peuvent avoir des droits différents ; respecter les CGU/ToS de chaque série, pas seulement du portail.
- Les données macro sont souvent publiées avec décalage et révisions. Un *point-in-time* strict nécessite une date de disponibilité vérifiable (ALFRED, dépôt `filed`, ou archives officielles) ; `fetched_at` ne transforme pas rétroactivement des historiques en données disponibles à l'époque.
- Séries cotées : ne pas créer une valeur pour les week-ends ; séries mensuelles : ne pas les recopier quotidiennement ; différences entre **prix**, **prix ajusté**, **total return** et **net return** à conserver explicitement.
- Quotas et fonctionnalités annoncés au **20 novembre 2026** : revérifier au moment du développement, notamment Alpha Vantage, EODHD, Twelve Data et Marketstack.
