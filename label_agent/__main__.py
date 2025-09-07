"""Ponto de entrada para servir o Label Agent como uma API."""

import click
import uvicorn
from fastapi import FastAPI
from google.adk.api import register_adk
from dotenv import load_dotenv

from .agent import create_label_agent


@click.command()
@click.option("--host", default="0.0.0.0", help="Host para o servidor.")
@click.option("--port", default=8000, help="Porta para o servidor.")
def main(host: str, port: int):
    """Inicia o servidor FastAPI para o Label Agent."""
    load_dotenv()
    
    app = FastAPI(
        title="Label Generation Agent Server",
        description="Um agente de IA que orquestra a geração de dados para etiquetas de produtos.",
        version="1.0.0",
    )

    agent = create_label_agent()

    # Registra os endpoints do ADK (ex: /chat) na aplicação FastAPI
    register_adk(agent, app)

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
