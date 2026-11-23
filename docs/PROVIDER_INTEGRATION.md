# Guide d'intégration des providers — consignes exécutables pour Codex

**À lire après** `AGENTS.md`, `docs/SPEC.md` et `docs/PROVIDERS.md`. Ce document décrit **comment brancher** les sources sans transformer la bibliothèque en framework.

## 1. Ce qui doit rester simple

- **Un seul module par fournisseur** réellement intégré : `src/financial_data/providers/fred.py`, `ecb.py`, etc. **Ne pas créer 44 modules vides.**
- **Une seule logique de persistance** dans `database.py`; les providers ne connaissent pas DuckDB.
- **Une seule orchestration de sync** dans `sync.py` ; une petite table explicite `{"fred": fred.fetch, "ecb": ecb.fetch}` suffit ; ni plugins, ni auto-discovery, ni classes abstraites imposées.
- **Un contrat simple** pour les données de série : `series_id`, `observation_date`, `value`, `published_at`/`vintage_date` si connus, `provider` + `provider_code`, `fetched_at` produit par la sync, metadata source ; `prices` pour OHLCV avec un `adjustment` explicite.
- **Authentification** via variables d'environnement (`FRED_API_KEY`, `EIA_API_KEY`, etc.), pas de secrets dans les logs, exceptions ou fixtures.
- Les éléments non structurés ou riches (companyfacts SEC, COT à nombreuses colonnes, mapping OpenFIGI) demandent **une projection métier explicite**. Ne pas écraser des états financiers en un `value` sans dimensions suffisantes ; conserver les faits bruts en fichier si nécessaire et ne créer de table dédiée qu'après usage démontré.

## 2. Contrat de sortie proposé (conceptuel, pas imposé comme code)

Un `fetch` retourne un **jeu de résultats normalisés + métadonnées**, sans effet secondaire en base. Par exemple :

```python
# Contrat cible conceptuel, à adapter au modèle déjà créé en phase 1
{
    "series": {
        "series_id": "FRED_UNRATE",
        "provider": "fred",
        "provider_code": "UNRATE",
        "frequency": "M",
        "unit": "percent",
        "currency": None,
        "value_kind": "level",
        "metadata": {"seasonal_adjustment": "SA"},
    },
    "observations": [
        {"observation_date": "2025-01-01", "value": 4.0,
         "vintage_date": None, "published_at": None}
    ],
}
```

**Exemple fictif de format**, et non la valeur officielle de l'indicateur. `observation_date` signifie *période* ; `published_at` n'est jamais rempli à partir de `fetched_at`.

**Pas de mauvaise équivalence :**

- FRED `DGS10` = rendement par an d'une obligation de maturité constante, unité `%`.
- Yahoo `^GSPC` = niveau d'indice **prix** ; pas un total return investissable.
- ETF `LQQ.PA` = instrument en EUR à levier, historique propre et split éventuel ; pas une série Nasdaq × 2 « parfaite ».
- FRED `VIXCLS` = niveau d'un indice de volatilité, pas P&L de futures VIX.
- CFTC `report_date` = date des positions, pas la date où elles ont été publiées.
- SEC `filed` = dépôt public, pas le début de la période comptable.

## 3. Transport HTTP minimal

Utiliser `requests` ou `httpx`, mais **un seul** des deux pour les connecteurs REST. Préférer les paramètres URL séparés de la chaîne, timeout, parsing strict et gestion des erreurs. Extrait de référence (illustration, pas module déjà intégré) :

```python
import os
import requests


def fred_observations(series_id: str, start: str) -> dict:
    key = os.environ["FRED_API_KEY"]
    response = requests.get(
        "https://api.stlouisfed.org/fred/series/observations",
        params={
            "series_id": series_id,
            "observation_start": start,
            "file_type": "json",
            "api_key": key,
        },
        timeout=30,
        headers={"User-Agent": "financial-data-engine/0.x"},
    )
    response.raise_for_status()
    body = response.json()
    if "observations" not in body:
        raise ValueError("FRED: réponse inattendue, vérifier les quotas et la clé")
    return body
```

Pour les intégrations suivantes, factoriser les **petites fonctions identiques seulement après un doublon réel**. Ne pas développer un système général de jobs, un client HTTP réutilisable de 500 lignes ou un registre de 44 interfaces.

**Comportement réseau :**

1. Toujours `timeout` ; distinguer 400/401/403/404 (paramètre/clé/droits) des 429 et 5xx (temporaires).
2. Backoff simple et borné pour 429/503 uniquement ; honorer `Retry-After` si fourni.
3. Respecter `offset`, `next_page`, ou pagination native **jusqu'à complétude** ; vérifier le nombre déclaré de lignes et la dernière date.
4. Vérifier les réponses d'erreur **dans le JSON même si le HTTP est 200** (Alpha Vantage, autres freemium).
5. Ne pas loguer les URLs complètes avec leurs clés ; masquer les secrets dans tracebacks et messages.
6. Stocker le code source de série et les éventuels liens officiels de métadonnées.

## 4. Métadonnées minimales indispensables par série

| Champ | Pourquoi |
|---|---|
| `provider` + `provider_code` | Traçabilité ; pas de fournisseur implicite |
| `name`, `frequency`, `unit` | Ne pas comparer des unités/fréquences incohérentes |
| `currency`, `timezone`, `calendar` | Marchés internationaux et séances |
| `value_kind` | `level`, `price`, `yield_percent`, `index_total_return`, `flow`, etc. |
| `adjustment` | `raw`, `split`, `split_dividend`, `index_TR`, `index_NR`, `unknown` |
| `source_url`, `documentation_url` | Audit et résolution des problèmes |
| `publication_granularity` | `unknown`, `date`, `timestamp` ; pour les révisions |
| `license_status` | `allowed`, `restricted`, `unknown` après revue juridique |
| `fetched_at` | Date de notre propre récupération |
| `last_successful_sync` | Diagnostic des données périmées |

**Principe d'immuabilité :** une série ne change jamais de devise, de méthode d'ajustement, d'unité ou de fournisseur sous le même ID. Par exemple, `SP500_PRICE_FRED` et `SP500_TR_PROVIDER_X` ne sont pas synonymes.

## 5. Révisions, corrections et données quotidiennement absentes

- **FRED / ALFRED :** préserver dates de vintage offertes par l'API, ne pas faire passer une date de vintage pour une heure de diffusion précise.
- **Eurostat / BCE / autres :** si l'historique vintage n'est pas distribué, enregistrer les nouvelles valeurs constatées **depuis le début de notre ingestion**. Les révisions antérieures ne sont pas reconstituables par magie.
- **Prix OHLCV :** ne stocker une ligne que pour une séance fournie ; jour sans séance ≠ `0` ≠ donnée manquante. Si un fournisseur corrige une valeur, signaler et historiser le changement d'une manière testable.
- **Format source ≠ fréquence :** une statistique de janvier reçue le 12 février reste une observation *mensuelle* pour janvier.
- **Pas de `ffill`, interpolation, FX conversion, annualisation ou adjusted close synthétique par défaut** : seules des fonctions explicites peuvent effectuer ces transformations.
- **Backtest strict PIT :** si la date de publication réelle est inconnue, l'API doit l'indiquer ; ne pas fabriquer `as_of` en décalant arbitrairement de 1 mois.

## 6. Normalisation de dates et unités

| Provenance | Date native | Normaliser | Piège |
|---|---|---|---|
| FRED | `date: YYYY-MM-DD` | période observée | `. = NULL`, vintages distinctes |
| ECB SDMX | `TIME_PERIOD` | date/période selon fréquence | clé SDMX multidimensionnelle |
| Eurostat JSON-stat | catégories `time` | date/période | dimensions compressées et status |
| World Bank | année `2024` | année (ou premier jour conventionnel + fréquence) | ne pas faire croire à daily |
| OCDE | `2024-Q1`, `2024-M01`... | période native explicite | unités/dataflow |
| Yahoo/Stooq | trading-date | séance locale du marché | timezone, ajustements |
| Binance | Unix ms | UTC puis date selon intervalle/fuseau choisi | crypto 7j/7 |
| SEC | `start`, `end`, `filed` | période + dépôt | instant vs durée, plusieurs filings |
| CFTC | position date, release date | deux dates distinctes | vendredi vs mardi |

**Ne pas créer de table `calendar` en V1** : si des contrôles de séances sont requis, utiliser un calendrier de marché de bibliothèque testée *pour les marchés pertinents*, et ne l'ajouter en dépendance que lorsque ce besoin apparaît.

## 7. Jeu de séries de démarrage suggéré

Ces codes sont des **candidats à confirmer individuellement** dans le catalogue de chaque source avant import ; ce n'est pas une promesse de disponibilité gratuite complète.

| Sujet | Séries | Source et code ou exemple |
|---|---|---|
| Inflation US | CPI headline, core | FRED `CPIAUCSL`, `CPILFESL` |
| Emploi US | chômage, payrolls | FRED `UNRATE`, `PAYEMS` |
| Activité US | PIB réel, production industrielle | FRED `GDPC1`, `INDPRO` |
| Fed/taux | Fed funds, 2Y, 10Y, 30Y | FRED `DFF`, `DGS2`, `DGS10`, `DGS30` |
| Pente courbe | 10Y-2Y | dérivé `DGS10 - DGS2`, pas une nouvelle source |
| Risque de crédit | spreads investment grade et high yield | Identifier codes FRED ICE BofA + vérifier licence |
| Volatilité | VIX | FRED `VIXCLS` ou Cboe |
| FX | EUR/USD | ECB `EXR/D.USD.EUR.SP00.A` ou Frankfurter avec source `ecb` |
| Inflation euro | HICP | Eurostat `prc_hicp_midx` + filtres vérifiés |
| Développement macro | PIB par pays | Banque mondiale `NY.GDP.MKTP.CD` |
| Bilan Fed | total assets | FRED `WALCL` |
| Énergie | Brent/WTI, gaz | EIA : choisir series exactes dans catalogue v2 |
| Futures positioning | marchés de devises/taux/actions | CFTC TFF avec codes contrats |
| ETF US | SPY/QQQ/GLD | fournisseur autorisé + type d'ajustement clarifié |
| ETF FR | LQQ.PA | fournisseur autorisé, vérifier corporate actions |

Ne pas réintroduire de proxies boursiers sans les documenter explicitement : données FactSet d'origine, ETF réel, indice prix, indice net return et simulation de levier ne doivent jamais être silencieusement équivalents.

## 8. Tests minimum de chaque provider

- Un fichier **fixture** de réponse réaliste, dont on sait qu'il correspond à l'API documentée, et un test de parsing sans réseau.
- Un test des valeurs manquantes et des types numériques ; conserver la fréquence et l'unité.
- Un test d'**idempotence** après deux synchronisations identiques.
- Un test d'erreur quota/auth (simulé) ; pas de corruption des anciennes valeurs.
- Un test propre au provider : `vintage_date` pour FRED, JSON-stat multidimensionnel pour Eurostat, pagination pour WDI, `auto_adjust` pour Yahoo, etc.
- Un test d'intégration réseau **optionnel** marqué `integration`, seulement quand token/connexion/CGU le permettent, et sans le déclarer passé si le test n'a pas été lancé.

## 9. Conditions de sortie et documentation à tenir à jour

Avant de passer un provider de `catalogue` à `production` :

```text
[ ] Endpoint testé réellement avec une série publique
[ ] Auth / quota / licence documentés au niveau du plan utilisé
[ ] Métadonnées et unité source confirmées
[ ] Dates / fréquence / fuseau / publication correctement mappés
[ ] Parsing des erreurs et pagination testés
[ ] Sync idempotente et signalement des corrections
[ ] Tests offline passés ; test online signalé séparément
[ ] Aucun effet de bord dans le provider (pas de write DuckDB)
[ ] README actualisé avec exemple de lecture via fd.get()
```

## 10. Prompt de reprise pour Codex

> Lis `AGENTS.md`, `docs/SPEC.md`, `docs/CODEX_TASKS.md`, `docs/PROVIDERS.md` et `docs/PROVIDER_INTEGRATION.md`. Le catalogue est une **référence technique**, pas une demande de coder tous les providers. Commence par les deux connecteurs prévus dans la phase actuelle, vérifie leurs endpoints et formats réels, puis normalise leurs sorties vers le contrat de données existant. Ne crée pas de système de plugins, de classes abstraites inutiles, de sous-tables par provider ni de nouveau fichier sans besoin concret. Ajoute des tests déterministes hors réseau et documente ce qui a été testé en live. Signale les restrictions de droits et les limites gratuites avant toute mise en production.
