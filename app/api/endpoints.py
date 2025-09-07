"""Endpoints da API para o Selo de Prometeu."""

from fastapi import APIRouter, HTTPException
import zplgrf

from app.models.schemas import GenerateLabelRequest
from app.services.adk_service import get_label_data
from app.services.label_service import create_label_image

router = APIRouter(
    prefix="/v1",
    tags=["Label Generation"],
)


@router.post("/labels/generate")
async def generate_label_endpoint(request: GenerateLabelRequest):
    """
    Orquestra a geração de uma etiqueta de produto.
    """
    try:
        # 1. Obter todos os dados da etiqueta com uma única chamada de alto nível
        label_data = await get_label_data(request.product_name, request.category)

        # 2. Criar a imagem da etiqueta
        image = create_label_image(label_data)

        # 3. Converter a imagem para ZPL
        zpl_data = zplgrf.GRF.from_image(image).to_zpl()

        return {"zpl_data": zpl_data}

    except Exception as e:
        # Tratamento de erro genérico
        raise HTTPException(status_code=500, detail=str(e))