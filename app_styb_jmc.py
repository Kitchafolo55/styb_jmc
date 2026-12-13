import streamlit as st
import pandas as pd
import psycopg2
import urllib.parse
from datetime import datetime

st.set_page_config(page_title="SERVICE STYB-JMC | Gestion & Suivi", page_icon="🛠️", layout="wide")

# --- CONNEXION BASE DE DONNÉES SUPABASE (POSTGRESQL) ---
def get_connection():
    return psycopg2.connect(st.secrets["DB_URL"])

def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS operations (
            id SERIAL PRIMARY KEY,
            date_enregistrement TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            type_service TEXT NOT NULL,
            client_nom TEXT NOT NULL,
            client_contact TEXT NOT NULL,
            appareil_article TEXT NOT NULL,
            panne_details TEXT,
            montant_total NUMERIC(12, 2) DEFAULT 0,
            avance NUMERIC(12, 2) DEFAULT 0,
            reste_a_payer NUMERIC(12, 2) DEFAULT 0,
            statut TEXT DEFAULT 'En cours',
            agent_depot TEXT,
            agent_retrait TEXT,
            date_retrait TIMESTAMP
        );
    """)
    conn.commit()
    cur.close()
    conn.close()

try:
    init_db()
except Exception as e:
    st.error(f"Erreur de connexion à Supabase : {e}")
    st.stop()

# --- FONCTION DE NOTIFICATION WHATSAPP ---
def envoyer_notification(contact, message):
    numero_propre = "".join(filter(str.isdigit, str(contact)))
    if len(numero_propre) == 10:
        numero_propre = "225" + numero_propre
    texte_encode = urllib.parse.quote(message)
    base_url = "https:/" + "/wa.me/"
    return f"{base_url}{numero_propre}?text={texte_encode}"

# --- SYSTÈME DE CONNEXION EMPLOYÉ / DIRECTEUR ---
if "role" not in st.session_state:
    st.session_state["role"] = None
if "user_name" not in st.session_state:
    st.session_state["user_name"] = ""

if st.session_state["role"] is None:
    st.title("🔐 Connexion — SERVICE STYB-JMC")
    st.info("Identifiez-vous pour accéder à la plateforme de gestion.")
    with st.form("login_form"):
        nom_agent = st.text_input("Votre nom ou prénom (ex. Koné, Awa, Directeur)")
        mot_de_passe = st.text_input("Mot de passe", type="password")
        submit = st.form_submit_button("Se connecter", use_container_width=True)
        if submit:
            if not nom_agent.strip():
                st.warning("Veuillez entrer votre nom.")
            elif mot_de_passe == st.secrets.get("ADMIN_PASS", "admin2026"):
                st.session_state["role"] = "Directeur"
                st.session_state["user_name"] = nom_agent.strip()
                st.rerun()
            elif mot_de_passe == st.secrets.get("EMPLOYE_PASS", "employe123"):
                st.session_state["role"] = "Employé"
                st.session_state["user_name"] = nom_agent.strip()
                st.rerun()
            else:
                st.error("Mot de passe incorrect.")
    st.stop()

# --- BARRE LATÉRALE ---
st.sidebar.title("🛠️ SERVICE STYB-JMC")
st.sidebar.success(f"Connecté : *{st.session_state['user_name']}* ({st.session_state['role']})")
if st.sidebar.button("🚪 Se déconnecter"):
    st.session_state["role"] = None
    st.session_state["user_name"] = ""
    st.rerun()

# --- EN-TÊTE DE L'APPLICATION ---
st.title("🛠️ SERVICE STYB-JMC")
st.subheader("Plateforme de Gestion des Réparations, Ventes d'Accessoires & Suivi")

onglet_depot, onglet_retrait, onglet_base, onglet_bi = st.tabs([
    "➕ Nouvel Enregistrement (Dépôt / Vente)",
    "✅ Validation de Retrait",
    "📋 Base de Données & Suivi",
    "📊 Tableau de Bord (Data Analytics)"
])

# --- ONGLET 1 : ENREGISTREMENT AU DÉPÔT OU VENTE ---
with onglet_depot:
    st.markdown("### Enregistrer un client (Dépôt matériel ou Achat d'accessoire)")
    with st.form("form_depot", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            type_service = st.selectbox("Type d'opération", ["Réparation Matériel", "Vente d'Accessoire", "Maintenance / Logiciel"])
            client_nom = st.text_input("Nom & Prénoms du client")
            client_contact = st.text_input("Téléphone (WhatsApp)")
        with col2:
            appareil_article = st.text_input("Appareil ou Article (ex. iPhone 13, Chargeur, PC HP)")
            panne_details = st.text_area("Panne signalée ou Détails de l'article", height=80)

        col3, col4 = st.columns(2)
        with col3:
            montant_total = st.number_input("Montant Total (FCFA)", min_value=0, step=500)
        with col4:
            avance = st.number_input("Avance versée (FCFA)", min_value=0, step=500)

        valider = st.form_submit_button("💾 Enregistrer l'opération", use_container_width=True)
        if valider:
            if not client_nom.strip() or not client_contact.strip() or not appareil_article.strip():
                st.warning("Veuillez remplir au moins le nom, le téléphone et l'appareil/article.")
            elif avance > montant_total:
                st.error("L'avance ne peut pas dépasser le montant total.")
            else:
                reste = montant_total - avance
                statut = "Livré / Payé" if type_service == "Vente d'Accessoire" and reste == 0 else "En cours"
                conn = get_connection()
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO operations (type_service, client_nom, client_contact, appareil_article, panne_details, montant_total, avance, reste_a_payer, statut, agent_depot)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
                """, (type_service, client_nom.strip(), client_contact.strip(), appareil_article.strip(), panne_details.strip(), montant_total, avance, reste, statut, st.session_state["user_name"]))
                ticket_id = cur.fetchone()[0]
                conn.commit()
                cur.close()
                conn.close()

                st.success(f"✅ Enregistrement réussi ! Ticket N° *{ticket_id}* — Reste à payer : *{reste:,.0f} FCFA*.")
                msg = (
                    f"Bonjour {client_nom.strip()}, merci pour votre confiance chez SERVICE STYB-JMC.\n"
                    f"Ticket N°{ticket_id} | {type_service} : {appareil_article.strip()}\n"
                    f"Total : {montant_total:,.0f} FCFA | Avance : {avance:,.0f} FCFA | Reste : {reste:,.0f} FCFA."
                )
                lien_wa = envoyer_notification(client_contact, msg)
                st.markdown(f"📲 *[Envoyer le reçu au client sur WhatsApp]({lien_wa})*")

# --- ONGLET 2 : VALIDATION DE RETRAIT ---
with onglet_retrait:
    st.markdown("### Valider la sortie d'un appareil ou encaisser le solde")
    conn = get_connection()
    df_encours = pd.read_sql("SELECT * FROM operations WHERE statut != 'Retiré / Soldé' ORDER BY id DESC", conn)
    conn.close()

    if df_encours.empty:
        st.info("Aucun dossier en attente de retrait.")
    else:
        choix_dossier = {
            f"Ticket #{row['id']} — {row['client_nom']} ({row['appareil_article']}) | Reste : {row['reste_a_payer']:,.0f} FCFA": row
            for _, row in df_encours.iterrows()
        }
        sel = st.selectbox("Choisir le ticket client", list(choix_dossier.keys()))
        dossier = choix_dossier[sel]

        st.write(f"*Contact :* {dossier['client_contact']} | *Panne/Détails :* {dossier['panne_details']} | *Statut actuel :* {dossier['statut']}")
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("🔔 Notifier sur WhatsApp que l'appareil est prêt", use_container_width=True):
                conn = get_connection()
                cur = conn.cursor()
                cur.execute("UPDATE operations SET statut = 'Prêt pour retrait' WHERE id = %s", (int(dossier["id"]),))
                conn.commit()
                cur.close()
                conn.close()
                msg_pret = (
                    f"Bonjour {dossier['client_nom']}, votre appareil ({dossier['appareil_article']}) est prêt chez SERVICE STYB-JMC (Ticket N°{dossier['id']}). "
                    f"Reste à régler au retrait : {dossier['reste_a_payer']:,.0f} FCFA."
                )
                st.markdown(f"📲 *[Cliquer ici pour ouvrir WhatsApp et prévenir le client]({envoyer_notification(dossier['client_contact'], msg_pret)})*")

        with col_b:
            if st.button("✅ Confirmer le Retrait & Solde Payé", type="primary", use_container_width=True):
                conn = get_connection()
                cur = conn.cursor()
                cur.execute("""
                    UPDATE operations
                    SET statut = 'Retiré / Soldé', avance = montant_total, reste_a_payer = 0, agent_retrait = %s, date_retrait = CURRENT_TIMESTAMP
                    WHERE id = %s
                """, (st.session_state["user_name"], int(dossier["id"])))
                conn.commit()
                cur.close()
                conn.close()
                st.success(f"Ticket #{dossier['id']} marqué comme Retiré et Soldé !")
                st.rerun()

# --- ONGLET 3 : BASE DE DONNÉES & SUIVI ---
with onglet_base:
    st.markdown("### Historique complet des opérations")
    conn = get_connection()
    df_all = pd.read_sql("SELECT * FROM operations ORDER BY id DESC", conn)
    conn.close()

    recherche = st.text_input("🔍 Rechercher par nom, téléphone ou appareil")
    if recherche.strip() and not df_all.empty:
        mask = (
            df_all["client_nom"].str.contains(recherche, case=False, na=False) |
            df_all["client_contact"].str.contains(recherche, case=False, na=False) |
            df_all["appareil_article"].str.contains(recherche, case=False, na=False)
        )
        df_all = df_all[mask]

    st.dataframe(df_all, use_container_width=True)

# --- ONGLET 4 : TABLEAU DE BORD (DIRECTEUR UNIQUEMENT) ---
with onglet_bi:
    if st.session_state["role"] != "Directeur":
        st.warning("🔒 Cet onglet financier est réservé à la Direction.")
    else:
        st.markdown("### 📊 Indicateurs Financiers & Performance (SERVICE STYB-JMC)")
        conn = get_connection()
        df_bi = pd.read_sql("SELECT * FROM operations", conn)
        conn.close()

        if df_bi.empty:
            st.info("Aucune donnée disponible pour le moment.")
        else:
            ca_encaisse = df_bi["avance"].sum()
            reste_total = df_bi["reste_a_payer"].sum()
            nb_dossiers = len(df_bi)
            en_cours = len(df_bi[df_bi["statut"] != "Retiré / Soldé"])

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Recettes Encaissées", f"{ca_encaisse:,.0f} FCFA")
            c2.metric("Reste à Encaisser", f"{reste_total:,.0f} FCFA")
            c3.metric("Total Opérations", nb_dossiers)
            c4.metric("Dossiers en cours", en_cours)

            st.subheader("Répartition par Type de Service")
            st.bar_chart(df_bi.groupby("type_service")["avance"].sum())

            csv = df_bi.to_csv(index=False).encode("utf-8")
            st.download_button("📥 Télécharger le rapport complet (CSV / Excel)", data=csv, file_name="rapport_styb_jmc.csv", mime="text/csv")
