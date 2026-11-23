import io
import os
import sys
from pathlib import Path

# Testes nunca chamam o OpenRouter de verdade
os.environ["VLM_MOCK"] = "true"
os.environ["ACCESS_CODE"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from PIL import Image  # noqa: E402


def gerar_imagem(tamanho=(400, 600), formato="PNG", exif=False) -> bytes:
    img = Image.new("RGB", tamanho, (200, 30, 30))
    buf = io.BytesIO()
    if exif:
        e = Image.Exif()
        e[0x010F] = "CameraTeste"  # Make
        img.save(buf, format="JPEG", exif=e)
    else:
        img.save(buf, format=formato)
    return buf.getvalue()


@pytest.fixture
def imagem_png():
    return gerar_imagem()
