"""Cliente do OpenRouter contra um servidor HTTP simulado (sem rede)."""
import asyncio
import json

import httpx
import pytest

from fashion_critic.config import settings
from fashion_critic.rate_limit import LimiteExcedido, OrcamentoGlobal
from fashion_critic.vlm_client import ClienteVLM, ErroVLM


def resposta_ok(conteudo: dict) -> httpx.Response:
    return httpx.Response(200, json={"model": "modelo/x",
                                     "choices": [{"message": {"content": json.dumps(conteudo)}}]})


def cliente_com(respostas, orcamento=10):
    recebidos = []
    fila = list(respostas)

    def handler(req: httpx.Request):
        recebidos.append(json.loads(req.content))
        return fila.pop(0)

    c = ClienteVLM(OrcamentoGlobal(orcamento), transport=httpx.MockTransport(handler))
    return c, recebidos


def chamar(c):
    return asyncio.run(c.chamar_json("modelo/x", [{"role": "user", "content": "oi"}], {"type": "object"}, "t"))


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(settings, "espera_max_s", 0)
    monkeypatch.setattr(settings, "json_mode", "schema")


def test_sucesso_com_json_schema():
    c, recebidos = cliente_com([resposta_ok({"a": 1})])
    dados, modelo = chamar(c)
    assert dados == {"a": 1} and modelo == "modelo/x"
    assert recebidos[0]["response_format"]["type"] == "json_schema"
    assert recebidos[0]["provider"]["require_parameters"] is True


def test_429_tenta_de_novo_e_consome_cota():
    c, _ = cliente_com([httpx.Response(429, headers={"retry-after": "0"}), resposta_ok({"a": 2})])
    assert chamar(c)[0] == {"a": 2}
    assert c.orcamento.restante() == 8  # as 2 tentativas contam


def test_sem_suporte_a_schema_rebaixa_para_json_object():
    c, recebidos = cliente_com([httpx.Response(400, text="no endpoints support response_format"),
                                resposta_ok({"a": 3})])
    assert chamar(c)[0] == {"a": 3}
    assert recebidos[1]["response_format"] == {"type": "json_object"}


def test_402_para_sem_insistir():
    c, recebidos = cliente_com([httpx.Response(402, text="limit")])
    with pytest.raises(ErroVLM):
        chamar(c)
    assert len(recebidos) == 1


def test_orcamento_esgotado_bloqueia_antes_de_chamar():
    c, recebidos = cliente_com([resposta_ok({})], orcamento=0)
    with pytest.raises(LimiteExcedido):
        chamar(c)
    assert recebidos == []


@pytest.mark.parametrize("valor, esperado", [
    ("off", {"enabled": False}),
    ("low", {"effort": "low"}),
    ("", None),
])
def test_parametro_de_raciocinio(monkeypatch, valor, esperado):
    monkeypatch.setattr(settings, "raciocinio", valor)
    c, recebidos = cliente_com([resposta_ok({"a": 1})])
    chamar(c)
    assert recebidos[0].get("reasoning") == esperado


@pytest.mark.parametrize("enviar", [True, False])
def test_temperature_so_vai_quando_o_modelo_aceita(monkeypatch, enviar):
    monkeypatch.setattr(settings, "enviar_temperatura", enviar)
    c, recebidos = cliente_com([resposta_ok({"a": 1})])
    chamar(c)
    assert ("temperature" in recebidos[0]) is enviar


def test_resposta_cortada_loga_detalhe_e_usuario_ve_mensagem_amigavel(caplog):
    cortada = httpx.Response(200, json={"choices": [{"finish_reason": "length", "message": {"content": None}}]})
    c, _ = cliente_com([cortada, cortada])
    with pytest.raises(ErroVLM) as erro:
        chamar(c)
    assert "max_tokens" in caplog.text  # detalhe técnico fica no log
    assert "VLM_" not in str(erro.value) and "max_tokens" not in str(erro.value)


def test_desiste_apos_max_tentativas():
    c, _ = cliente_com([httpx.Response(503)] * 3)
    with pytest.raises(ErroVLM):
        chamar(c)
