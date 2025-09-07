"""Testes para os módulos de serviço."""

import pytest
import json
from unittest.mock import patch, AsyncMock, MagicMock, call, mock_open
from PIL import Image

from app.config import ADK_AGENT_URL
from app.services.adk_service import get_schema_for_category, get_attributes_for_product
from app.services.label_service import create_label_image


@pytest.mark.asyncio
@patch('app.services.adk_service.os.path.exists', return_value=True)
@patch('app.services.adk_service._call_agent_with_prompt', new_callable=AsyncMock)
async def test_get_schema_for_category_uses_local_cache(mock_call_agent, mock_exists):
    """
    Testa se, quando um schema local existe, ele é lido e o agente não é chamado.
    """
    category = "Eletrônicos"
    mock_schema_data = {"schema": "cached_schema"}
    
    # Mock para leitura de arquivo
    m_open = mock_open(read_data=json.dumps(mock_schema_data))
    with patch('app.services.adk_service.open', m_open):
        result = await get_schema_for_category(category)

        # Verifica se o arquivo foi lido
        m_open.assert_called_once_with(f'data/schemas/{category}.json', 'r', encoding='utf-8')
        # Verifica se o resultado é o do arquivo mockado
        assert result == mock_schema_data
        # Garante que o agente NÃO foi chamado
        mock_call_agent.assert_not_called()


@pytest.mark.asyncio
@patch('app.services.adk_service.os.makedirs')
@patch('app.services.adk_service.os.path.exists', return_value=False)
@patch('app.services.adk_service._call_agent_with_prompt', new_callable=AsyncMock)
async def test_get_schema_for_category_fetches_and_saves_schema(mock_call_agent, mock_exists, mock_makedirs):
    """
    Testa se, quando um schema não existe, o agente é chamado e o resultado é salvo.
    """
    category = "Bebidas"
    mock_schema_data = {"schema": "newly_fetched_schema"}
    mock_call_agent.return_value = mock_schema_data

    m_open = mock_open()
    with patch('app.services.adk_service.open', m_open):
        result = await get_schema_for_category(category)

        # Verifica se o agente foi chamado
        mock_call_agent.assert_called_once()
        # Verifica se o resultado é o retornado pelo agente
        assert result == mock_schema_data
        # Verifica se o diretório foi criado
        mock_makedirs.assert_called_once_with('data/schemas', exist_ok=True)
        # Verifica se o novo schema foi salvo no arquivo
        m_open.assert_called_once_with(f'data/schemas/{category}.json', 'w', encoding='utf-8')
        # Concatena todas as chamadas de escrita para verificar o conteúdo final
        written_content = "".join(call.args[0] for call in m_open().write.call_args_list)
        assert written_content == json.dumps(mock_schema_data, indent=4)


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

    assert mock_draw_instance.text.call_count == 3

    calls = mock_draw_instance.text.call_args_list
    drawn_texts = [c.kwargs['text'] for c in calls]
    
    assert "Atributo 1: Valor 1" in drawn_texts
    assert "Atributo 2: Valor 2" in drawn_texts
