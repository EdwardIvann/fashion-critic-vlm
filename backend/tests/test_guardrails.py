import io

import pytest
from PIL import Image

from fashion_critic.guardrails import (ImagemInvalida, censurar, extrair_json, pecas_inventadas,
                                       preparar_imagem, termos_proibidos)
from fashion_critic.rate_limit import LimitadorIP, LimiteExcedido, OrcamentoGlobal

from .conftest import gerar_imagem


def test_imagem_valida_vira_jpeg_reduzido(imagem_png):
    grande = gerar_imagem((3000, 2000))
    jpeg, url = preparar_imagem(grande)
    img = Image.open(io.BytesIO(jpeg))
    assert img.format == "JPEG"
    assert max(img.size) <= 1024
    assert url.startswith("data:image/jpeg;base64,")


def test_exif_removido():
    jpeg, _ = preparar_imagem(gerar_imagem(formato="JPEG", exif=True))
    assert len(Image.open(io.BytesIO(jpeg)).getexif()) == 0


@pytest.mark.parametrize("dados", [b"", b"nao sou imagem", b"%PDF-1.4 fake"])
def test_arquivo_invalido(dados):
    with pytest.raises(ImagemInvalida):
        preparar_imagem(dados)


def test_imagem_pequena():
    with pytest.raises(ImagemInvalida):
        preparar_imagem(gerar_imagem((50, 50)))


def test_gif_recusado():
    buf = io.BytesIO()
    Image.new("RGB", (300, 300)).save(buf, format="GIF")
    with pytest.raises(ImagemInvalida):
        preparar_imagem(buf.getvalue())


def test_extrair_json_com_cerca_e_lixo():
    assert extrair_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extrair_json('Claro! Aqui está: {"a": 2} espero ter ajudado') == {"a": 2}
    with pytest.raises(ValueError):
        extrair_json("sem json aqui")


def test_censura_palavroes_com_asteriscos():
    assert censurar("Que porra é essa, caralho!") == "Que p***a é essa, c*****o!"
    assert censurar("Puta que pariu, que MERDA de calça") == "P**a que pariu, que M***A de calça"
    assert censurar("Fodase esse cinto, vai tomar no cu") == "F****e esse cinto, vai tomar no c*"
    # não mexe em palavras normais que contêm os mesmos pedaços
    assert censurar("A cueca e a computação curta") == "A cueca e a computação curta"
    assert censurar("Camisa de flanela marrom") == "Camisa de flanela marrom"


def test_termos_proibidos():
    assert termos_proibidos("A bermuda é feia e você está GORDO") == ["feia", "gordo"]
    assert termos_proibidos("A camisa xadrez transparente não combina") == []


def test_pecas_inventadas():
    detectadas = ["camisa de flanela", "bermuda cargo"]
    assert pecas_inventadas(["Camisa de Flanela", "bermuda"], detectadas) == []
    assert pecas_inventadas(["chapéu"], detectadas) == ["chapéu"]


def test_limite_por_minuto():
    lim = LimitadorIP(por_minuto=2, por_dia=10)
    lim.registrar("1.1.1.1")
    lim.registrar("1.1.1.1")
    with pytest.raises(LimiteExcedido):
        lim.registrar("1.1.1.1")
    lim.registrar("2.2.2.2")  # outro IP não é afetado


def test_orcamento_global():
    orc = OrcamentoGlobal(3)
    orc.consumir(2)
    assert orc.restante() == 1
    with pytest.raises(LimiteExcedido):
        orc.consumir(2)
