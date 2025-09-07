"""Módulo de configurações para a aplicação Selo de Prometeu."""

import os
from typing import Final

from dotenv import load_dotenv

# Carrega as variáveis de ambiente do arquivo .env
load_dotenv()

# URL do endpoint de chat do ADK Agent Server
ADK_AGENT_URL: Final[str] = os.getenv("ADK_AGENT_URL", "http://localhost:8000/chat")
