import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

EXTENSOES_PERMITIDAS = {".jpg", ".jpeg", ".png", ".webp"}
FORMATOS_PERMITIDOS = {"JPEG", "PNG", "WEBP"}


def validar_imagem(arquivo):
    """Valida extensão, tamanho e conteúdo real da imagem enviada."""
    extensao = Path(arquivo.name).suffix.lower()
    if extensao not in EXTENSOES_PERMITIDAS:
        raise ValidationError("Formato não permitido. Envie JPEG, PNG ou WebP.")

    if arquivo.size > settings.UPLOAD_IMAGEM_MAX_BYTES:
        limite_mb = settings.UPLOAD_IMAGEM_MAX_BYTES // (1024 * 1024)
        raise ValidationError(f"A imagem deve ter no máximo {limite_mb} MB.")

    try:
        arquivo.seek(0)
        with Image.open(arquivo) as imagem:
            imagem.verify()
            formato = imagem.format
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValidationError("O arquivo enviado não é uma imagem válida.")
    finally:
        arquivo.seek(0)

    if formato not in FORMATOS_PERMITIDOS:
        raise ValidationError("Formato real da imagem não permitido.")


def caminho_seguro_imagem(instance, filename):
    """Gera nome aleatório para evitar colisões e nomes arbitrários enviados pelo usuário."""
    extensao = Path(filename).suffix.lower()
    if extensao not in EXTENSOES_PERMITIDAS:
        extensao = ".jpg"
    return f"produtos/{uuid.uuid4().hex}{extensao}"


def validar_limite_imagens(quantidade):
    limite = settings.UPLOAD_IMAGEM_MAX_POR_PRODUTO
    if quantidade > limite:
        raise ValidationError(f"Cada produto pode ter no máximo {limite} imagens.")
