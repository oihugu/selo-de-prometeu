"""Serviço para comunicação com o Agente ADK."""

import httpx

from app.config import ADK_AGENT_URL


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
    Busca o schema de uma categoria de produto no agente ADK.

    Args:
        category: A categoria do produto.

    Returns:
        Um dicionário contendo o schema retornado pelo agente.
    """
    prompt = f"Gere um schema JSON com 3 a 5 atributos essenciais para a categoria '{category}', otimizado para uma etiqueta térmica."
    return await _call_agent_with_prompt(prompt)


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
