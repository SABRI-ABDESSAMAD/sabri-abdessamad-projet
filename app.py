"""Interface Streamlit — chat conversationnel sur le dataset éCO2mix.

Lancer : python -m streamlit run app.py
"""
import asyncio
import os

import pandas as pd
import plotly.express as px
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "data", "eco2mix_regional.csv")
DASH_PATH = os.path.join(BASE_DIR, "assets", "dashboard.html")
FILIERES = ["Nucléaire", "Eolien", "Solaire", "Hydraulique", "Thermique", "Bioénergies"]

st.set_page_config(page_title="Assistant éCO2mix", page_icon="⚡", layout="wide")
st.title("⚡ Assistant d'analyse éCO2mix")
st.caption(
    "Pose une question en français sur la consommation et la production "
    "d'électricité par région française (juillet–août 2026)."
)


@st.cache_data
def charger_donnees():
    df = pd.read_csv(CSV_PATH, sep=";")
    df = df.drop(columns=["Column 30"], errors="ignore")
    return df


# ── Barre latérale : 2 graphiques d'aperçu du dataset ────────────────────────
with st.sidebar:
    st.header("Aperçu du dataset")
    try:
        df = charger_donnees()
        conso = (
            df.groupby("Région")["Consommation (MW)"]
            .mean()
            .sort_values()
            .reset_index()
        )
        st.plotly_chart(
            px.bar(conso, x="Consommation (MW)", y="Région", orientation="h",
                   title="Consommation moyenne par région"),
            use_container_width=True,
        )
        mix = pd.DataFrame(
            {"filière": FILIERES,
             "MW": [df[f"{f} (MW)"].dropna().mean() for f in FILIERES]}
        ).dropna()
        st.plotly_chart(
            px.bar(mix, x="filière", y="MW", title="Mix énergétique national (MW moyen)",
                   color="filière"),
            use_container_width=True,
        )
    except Exception as e:
        st.error(f"Dataset illisible : {e}")

# ── Historique de conversation ────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("etapes"):
            with st.expander("🔍 Étapes de l'agent"):
                for e in m["etapes"]:
                    st.text(e)

# ── Boucle de chat ────────────────────────────────────────────────────────────
if question := st.chat_input("Ex : Quel est le mix énergétique de l'Occitanie ?"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            from agent import run_agent
            with st.spinner("L'agent réfléchit…"):
                reponse, etapes = asyncio.run(run_agent(question, "ui"))
        except Exception as e:
            reponse, etapes = None, []
            st.error(
                "L'agent est indisponible. Vérifie que `ollama serve` tourne "
                "et que le serveur MCP démarre. Détail : " + str(e)
            )
        if reponse:
            st.markdown(reponse)
            if etapes:
                with st.expander("🔍 Étapes de l'agent"):
                    for e in etapes:
                        st.text(e)
            # Si l'agent a généré le dashboard, on l'affiche dans la page
            if "dashboard" in reponse.lower() and os.path.exists(DASH_PATH):
                st.components.v1.html(
                    open(DASH_PATH, encoding="utf-8").read(),
                    height=600,
                    scrolling=True,
                )
            st.session_state.messages.append(
                {"role": "assistant", "content": reponse, "etapes": etapes}
            )
