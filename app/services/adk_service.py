"""Serviço para comunicação com o Agente Gerador de Etiquetas."""

import httpx
import json

from app.config import ADK_AGENT_URL


async def _call_agent_with_prompt(prompt: str) -> dict:
    """Função auxiliar para fazer a chamada POST ao agente ADK."""
    payload = {"prompt": prompt}
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ADK_AGENT_URL,
            json=payload,
            timeout=180  # Aumentado para dar tempo ao agente para orquestrar
        )
        response.raise_for_status()
        # O agente deve retornar um JSON puro, mas a resposta da API do ADK o aninha
        agent_response_str = response.json().get('text', '{}')
        return json.loads(agent_response_str)


async def get_label_data(product_name: str, category: str) -> dict:
    """
    Envia um objetivo de alto nível para o agente e retorna os dados da etiqueta.

    Args:
        product_name: O nome do produto.
        category: A categoria do produto.

    Returns:
        Um dicionário com todos os dados da etiqueta (schema e atributos).
    """
    prompt = f"Gere os dados completos da etiqueta para o produto '{product_name}' da categoria '{category}'."
    return await _call_agent_with_prompt(prompt)