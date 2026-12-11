# Source des données — éCO2mix régional

- **Nom du jeu** : éCO2mix — Consommation et production d'électricité par région (données consolidées)
- **Producteur** : RTE (Réseau de Transport d'Électricité), portail open data ODRE
- **URL d'origine** : https://odre.opendatasoft.com/explore/dataset/eco2mix-regional-cons-def/
- **URL de téléchargement utilisée** : https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/eco2mix-regional-cons-def/exports/csv?lang=fr&timezone=Europe%2FBerlin&use_labels=true&delimiter=%3B&order_by=date_heure%20DESC&limit=20000
- **Date de récupération** : 2026-12-11
- **Licence** : Licence Ouverte / Open Licence (ETALAB) — données publiques RTE
- **Volume retenu** : 20 000 lignes × 32 colonnes (~5 semaines : 2026-07-28 → 2026-08-31, 12 régions, pas de 30 min)

## Colonnes principales

| Colonne | Description |
|---|---|
| Région | Région française (12 valeurs) |
| Date - Heure | Horodatage de la mesure (pas de 30 min) |
| Consommation (MW) | Consommation électrique régionale |
| Nucléaire / Eolien / Solaire / Hydraulique / Thermique / Bioénergies (MW) | Production par filière |
| Pompage / Ech. physiques (MW) | Stockage et échanges internationaux |
| TCO/TCH * (%) | Taux de couverture par filière |
| Column 30 | Colonne vide (artefact de séparateur final) — supprimée au nettoyage |

## Limites connues

- Données **consolidées** : décalage de quelques semaines par rapport au temps réel.
- Périmètre **régional uniquement** : le total national est une somme, pas une mesure RTE officielle.
- Quelques valeurs manquantes (ex. `TCH Nucléaire (%)`) — traitées par suppression des NaN à l'analyse.
- Fenêtre courte (été 2026) : pas de saisonnalité hivernale visible.
