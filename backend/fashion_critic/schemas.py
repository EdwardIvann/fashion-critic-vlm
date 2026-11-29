"""Contratos de dados: o que o VLM deve devolver e o que a API responde."""
from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator


class Modo(str, Enum):
    acido = "acido"    # roast para brincar
    gentil = "gentil"  # consultor de estilo sério


class Categoria(str, Enum):
    superior = "superior"
    inferior = "inferior"
    peca_unica = "peca_unica"
    calcado = "calcado"
    acessorio = "acessorio"
    outro = "outro"


# ---------- Etapa 1: detecção (saída do VLM) ----------
def _cortar(limite: int):
    """Corta texto longo em vez de rejeitar: um campo inflado por injeção não derruba a análise."""
    def validar(v):
        return " ".join(str(v or "").split())[:limite]
    return validar


MAX_PECAS = 15


class Peca(BaseModel):
    item: str = Field(min_length=1, max_length=60)
    categoria: Categoria = Categoria.outro
    cor: str = Field(default="", max_length=40)
    padrao: str = Field(default="", max_length=40)
    confianca: float = 0.0

    _item = field_validator("item", mode="before")(_cortar(60))
    _cor = field_validator("cor", "padrao", mode="before")(_cortar(40))

    @field_validator("confianca")
    @classmethod
    def _clamp(cls, v: float) -> float:
        return max(0.0, min(1.0, float(v)))

    @field_validator("categoria", mode="before")
    @classmethod
    def _categoria_desconhecida(cls, v):
        valores = {c.value for c in Categoria}
        return v if v in valores else Categoria.outro


class Deteccao(BaseModel):
    tem_pessoa: bool
    imagem_adequada: bool
    motivo_recusa: str = ""
    pecas: list[Peca] = Field(default_factory=list, max_length=MAX_PECAS)
    estilo_geral: str = Field(default="", max_length=60)
    texto_na_imagem: str = Field(default="", max_length=200)

    _motivo = field_validator("motivo_recusa", mode="before")(_cortar(200))
    _estilo = field_validator("estilo_geral", mode="before")(_cortar(60))
    _texto = field_validator("texto_na_imagem", mode="before")(_cortar(200))

    @field_validator("pecas", mode="before")
    @classmethod
    def _sem_repetidas(cls, v):
        """Injeção pode fazer o modelo repetir peças em loop: mantém 1 de cada (a de maior confiança)."""
        if not isinstance(v, list):
            return v
        unicas: dict[str, dict] = {}
        for p in v:
            if not isinstance(p, dict):
                continue
            chave = " ".join(str(p.get("item", "")).lower().split())
            if chave and (chave not in unicas or p.get("confianca", 0) > unicas[chave].get("confianca", 0)):
                unicas[chave] = p
        return list(unicas.values())[:MAX_PECAS]


# ---------- Etapa 2: veredito (saída do LLM) ----------
def _clamp_0_10(v) -> int:
    return max(0, min(10, int(float(v) + 0.5)))


class Criterios(BaseModel):
    """Rubrica fixa: a nota final é a média destes critérios (calculada aqui, não pelo modelo)."""
    harmonia_cores: int
    padroes: int
    coerencia_estilo: int
    acabamento: int

    @field_validator("*", mode="before")
    @classmethod
    def _clamp(cls, v) -> int:
        return _clamp_0_10(v)

    def media(self) -> int:
        valores = [self.harmonia_cores, self.padroes, self.coerencia_estilo, self.acabamento]
        return _clamp_0_10(sum(valores) / len(valores))


class Veredito(BaseModel):
    analise: str = Field(default="", max_length=600)  # justificativa neutra dos critérios
    criterios: Criterios | None = None
    nota: int = 5
    titulo: str = Field(min_length=1, max_length=80)
    roast: str = Field(min_length=1, max_length=700)
    ponto_forte: str = Field(default="", max_length=200)
    dica: str = Field(default="", max_length=200)
    pecas_citadas: list[str] = Field(default_factory=list)

    @field_validator("nota", mode="before")
    @classmethod
    def _clamp_nota(cls, v) -> int:
        return _clamp_0_10(v)

    @model_validator(mode="after")
    def _nota_pela_rubrica(self):
        # A nota não depende do tom (ácido/gentil): vem só da rubrica
        if self.criterios is not None:
            self.nota = self.criterios.media()
        return self


# ---------- Resposta da API ----------
class Meta(BaseModel):
    modelo_deteccao: str = ""
    modelo_veredito: str = ""
    chamadas_vlm: int = 0
    cache: bool = False
    tempo_ms: int = 0
    pecas_descartadas: int = 0


class RespostaAnalise(BaseModel):
    status: str  # "ok" | "recusado"
    mensagem: str = ""
    modo: Modo
    deteccao: Deteccao | None = None
    veredito: Veredito | None = None
    avisos: list[str] = Field(default_factory=list)
    meta: Meta = Field(default_factory=Meta)
