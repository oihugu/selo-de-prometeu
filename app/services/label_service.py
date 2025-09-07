"""Serviço para criação da imagem da etiqueta."""

from PIL import Image, ImageDraw, ImageFont

# Constantes para a etiqueta
LABEL_WIDTH = 800  # Largura em pixels para uma etiqueta de 8cm a 300 DPI
LABEL_HEIGHT = 500 # Altura em pixels para uma etiqueta de 5cm a 300 DPI


def create_label_image(product_data: dict) -> Image.Image:
    """
    Cria a imagem da etiqueta com base nos dados do produto.

    Args:
        product_data: Dicionário com as informações do produto.

    Returns:
        Um objeto Image da biblioteca Pillow.
    """
    # Cria uma imagem em branco, modo '1' para monocromático (preto e branco)
    image = Image.new("1", (LABEL_WIDTH, LABEL_HEIGHT), color=1) # color=1 é branco
    draw = ImageDraw.Draw(image)

    # Carrega a fonte padrão
    font = ImageFont.load_default()

    # Extrai o nome do produto
    product_name = product_data.get("product_name", "")

    # Define a posição e desenha o nome do produto
    draw.text((10, 10), text=product_name, font=font, fill=0)

    # Desenha uma linha separadora
    draw.line([(10, 30), (LABEL_WIDTH - 10, 30)], fill=0, width=2)

    # Desenha os atributos
    attributes = product_data.get("attributes", {})
    current_y = 40
    for key, value in attributes.items():
        attribute_text = f"{key}: {value}"
        draw.text((10, current_y), text=attribute_text, font=font, fill=0)
        current_y += 20  # Incrementa a posição Y para a próxima linha

    return image