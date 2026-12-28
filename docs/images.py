"""The screenshots, made light enough to embed in a document (build_user_guide, build_manuels)."""

import base64
import io
from pathlib import Path

from PIL import Image

LARGEUR = 1600  # pixels: sharp on a page as wide as the guide, and on A4


def webp(path: Path) -> str:
    """The picture as a WebP data URI, at most LARGEUR wide."""
    with Image.open(path) as image:
        image = image.convert("RGB")
        if image.width > LARGEUR:
            image = image.resize(
                (LARGEUR, round(image.height * LARGEUR / image.width)), Image.LANCZOS
            )
        sortie = io.BytesIO()
        image.save(sortie, "WEBP", quality=82, method=6)
    return "data:image/webp;base64," + base64.b64encode(sortie.getvalue()).decode()
