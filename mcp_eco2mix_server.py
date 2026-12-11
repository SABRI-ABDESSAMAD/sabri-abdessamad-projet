"""Serveur MCP éCO2mix — expose le dataset électricité régionale via des tools.

Chaque tool retourne une chaîne de caractères (str) : c'est le texte que l'agent
LLM lira comme observation. Aucun DataFrame ni objet n'est renvoyé.
"""
import os

import pandas as pd
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Eco2mixServer")

# Chemin relatif au fichier serveur (jamais un chemin absolu en dur)
CSV_PATH = os.path.join(os.path.dirname(__file__), "data", "eco2mix_regional.csv")

# Filières de production présentes dans le dataset (colonnes en MW)
FILIERES = ["Nucléaire", "Eolien", "Solaire", "Hydraulique", "Thermique", "Bioénergies"]


def load() -> pd.DataFrame:
    """Charge le CSV et applique le nettoyage documenté dans le notebook."""
    df = pd.read_csv(CSV_PATH, sep=";")
    # 'Column 30' est une colonne vide produite par un séparateur final du CSV
    df = df.drop(columns=["Column 30"], errors="ignore")
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    for col in ["Consommation (MW)"] + [f"{f} (MW)" for f in FILIERES]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def _trouver_region(df: pd.DataFrame, region: str) -> str:
    """Résout un nom de région approximatif vers le nom exact du dataset."""
    regions = sorted(df["Région"].dropna().unique())
    r = region.strip().lower()
    for x in regions:
        if x.lower() == r:
            return x
    for x in regions:
        if r in x.lower() or x.lower() in r:
            return x
    return ""


@mcp.tool()
def describe_dataset() -> str:
    """Aperçu général du dataset éCO2mix : volume, période, régions, colonnes.
    À utiliser EN PREMIER pour découvrir le jeu de données."""
    try:
        df = load()
    except Exception as e:
        return f"Erreur de chargement du dataset : {e}"
    regions = sorted(df["Région"].dropna().unique())
    # Top-3 des consommatrices : donne à l'agent des chiffres réels dès le 1er
    # appel (sinon le LLM répond de mémoire et invente des valeurs).
    top3 = df.groupby("Région")["Consommation (MW)"].mean().nlargest(3)
    top = ", ".join(f"{r} ({v:.0f} MW)" for r, v in top3.items())
    return (
        f"Dataset éCO2mix : {df.shape[0]} mesures × {df.shape[1]} colonnes.\n"
        f"Période : {df['Date'].min().date()} → {df['Date'].max().date()} "
        f"(pas de 30 min, données consolidées).\n"
        f"Régions ({len(regions)}) : {', '.join(regions)}.\n"
        f"Régions les plus consommatrices : {top}.\n"
        f"Colonnes énergie (MW) : Consommation, {', '.join(FILIERES)}, "
        f"Pompage, Ech. physiques."
    )


@mcp.tool()
def consommation_region(region: str = "") -> str:
    """Statistiques de consommation (moyenne, min, max en MW) pour une région.
    Args:
        region: nom exact ou partiel de la région (ex. 'Occitanie').
    """
    df = load()
    col = "Consommation (MW)"
    if not region:
        moy = df.groupby("Région")[col].mean().sort_values(ascending=False)
        lignes = "\n".join(f"  - {r} : {v:.0f} MW" for r, v in moy.items())
        return "Consommation moyenne par région :\n" + lignes
    nom = _trouver_region(df, region)
    if not nom:
        dispo = ", ".join(sorted(df["Région"].dropna().unique()))
        return f"Région '{region}' introuvable. Utilise un de ces noms : {dispo}"
    s = df.loc[df["Région"] == nom, col].dropna()
    if s.empty:
        return f"Aucune mesure de consommation pour {nom}."
    return (
        f"Consommation — {nom} ({len(s)} mesures) :\n"
        f"  moyenne = {s.mean():.0f} MW, min = {s.min():.0f} MW, "
        f"max = {s.max():.0f} MW"
    )


@mcp.tool()
def mix_energetique(region: str = "") -> str:
    """Production moyenne par filière (MW) et part en % du mix.
    Sans argument : moyenne toutes régions (national).
    Args:
        region: nom exact ou partiel de la région, vide = national.
    """
    df = load()
    if region:
        nom = _trouver_region(df, region)
        if not nom:
            dispo = ", ".join(sorted(df["Région"].dropna().unique()))
            return f"Région '{region}' introuvable. Utilise : {dispo}"
        df = df[df["Région"] == nom]
        titre = nom
    else:
        titre = "France entière (moyenne des régions)"
    moyennes = {}
    total = 0.0
    for f in FILIERES:
        v = df[f"{f} (MW)"].dropna().mean()
        if pd.notna(v) and v > 0:
            moyennes[f] = v
            total += v
    if not moyennes:
        return f"Aucune donnée de production pour {titre}."
    lignes = "\n".join(
        f"  - {f} : {v:.0f} MW ({100 * v / total:.1f}%)"
        for f, v in sorted(moyennes.items(), key=lambda kv: -kv[1])
    )
    return f"Mix énergétique — {titre} :\n{lignes}"


@mcp.tool()
def evolution_consommation(region: str = "") -> str:
    """Consommation moyenne par jour et tendance (hausse/baisse) pour une région.
    Args:
        region: nom exact ou partiel de la région ; vide = total national.
    """
    df = load()
    titre = "national (toutes régions)"
    if region:
        nom = _trouver_region(df, region)
        if not nom:
            dispo = ", ".join(sorted(df["Région"].dropna().unique()))
            return f"Région '{region}' introuvable. Utilise : {dispo}"
        df = df[df["Région"] == nom]
        titre = nom
    par_jour = df.groupby("Date")["Consommation (MW)"].sum().dropna()
    if par_jour.empty:
        return f"Aucune donnée pour {titre}."
    debut = par_jour.head(7).mean()
    fin = par_jour.tail(7).mean()
    tendance = "hausse" if fin > debut else "baisse"
    return (
        f"Évolution de la consommation — {titre} :\n"
        f"  1ère semaine : {debut:,.0f} MW/jour en moyenne\n"
        f"  dernière semaine : {fin:,.0f} MW/jour en moyenne\n"
        f"  tendance : {tendance} ({100 * (fin - debut) / debut:+.1f}%),\n"
        f"  pic = {par_jour.max():,.0f} MW le {par_jour.idxmax().date()}"
    )


if __name__ == "__main__":
    mcp.run()
