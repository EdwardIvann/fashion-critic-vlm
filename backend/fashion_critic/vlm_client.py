"""Cliente do OpenRouter (API compatível com OpenAI) com robustez:

- json_schema estrito (cai para json_object se o modelo não suportar);
- fallback de modelos pelo próprio OpenRouter (campo "models");
- nova tentativa com espera em 429/5xx;
- cada tentativa consome o orçamento global (falhas também contam na cota da conta).
"""
import asyncio
import json
import logging

import httpx

from .config import settings
from .guardrails import extrair_json
from .rate_limit import OrcamentoGlobal

log = logging.getLogger("vlm")

RETRY_STATUS = {429, 500, 502, 503, 504}


class ErroVLM(Exception):
    def __init__(self, mensagem: str, status: int = 502):
        super().__init__(mensagem)
        self.status = status


class ClienteVLM:
    def __init__(self, orcamento: OrcamentoGlobal, transport: httpx.AsyncBaseTransport | None = None):
        self.orcamento = orcamento
        self.transport = transport  # usado nos testes para simular o OpenRouter
        self.chamadas = 0  # total do processo, para /api/status

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.app_url,  # identifica o app no painel do OpenRouter
            "X-Title": "Fashion Critic VLM - P4 Visao Computacional",
        }

    def _payload(self, modelo: str, mensagens: list, schema: dict, nome: str,
                 temperatura: float, json_mode: str) -> dict:
        corpo = {
            "model": modelo,
            "messages": mensagens,
            "max_tokens": settings.max_tokens,
        }
        if settings.enviar_temperatura:
            corpo["temperature"] = temperatura
        # Modelos que "raciocinam" podem gastar todo o max_tokens pensando e devolver content vazio
        if settings.raciocinio == "off":
            corpo["reasoning"] = {"enabled": False}
        elif settings.raciocinio:
            corpo["reasoning"] = {"effort": settings.raciocinio}
        fallbacks = [m for m in settings.modelos_fallback if m != modelo]
        if fallbacks:
            corpo["models"] = [modelo, *fallbacks]
        if json_mode == "schema":
            corpo["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": nome, "strict": True, "schema": schema},
            }
            # só roteia para provedores que suportam o parâmetro
            corpo["provider"] = {"require_parameters": True}
        else:
            corpo["response_format"] = {"type": "json_object"}
        return corpo

    async def chamar_json(self, modelo: str, mensagens: list, schema: dict, nome: str,
                          temperatura: float = 0.0) -> tuple[dict, str]:
        """Retorna (json_dict, modelo_que_respondeu)."""
        json_mode = settings.json_mode
        ultimo_erro = "erro desconhecido"

        async with httpx.AsyncClient(timeout=settings.timeout_s, transport=self.transport) as http:
            for tentativa in range(1, settings.max_tentativas + 1):
                self.orcamento.consumir(1)
                self.chamadas += 1
                corpo = self._payload(modelo, mensagens, schema, nome, temperatura, json_mode)
                try:
                    r = await http.post(settings.openrouter_url, headers=self._headers(), json=corpo)
                except httpx.TimeoutException:
                    ultimo_erro = "tempo esgotado"
                    await asyncio.sleep(1.5 * tentativa)
                    continue
                except httpx.HTTPError as e:
                    ultimo_erro = f"falha de rede: {e.__class__.__name__}"
                    await asyncio.sleep(1.5 * tentativa)
                    continue

                if r.status_code == 200:
                    dados = r.json()
                    if "error" in dados:  # OpenRouter pode devolver erro com 200
                        ultimo_erro = str(dados["error"].get("message", dados["error"]))[:200]
                        await asyncio.sleep(1.5 * tentativa)
                        continue
                    try:
                        escolha = dados["choices"][0]
                        conteudo = escolha["message"]["content"] or ""
                        return extrair_json(conteudo), dados.get("model", modelo)
                    except (KeyError, IndexError, ValueError, json.JSONDecodeError):
                        if dados.get("choices") and dados["choices"][0].get("finish_reason") == "length":
                            ultimo_erro = "resposta cortada por max_tokens (aumente VLM_MAX_TOKENS ou use VLM_RACIOCINIO=off)"
                        else:
                            ultimo_erro = "modelo não devolveu JSON válido"
                        log.warning("Resposta sem JSON (tentativa %s): %s", tentativa, ultimo_erro)
                        continue

                texto = r.text[:300]
                log.warning("OpenRouter %s (tentativa %s): %s", r.status_code, tentativa, texto)

                # Modelo/provedor sem suporte a json_schema -> rebaixa para json_object uma vez
                if r.status_code in (400, 404) and json_mode == "schema":
                    json_mode = "object"
                    ultimo_erro = "modelo sem suporte a json_schema"
                    continue
                if r.status_code == 401:
                    raise ErroVLM("Chave do OpenRouter inválida.", 500)
                if r.status_code == 402:
                    raise ErroVLM("Sem créditos ou limite da chave atingido no OpenRouter.", 503)
                if r.status_code == 403:
                    raise ErroVLM("Bloqueado por guardrail do OpenRouter (modelo não permitido ou conteúdo).", 503)
                if r.status_code in RETRY_STATUS:
                    ultimo_erro = "modelo ocupado ou limite do provedor"
                    espera = min(float(r.headers.get("retry-after", 2 * tentativa)), 8)
                    espera = min(espera, settings.espera_max_s)
                    await asyncio.sleep(espera)
                    continue
                raise ErroVLM(f"Erro do OpenRouter ({r.status_code}).", 502)

        # Detalhe técnico só no log; o usuário recebe mensagem amigável (sem nomes de variáveis/config)
        log.warning("Falha após %s tentativas: %s", settings.max_tentativas, ultimo_erro)
        if "ocupado" in ultimo_erro or "tempo" in ultimo_erro or "rede" in ultimo_erro:
            raise ErroVLM("O crítico está ocupado agora. Tente de novo em alguns segundos.", 503)
        raise ErroVLM("Não consegui analisar esta foto agora. Tente de novo ou use outra imagem.", 503)
