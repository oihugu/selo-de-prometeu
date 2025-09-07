"""Definição do Agente Gerador de Etiquetas."""

from google.adk.agents import Agent
from google.adk.models import Gemini

from .prompt import LABEL_AGENT_PROMPT


def create_label_agent() -> Agent:
    """Cria o Agente ADK com as instruções de orquestração."""
    return Agent(
        name="label_agent",
        model=Gemini(), # Usa o Gemini configurado por padrão (via GOOGLE_API_KEY)
        instruction=LABEL_AGENT_PROMPT,
    )


# Instância principal para ser descoberta pelo ADK
root_agent = create_label_agent()
