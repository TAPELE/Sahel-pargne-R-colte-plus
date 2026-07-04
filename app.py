"""
SAHEL ÉPARGNE RÉCOLTE — MVP
Plateforme d'épargne agricole, tontine numérique et assurance indicielle
pour les agriculteurs de Maroua (Cameroun) et environs.

Lancement : streamlit run app.py
"""
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

import db
import satellite

# ---------------------------------------------------------------------------
# CONFIGURATION GÉNÉRALE
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Sahel Épargne Récolte",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

MAROUA_LAT, MAROUA_LON = 10.591, 14.315  # Coordonnées de Maroua, Cameroun

# Palette pan-africaine (vert / or / rouge)
VERT = "#00853F"
OR = "#FCD116"
ROUGE = "#CE1126"
VERT_FONCE = "#00512A"
FOND = "#F7F3E9"

CUSTOM_CSS = f"""
<style>
    .stApp {{ background-color: {FOND}; }}
    section[data-testid="stSidebar"] {{
        background-color: {VERT_FONCE};
    }}
    section[data-testid="stSidebar"] * {{ color: white !important; }}
    div.stButton > button {{
        background-color: {VERT};
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
    }}
    div.stButton > button:hover {{
        background-color: {VERT_FONCE};
        color: {OR};
    }}
    .carte {{
        background-color: white;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        border-left: 6px solid {VERT};
        margin-bottom: 1rem;
        box-shadow: 0 1px 4px rgba(0,0,0,0.08);
    }}
    .carte-alerte {{ border-left: 6px solid {ROUGE}; }}
    .carte-or {{ border-left: 6px solid {OR}; }}
    .badge-risque-normal {{ color: {VERT}; font-weight: 700; }}
    .badge-risque-alerte {{ color: #B8860B; font-weight: 700; }}
    .badge-risque-critique {{ color: {ROUGE}; font-weight: 700; }}
    h1, h2, h3 {{ color: {VERT_FONCE}; }}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

db.init_db()

# ---------------------------------------------------------------------------
# ÉTAT DE SESSION
# ---------------------------------------------------------------------------
if "user" not in st.session_state:
    st.session_state.user = None


def fcfa(montant):
    return f"{montant:,.0f} FCFA".replace(",", " ")


# ---------------------------------------------------------------------------
# ÉCRAN DE CONNEXION / INSCRIPTION
# ---------------------------------------------------------------------------
def ecran_authentification():
    st.markdown(
        f"<h1 style='text-align:center;'>🌾 Sahel Épargne Récolte</h1>"
        f"<p style='text-align:center; color:{VERT_FONCE}; font-size:1.1rem;'>"
        f"Épargne agricole · Tontine numérique · Assurance récolte — Maroua, Cameroun</p>",
        unsafe_allow_html=True,
    )
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Se connecter")
        phone = st.text_input("Numéro de téléphone", key="login_phone", placeholder="6XX XX XX XX")
        pin = st.text_input("Code PIN", key="login_pin", type="password", max_chars=6)
        if st.button("Connexion", key="btn_login"):
            user = db.authenticate(phone.strip(), pin.strip())
            if user:
                st.session_state.user = user
                st.rerun()
            else:
                st.error("Numéro ou code PIN incorrect.")

    with col2:
        st.subheader("Créer un compte")
        nom = st.text_input("Nom complet", key="reg_nom")
        phone_r = st.text_input("Numéro de téléphone", key="reg_phone", placeholder="6XX XX XX XX")
        quartier = st.selectbox(
            "Quartier / Village",
            ["Domayo", "Kongola", "Doualaré", "Djarengol", "Founangué", "Palar", "Autre"],
        )
        pin_r = st.text_input("Choisir un code PIN (4 chiffres)", key="reg_pin", type="password", max_chars=6)
        if st.button("Créer mon compte", key="btn_register"):
            if not (nom and phone_r and pin_r):
                st.warning("Merci de remplir tous les champs.")
            else:
                ok, msg = db.create_user(phone_r.strip(), nom.strip(), pin_r.strip(), quartier)
                if ok:
                    st.success(msg + " Vous pouvez maintenant vous connecter.")
                else:
                    st.error(msg)

    st.info(
        "💡 Compte de démonstration : téléphone **699000001**, PIN **1234** "
        "(créé automatiquement au premier lancement)."
    )


# ---------------------------------------------------------------------------
# TABLEAU DE BORD / ACCUEIL
# ---------------------------------------------------------------------------
def page_accueil():
    user = st.session_state.user
    st.markdown(f"## 👋 Bonjour, {user['nom']}")
    st.caption(f"{user['quartier']} · Score de confiance : {user['score_confiance']}/100")

    pockets = db.get_pockets_for_user(user["id"])
    total_epargne = sum(p["solde"] for p in pockets)
    groups = db.get_groups_for_user(user["id"])
    contracts = db.get_contracts_for_user(user["id"])

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f"<div class='carte'><h4>💰 Épargne totale</h4>"
            f"<h2>{fcfa(total_epargne)}</h2>"
            f"<p>{len(pockets)} panier(s) actif(s)</p></div>",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"<div class='carte carte-or'><h4>🤝 Tontines</h4>"
            f"<h2>{len(groups)}</h2>"
            f"<p>Groupe(s) rejoint(s)</p></div>",
            unsafe_allow_html=True,
        )
    with c3:
        actifs = [c for c in contracts if c["statut"] == "actif"]
        st.markdown(
            f"<div class='carte'><h4>🛡️ Assurance</h4>"
            f"<h2>{len(actifs)}</h2>"
            f"<p>Contrat(s) actif(s)</p></div>",
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.subheader("📢 Alertes récentes")
    declenches = [c for c in contracts if c["statut"] == "declenche"]
    if declenches:
        for c in declenches:
            action_txt = (
                "restructuration de votre échéance (report de paiement)"
                if c["action_declenchee"] == "restructuration"
                else "annulation de votre dette + versement de l'indemnité"
            )
            st.markdown(
                f"<div class='carte carte-alerte'>⚠️ Notre système satellite a détecté un risque climatique "
                f"sur votre parcelle le {c['date_declenchement'][:10]}. "
                f"Action déclenchée : <b>{action_txt}</b>.</div>",
                unsafe_allow_html=True,
            )
    else:
        st.write("Aucune alerte pour le moment. Vos parcelles sont sous surveillance satellite quotidienne.")


# ---------------------------------------------------------------------------
# MODULE ÉPARGNE AGRICOLE
# ---------------------------------------------------------------------------
def page_epargne():
    user = st.session_state.user
    st.markdown("## 💰 Sahel Épargne — Épargne Agricole")
    st.caption(
        "Épargnez chaque semaine. Au bout de 90 jours, convertissez votre solde "
        "en Panier Agricole (semences + engrais) ou en crédit complémentaire (30% du montant épargné)."
    )

    tab1, tab2 = st.tabs(["Mes paniers d'épargne", "Ouvrir un nouveau panier"])

    with tab1:
        pockets = db.get_pockets_for_user(user["id"])
        if not pockets:
            st.info("Vous n'avez encore aucun panier d'épargne. Ouvrez-en un dans l'onglet suivant.")
        for p in pockets:
            date_maturite = datetime.fromisoformat(p["date_maturite"])
            jours_restants = (date_maturite - datetime.now()).days
            statut_txt = {
                "actif": f"🟢 Actif — maturité dans {max(jours_restants, 0)} jour(s)",
                "mature": "🟡 Mature — prêt à convertir",
                "converti": f"✅ Converti ({p['type_conversion']})",
            }.get(p["statut"], p["statut"])

            with st.container():
                st.markdown(
                    f"<div class='carte'><h4>Panier #{p['id']} — {fcfa(p['montant_hebdo'])}/semaine</h4>"
                    f"<p>Solde actuel : <b>{fcfa(p['solde'])}</b><br>{statut_txt}</p></div>",
                    unsafe_allow_html=True,
                )
                col1, col2, col3 = st.columns(3)
                with col1:
                    if p["statut"] == "actif":
                        montant_depot = st.number_input(
                            "Montant du dépôt (FCFA)", min_value=100, step=100,
                            value=p["montant_hebdo"], key=f"depot_{p['id']}"
                        )
                with col2:
                    if p["statut"] == "actif":
                        if st.button("Déposer via Mobile Money", key=f"btn_depot_{p['id']}"):
                            db.deposit_to_pocket(p["id"], montant_depot)
                            st.success(f"Dépôt de {fcfa(montant_depot)} enregistré !")
                            st.rerun()
                with col3:
                    if jours_restants <= 0 and p["statut"] == "actif":
                        if st.button("🎁 Convertir en Panier Agricole", key=f"btn_panier_{p['id']}"):
                            db.mature_pocket(p["id"], "panier_agricole")
                            st.success("Converti en Panier Agricole (semences + engrais) !")
                            st.rerun()
                        if st.button(
                            f"💳 Convertir en crédit (+{int(p['solde']*0.3)} FCFA)",
                            key=f"btn_credit_{p['id']}",
                        ):
                            db.mature_pocket(p["id"], "credit")
                            st.success(f"Crédit complémentaire de {fcfa(p['solde']*0.3)} accordé !")
                            st.rerun()

                with st.expander("Historique des dépôts"):
                    deps = db.get_deposits_for_pocket(p["id"])
                    if deps:
                        df = pd.DataFrame(deps)[["date_depot", "montant", "mode_paiement"]]
                        st.dataframe(df, use_container_width=True, hide_index=True)
                    else:
                        st.write("Aucun dépôt encore.")

    with tab2:
        st.write("Choisissez votre rythme d'épargne hebdomadaire :")
        montant = st.radio("Montant hebdomadaire", [500, 1000, 2000], horizontal=True, key="montant_nouveau")
        jours = st.slider("Durée avant maturité (jours)", 30, 180, 90, step=10)
        if st.button("Ouvrir ce panier d'épargne"):
            db.create_saving_pocket(user["id"], montant, jours)
            st.success("Nouveau panier d'épargne ouvert !")
            st.rerun()


# ---------------------------------------------------------------------------
# MODULE TONTINE NUMÉRIQUE
# ---------------------------------------------------------------------------
def page_tontine():
    user = st.session_state.user
    st.markdown("## 🤝 Groupe d'Épargne — Tontine Numérique")
    st.caption("Groupes de 20 à 50 membres géolocalisés. Rotation automatique de la cagnotte.")

    tab1, tab2, tab3 = st.tabs(["Mes groupes", "Rejoindre / créer un groupe", "Tous les groupes"])

    with tab1:
        groups = db.get_groups_for_user(user["id"])
        if not groups:
            st.info("Vous ne participez à aucun groupe pour le moment.")
        for g in groups:
            st.markdown(
                f"<div class='carte carte-or'><h4>{g['nom']}</h4>"
                f"<p>{g['quartier']} · Cotisation {g['frequence']} de {fcfa(g['montant_cotisation'])}</p></div>",
                unsafe_allow_html=True,
            )
            members = db.get_members_for_group(g["id"])
            with st.expander(f"Voir les {len(members)} membre(s) et le score de confiance"):
                df = pd.DataFrame(members)[["nom", "ordre_rotation", "score_confiance", "a_recu_cagnotte"]]
                df.columns = ["Nom", "Ordre rotation", "Score confiance", "A reçu cagnotte"]
                st.dataframe(df, use_container_width=True, hide_index=True)

            cycle = db.get_active_cycle(g["id"])
            if not cycle:
                if st.button(f"Démarrer un nouveau cycle — {g['nom']}", key=f"start_{g['id']}"):
                    db.start_new_cycle(g["id"])
                    st.rerun()
            else:
                beneficiaire = db.get_user_by_id(cycle["beneficiaire_user_id"]) if cycle["beneficiaire_user_id"] else None
                st.write(
                    f"**Cycle #{cycle['cycle_number']}** en cours — "
                    f"Bénéficiaire prévu : **{beneficiaire['nom'] if beneficiaire else 'Non défini'}**"
                )
                cotisations = db.get_cotisations_for_cycle(cycle["id"])
                deja_cotise = any(c["user_id"] == user["id"] for c in cotisations)

                colA, colB = st.columns(2)
                with colA:
                    if not deja_cotise:
                        if st.button(f"Cotiser {fcfa(g['montant_cotisation'])} via Mobile Money", key=f"cotise_{g['id']}"):
                            db.cotiser(cycle["id"], user["id"], g["montant_cotisation"])
                            st.success("Cotisation enregistrée ! +2 points de confiance.")
                            st.rerun()
                    else:
                        st.write("✅ Vous avez déjà cotisé pour ce cycle.")
                with colB:
                    montant_total = sum(c["montant"] for c in cotisations)
                    st.metric("Cagnotte actuelle", fcfa(montant_total))

                if user["id"] == g["chef_user_id"] and beneficiaire:
                    if st.button(f"Clôturer le cycle et verser la cagnotte à {beneficiaire['nom']}", key=f"close_{g['id']}"):
                        db.close_cycle(cycle["id"], g["id"], beneficiaire["id"])
                        st.success(f"Cagnotte de {fcfa(montant_total)} versée à {beneficiaire['nom']} via Mobile Money.")
                        st.rerun()

    with tab2:
        st.subheader("Créer un nouveau groupe")
        nom_g = st.text_input("Nom du groupe", placeholder="Ex: Tontine Femmes de Domayo")
        quartier_g = st.selectbox(
            "Quartier", ["Domayo", "Kongola", "Doualaré", "Djarengol", "Founangué", "Palar", "Autre"], key="quartier_g"
        )
        freq_g = st.radio("Fréquence de cotisation", ["hebdomadaire", "mensuelle"], horizontal=True)
        montant_g = st.number_input("Montant de la cotisation (FCFA)", min_value=500, step=500, value=2000)
        if st.button("Créer le groupe (je deviens chef de groupe)"):
            gid = db.create_group(nom_g, quartier_g, freq_g, montant_g, user["id"])
            st.success(f"Groupe '{nom_g}' créé ! Vous êtes le chef de groupe.")
            st.rerun()

        st.markdown("---")
        st.subheader("Rejoindre un groupe existant")
        tous = db.get_all_groups()
        mes_ids = {g["id"] for g in db.get_groups_for_user(user["id"])}
        dispo = [g for g in tous if g["id"] not in mes_ids]
        if dispo:
            choix = st.selectbox("Choisir un groupe", dispo, format_func=lambda g: f"{g['nom']} ({g['quartier']})")
            if st.button("Rejoindre ce groupe"):
                ok = db.add_member_to_group(choix["id"], user["id"])
                if ok:
                    st.success(f"Vous avez rejoint {choix['nom']} !")
                    st.rerun()
                else:
                    st.warning("Vous êtes déjà membre de ce groupe.")
        else:
            st.write("Aucun autre groupe disponible pour le moment.")

    with tab3:
        tous = db.get_all_groups()
        if tous:
            df = pd.DataFrame(tous)[["nom", "quartier", "frequence", "montant_cotisation"]]
            df.columns = ["Nom", "Quartier", "Fréquence", "Cotisation (FCFA)"]
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.write("Aucun groupe créé pour le moment.")


# ---------------------------------------------------------------------------
# MODULE ASSURANCE INDICIELLE
# ---------------------------------------------------------------------------
def page_assurance():
    user = st.session_state.user
    st.markdown("## 🛡️ Sahel Assurance Récolte — Assurance Indicielle")
    st.caption(
        "Prime de 500 à 2000 FCFA/mois. Déclenchement automatique basé sur des données "
        "satellites simulées (humidité du sol, précipitations) sur votre parcelle."
    )

    tab1, tab2 = st.tabs(["Mes contrats", "Souscrire un contrat"])

    with tab1:
        contracts = db.get_contracts_for_user(user["id"])
        if not contracts:
            st.info("Vous n'avez aucun contrat d'assurance. Souscrivez-en un dans l'onglet suivant.")
        for c in contracts:
            couleur = "carte-alerte" if c["statut"] == "declenche" else "carte"
            st.markdown(
                f"<div class='carte {couleur}'><h4>Contrat #{c['id']} — {fcfa(c['prime_mensuelle'])}/mois</h4>"
                f"<p>Parcelle : {c['latitude']:.3f}, {c['longitude']:.3f}<br>"
                f"Prime totale versée : {fcfa(c['solde_prime_paye'])}<br>"
                f"Statut : <b>{c['statut']}</b></p></div>",
                unsafe_allow_html=True,
            )
            col1, col2 = st.columns(2)
            with col1:
                if c["statut"] == "actif" and st.button(f"Payer la prime mensuelle ({fcfa(c['prime_mensuelle'])})", key=f"pay_{c['id']}"):
                    db.pay_premium(c["id"], c["prime_mensuelle"])
                    st.success("Prime payée via Mobile Money.")
                    st.rerun()
            with col2:
                if st.button("🛰️ Vérifier le risque climatique (CheckWeatherRisk)", key=f"check_{c['id']}"):
                    resultat = satellite.check_weather_risk(c["latitude"], c["longitude"])
                    afficher_resultat_risque(resultat, c)

    with tab2:
        prime = st.radio("Prime mensuelle", [500, 1000, 1500, 2000], horizontal=True)
        st.write("📍 Localisation de la parcelle (par défaut : région de Maroua)")
        lat = st.number_input("Latitude", value=MAROUA_LAT, format="%.4f")
        lon = st.number_input("Longitude", value=MAROUA_LON, format="%.4f")
        if st.button("Souscrire au contrat d'assurance"):
            db.create_insurance_contract(user["id"], prime, lat, lon)
            st.success("Contrat d'assurance souscrit avec succès !")
            st.rerun()


def afficher_resultat_risque(resultat, contract):
    if resultat["risque_detecte"]:
        st.error(
            f"⚠️ SEUIL CRITIQUE DÉTECTÉ — {resultat['type_evenement'].upper()} "
            f"pendant {resultat['jours_consecutifs_critiques']} jours consécutifs."
        )
        action = resultat["recommandation"]
        action_txt = "Restructuration du prêt (report d'échéance)" if action == "restructuration" else "Annulation de la dette + versement de l'indemnité"
        st.warning(f"Action IA recommandée : **{action_txt}**")
        if st.button("✅ Appliquer l'action et notifier l'agriculteur", key=f"apply_{contract['id']}"):
            db.trigger_insurance(contract["id"], action)
            st.success("Action appliquée. L'agriculteur a été notifié via WhatsApp/SMS.")
            st.rerun()
    else:
        st.success(
            f"✅ Aucun seuil critique atteint. "
            f"({resultat['jours_consecutifs_critiques']}/{satellite.JOURS_CONSECUTIFS_DECLENCHEUR} jours critiques consécutifs)"
        )
    with st.expander("Voir les données satellites brutes (15 derniers jours)"):
        if resultat["details"]:
            df = pd.DataFrame(resultat["details"])[["date", "humidite_sol", "precipitation_mm", "niveau_risque"]]
            df.columns = ["Date", "Humidité sol (%)", "Précipitation (mm)", "Niveau de risque"]
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.write("Aucune donnée satellite disponible pour cette parcelle. Utilisez la page Simulation pour en générer.")


# ---------------------------------------------------------------------------
# PAGE SIMULATION SATELLITE (DÉMO / ADMINISTRATION)
# ---------------------------------------------------------------------------
def page_simulation():
    st.markdown("## 📡 Simulation des Données Satellites (Démo)")
    st.caption(
        "En production, ce module interrogerait quotidiennement une API satellite "
        "(Copernicus / NASA POWER / NOAA) pour la zone de Maroua. Ici, générez un "
        "historique simulé pour tester la logique de déclenchement de l'assurance."
    )

    col1, col2 = st.columns(2)
    with col1:
        lat = st.number_input("Latitude de la parcelle", value=MAROUA_LAT, format="%.4f", key="sim_lat")
        lon = st.number_input("Longitude de la parcelle", value=MAROUA_LON, format="%.4f", key="sim_lon")
    with col2:
        scenario = st.selectbox(
            "Scénario climatique",
            ["normal", "secheresse", "inondation"],
            format_func=lambda s: {"normal": "Conditions normales", "secheresse": "Sécheresse prolongée", "inondation": "Inondation"}[s],
        )
        jours = st.slider("Nombre de jours d'historique à générer", 15, 60, 30)

    if st.button("🛰️ Générer l'historique satellite simulé"):
        satellite.generate_history(lat, lon, jours=jours, scenario=scenario, scenario_derniers_jours=15)
        st.success(f"{jours} jours de données générés pour ({lat:.4f}, {lon:.4f}) — scénario : {scenario}.")

    logs = db.get_recent_satellite_logs(lat, lon, jours=jours)
    if logs:
        df = pd.DataFrame(logs).sort_values("date")
        st.line_chart(df.set_index("date")[["humidite_sol", "precipitation_mm"]])
        st.dataframe(
            df[["date", "humidite_sol", "precipitation_mm", "niveau_risque"]]
            .rename(columns={"date": "Date", "humidite_sol": "Humidité sol (%)",
                              "precipitation_mm": "Précipitation (mm)", "niveau_risque": "Niveau de risque"})
            .sort_values("Date", ascending=False),
            use_container_width=True, hide_index=True,
        )

    st.markdown("---")
    st.subheader("Vérifier tous les contrats actifs")
    if st.button("🔍 Lancer CheckWeatherRisk sur tous les contrats actifs"):
        contracts = db.get_all_active_contracts()
        if not contracts:
            st.info("Aucun contrat actif.")
        for c in contracts:
            res = satellite.check_weather_risk(c["latitude"], c["longitude"])
            user_c = db.get_user_by_id(c["user_id"])
            if res["risque_detecte"]:
                st.error(f"Contrat #{c['id']} ({user_c['nom']}) : risque {res['type_evenement']} détecté → {res['recommandation']}")
            else:
                st.write(f"Contrat #{c['id']} ({user_c['nom']}) : aucun risque détecté.")


# ---------------------------------------------------------------------------
# NAVIGATION PRINCIPALE
# ---------------------------------------------------------------------------
def ensure_demo_account():
    if not db.authenticate("699000001", "1234"):
        db.create_user("699000001", "Jean Mahamat (démo)", "1234", "Domayo")


def main():
    ensure_demo_account()

    if st.session_state.user is None:
        ecran_authentification()
        return

    with st.sidebar:
        st.markdown(f"### 🌾 Sahel Épargne Récolte")
        st.write(f"**{st.session_state.user['nom']}**")
        st.write(f"📞 {st.session_state.user['phone']}")
        page = st.radio(
            "Navigation",
            ["🏠 Accueil", "💰 Épargne Agricole", "🤝 Tontine Numérique", "🛡️ Assurance Récolte", "📡 Simulation Satellite"],
        )
        st.markdown("---")
        if st.button("Se déconnecter"):
            st.session_state.user = None
            st.rerun()

    if page == "🏠 Accueil":
        page_accueil()
    elif page == "💰 Épargne Agricole":
        page_epargne()
    elif page == "🤝 Tontine Numérique":
        page_tontine()
    elif page == "🛡️ Assurance Récolte":
        page_assurance()
    elif page == "📡 Simulation Satellite":
        page_simulation()


if __name__ == "__main__":
    main()
