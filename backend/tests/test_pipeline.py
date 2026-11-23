"""Testa os guardrails do pipeline simulando respostas do modelo."""
import asyncio
import copy

import pytest

from fashion_critic.pipeline import _MOCKS, Pipeline
from fashion_critic.schemas import Modo


def rodar(respostas: list[dict], modo=Modo.acido):
    """Pipeline com _chamar trocado por uma fila de respostas pré-definidas."""
    fila = list(respostas)
    p = Pipeline(cliente=None)

    async def falso(*_args, **_kw):
        return fila.pop(0), "falso"

    p._chamar = falso
    resp = asyncio.run(p.analisar("data:image/jpeg;base64,xx", modo))
    return resp, fila


def det(**mudancas):
    d = copy.deepcopy(_MOCKS["deteccao"])
    d.update(mudancas)
    return d


def test_fluxo_ok_descarta_baixa_confianca():
    resp, _ = rodar([det(), _MOCKS["veredito_acido"]])
    assert resp.status == "ok"
    assert [p.item for p in resp.deteccao.pecas] == ["camisa de flanela", "bermuda cargo", "meia"]
    assert resp.meta.pecas_descartadas == 1  # relógio com 0.35
    assert resp.meta.chamadas_vlm == 2


@pytest.mark.parametrize("mudanca,trecho", [
    ({"tem_pessoa": False}, "pessoa"),
    ({"imagem_adequada": False, "motivo_recusa": "Conteúdo impróprio"}, "impróprio"),
    ({"pecas": [{"item": "boné", "categoria": "acessorio", "cor": "", "padrao": "", "confianca": 0.2}]}, "roupas"),
])
def test_portoes_recusam_sem_chamar_veredito(mudanca, trecho):
    resp, fila = rodar([det(**mudanca), _MOCKS["veredito_acido"]])
    assert resp.status == "recusado"
    assert trecho in resp.mensagem
    assert len(fila) == 1  # etapa 2 não foi chamada (economiza cota)


def test_peca_inventada_regenera():
    inventou = dict(_MOCKS["veredito_acido"], pecas_citadas=["chapéu de cowboy"])
    resp, _ = rodar([det(), inventou, _MOCKS["veredito_acido"]])
    assert resp.status == "ok"
    assert any("inventadas" in a for a in resp.avisos)
    assert resp.meta.chamadas_vlm == 3


def test_termo_proibido_duas_vezes_vira_mensagem_segura():
    ofensivo = dict(_MOCKS["veredito_acido"], roast="Roupa ok, mas você está gordo.")
    resp, _ = rodar([det(), ofensivo, ofensivo])
    assert resp.veredito.titulo == "Sem veredito desta vez"
    assert any("proibidos" in a for a in resp.avisos)


def test_nota_fora_da_faixa_e_corrigida():
    resp, _ = rodar([det(), dict(_MOCKS["veredito_acido"], nota=42)])
    assert resp.veredito.nota == 10


def test_deteccao_fora_do_contrato_tenta_de_novo():
    resp, _ = rodar([{"lixo": True}, det(), _MOCKS["veredito_gentil"]], modo=Modo.gentil)
    assert resp.status == "ok"
    assert resp.meta.chamadas_vlm == 3
