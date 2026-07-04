"""
Simulation des données satellites (humidité des sols / précipitations)
et logique de déclenchement de l'assurance indicielle.

Dans un environnement de production, ce module interrogerait une API réelle
(Copernicus, NASA POWER, NOAA). Ici, les données sont simulées de façon
déterministe (seed basé sur date+coordonnées) pour permettre une démo
reproductible, avec un mode "scénario" pour injecter une sécheresse ou
une inondation.

Seuils utilisés (paramétrables) :
- Sécheresse : humidité du sol < SEUIL_SECHERESSE (%) pendant 15 jours consécutifs
- Inondation : précipitations > SEUIL_INONDATION (mm/jour) pendant 15 jours consécutifs
"""
import hashlib
import math
from datetime import datetime, timedelta

import db

SEUIL_SECHERESSE_HUMIDITE = 20.0   # % d'humidité du sol en dessous duquel il y a risque
SEUIL_INONDATION_PRECIP = 45.0     # mm/jour au-dessus duquel il y a risque d'inondation
JOURS_CONSECUTIFS_DECLENCHEUR = 15


def _seeded_random(lat, lon, date_str, salt=""):
    """Génère un flottant pseudo-aléatoire reproductible entre 0 et 1."""
    key = f"{lat:.4f}-{lon:.4f}-{date_str}-{salt}"
    h = hashlib.sha256(key.encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def simulate_day(latitude, longitude, date, scenario="normal"):
    """
    Simule humidité du sol (%) et précipitations (mm) pour un jour donné.
    scenario : 'normal' | 'secheresse' | 'inondation'
    Retourne (humidite_sol, precipitation_mm, niveau_risque).
    """
    date_str = date if isinstance(date, str) else date.strftime("%Y-%m-%d")
    r1 = _seeded_random(latitude, longitude, date_str, "humidite")
    r2 = _seeded_random(latitude, longitude, date_str, "precip")

    # Saisonnalité simplifiée pour la région de Maroua (saison sèche nov-mai,
    # saison des pluies juin-oct)
    month = int(date_str[5:7])
    saison_pluvieuse = month in (6, 7, 8, 9, 10)

    if scenario == "secheresse":
        humidite = 5 + r1 * 8          # 5% à 13% -> critique
        precipitation = r2 * 2         # quasi nulle
    elif scenario == "inondation":
        humidite = 70 + r1 * 20        # sol saturé
        precipitation = 50 + r2 * 40   # fortes pluies
    else:
        if saison_pluvieuse:
            humidite = 35 + r1 * 30    # 35% à 65%
            precipitation = 5 + r2 * 25
        else:
            humidite = 15 + r1 * 20    # 15% à 35%
            precipitation = r2 * 3

    if humidite < SEUIL_SECHERESSE_HUMIDITE:
        niveau = "critique"
    elif precipitation > SEUIL_INONDATION_PRECIP:
        niveau = "critique"
    elif humidite < SEUIL_SECHERESSE_HUMIDITE + 8:
        niveau = "alerte"
    else:
        niveau = "normal"

    return round(humidite, 1), round(precipitation, 1), niveau


def generate_history(latitude, longitude, jours=30, scenario="normal", scenario_derniers_jours=15):
    """
    Génère et enregistre `jours` jours d'historique satellite.
    Si scenario != 'normal', les `scenario_derniers_jours` derniers jours
    utilisent ce scénario pour simuler un événement climatique.
    """
    today = datetime.now().date()
    for i in range(jours, 0, -1):
        day = today - timedelta(days=i - 1)
        date_str = day.strftime("%Y-%m-%d")
        jours_avant_fin = jours - i  # 0 = plus ancien
        if scenario != "normal" and (jours - i) >= (jours - scenario_derniers_jours):
            s = scenario
        else:
            s = "normal"
        humidite, precip, niveau = simulate_day(latitude, longitude, date_str, scenario=s)
        db.log_satellite_data(latitude, longitude, date_str, humidite, precip, niveau)


def check_weather_risk(latitude, longitude):
    """
    CheckWeatherRisk(lat, long) — cœur de la logique métier IA.

    Analyse les JOURS_CONSECUTIFS_DECLENCHEUR derniers relevés satellites
    pour ce site et détermine si le seuil critique est dépassé de façon
    consécutive, déclenchant une action sur les contrats d'assurance.

    Retourne un dict :
    {
        "risque_detecte": bool,
        "type_evenement": "secheresse" | "inondation" | None,
        "jours_consecutifs_critiques": int,
        "recommandation": "restructuration" | "annulation_dette" | None,
        "details": [...]
    }
    """
    logs = db.get_recent_satellite_logs(latitude, longitude, jours=JOURS_CONSECUTIFS_DECLENCHEUR)

    if len(logs) < JOURS_CONSECUTIFS_DECLENCHEUR:
        return {
            "risque_detecte": False,
            "type_evenement": None,
            "jours_consecutifs_critiques": len(logs),
            "recommandation": None,
            "details": logs,
        }

    # logs triés du plus récent au plus ancien (voir db.get_recent_satellite_logs)
    consecutifs_secheresse = 0
    consecutifs_inondation = 0
    for log in logs:
        if log["humidite_sol"] < SEUIL_SECHERESSE_HUMIDITE:
            consecutifs_secheresse += 1
        else:
            break
    for log in logs:
        if log["precipitation_mm"] > SEUIL_INONDATION_PRECIP:
            consecutifs_inondation += 1
        else:
            break

    if consecutifs_secheresse >= JOURS_CONSECUTIFS_DECLENCHEUR:
        return {
            "risque_detecte": True,
            "type_evenement": "secheresse",
            "jours_consecutifs_critiques": consecutifs_secheresse,
            # Règle métier : sécheresse prolongée -> annulation de la dette
            # + versement de l'indemnité (perte totale de récolte probable)
            "recommandation": "annulation_dette",
            "details": logs,
        }

    if consecutifs_inondation >= JOURS_CONSECUTIFS_DECLENCHEUR:
        return {
            "risque_detecte": True,
            "type_evenement": "inondation",
            "jours_consecutifs_critiques": consecutifs_inondation,
            # Règle métier : inondation -> restructuration (report d'échéance),
            # car la parcelle peut redevenir productive plus vite qu'après sécheresse
            "recommandation": "restructuration",
            "details": logs,
        }

    return {
        "risque_detecte": False,
        "type_evenement": None,
        "jours_consecutifs_critiques": max(consecutifs_secheresse, consecutifs_inondation),
        "recommandation": None,
        "details": logs,
    }
