"""Testes para a API e seus endpoints."""

from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock, MagicMock
from PIL import Image

from app.main import app


@patch('app.api.endpoints.zplgrf')
@patch('app.api.endpoints.create_label_image')
@patch('app.api.endpoints.get_label_data', new_callable=AsyncMock)
def test_generate_label_endpoint(
    mock_get_label_data, mock_create_label, mock_zplgrf
):
    """
    Testa o endpoint de geração de etiqueta, mockando os serviços subjacentes.
    """
    # Configuração dos Mocks
    mock_get_label_data.return_value = {"product_name": "...", "attributes": {}}
    mock_image = MagicMock(spec=Image.Image)
    mock_create_label.return_value = mock_image
    mock_zplgrf.GRF.from_image.return_value.to_zpl.return_value = "^XA...mock_zpl...^XZ"

    client = TestClient(app)

    payload = {"product_name": "Produto Teste", "category": "Categoria Teste"}

    response = client.post("/v1/labels/generate", json=payload)

    # Verificações
    assert response.status_code == 200
    assert response.json() == {"zpl_data": "^XA...mock_zpl...^XZ"}

    # Verifica se os serviços foram chamados
    mock_get_label_data.assert_called_once_with(payload["product_name"], payload["category"])
    mock_create_label.assert_called_once_with(mock_get_label_data.return_value)
    mock_zplgrf.GRF.from_image.assert_called_once_with(mock_image)