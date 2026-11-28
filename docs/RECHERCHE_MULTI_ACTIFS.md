# Données multi-actifs : contrôles et limites

Contrôles réseau du 28 novembre 2026. Le catalogue identifie des candidats ; il ne constitue ni un avis d'investissement ni une certification des séries. Les séries ne sont enregistrées et téléchargées que sur demande, dans la base choisie par l'utilisateur. Aucun calendrier de séances complet ni historique point-in-time n'a été établi. Les fonds actifs, indices et ETF ne sont pas interchangeables.

## Yahoo : comparaison aux émetteurs

Rendements avant impôts calculés avec `adjusted_close`, entre les dernières séances des 31 décembre 2015, 2020, 2024 et 2025. Les 5 et 10 ans sont annualisés géométriquement. La performance cumulée se calcule par `(1 + taux annualisé)^années - 1`. Les chiffres officiels sont des rendements annualisés de NAV avec distributions réinvesties, arrondis à 0,01 %. Écarts de méthode, dates de réinvestissement, corrections du fournisseur et arrondis peuvent contribuer aux différences ; aucune cause n'a été démontrée.

| Fonds | Yahoo 1 / 5 / 10 ans % | Officiel 1 / 5 / 10 ans % | Conclusion bornée |
|---|---|---|---|
| VBMFX | 6,705 / -0,572 / 1,870 | 7,03 / -0,52 / 1,89 | Écart de 0,325 point sur un an ; à investiguer |
| VBTLX | 7,168 / -0,400 / 2,008 | 7,15 / -0,42 / 1,99 | Rapprochement indicatif, pas validation quotidienne |
| VUSTX | 5,540 / -7,275 / -0,025 | 5,54 / -7,30 / -0,04 | Rapprochement indicatif |
| VFISX | 5,349 / 1,348 / 1,700 | 5,35 / 1,33 / 1,69 | Rapprochement indicatif |
| VFITX | 7,565 / -0,128 / 1,727 | 7,53 / -0,14 / 1,71 | Rapprochement indicatif |
| VFSTX | 6,750 / 2,189 / 2,740 | 6,73 / 2,18 / 2,73 | Rapprochement indicatif |
| VWESX | 7,219 / -3,713 / 2,715 | 7,18 / -3,74 / 2,68 | Rapprochement indicatif |
| VWEHX | 9,375 / 4,146 / 5,619 | 9,35 / 4,11 / 5,58 | Rapprochement indicatif |

Exemple cumulé sur cinq ans : VBMFX Yahoo environ -2,83 %, contre -2,57 % à partir du taux officiel arrondi. Il faut rapprocher les distributions et leurs dates pour expliquer l'écart ; ne pas substituer automatiquement VBTLX à VBMFX, dont la classe de parts et les frais diffèrent.

Sources : [VBMFX et VBTLX, rapport annuel Vanguard](https://www.sec.gov/Archives/edgar/data/794105/000110465926021506/R2.htm), [fonds Treasury et VFSTX](https://www.sec.gov/Archives/edgar/data/106444/000010644426000213/f45326d1.htm), [VFISX](https://www.sec.gov/Archives/edgar/data/106444/000010644426000225/f45303d1.htm), [VFITX](https://www.sec.gov/Archives/edgar/data/106444/000010644426000218/f45290d1.htm), [VWESX](https://www.sec.gov/Archives/edgar/data/106444/000010644426000222/f45299d1.htm), [VWEHX](https://www.sec.gov/Archives/edgar/data/106444/000010644426000221/f45313d1.htm).

Yahoo a renvoyé des distributions pour tous ces fonds (VBMFX : 493 ; VWEHX : 560) ; leur présence ne prouve pas leur exhaustivité, ni les modalités de réinvestissement. Les plus longs intervalles entre deux observations des huit fonds examinés étaient de 5 à 7 jours calendaires : ce contrôle ne remplace pas un calendrier des séances. Plus fortes variations ajustées : VUSTX -7,76 % en valeur absolue le 22/10/1987, VWEHX 13,66 % le 25/11/1981 ; valeurs à rapprocher d'une autre source, sans correction automatique.

Yahoo signale des splits pour les ETF à levier. Les clôtures ajustées `LQQ.PA` affichent une variation absolue de 99,5 % le 02/01/2015 et `CL2.PA` des variations de plusieurs centaines de fois en 2013–2014. Ne pas les utiliser pour ces périodes sans réconciliation avec l'émetteur. Le validateur signale désormais séparément les mouvements extrêmes de `adjusted_close`, y compris les jours de split. Un simple statut de sync réussi ne certifie pas la qualité financière.

## Safe Rate et or

Le CSV Safe Rate fournit dix séries du 01/10/2008 au 25/11/2026 (4 537 observations chacune), et FRN du 01/12/2014 (2 998). Ce sont des indices calculés par Safe Rate, rééquilibrés mensuellement, pas des statistiques officielles du Trésor. `AGG` couvre les Treasury, pas l'aggregate comprenant crédit et MBS. Le CSV exige l'attribution ; l'utilisation de l'indice comme sous-jacent de produit peut exiger une licence. [Source et droits](https://markets.saferate.com/docs/indices).

Le CSV GoldPrice.com téléchargé contient 14 798 prix journaliers USD/once du 01/04/1968 au 26/11/2026, après retrait de la ligne de licence. La source indique une composition de fixings LBMA historiques et de clôtures Metals.dev plus récentes, avec attribution CC BY 4.0. Sur 703 mois communs d'avril 1968 à octobre 2026, une comparaison des moyennes du CSV quotidien avec la série mensuelle Gold du World Bank Pink Sheet donne un écart absolu médian de 0,065 %, 95e percentile de 0,542 % et maximum de 10,58 % en décembre 1980. Les calendriers, fixes, moyennes et méthodes peuvent différer ; ce rapprochement mensuel ne valide pas les points quotidiens et la forte divergence historique reste non résolue. Prix indicatifs, sans frais de stockage ni rendement de fonds. [GoldPrice.com](https://goldprice.com/gold-price-history), [World Bank](https://www.worldbank.org/en/research/commodity-markets).

## Europe, monde et monétaire

Nouveaux candidats Yahoo testés jusqu'au 27/11/2026 : souverains EUR `IBGS.AS` (1–3 ans, 02/01/2008), `IBGM.AS` (7–10 ans, 02/01/2008), `IBGL.AS` (15–30 ans, 02/01/2008), `CSBGE3.MI` (1–3 ans, 16/10/2009) ; corporate IG `IEAC.L` (06/03/2009) ; high yield `HIGH.L` (21/09/2017) ; aggregate mondial couvert EUR `VAGF.DE` et `VAGE.DE` (18/06/2019), `AGGH.MI` (12/06/2019). Les suffixes désignent les cotations, pas nécessairement la devise : ces symboles renvoyaient EUR. Historique Yahoo non encore rapproché des rendements des émetteurs. [iShares 1–3 ans](https://www.ishares.com/uk/individual/en/products/253455/ishares-euro-government-bond-13-ucits-etf-acc-fund), [iShares high yield](https://www.ishares.com/uk/individual/en/products/290618/ishares-high-yield-corp-bond-ucits-etf-eur-acc-fund), [Vanguard aggregate mondial couvert](https://www.vanguard.co.uk/professional/product/etf/bond/9443/global-aggregate-bond-ucits).

Un fonds corporate européen plus ancien, CT (Lux) European Corporate Bond Plus, est signalé depuis 1999 ; aucun historique quotidien exploitable n'a été vérifié. L’ETF Amundi `LWLD.PA` (ISIN FR0014010HV4) a fourni 287 prix ajustés EUR du 13/10/2025 au 27/11/2026 ; ils ne sont pas comparés à la NAV officielle. Le benchmark MSCI World Leveraged 2X Daily Net existe, mais son téléchargement quotidien long et ses droits n'ont pas été établis. [Amundi](https://www.amundietf.fr/pdfDocuments/download/3e435c51-a325-44c7-930f-deaa47f85b4b/MonthlyFactsheet_4119943_CL213618_FRA_FRA_ETF_INSTITUTIONNEL_20251130.pdf) [MSCI méthodologie](https://www.msci.com/eqb/methodology/meth_docs/MSCI_Short_and_Leveraged_Indices_Methodology_Feb2011.pdf).

FRED `EONIARATE` couvre 1999–2021 (5 998 valeurs non nulles reçues) ; c'est un taux, non un indice. L'EONIA a changé de méthode en octobre 2019 et s'est arrêté fin 2021. L'indice composé €STR officiel commence le 01/10/2019 mais sa publication a commencé en 2021 : les niveaux reconstruits antérieurs ne prouvent pas leur disponibilité à l'époque. Pas de raccord automatique EONIA/€STR. [FRED](https://fred.stlouisfed.org/series/EONIARATE), [BCE](https://data.ecb.europa.eu/data/datasets/EON/data-information).

### Étude initiale d'un indice monétaire calculé

Avant la consolidation ci-dessous, la proposition était de faire accepter à une fonction des dates effectives et leur taux explicitement exprimé en pourcentage annuel, la base de jours, un calendrier valide, un taux applicable à chaque intervalle, une date de fin explicite et la règle de capitalisation de la source. Pour un overnight ACT/360 à intérêts simples pendant les jours non ouvrés et capitalisation aux dates ouvrées : `I(t_next) = I(t) * (1 + r(t)/100 * jours_calendaires/360)`. Un taux négatif est permis tant que le facteur reste positif. Refuser valeurs manquantes, dates dupliquées, intervalles non justifiés, taux de publication ambigu et extrapolation silencieuse ; ne pas convertir un taux d'escompte DTB3 comme un overnight. Les dates de publication déterminent l'utilisation en décision. Comparer les ratios aux indices officiels SOFR et €STR, y compris jours fériés et valeurs négatives, avant de proposer l'API. Les résultats de l’implémentation ultérieure figurent dans la section de consolidation ci-dessous. [Conventions NY Fed](https://www.newyorkfed.org/medialibrary/Microsites/arrc/files/2021/users-guide-to-sofr2021-update.pdf).

## Recherche levier : comparaison exploratoire

Simulation de rendement `2 × rendement ajusté du proxy - (dernier DFF antérieur + 0,9 % annuel) × jours calendaires / 360`. Les frais sont une hypothèse fixe, non une reconstitution historique. Yahoo est utilisé pour le fonds et le proxy. Résultats du lancement Yahoo jusqu'au 27/11/2026 :

| Fonds / proxy | Début | Nombre de rendements | Multiple réel / simulé | Erreur quadratique quotidienne |
|---|---|---:|---|---:|
| SSO / SPY | 21/06/2006 | 5 141 | 17,088 / 18,954 | 22,90 pb |
| QLD / QQQ | 21/06/2006 | 5 141 | 73,032 / 81,337 | 24,78 pb |
| DDM / DIA | 21/06/2006 | 5 141 | 13,499 / 14,767 | 27,90 pb |
| UWM / IWM | 25/01/2007 | 4 992 | 3,324 / 3,704 | 24,93 pb |

Les ETF x1 ne sont pas les indices de référence : frais, timing, dividendes et tracking diffèrent. La disponibilité effective et les révisions de DFF, la différence entre NAV et cours, les frais et financements réels restent à vérifier. Ce modèle n'est pas validé et aucun historique synthétique n'est intégré.

## Consolidation complémentaire du 28 novembre 2026

### Anomalies de fonds et contrôle des émetteurs

- **VBMFX :** Yahoo renvoie 11 distributions en 2025 ; celle du 29 août manque. Pour VBTLX, Yahoo renvoie bien une distribution de 0,032 USD ce jour-là. Le calendrier [Vanguard 2025](https://investor.vanguard.com/content/dam/retail/publicsite/en/documents/taxes/DIVDAT_012025.pdf) précise que le fonds distribue le revenu quotidiennement et le paie mensuellement. L'omission d'environ 0,031 USD rapportée à une NAV proche de 9,5 USD représente environ 0,33 point, cohérent avec l'écart de 0,325 point de rendement. C'est une cause très probable, à confirmer par le détail officiel de VBMFX et le calcul du facteur exact. On ne complète pas la donnée Yahoo par celle d'une autre classe de parts.
- **LQQ.PA :** Yahoo indique un split de 200 pour 1 le 09/07/2026 ; [Amundi confirme le facteur 200](https://www.amundietf.lu/pdfDocuments/download/e18b29b9-ac3d-4652-a87b-619e2f2b04b6/NoticeToShareholders_FR0010342592_LUX_ENG_20260609.pdf). Les niveaux du 31/12/2014 au 02/01/2015 passent de 86,29 à 0,42143, soit un facteur proche de 200, à une date distincte de l'événement réel. Cela suggère un ajustement appliqué de manière incohérente dans l'historique Yahoo ; une NAV historique officielle complète reste nécessaire avant correction.
- **CL2.PA :** Yahoo et [Amundi](https://www.amundietf.fr/pdfDocuments/download/9ec1d71c-7939-4ff8-b80e-794d32d92c5b/NoticeToShareholders_FR0010755611_FRA_FRA_20230908.pdf) indiquent un split de 300 pour 1 le 10/10/2023. Les 19 sauts suspects se produisent en 2012–2015, plusieurs fois par allers-retours proches d'un facteur 300. Ces événements ne sont pas des splits économiques aux dates concernées ; la plage est non fiable. Aucun remplacement d'office : l'accès à une série NAV officielle exploitable et ses modalités de réinvestissement restent à établir.
- **ETF européens :** comparaison Yahoo clôture ajustée / NAV officielle iShares, rendements 2024 et 2025 en % : IBGS.AS 3,18 / 2,32 contre 3,09 / 2,30 ; IBGM.AS 1,28 / 1,50 contre 1,2 / 1,5 ; IEAC.L 4,32 / 3,22 contre 4,6 / 3,1 ; HIGH.L 5,78 / 4,81 contre 6,7 / 4,8 ; AGGH.MI 1,66 / 2,44 contre 1,53 / 2,56. Prix de marché et NAV n'ont pas nécessairement le même instant ni les mêmes conventions ; les écarts, notamment HIGH 2024 et IEAC 2024, empêchent une validation intégrale. Sources : [IBGS](https://www.ishares.com/gls-download/literature/fact-sheet/ibgs-ishares-govt-bond-1-3yr-ucits-etf-fund-fact-sheet-en-gb.pdf), [IBGM](https://www.ishares.com/uk/individual/en/products/251738/ishares-govt-bond-7-10yr-ucits-etf-ibgm), [IEAC](https://www.ishares.com/uk/individual/en/products/251726/ishares-core-corp-bond-ucits-etf-ieac), [HIGH](https://www.ishares.com/uk/individual/en/products/290618/), [AGGH](https://www.ishares.com/gls-download/literature/fact-sheet/aggh-ishares-core-global-aggregate-bond-ucits-etf-fund-fact-sheet-en-de.pdf).

### Or : seconde comparaison quotidienne

GLD est une seconde série quotidienne indépendante de distribution, mais ce fonds physique comporte des frais et les horaires de clôture diffèrent : ce n'est ni le même fixing ni un témoin parfait du spot. Sur 5 400 dates communes du 18/11/2004 au 25/11/2026, écart absolu médian des rendements quotidiens 45,88 pb, 95e percentile 190,38 pb, maximum 935,46 pb le 10/10/2008 ; corrélation 0,671. Les dates et horaires différents, y compris jours fériés, peuvent contribuer aux écarts ; ils ne suffisent pas à en établir la cause. Par exemple, performances 2025 sur dates communes : GoldPrice +67,406 %, GLD +65,769 %. La source composite reste utilisable avec réserves, pas validée point par point. Les anciens codes Bundesbank WT5511/WT5512 étaient indisponibles sur l'API testée. FRED et WGC ne sont plus des alternatives quotidiennes LBMA librement accessibles identifiées dans cette recherche.

### Monétaire : construction et comparaison indépendante

`compound_overnight_index` accepte des taux annualisés en pourcentage et un calendrier complet de bornes fourni par l'appelant. Il calcule des intérêts simples ACT/base entre bornes et capitalise à chaque borne. Il refuse les dates manquantes dans le calendrier fourni, les taux manquants, les doublons, les valeurs non finies et facteurs non positifs. Il ne certifie pas que le calendrier fourni est complet et ne déduit pas les heures de publication ; ces vérifications incombent à l'appelant. Pas de date de fin extrapolée ni d'adaptation d'un taux d'escompte. La fonction est un calcul de capitalisation réalisée, pas une stratégie de trading PIT.

Les taux [BCE EONIA](https://data.ecb.europa.eu/data/datasets/EON/EON.D.EONIA_TO.RATE) du 04/01/1999 au 30/09/2019 et [€STR](https://data.ecb.europa.eu/data/datasets/EST/EST.B.EU000A2X2A25.WT) à partir du 01/10/2019 sont chaînés en ACT/360, base 100 le 04/01/1999. Le taux €STR effectif du 26/11/2026 fournit le dernier intervalle jusqu'au 27/11/2026. Le calendrier obtenu comporte 7 146 dates, identiques aux dates EUR/USD BCE observées sur la même période ; résultat 153,49543354 au 27/11/2026. L'indice composite n'est pas un indice officiel et n'inclut ni frais ni crédit. À compter du 01/10/2019, EONIA était €STR + 8,5 pb ; l'écart est exactement de 0,085 point sur 579 dates communes examinées. Le raccord constitue donc un changement de référence, pas une continuité économique parfaite. La BCE n'a commencé la publication de l'indice composé qu'en 2021 : ses valeurs antérieures sont rétrospectives.

Reconstruction de l'indice composé officiel €STR du 01/10/2019 au 27/11/2026, 1 835 bornes : erreur absolue maximale 0,000000005 point, cohérente avec l'arrondi de l'indice source. Reconstruction SOFR sur 1 684 bornes du 02/03/2020 au 27/11/2026 à partir de la NY Fed : erreur maximale 0,0000000066 point. L'indice officiel SOFR existant reste préférable à une reconstruction USD. [BCE](https://www.ecb.europa.eu/stats/euro-short-term-rates/interest_rate_benchmarks/WG_euro_risk-free_rates/shared/pdf/ecb.Compounded_euro_short-term_rate_calculation_rules.om.pdf), [NY Fed](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates). Les données sont révisées et la disponibilité historique des taux n'est pas attestée par leur date effective. `examples/eur_overnight_index.py` reconstruit le fichier à partir de séries synchronisées dans une base choisie ; l'utilisateur fournit un identifiant de calendrier BCE et un chemin de sortie.

### Indices à levier et limites de reconstruction

La méthode [S&P 500 2x](https://www.spglobal.com/spdji/en/indices/other-strategies/sp-500-2x-leverage-daily-index/) inclut rendement de l'indice et coût d'emprunt ; le [LevDAX x2 STOXX](https://stoxx.com/index/levdax2n/factsheet/) inclut aussi un spread de financement. Les ETF ont leurs propres frais historiques et prix de marché, potentiellement distincts de leurs NAV. Pour CL2, les frais ont changé en 2023 selon la documentation à vérifier pour chaque période. L'écart avec les simulations précédentes ne peut pas être attribué à une seule cause.

L'indice officiel [MSCI World Leveraged 2X Daily Net](https://www.msci.com/indexes/index/760497/msci-world-leveraged-2x-daily-net-index) est identifié sous 760497 ; l'appel du connecteur existant `760497/NETR/USD` n'a retourné aucun historique. Nasdaq propose des données historiques d'indice, mais téléchargement gratuit quotidien ancien non démontré. Les pages officielles S&P et STOXX décrivent les indices, sans téléchargement long quotidien vérifié ici. Aucune série synthétique n'est déclarée validée.

### Classement et univers

- **Validé pour le calcul et les périodes de contrôle uniquement :** reconstruction €STR sur 1 835 dates et SOFR sur 1 684 dates contre leurs indices officiels. Cela ne valide pas la disponibilité PIT ni tout historique monétaire reconstitué.
- **Utilisable avec réserves :** fonds Vanguard avec rapprochement officiel borné sauf VBMFX ; ETF obligataires européens contrôlés, avec écarts NAV/cours ; GoldPrice et GLD ; Safe Rate ; MSCI World Net ; S&P 500 TR via miroir ; change BCE et indice EUR composite. Le qualificatif indique un usage exploratoire exigeant politique de calendrier, heures, source, licence et erreurs explicites.
- **Non fiable dans les périodes examinées :** `LQQ.PA` avant 2015 et `CL2.PA` avec anomalies 2012–2015 ; `VBMFX` pour 2025 avec distribution manquante. Une absence d'anomalie sur une autre période ne la valide pas automatiquement.

Audit Yahoo des 53 entrées : 53 téléchargements, toutes fraîches au 27/11/2026 ; aucune interruption entre observations de plus de 10 jours calendaires. Cela ne prouve pas l'absence de séances manquantes. Deux séries ont plus de 50 % de variation ajustée : LQQ (1) et CL2 (19). Les dates, devises, nombres de lignes, distributions et splits sont recensés dans le fichier d'audit généré lors de cette recherche ; une grande partie des fonds n'a pas de comparaison officielle indépendante.

Univers *exploratoires avec réserves*, et non validés quotidiennement : depuis 1999 et 2000, S&P 500 TR miroir, VFISX/VFITX/VUSTX, VFSTX/VWESX/VWEHX, monétaire EUR composite, change BCE, or composite ; VBMFX est exclu tant que la distribution manque. Depuis 2005, ajouter MSCI World Net, SHY/IEF/TLT/LQD/AGG/TIP et GLD. Depuis 2007, ajouter SSO/QLD/DDM dès janvier, IEI/TLH en janvier, HYG/BND en avril, BIL en mai et JNK/EMB en décembre. Le portefeuille complet contenant EMB ne démarre qu'après le 19/12/2007. L'union ou l'intersection exacte de tous les calendriers, les horaires et la qualité PIT n'ont pas été validés : aucun de ces ensembles ne constitue encore un univers institutionnel certifié.

## Mise en service : vérifications complémentaires

### Données Amundi officielles

L'endpoint utilisé par le widget officiel, `POST https://www.amundietf.fr/mapi/ProductAPI/getProductsData`, renvoie les indicateurs `countervalorisedAdjustedNAV` et `adjustedBenchPrice`. Quatre séries séparées sont disponibles : `AMUNDI_LQQ_ADJUSTED_NAV`, `AMUNDI_CL2_ADJUSTED_NAV` et les deux suffixées `BENCHMARK`. Au 28/11/2026 les historiques de graphiques allaient du 01/10/2012 au 25/11/2026 : 3 540 dates pour LQQ et 3 622 pour CL2. La NAV brute `officialNav` reçue avait une couverture différente. Ces niveaux sont ceux des graphiques officiels Amundi ; ce ne sont pas des cours de Bourse. Le détail complet de la méthode d'ajustement et la devise du benchmark de graphique ne sont pas attestés ; la devise du benchmark reste donc non renseignée.

La NAV ajustée LQQ passe de 557,90664 le 31/12/2014 à 559,67417 le 02/01/2015, tandis que Yahoo affiche un facteur aberrant voisin de 1/200. Les NAV ajustées CL2 publiées sont cohérentes autour de la division 300 pour 1 du 10/10/2023 ; les variations aberrantes Yahoo de 2012–2015 ne sont pas recopiées. Pour CL2, les performances de la NAV ajustée du graphique en 2021–2025 sont respectivement 81,38 %, -31,43 %, 41,19 %, 65,62 % et -0,19 %, identiques au [document Amundi](https://www.amundietf.it/pdfDocuments/monthly-factsheet/FR0010755611/ITA/ITA/INSTITUTIONNEL/ETF/20260228). Cet échantillon ne garantit pas chaque date ni les années antérieures à 2012.

Deux sites tiers indiquent une distribution VBMFX de 0,0312 USD le 29/08/2025, mais aucun montant d'origine Vanguard n'a été obtenu pour cette date. Le calendrier Vanguard confirme une distribution quotidienne payée mensuellement, sans confirmer ici ce montant précis. La donnée Yahoo originale est donc conservée intacte et l'alerte subsiste ; ne pas considérer ce montant tiers comme une correction officielle.

### Analyse des écarts quotidiens de l'or

Sur les dates communes GoldPrice / GLD, les corrélations des rendements de même date sont 0,607 (2005–2014), 0,689 (2015–2020) et 0,717 (2021–2025). Décaler GoldPrice d'une séance vers l'avenir donne respectivement 0,390 / 0,310 / 0,258 ; le décalage opposé donne -0,021 / 0,013 / -0,015. Un simple décalage d'une journée ne résout donc pas l'écart. GLD est un cours de marché américain, avec frais et heures propres ; GoldPrice combine fixing historique et source de clôture différente : calendriers, fuseaux et méthodes peuvent diverger. Sans deux séries intrajournalières homogènes, la contribution exacte de chaque cause reste inconnue. Aucun alignement artificiel n'est appliqué.

### Contrôle de modèles x2 par périodes

Trois fenêtres distinctes, sans réoptimisation : 2007–2011, 2012–2018 et 2019–2025. Hypothèse fixée avant comparaison : `2 × rendement du sous-jacent - (DFF précédent + 0,9 % annuel) × jours/360`. Pour SSO, le sous-jacent est l'indice S&P 500 Total Return du miroir StockQuote ; QLD, DDM et UWM utilisent respectivement les cours ajustés QQQ, DIA et IWM comme proxies, donc avec leurs propres frais et dates. DFF révisé ne prouve pas sa disponibilité PIT.

| ETF | Écart moyen quotidien réel moins modèle, pb : 2007–11 / 2012–18 / 2019–25 |
|---|---|
| SSO | -0,660 / -0,207 / -0,352 |
| QLD | -0,435 / -0,097 / -0,241 |
| DDM | -0,624 / -0,110 / -0,345 |
| UWM | -0,208 / -0,057 / -0,291 |

Le biais reste négatif mais varie nettement selon l'ETF et l'époque. L'erreur quadratique quotidienne va d'environ 8 à 53 pb ; frais variables, coût et spread des swaps, composition des indices, distributions, horaires et prix de marché peuvent intervenir. Ce calcul ne les identifie pas séparément ; aucun spread constant n'a été ajusté a posteriori.

Contrôle complémentaire sur les graphiques Amundi, dont les benchmarks sont déjà à levier : sous-performance relative annualisée NAV / benchmark en 2013–18, 2019–22 et 2023–25 respectivement de -0,686 %, -0,549 % et -0,646 % pour LQQ ; -0,366 %, -0,347 % et -0,574 % pour CL2. Ces valeurs sont compatibles avec des frais et écarts de suivi mais ne les prouvent pas isolément. Amundi a modifié les frais CL2 de 0,35 % à 0,50 % au 10/10/2023 selon [l'avis officiel](https://www.amundietf.fr/pdfDocuments/download/9ec1d71c-7939-4ff8-b80e-794d32d92c5b/NoticeToShareholders_FR0010755611_FRA_FRA_20230908.pdf). Aucun modèle synthétique n'est validé.
