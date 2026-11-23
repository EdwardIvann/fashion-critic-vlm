"""Guardrails de entrada (imagem) e de saída (texto do VLM/LLM)."""
import base64
import io
import json
import re
import unicodedata

from PIL import Image, ImageOps, UnidentifiedImageError

from .config import settings

FORMATOS_ACEITOS = {"JPEG", "PNG", "WEBP"}
Image.MAX_IMAGE_PIXELS = 40_000_000  # evita "bomba de descompressão"


class ImagemInvalida(ValueError):
    pass


def preparar_imagem(dados: bytes) -> tuple[bytes, str]:
    """Valida, corrige orientação, reduz e re-codifica em JPEG (remove EXIF/GPS).

    Retorna (jpeg_bytes, data_url).
    """
    limite = int(settings.max_upload_mb * 1024 * 1024)
    if not dados:
        raise ImagemInvalida("Arquivo vazio.")
    if len(dados) > limite:
        raise ImagemInvalida(f"Imagem maior que {settings.max_upload_mb:g} MB.")

    try:
        with Image.open(io.BytesIO(dados)) as teste:
            formato = teste.format
            teste.verify()  # detecta arquivo corrompido / disfarçado
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImagemInvalida("Arquivo não é uma imagem válida.")

    if formato not in FORMATOS_ACEITOS:
        raise ImagemInvalida("Formato não suportado. Use JPG, PNG ou WEBP.")

    img = Image.open(io.BytesIO(dados))
    img = ImageOps.exif_transpose(img)  # foto de celular "deitada"
    if min(img.size) < settings.min_lado_px:
        raise ImagemInvalida(f"Imagem muito pequena (mínimo {settings.min_lado_px}px).")

    img = img.convert("RGB")
    img.thumbnail((settings.max_lado_px, settings.max_lado_px))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)  # salvar sem exif = metadados descartados
    jpeg = buf.getvalue()
    data_url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
    return jpeg, data_url


def extrair_json(texto: str) -> dict:
    """Plano B quando o modelo não respeita o modo JSON: acha o 1º objeto {...}."""
    texto = texto.strip()
    texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto)
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        pass
    inicio = texto.find("{")
    fim = texto.rfind("}")
    if inicio == -1 or fim <= inicio:
        raise ValueError("Resposta sem JSON.")
    return json.loads(texto[inicio : fim + 1])


def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


# Temas proibidos no veredito (só a roupa pode ser alvo)
_TERMOS_PROIBIDOS = [
    r"gord[oa]s?", r"magr[oa]s?", r"obes[oa]", r"peso", r"barriga", r"pele", r"negr[oa]", r"branquel[oa]",
    r"ra[cç]a", r"etnia", r"velh[oa]", r"idos[oa]", r"idade", r"feio", r"feia", r"careca", r"nariz", r"dentes?",
    r"corpo", r"bunda", r"seios?", r"peitos?", r"gay", r"viad[oa]", r"sapat[aã]o", r"trans", r"deficiente",
    r"pobre", r"favelad[oa]", r"macaco", r"retardad[oa]", r"autista",
]
_REGEX_PROIBIDO = re.compile(r"\b(" + "|".join(_TERMOS_PROIBIDOS) + r")\b", re.IGNORECASE)


def termos_proibidos(texto: str) -> list[str]:
    return sorted({m.group(0).lower() for m in _REGEX_PROIBIDO.finditer(normalizar(texto))})


# Palavrões liberados no modo ácido, mas exibidos com asteriscos (p***a, c*****o)
_PALAVROES = [
    r"porra\w*", r"caralh\w*", r"merd\w*", r"puta\w*", r"put[aã]ri\w*", r"fod[aeio]\w*", r"fudid\w*",
    r"cacete\w*", r"bost\w*", r"cu", r"cuz[aã]o\w*", r"cuzinh\w*", r"arrombad\w*", r"desgra[cç]ad\w*",
    r"vsf", r"pqp", r"fdp",
]
_REGEX_PALAVRAO = re.compile(r"\b(" + "|".join(_PALAVROES) + r")\b", re.IGNORECASE)


def _mascarar(m: re.Match) -> str:
    p = m.group(0)
    if len(p) <= 2:  # "cu" -> "c*"
        return p[0] + "*" * (len(p) - 1)
    return p[0] + "*" * (len(p) - 2) + p[-1]


def censurar(texto: str) -> str:
    """Troca as letras do meio dos palavrões por asteriscos, mantendo a primeira e a última."""
    return _REGEX_PALAVRAO.sub(_mascarar, texto or "")


def pecas_inventadas(citadas: list[str], detectadas: list[str]) -> list[str]:
    """Peças citadas no veredito que não batem com nenhuma peça detectada."""
    det = [normalizar(d) for d in detectadas]
    fora = []
    for c in citadas:
        n = normalizar(c)
        if not any(n == d or n in d or d in n for d in det):
            fora.append(c)
    return fora
