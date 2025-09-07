"""Schemas Pydantic para validação de dados da API."""

from pydantic import BaseModel, Field


class GenerateLabelRequest(BaseModel):
    """Schema para o corpo da requisição de geração de etiqueta."""
    product_name: str = Field(..., description="O nome do produto.")
    category: str = Field(..., description="A categoria na qual o produto se encaixa.")