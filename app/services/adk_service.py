"""Serviço para comunicação com o Agente ADK."""

import httpx
import os
import json

from app.config import ADK_AGENT_URL

SCHEMA_DIR = "data/schemas"


async def _call_agent_with_prompt(prompt: str) -> dict:
    """Função auxiliar para fazer a chamada POST ao agente ADK."""
    payload = {"prompt": prompt}
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ADK_AGENT_URL,
            json=payload,
            timeout=120
        )
        response.raise_for_status()  # Lança exceção para status de erro HTTP
        return await response.json()


async def get_schema_for_category(category: str) -> dict:
    """
    Busca o schema de uma categoria de produto.
    Primeiro, verifica o cache local. Se não encontrado, chama o agente ADK
    e salva o resultado no cache para uso futuro.
    """
    schema_path = f"{SCHEMA_DIR}/{category}.json"

    # Verifica se o schema existe localmente
    if os.path.exists(schema_path):
        with open(schema_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    # Se não existe, busca no agente
    prompt = f"Gere um schema JSON com 3 a 5 atributos essenciais para a categoria '{category}', otimizado para uma etiqueta térmica."
    schema = await _call_agent_with_prompt(prompt)

    # Cria o diretório e salva o novo schema
    os.makedirs(SCHEMA_DIR, exist_ok=True)
    with open(schema_path, 'w', encoding='utf-8') as f:
        json.dump(schema, f, indent=4)

    return schema


async def get_attributes_for_product(product_name: str, schema: dict) -> dict:
    """
    Busca os atributos de um produto no agente ADK, baseado em um schema.

    Args:
        product_name: O nome do produto.
        schema: O schema JSON que define os atributos a serem gerados.

    Returns:
        Um dicionário contendo os atributos e seus valores.
    """
    prompt = f"Para o produto '{product_name}', gere os valores para os seguintes atributos, baseado no schema JSON: {schema}"
    return await _call_agent_with_prompt(prompt)
