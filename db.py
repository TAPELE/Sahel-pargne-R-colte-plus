"""
Module de gestion de la base de données pour Sahel Épargne Récolte.
Schéma : Users, Groups, GroupMembers, TontineCycles, TontineCotisations,
SavingPockets, SavingDeposits, InsuranceContracts, SatelliteDataLogs
"""
import sqlite3
import os
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "sahel_epargne_recolte.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.executescript("""
    CREATE TABLE IF NOT EXISTS Users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phone TEXT UNIQUE NOT NULL,
        nom TEXT NOT NULL,
        pin TEXT NOT NULL,
        quartier TEXT,
        score_confiance INTEGER DEFAULT 50,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS Groups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        quartier TEXT,
        frequence TEXT NOT NULL,          -- 'hebdomadaire' / 'mensuelle'
        montant_cotisation INTEGER NOT NULL,
        chef_user_id INTEGER,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (chef_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS GroupMembers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        ordre_rotation INTEGER,
        a_recu_cagnotte INTEGER DEFAULT 0,
        date_ajout TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (group_id) REFERENCES Groups(id),
        FOREIGN KEY (user_id) REFERENCES Users(id),
        UNIQUE(group_id, user_id)
    );

    CREATE TABLE IF NOT EXISTS TontineCycles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER NOT NULL,
        cycle_number INTEGER NOT NULL,
        beneficiaire_user_id INTEGER,
        date_debut TEXT,
        date_fin TEXT,
        statut TEXT DEFAULT 'en_cours',   -- en_cours / cloture
        FOREIGN KEY (group_id) REFERENCES Groups(id),
        FOREIGN KEY (beneficiaire_user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS TontineCotisations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cycle_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        montant INTEGER NOT NULL,
        date_paiement TEXT DEFAULT (datetime('now')),
        statut TEXT DEFAULT 'paye',       -- paye / en_retard
        FOREIGN KEY (cycle_id) REFERENCES TontineCycles(id),
        FOREIGN KEY (user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS SavingPockets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        montant_hebdo INTEGER NOT NULL,
        solde INTEGER DEFAULT 0,
        date_debut TEXT DEFAULT (datetime('now')),
        date_maturite TEXT,
        statut TEXT DEFAULT 'actif',      -- actif / mature / converti
        type_conversion TEXT,             -- panier_agricole / credit
        FOREIGN KEY (user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS SavingDeposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pocket_id INTEGER NOT NULL,
        montant INTEGER NOT NULL,
        date_depot TEXT DEFAULT (datetime('now')),
        mode_paiement TEXT DEFAULT 'Orange Money',
        FOREIGN KEY (pocket_id) REFERENCES SavingPockets(id)
    );

    CREATE TABLE IF NOT EXISTS InsuranceContracts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        prime_mensuelle INTEGER NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        solde_prime_paye INTEGER DEFAULT 0,
        statut TEXT DEFAULT 'actif',      -- actif / declenche / resilie
        date_souscription TEXT DEFAULT (datetime('now')),
        date_declenchement TEXT,
        action_declenchee TEXT,           -- restructuration / annulation_dette
        FOREIGN KEY (user_id) REFERENCES Users(id)
    );

    CREATE TABLE IF NOT EXISTS SatelliteDataLogs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        date TEXT NOT NULL,
        humidite_sol REAL NOT NULL,       -- % (0-100)
        precipitation_mm REAL NOT NULL,
        niveau_risque TEXT NOT NULL,      -- normal / alerte / critique
        UNIQUE(latitude, longitude, date)
    );
    """)
    conn.commit()
    conn.close()


# ---------- Helpers Utilisateurs ----------

def create_user(phone, nom, pin, quartier):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO Users (phone, nom, pin, quartier) VALUES (?, ?, ?, ?)",
            (phone, nom, pin, quartier),
        )
        conn.commit()
        return True, "Compte créé avec succès."
    except sqlite3.IntegrityError:
        return False, "Ce numéro est déjà enregistré."
    finally:
        conn.close()


def authenticate(phone, pin):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM Users WHERE phone = ? AND pin = ?", (phone, pin)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_id(user_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM Users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_trust_score(user_id, delta):
    conn = get_connection()
    conn.execute(
        "UPDATE Users SET score_confiance = MAX(0, MIN(100, score_confiance + ?)) WHERE id = ?",
        (delta, user_id),
    )
    conn.commit()
    conn.close()


# ---------- Helpers Épargne ----------

def create_saving_pocket(user_id, montant_hebdo, jours_maturite=90):
    conn = get_connection()
    date_debut = datetime.now()
    date_maturite = date_debut + timedelta(days=jours_maturite)
    cur = conn.execute(
        "INSERT INTO SavingPockets (user_id, montant_hebdo, date_debut, date_maturite) VALUES (?, ?, ?, ?)",
        (user_id, montant_hebdo, date_debut.isoformat(), date_maturite.isoformat()),
    )
    conn.commit()
    pocket_id = cur.lastrowid
    conn.close()
    return pocket_id


def deposit_to_pocket(pocket_id, montant, mode_paiement="Orange Money"):
    conn = get_connection()
    conn.execute(
        "INSERT INTO SavingDeposits (pocket_id, montant, mode_paiement) VALUES (?, ?, ?)",
        (pocket_id, montant, mode_paiement),
    )
    conn.execute(
        "UPDATE SavingPockets SET solde = solde + ? WHERE id = ?", (montant, pocket_id)
    )
    conn.commit()
    conn.close()


def get_pockets_for_user(user_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM SavingPockets WHERE user_id = ? ORDER BY date_debut DESC", (user_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_deposits_for_pocket(pocket_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM SavingDeposits WHERE pocket_id = ? ORDER BY date_depot DESC", (pocket_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mature_pocket(pocket_id, type_conversion):
    conn = get_connection()
    conn.execute(
        "UPDATE SavingPockets SET statut = 'converti', type_conversion = ? WHERE id = ?",
        (type_conversion, pocket_id),
    )
    conn.commit()
    conn.close()


# ---------- Helpers Tontine ----------

def create_group(nom, quartier, frequence, montant_cotisation, chef_user_id):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO Groups (nom, quartier, frequence, montant_cotisation, chef_user_id) VALUES (?, ?, ?, ?, ?)",
        (nom, quartier, frequence, montant_cotisation, chef_user_id),
    )
    conn.commit()
    group_id = cur.lastrowid
    add_member_to_group(group_id, chef_user_id)
    conn.close()
    return group_id


def add_member_to_group(group_id, user_id):
    conn = get_connection()
    count = conn.execute(
        "SELECT COUNT(*) as n FROM GroupMembers WHERE group_id = ?", (group_id,)
    ).fetchone()["n"]
    try:
        conn.execute(
            "INSERT INTO GroupMembers (group_id, user_id, ordre_rotation) VALUES (?, ?, ?)",
            (group_id, user_id, count + 1),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_all_groups():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM Groups ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_groups_for_user(user_id):
    conn = get_connection()
    rows = conn.execute(
        """SELECT g.* FROM Groups g
           JOIN GroupMembers gm ON gm.group_id = g.id
           WHERE gm.user_id = ? ORDER BY g.created_at DESC""",
        (user_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_members_for_group(group_id):
    conn = get_connection()
    rows = conn.execute(
        """SELECT gm.*, u.nom, u.phone, u.score_confiance FROM GroupMembers gm
           JOIN Users u ON u.id = gm.user_id
           WHERE gm.group_id = ? ORDER BY gm.ordre_rotation""",
        (group_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def start_new_cycle(group_id):
    conn = get_connection()
    last = conn.execute(
        "SELECT MAX(cycle_number) as m FROM TontineCycles WHERE group_id = ?", (group_id,)
    ).fetchone()["m"]
    cycle_number = (last or 0) + 1

    members = conn.execute(
        """SELECT gm.user_id, gm.ordre_rotation FROM GroupMembers gm
           WHERE gm.group_id = ? AND gm.a_recu_cagnotte = 0
           ORDER BY gm.ordre_rotation LIMIT 1""",
        (group_id,),
    ).fetchone()

    beneficiaire = members["user_id"] if members else None
    date_debut = datetime.now().isoformat()
    cur = conn.execute(
        "INSERT INTO TontineCycles (group_id, cycle_number, beneficiaire_user_id, date_debut, statut) VALUES (?, ?, ?, ?, 'en_cours')",
        (group_id, cycle_number, beneficiaire, date_debut),
    )
    conn.commit()
    cycle_id = cur.lastrowid
    conn.close()
    return cycle_id


def get_active_cycle(group_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM TontineCycles WHERE group_id = ? AND statut = 'en_cours' ORDER BY cycle_number DESC LIMIT 1",
        (group_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def cotiser(cycle_id, user_id, montant):
    conn = get_connection()
    conn.execute(
        "INSERT INTO TontineCotisations (cycle_id, user_id, montant, statut) VALUES (?, ?, ?, 'paye')",
        (cycle_id, user_id, montant),
    )
    conn.commit()
    conn.close()
    update_trust_score(user_id, +2)


def get_cotisations_for_cycle(cycle_id):
    conn = get_connection()
    rows = conn.execute(
        """SELECT tc.*, u.nom FROM TontineCotisations tc
           JOIN Users u ON u.id = tc.user_id
           WHERE tc.cycle_id = ?""",
        (cycle_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def close_cycle(cycle_id, group_id, beneficiaire_user_id):
    conn = get_connection()
    conn.execute(
        "UPDATE TontineCycles SET statut = 'cloture', date_fin = ? WHERE id = ?",
        (datetime.now().isoformat(), cycle_id),
    )
    conn.execute(
        "UPDATE GroupMembers SET a_recu_cagnotte = 1 WHERE group_id = ? AND user_id = ?",
        (group_id, beneficiaire_user_id),
    )
    remaining = conn.execute(
        "SELECT COUNT(*) as n FROM GroupMembers WHERE group_id = ? AND a_recu_cagnotte = 0",
        (group_id,),
    ).fetchone()["n"]
    if remaining == 0:
        conn.execute("UPDATE GroupMembers SET a_recu_cagnotte = 0 WHERE group_id = ?", (group_id,))
    conn.commit()
    conn.close()


# ---------- Helpers Assurance ----------

def create_insurance_contract(user_id, prime_mensuelle, latitude, longitude):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO InsuranceContracts (user_id, prime_mensuelle, latitude, longitude) VALUES (?, ?, ?, ?)",
        (user_id, prime_mensuelle, latitude, longitude),
    )
    conn.commit()
    contract_id = cur.lastrowid
    conn.close()
    return contract_id


def pay_premium(contract_id, montant):
    conn = get_connection()
    conn.execute(
        "UPDATE InsuranceContracts SET solde_prime_paye = solde_prime_paye + ? WHERE id = ?",
        (montant, contract_id),
    )
    conn.commit()
    conn.close()


def get_contracts_for_user(user_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM InsuranceContracts WHERE user_id = ? ORDER BY date_souscription DESC",
        (user_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_active_contracts():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM InsuranceContracts WHERE statut = 'actif'").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def trigger_insurance(contract_id, action):
    conn = get_connection()
    conn.execute(
        """UPDATE InsuranceContracts
           SET statut = 'declenche', date_declenchement = ?, action_declenchee = ?
           WHERE id = ?""",
        (datetime.now().isoformat(), action, contract_id),
    )
    conn.commit()
    conn.close()


# ---------- Helpers Données Satellite ----------

def log_satellite_data(latitude, longitude, date, humidite_sol, precipitation_mm, niveau_risque):
    conn = get_connection()
    conn.execute(
        """INSERT OR REPLACE INTO SatelliteDataLogs
           (latitude, longitude, date, humidite_sol, precipitation_mm, niveau_risque)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (latitude, longitude, date, humidite_sol, precipitation_mm, niveau_risque),
    )
    conn.commit()
    conn.close()


def get_recent_satellite_logs(latitude, longitude, jours=15):
    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM SatelliteDataLogs
           WHERE latitude = ? AND longitude = ?
           ORDER BY date DESC LIMIT ?""",
        (latitude, longitude, jours),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
