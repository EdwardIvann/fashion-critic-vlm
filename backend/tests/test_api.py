from fastapi.testclient import TestClient

from fashion_critic import main
from fashion_critic.config import settings
from fashion_critic.rate_limit import LimitadorIP

from .conftest import gerar_imagem

client = TestClient(main.app)


def enviar(img: bytes, modo="acido", headers=None, ip="9.9.9.9"):
    h = {"x-forwarded-for": ip, **(headers or {})}
    return client.post("/api/analisar", files={"imagem": ("f.png", img, "image/png")},
                       data={"modo": modo}, headers=h)


def test_status():
    r = client.get("/api/status")
    assert r.status_code == 200
    assert r.json()["mock"] is True


def test_analise_mock_e_cache():
    img = gerar_imagem((500, 700))
    r1 = enviar(img)
    assert r1.status_code == 200, r1.text
    corpo = r1.json()
    assert corpo["status"] == "ok"
    assert corpo["veredito"]["nota"] == 4
    assert corpo["meta"]["cache"] is False

    r2 = enviar(img)
    assert r2.json()["meta"]["cache"] is True


def test_modo_invalido():
    assert enviar(gerar_imagem(), modo="cruel").status_code == 422


def test_arquivo_invalido():
    r = client.post("/api/analisar", files={"imagem": ("x.png", b"oi", "image/png")})
    assert r.status_code == 400


def test_codigo_de_acesso(monkeypatch):
    monkeypatch.setattr(settings, "access_code", "turma2026")
    assert enviar(gerar_imagem((310, 310))).status_code == 401
    ok = enviar(gerar_imagem((311, 311)), headers={"x-access-code": "turma2026"})
    assert ok.status_code == 200


def test_rate_limit_por_ip(monkeypatch):
    monkeypatch.setattr(main, "limitador", LimitadorIP(por_minuto=2, por_dia=10))
    codigos = [enviar(gerar_imagem((400 + i, 400)), ip="7.7.7.7").status_code for i in range(3)]
    assert codigos == [200, 200, 429]
