# Assistant d'analyse de données ouvertes — éCO2mix

Mini-projet du cours **Agentic DataViz** (M2 I2A — AMMI).
Auteur : SABRI ABDESSAMAD — décembre 2026.

Un assistant conversationnel qui répond en français à des questions sur la
**consommation et la production d'électricité par région française**, en
appelant des tools exposés par un serveur MCP, et qui peut générer un
dashboard Plotly dans une interface Streamlit.

## Dataset

**éCO2mix — données consolidées régionales** (RTE, portail open data ODRE).

- 20 000 lignes × 31 colonnes, pas de 30 minutes, 12 régions,
  période : 2026-07-28 → 2026-08-31.
- Licence Ouverte / Open Licence (ETALAB).
- Provenance, colonnes et limites détaillées dans `data/SOURCE.md`.

## Architecture

![Architecture](assets/architecture.png)

```
Utilisateur → Streamlit (app.py)
            → Agent ReAct LangGraph + MemorySaver (agent.py)
              ├── Serveur MCP (stdio) → 4 tools sur le dataset
              └── tool local make_dashboard (viz.py) → assets/dashboard.html
            → ChatOllama llama3.2:1b (Ollama local)
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `mcp_eco2mix_server.py` | Serveur FastMCP — 4 tools : `describe_dataset`, `consommation_region`, `mix_energetique`, `evolution_consommation` (chacun retourne une `str`) |
| `viz.py` | Tool local `make_dashboard` : figure Plotly 2 graphiques → `assets/dashboard.html` |
| `agent.py` | Agent ReAct + `MultiServerMCPClient` + `MemorySaver` + system prompt dédié ; `async def run_agent(question, thread_id) -> (reponse, etapes)` |
| `app.py` | Interface Streamlit : chat avec historique, étapes de l'agent, 2 graphiques d'aperçu + dashboard intégré |
| `notebooks/01_exploration.ipynb` | Notebook rendu : contexte, source, nettoyage, 3 graphiques, tests MCP/agent, dashboard, limites |
| `data/eco2mix_regional.csv` + `data/SOURCE.md` | Données + documentation de provenance |

## Installation

```bash
# 1) Environnement
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

# 2) LLM local : Ollama + modèle
#    installer Ollama (https://ollama.com) puis :
ollama pull llama3.2:1b
ollama serve
```

> **Choix du modèle** : `llama3.2:1b` (et non `llama3.2` standard) — modèle
> installé localement, suffisant pour le tool calling à `temperature=0`.
> `temperature=0` est indispensable : à température > 0, le modèle 1B récite
> parfois le schéma JSON du tool au lieu de l'appeler.

## Utilisation

```bash
# Interface Streamlit
python -m streamlit run app.py

# Serveur MCP seul (stdio — normalement lancé par l'agent)
python mcp_eco2mix_server.py
```

## Choix techniques

- **Tools → `str`** : un tool MCP communique par texte ; l'agent lit
  l'observation comme un message. Un DataFrame ne traverserait pas le canal stdio.
- **Transport stdio** : le serveur MCP est un sous-processus lancé par
  `MultiServerMCPClient` (`command=sys.executable` : garantit le même venv).
- **Fix Windows/Jupyter** : `sys.stderr` d'ipykernel n'a pas de `fileno()` →
  `agent.py` redirige le stderr des serveurs MCP vers `mcp_server_stderr.log`.
- **Mémoire** : `MemorySaver` + `thread_id` — un même thread conserve
  l'historique (questions de suivi type « Et pour l'Île-de-France ? »).
- **Grounding** : `describe_dataset` inclut le top-3 des consommatrices, car le
  modèle 1B répondait de mémoire (chiffres inventés) quand l'observation ne
  contenait que des noms (voir section 9 du notebook).

## Limites

- Fenêtre courte (été 2026), données consolidées, périmètre régional.
- Le modèle 1B peut ne déclencher qu'un seul appel pour une question composée —
  découper la question ou utiliser un modèle plus grand.
- Pas de vérification d'arguments côté agent : le tool `_trouver_region` fait
  une correspondance approximative et signale les noms valides.
