from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from backend.dominio import ErrorSubasta


MAX_BYTES = 4 * 1024 * 1024
MAX_PIXELES = 12_000_000


def preparar_foto(datos: bytes) -> bytes:
    if len(datos) > MAX_BYTES:
        raise ErrorSubasta("FOTO_GRANDE", "La foto debe ocupar hasta 4 MB.", 413)
    try:
        with Image.open(BytesIO(datos), formats=["JPEG", "PNG", "WEBP"]) as original:
            if original.width * original.height > MAX_PIXELES or getattr(original, "is_animated", False):
                raise ErrorSubasta("FOTO_INVALIDA", "Sube una imagen fija de hasta 12 megapíxeles.", 422)
            imagen = ImageOps.exif_transpose(original).convert("RGB")
            imagen.thumbnail((1600, 1600))
            salida = BytesIO()
            imagen.save(salida, "JPEG", quality=88)
            return salida.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ErrorSubasta("FOTO_INVALIDA", "El archivo debe ser una foto JPG, PNG o WebP válida.", 422) from None
