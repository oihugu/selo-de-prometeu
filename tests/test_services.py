"""Testes para os módulos de serviço."""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock, call
from PIL import Image

from app.config import ADK_AGENT_URL
from app.services.adk_service import get_schema_for_category, get_attributes_for_product
from app.services.label_service import create_label_image


@pytest.mark.asyncio
@patch('app.services.adk_service.httpx.AsyncClient')
async def test_get_schema_for_category_calls_agent(mock_async_client):
    """
    Testa se a função get_schema_for_category chama o endpoint do agente
    com a URL e o payload corretos.
    """
    mock_post = AsyncMock()
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {"schema": "mock_schema"}
    mock_async_client.return_value.__aenter__.return_value.post = mock_post

    category = "Eletrônicos"
    expected_prompt = f"Gere um schema JSON com 3 a 5 atributos essenciais para a categoria '{category}', otimizado para uma etiqueta térmica."
    expected_payload = {"prompt": expected_prompt}

    result = await get_schema_for_category(category)

    mock_post.assert_called_once_with(
        ADK_AGENT_URL,
        json=expected_payload,
        timeout=120
    )
    assert result == {"schema": "mock_schema"}


@pytest.mark.asyncio
@patch('app.services.adk_service.httpx.AsyncClient')
async def test_get_attributes_for_product_calls_agent(mock_async_client):
    """
    Testa se a função get_attributes_for_product chama o agente
    com o schema e o nome do produto corretos.
    """
    mock_post = AsyncMock()
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {"attributes": "mock_attributes"}
    mock_async_client.return_value.__aenter__.return_value.post = mock_post

    product_name = "Smartphone XPTO"
    schema = {"type": "object", "properties": {"screen_size": {"type": "string"}}}

    expected_prompt = f"Para o produto '{product_name}', gere os valores para os seguintes atributos, baseado no schema JSON: {schema}"
    expected_payload = {"prompt": expected_prompt}

    result = await get_attributes_for_product(product_name, schema)

    mock_post.assert_called_once_with(
        ADK_AGENT_URL,
        json=expected_payload,
        timeout=120
    )
    assert result == {"attributes": "mock_attributes"}


def test_create_label_image_returns_image_object():
    """
    Testa se a função create_label_image retorna um objeto de imagem Pillow.
    """
    product_data = {
        "product_name": "Produto Teste",
        "category": "Categoria Teste",
        "attributes": {
            "Atributo 1": "Valor 1",
            "Atributo 2": "Valor 2",
        }
    }

    result_image = create_label_image(product_data)

    assert isinstance(result_image, Image.Image)


@patch('app.services.label_service.ImageDraw.Draw')
@patch('app.services.label_service.ImageFont.load_default')
def test_create_label_image_draws_product_name(mock_load_font, mock_imagedraw):
    """
    Testa se o nome do produto é desenhado na imagem.
    """
    mock_draw_instance = MagicMock()
    mock_imagedraw.return_value = mock_draw_instance
    mock_load_font.return_value = MagicMock()

    product_data = {"product_name": "Produto Teste Super Longo", "attributes": {}}

    create_label_image(product_data)

    mock_draw_instance.text.assert_called_once()
    args, kwargs = mock_draw_instance.text.call_args
    assert kwargs['text'] == product_data["product_name"]


@patch('app.services.label_service.ImageDraw.Draw')
def test_create_label_image_draws_separator_line(mock_imagedraw):
    """
    Testa se uma linha separadora é desenhada.
    """
    mock_draw_instance = MagicMock()
    mock_imagedraw.return_value = mock_draw_instance

    product_data = {"product_name": "Produto Teste", "attributes": {}}

    create_label_image(product_data)

    mock_draw_instance.line.assert_called_once()
    args, kwargs = mock_draw_instance.line.call_args
    assert kwargs['fill'] == 0


@patch('app.services.label_service.ImageDraw.Draw')
@patch('app.services.label_service.ImageFont.load_default')
def test_create_label_image_draws_attributes(mock_load_font, mock_imagedraw):
    """
    Testa se os atributos do produto são desenhados na imagem.
    """
    mock_draw_instance = MagicMock()
    mock_imagedraw.return_value = mock_draw_instance
    mock_load_font.return_value = MagicMock()

    product_data = {
        "product_name": "Produto Teste",
        "attributes": {
            "Atributo 1": "Valor 1",
            "Atributo 2": "Valor 2",
        }
    }

    create_label_image(product_data)

    # Esperamos 3 chamadas para .text(): 1 para o título + 2 para os atributos
    assert mock_draw_instance.text.call_count == 3

    # Verifica se os textos dos atributos foram passados para o mock
    calls = mock_draw_instance.text.call_args_list
    drawn_texts = [c.kwargs['text'] for c in calls]
    
    assert "Atributo 1: Valor 1" in drawn_texts
    assert "Atributo 2: Valor 2" in drawn_texts