"""
Ponto de entrada para servir o Label Agent como uma API FastAPI customizada.
"""

import click
import uvicorn
import uuid
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Dict, Any

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as adk_types
from dotenv import load_dotenv

from .agent import root_agent
from .agent_executor import LabelAgentExecutor

# Carrega as variáveis de ambiente (ex: GOOGLE_API_KEY)
load_dotenv()

# --- Modelos de Dados (Pydantic) ---
class RequestPart(BaseModel):
    text: str

class RequestMessage(BaseModel):
    parts: List[RequestPart]

class RunRequest(BaseModel):
    new_message: RequestMessage
    session_id: str = Field(default_factory=lambda: f"session_{uuid.uuid4().hex}")
    user_id: str = Field(default_factory=lambda: "default_user")

# --- Inicialização da Aplicação e do Agente ---

app = FastAPI(
    title="Label Generation Agent Server",
    description="Um agente de IA que orquestra a geração de dados para etiquetas de produtos.",
    version="1.0.1",
)

# Cria uma instância única do Runner que persistirá durante a vida da aplicação
ADK_RUNNER = Runner(
    agent=root_agent,
    app_name="label_agent",
    session_service=InMemorySessionService(),
)

# --- Endpoints da API ---

@app.post("/run")
async def agent_run(req: RunRequest) -> Dict[str, Any]:
    """
    Executa o agente com a mensagem fornecida e retorna a resposta final.
    """
    try:
        # Garante que a sessão existe
        await ADK_RUNNER.session_service.create_session(
            app_name="label_agent",
            user_id=req.user_id,
            session_id=req.session_id
        )

        # Constrói a mensagem para o ADK
        adk_message = adk_types.Content(
            role="user", 
            parts=[adk_types.Part(text=p.text) for p in req.new_message.parts]
        )

        final_response_text = ""

        # Executa o agente e processa os eventos em stream
        async for event in ADK_RUNNER.run_async(
            user_id=req.user_id,
            session_id=req.session_id,
            new_message=adk_message
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_response_text = "".join(
                    p.text for p in event.content.parts if p.text
                )
                break
        
        if not final_response_text:
            raise HTTPException(status_code=500, detail="Agente não produziu uma resposta final.")

        return {"text": final_response_text}

    except Exception as e:
        print(f"Erro durante a execução do agente: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health", tags=["Monitoring"])
def health_check():
    return {"status": "ok"}

# --- Ponto de Entrada para Uvicorn ---

@click.command()
@click.option("--host", default="0.0.0.0", help="Host para o servidor.")
@click.option("--port", default=8001, help="Porta para o servidor.")
def main(host: str, port: int):
    """Inicia o servidor FastAPI para o Label Agent."""
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
