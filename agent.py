"""Agent ReAct LangGraph : langage naturel → tools MCP éCO2mix + tool local viz.

Architecture :
    question (français)
        → ChatOllama (llama3.2:1b) décide quel tool appeler
        → tools du serveur MCP (processus séparé, stdio) pour les chiffres
        → tool local make_dashboard (viz.py) pour produire le dashboard HTML
        → MemorySaver conserve l'historique par thread_id (questions de suivi)
"""
import os
import sys

# Sous Windows + Jupyter, sys.stderr (ipykernel) n'a pas de fileno() : le SDK MCP
# ne peut alors pas lancer le sous-processus du serveur en transport stdio.
# On redirige le stderr des serveurs MCP vers un fichier réel.
import mcp.client.stdio as _mcp_stdio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_MCP_ERRLOG = open(os.path.join(BASE_DIR, "mcp_server_stderr.log"), "a", encoding="utf-8")
_mcp_stdio.stdio_client.__wrapped__.__defaults__ = (_MCP_ERRLOG,)

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from viz import make_dashboard

SERVER_PATH = os.path.join(BASE_DIR, "mcp_eco2mix_server.py")

# llama3.2:1b (seul modèle llama3.2 installé localement) — temperature=0 est
# indispensable : à température 1.0, le 1B écrit le schéma JSON des tools au
# lieu de les appeler. num_predict borne les réponses (anti génération infinie).
llm = ChatOllama(model="llama3.2:1b", temperature=0, num_predict=512, num_ctx=8192)

SYSTEM_PROMPT = (
    "Tu es un assistant d'analyse énergétique francophone. Tu réponds à des "
    "questions sur le dataset éCO2mix (production et consommation d'électricité "
    "par région française, pas de 30 minutes, juillet-août 2026). "
    "RÈGLES STRICTES : "
    "1) Réponds toujours en français, en 2-3 phrases maximum. "
    "2) N'invente JAMAIS de chiffre : obtiens-les en appelant les tools. "
    "3) Ordre conseillé : describe_dataset pour découvrir → tools d'analyse "
    "(consommation_region, mix_energetique, evolution_consommation) → "
    "make_dashboard SEULEMENT si l'utilisateur demande un graphique/dashboard. "
    "4) Si la question sort du sujet du dataset, dis-le clairement. "
    "5) Quand un fichier est sauvegardé, termine par 'Fichier généré : <nom>' "
    "sans ajouter de tableau ni de statistiques."
)

# Mémoire partagée : même thread_id = même conversation (questions de suivi)
_MEMORY = MemorySaver()


async def run_agent(question: str, thread_id: str = "default") -> tuple[str, list]:
    """Interroge l'agent et retourne (réponse finale, liste des étapes).

    Étapes = appels de tools observés + début de chaque observation,
    pour rendre la boucle ReAct traçable (notebook et interface Streamlit).
    """
    client = MultiServerMCPClient(
        {
            "eco2mix": {
                "command": sys.executable,          # jamais 'python' en dur
                "args": [SERVER_PATH],
                "transport": "stdio",
            }
        }
    )
    # Tools MCP (chiffres) + tool local (dashboard) : même interface pour l'agent
    tools = await client.get_tools() + [make_dashboard]
    agent = create_react_agent(llm, tools, checkpointer=_MEMORY, prompt=SYSTEM_PROMPT)
    config = {"configurable": {"thread_id": thread_id}}

    etapes = []
    final = ""
    async for chunk in agent.astream({"messages": [("user", question)]}, config):
        if "agent" in chunk:
            msg = chunk["agent"]["messages"][0]
            if getattr(msg, "tool_calls", None):
                for tc in msg.tool_calls:
                    etapes.append(f"▶ tool : {tc['name']}({tc['args']})")
            elif msg.content:
                final = msg.content
        elif "tools" in chunk:
            obs = chunk["tools"]["messages"][0].content
            etapes.append(f"◀ observation : {str(obs)[:120]}")
    return final, etapes
