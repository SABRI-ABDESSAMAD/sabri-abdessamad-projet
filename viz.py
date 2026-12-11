"""Tool de visualisation locale : dashboard Plotly à partir du dataset éCO2mix.

Contrairement aux tools du serveur MCP (processus séparé), make_dashboard est un
@tool LangChain exécuté dans le même processus que l'agent : il peut donc créer
des fichiers HTML directement sur disque.
"""
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from langchain_core.tools import tool
from plotly.subplots import make_subplots

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "data", "eco2mix_regional.csv")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

FILIERES = ["Nucléaire", "Eolien", "Solaire", "Hydraulique", "Thermique", "Bioénergies"]


def _load() -> pd.DataFrame:
    """Charge le CSV avec le même nettoyage que le serveur MCP."""
    df = pd.read_csv(CSV_PATH, sep=";")
    df = df.drop(columns=["Column 30"], errors="ignore")
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    for col in ["Consommation (MW)"] + [f"{f} (MW)" for f in FILIERES]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def _trouver_region(df: pd.DataFrame, region: str) -> str:
    regions = sorted(df["Région"].dropna().unique())
    r = region.strip().lower()
    for x in regions:
        if x.lower() == r:
            return x
    for x in regions:
        if r in x.lower() or x.lower() in r:
            return x
    return ""


@tool
def make_dashboard(region: str = "") -> str:
    """Génère un dashboard HTML avec 2 graphiques côte à côte :
    consommation moyenne par région (bar) et mix énergétique (bar).
    Args:
        region: nom de région pour colorer la barre correspondante ; vide = toutes.
    """
    try:
        df = _load()
    except Exception as e:
        return f"Erreur de chargement du dataset : {e}"

    # Graphique 1 : consommation moyenne par région
    conso = (
        df.groupby("Région")["Consommation (MW)"]
        .mean()
        .sort_values()
        .reset_index()
    )
    focus = _trouver_region(df, region) if region else ""
    couleurs = ["#e74c3c" if r == focus else "#2e86c1" for r in conso["Région"]]

    # Graphique 2 : mix énergétique moyen (région choisie ou national)
    dff = df[df["Région"] == focus] if focus else df
    titre_mix = focus if focus else "France (moyenne des régions)"
    mix = pd.DataFrame(
        {
            "filière": FILIERES,
            "MW": [dff[f"{f} (MW)"].dropna().mean() for f in FILIERES],
        }
    ).dropna()

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=[
            "Consommation moyenne par région (MW)",
            f"Mix énergétique moyen — {titre_mix} (MW)",
        ],
        horizontal_spacing=0.12,
    )
    fig.add_trace(
        go.Bar(
            x=conso["Consommation (MW)"],
            y=conso["Région"],
            orientation="h",
            marker_color=couleurs,
            name="Consommation",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=mix["filière"],
            y=mix["MW"],
            marker_color="#27ae60",
            name="Production moyenne",
        ),
        row=1,
        col=2,
    )
    fig.update_layout(
        title_text="Tableau de bord éCO2mix",
        height=520,
        showlegend=False,
        template="plotly_white",
    )

    os.makedirs(ASSETS_DIR, exist_ok=True)
    out = os.path.join(ASSETS_DIR, "dashboard.html")
    fig.write_html(out)
    resume = (
        f"Dashboard sauvegardé : {out} "
        f"(conso moyenne max : {conso.iloc[-1]['Région']} "
        f"{conso.iloc[-1]['Consommation (MW)']:.0f} MW)"
    )
    return resume
