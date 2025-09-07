"""Ponto de entrada principal da aplicação FastAPI."""

from fastapi import FastAPI
from app.api import endpoints

app = FastAPI(
    title="Selo de Prometeu",
    description="API para geração de etiquetas de produtos com IA.",
    version="1.0.0",
)

# Inclui os endpoints definidos em app/api/endpoints.py
app.include_router(endpoints.router)


@app.get("/health", tags=["Monitoring"])
def health_check():
    """Endpoint simples para verificar se a API está no ar."""
    return {"status": "ok"}