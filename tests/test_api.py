"""Testes para a API e seus endpoints."""

from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock, MagicMock
from PIL import Image

from app.main import app

# Mock para a classe GRF inteira
@patch('app.api.endpoints.zplgrf.GRF')
@patch('app.api.endpoints.create_label_image')
@patch('app.api.endpoints.get_attributes_for_product', new_callable=AsyncMock)
@patch('app.api.endpoints.get_schema_for_category', new_callable=AsyncMock)
def test_generate_label_endpoint(
    mock_get_schema, mock_get_attributes, mock_create_label, mock_grf_class
):
    """
    Testa o endpoint de geração de etiqueta, incluindo a conversão para ZPL.
    """
    # Configuração dos Mocks
    mock_get_schema.return_value = {"schema": "mock_schema"}
    mock_get_attributes.return_value = {"attributes": "mock_attributes"}
    mock_image = MagicMock(spec=Image.Image)
    mock_create_label.return_value = mock_image

    # Configura o mock da classe GRF
    mock_grf_instance = MagicMock()
    mock_grf_instance.to_zpl.return_value = "^XA...mock_zpl...^XZ"
    mock_grf_class.from_image.return_value = mock_grf_instance

    client = TestClient(app)

    payload = {"product_name": "Produto Teste", "category": "Categoria Teste"}

    response = client.post("/v1/labels/generate", json=payload)

    # Verificações
    assert response.status_code == 200
    assert response.json() == {"zpl_data": "^XA...mock_zpl...^XZ"}

    mock_get_schema.assert_called_once()
    mock_get_attributes.assert_called_once()
    mock_create_label.assert_called_once()
    # Verifica se o construtor da classe foi chamado com a imagem
    mock_grf_class.from_image.assert_called_once_with(mock_image)
    # Verifica se o método de conversão foi chamado na instância
    mock_grf_instance.to_zpl.assert_called_once()
