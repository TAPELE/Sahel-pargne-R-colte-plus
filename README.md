# Sahel Épargne Récolte — MVP

Application Streamlit pour Maroua (Cameroun) : épargne agricole, tontine numérique
et assurance indicielle basée sur des données satellites simulées.

## Installation

```bash
pip install streamlit pandas
streamlit run app.py
```

## Compte de démonstration
- Téléphone : `699000001`
- PIN : `1234`

## Structure
- `db.py` — schéma SQLite (Users, Groups, GroupMembers, TontineCycles,
  TontineCotisations, SavingPockets, SavingDeposits, InsuranceContracts,
  SatelliteDataLogs) et fonctions CRUD.
- `satellite.py` — simulation des données satellites (humidité du sol,
  précipitations) et logique `check_weather_risk()` (CheckWeatherRisk)
  qui déclenche restructuration ou annulation de dette après 15 jours
  consécutifs de seuil critique.
- `app.py` — interface Streamlit (5 pages : Accueil, Épargne, Tontine,
  Assurance, Simulation Satellite).

## Notes
- Les appels aux vraies API satellites (Copernicus, NASA POWER, NOAA) et
  Mobile Money (Orange Money, MTN MoMo) sont simulés pour cette démo ;
  les points d'intégration sont clairement isolés dans `satellite.py` et
  dans les boutons "via Mobile Money" de `app.py` pour un branchement futur.
- Base de données : `sahel_epargne_recolte.db` (SQLite, créée automatiquement
  au premier lancement).
