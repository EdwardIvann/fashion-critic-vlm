"""Configuração lida do ambiente (.env em dev, variáveis do Render em produção)."""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


def _bool(nome: str, padrao: bool = False) -> bool:
    return os.getenv(nome, str(padrao)).strip().lower() in {"1", "true", "sim", "yes"}


def _int(nome: str, padrao: int) -> int:
    return int(os.getenv(nome, padrao))


def _float(nome: str, padrao: float) -> float:
    return float(os.getenv(nome, padrao))


def _lista(nome: str) -> list[str]:
    return [m.strip() for m in os.getenv(nome, "").split(",") if m.strip()]


@dataclass
class Settings:
    # OpenRouter
    openrouter_api_key: str = field(default_factory=lambda: os.getenv("OPENROUTER_API_KEY", ""))
    openrouter_url: str = "https://openrouter.ai/api/v1/chat/completions"
    modelo_deteccao: str = field(default_factory=lambda: os.getenv("MODELO_DETECCAO", ""))
    modelos_fallback: list[str] = field(default_factory=lambda: _lista("MODELOS_FALLBACK"))
    # Etapa 2 é só texto; se vazio, usa o mesmo modelo da detecção
    modelo_veredito: str = field(default_factory=lambda: os.getenv("MODELO_VEREDITO", ""))
    # "schema" = json_schema estrito; "object" = json_object simples
    json_mode: str = field(default_factory=lambda: os.getenv("JSON_MODE", "schema"))
    timeout_s: float = field(default_factory=lambda: _float("VLM_TIMEOUT_S", 60))
    espera_max_s: float = field(default_factory=lambda: _float("VLM_ESPERA_MAX_S", 8))
    max_tentativas: int = field(default_factory=lambda: _int("VLM_MAX_TENTATIVAS", 2))
    max_tokens: int = field(default_factory=lambda: _int("VLM_MAX_TOKENS", 900))
    # Alguns modelos (ex.: openai/gpt-6-luna, anthropic/claude-haiku-5.5) NÃO aceitam temperature; com
    # require_parameters, enviar o parâmetro faz o OpenRouter recusar a chamada (404). false = não envia.
    enviar_temperatura: bool = field(default_factory=lambda: _bool("VLM_ENVIAR_TEMPERATURA", True))
    # Raciocínio de modelos "thinking": off = desliga (rápido e não estoura max_tokens);
    # low/medium/high = esforço; vazio = não envia o parâmetro
    raciocinio: str = field(default_factory=lambda: os.getenv("VLM_RACIOCINIO", "off").strip().lower())
    app_url: str = field(default_factory=lambda: os.getenv("APP_URL", "http://localhost:8000"))

    # Modo mock: respostas fixas, não gasta cota (dev do front e testes)
    vlm_mock: bool = field(default_factory=lambda: _bool("VLM_MOCK", False))

    # Segurança / abuso
    access_code: str = field(default_factory=lambda: os.getenv("ACCESS_CODE", ""))
    limite_por_minuto_ip: int = field(default_factory=lambda: _int("LIMITE_POR_MINUTO_IP", 5))
    limite_por_dia_ip: int = field(default_factory=lambda: _int("LIMITE_POR_DIA_IP", 30))
    # Teto global de chamadas ao OpenRouter por dia (UTC). Deixe abaixo da cota da conta.
    orcamento_diario_chamadas: int = field(default_factory=lambda: _int("ORCAMENTO_DIARIO_CHAMADAS", 40))
    max_concorrencia: int = field(default_factory=lambda: _int("MAX_CONCORRENCIA", 2))
    # Tentativas erradas de ACCESS_CODE por IP (anti força bruta)
    limite_codigo_errado_minuto: int = field(default_factory=lambda: _int("LIMITE_CODIGO_ERRADO_MINUTO", 5))
    # Nº de proxies na frente do app que ACRESCENTAM IP ao X-Forwarded-For (Render = 1; local sem proxy = 0)
    proxies_confiaveis: int = field(default_factory=lambda: _int("PROXIES_CONFIAVEIS", 1))
    # Loga o X-Forwarded-For bruto (só para calibrar PROXIES_CONFIAVEIS no deploy; depois desligar)
    debug_ip: bool = field(default_factory=lambda: _bool("DEBUG_IP", False))
    # Swagger (/docs) só em desenvolvimento
    expor_docs: bool = field(default_factory=lambda: _bool("EXPOR_DOCS", False))

    # Imagem
    max_upload_mb: float = field(default_factory=lambda: _float("MAX_UPLOAD_MB", 5))
    max_lado_px: int = field(default_factory=lambda: _int("MAX_LADO_PX", 1024))
    min_lado_px: int = field(default_factory=lambda: _int("MIN_LADO_PX", 128))
    # Resolução máxima aceita (anti bomba de descompressão). 40 MP cobre fotos de celular comuns.
    max_pixels: int = field(default_factory=lambda: _int("MAX_PIXELS", 40_000_000))

    # Guardrails
    confianca_minima: float = field(default_factory=lambda: _float("CONFIANCA_MINIMA", 0.6))
    temperatura_veredito: float = field(default_factory=lambda: _float("TEMPERATURA_VEREDITO", 0.9))

    # CORS só é necessário em dev se rodar o front fora do proxy do Vite
    cors_origins: list[str] = field(default_factory=lambda: _lista("CORS_ORIGINS"))

    @property
    def modelo_texto(self) -> str:
        return self.modelo_veredito or self.modelo_deteccao

    def validar(self) -> list[str]:
        """Retorna problemas de configuração (vazio = ok)."""
        erros = []
        if not self.vlm_mock:
            if not self.openrouter_api_key:
                erros.append("OPENROUTER_API_KEY não definida")
            if not self.modelo_deteccao:
                erros.append("MODELO_DETECCAO não definido")
        if self.json_mode not in {"schema", "object"}:
            erros.append("JSON_MODE deve ser 'schema' ou 'object'")
        return erros


settings = Settings()
