"""Testes para os módulos de serviço."""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock, call
from PIL import Image

# A importação de get_label_data é a única necessária do adk_service agora
from app.services.adk_service import get_label_data
from app.services.label_service import create_label_image


@pytest.mark.asyncio
@patch('app.services.adk_service._call_agent_with_prompt', new_callable=AsyncMock)
async def test_get_label_data_sends_high_level_prompt(mock_call_agent):
    """
    Testa se get_label_data chama o agente com o prompt de alto nível correto.
    """
    product_name = "Produto Teste"
    category = "Categoria Teste"
    expected_prompt = f"Gere os dados completos da etiqueta para o produto '{product_name}' da categoria '{category}'."
    mock_call_agent.return_value = {"status": "ok"} # O conteúdo não importa para este teste

    result = await get_label_data(product_name, category)

    # Verifica se a função de chamada do agente foi chamada com o prompt correto
    mock_call_agent.assert_called_once_with(expected_prompt)
    assert result == {"status": "ok"}


# --- Testes para label_service (permanecem inalterados) ---

def test_create_label_image_returns_image_object():
    """
    Testa se a função create_label_image retorna um objeto de imagem Pillow.
    """
    product_data = {
        "product_name": "Produto Teste",
        "attributes": {"Atributo 1": "Valor 1"}
    }
    result_image = create_label_image(product_data)
    assert isinstance(result_image, Image.Image)


@patch('app.services.label_service.ImageDraw.Draw')
@patch('app.services.label_service.ImageFont.load_default')
def test_create_label_image_draws_elements(mock_load_font, mock_imagedraw):
    """
    Testa se os elementos (título, linha, atributos) são desenhados.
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

    # Verifica se a função de linha foi chamada
    mock_draw_instance.line.assert_called_once()
    # Verifica se a função de texto foi chamada para o título e os 2 atributos
    assert mock_draw_instance.text.call_count == 3