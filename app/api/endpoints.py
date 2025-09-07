"""Endpoints da API para o Selo de Prometeu."""

from fastapi import APIRouter, HTTPException
import zplgrf

from app.models.schemas import GenerateLabelRequest
from app.services.adk_service import get_schema_for_category, get_attributes_for_product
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
        # 1. Obter o schema para a categoria
        schema = await get_schema_for_category(request.category)

        # 2. Obter os atributos para o produto usando o schema
        attributes = await get_attributes_for_product(request.product_name, schema)

        # 3. Montar os dados completos do produto
        product_data = {
            "product_name": request.product_name,
            "category": request.category,
            "attributes": attributes,
        }

        # 4. Criar a imagem da etiqueta
        image = create_label_image(product_data)

        # 5. Converter a imagem para ZPL
        grf = zplgrf.GRF.from_image(image)
        zpl_data = grf.to_zpl()

        return {"zpl_data": zpl_data}

    except Exception as e:
        # Tratamento de erro genérico
        raise HTTPException(status_code=500, detail=str(e))