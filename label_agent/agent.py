from google.adk.agents import Agent
from google.adk.models import Gemini

from .prompt import LABEL_AGENT_PROMPT


# A definição do agente é feita diretamente na variável `root_agent`
# para ser descoberta pelo ADK.
root_agent = Agent(
    name="label_agent",
    model=Gemini(), # Usa o Gemini configurado por padrão (via GOOGLE_API_KEY)
    instruction=LABEL_AGENT_PROMPT,
)
