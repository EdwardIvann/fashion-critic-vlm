"""API FastAPI + entrega do front React (build) na mesma origem."""
import asyncio
import hmac
import logging
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .cache import CacheLRU
from .config import settings
from .guardrails import ImagemInvalida, preparar_imagem
from .pipeline import Pipeline
from .rate_limit import LimitadorIP, LimiteExcedido, OrcamentoGlobal, ip_do_cliente
from .schemas import Modo, RespostaAnalise
from .vlm_client import ClienteVLM, ErroVLM

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("app")

problemas = settings.validar()
if problemas:
    log.warning("Configuração incompleta: %s", "; ".join(problemas))

# Swagger/OpenAPI só em desenvolvimento (EXPOR_DOCS=true): em produção não mapeia a API para curiosos
app = FastAPI(
    title="Fashion Critic VLM", version="0.1.0",
    docs_url="/docs" if settings.expor_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.expor_docs else None,
)

if settings.cors_origins:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                       allow_methods=["GET", "POST"], allow_headers=["*"])

limitador = LimitadorIP(settings.limite_por_minuto_ip, settings.limite_por_dia_ip)
limitador_codigo = LimitadorIP(settings.limite_codigo_errado_minuto, settings.limite_codigo_errado_minuto * 10)
# Corpo máximo de um POST: imagem + folga do multipart. Recusado ANTES de ler o upload.
LIMITE_CORPO = int(settings.max_upload_mb * 1024 * 1024) + 64 * 1024
orcamento = OrcamentoGlobal(settings.orcamento_diario_chamadas)
cache = CacheLRU(maximo=100)
cliente = ClienteVLM(orcamento)
pipeline = Pipeline(cliente)
semaforo = asyncio.Semaphore(settings.max_concorrencia)


@app.exception_handler(LimiteExcedido)
async def _limite(_: Request, exc: LimiteExcedido):
    return JSONResponse(status_code=429, content={"detail": str(exc), "retry_after": exc.retry_after},
                        headers={"Retry-After": str(exc.retry_after)})


@app.exception_handler(ErroVLM)
async def _erro_vlm(_: Request, exc: ErroVLM):
    return JSONResponse(status_code=exc.status, content={"detail": str(exc)})


@app.middleware("http")
async def _limite_corpo(request: Request, call_next):
    """Evita upload gigante: o servidor nem começa a receber um corpo acima do limite."""
    if request.method == "POST":
        tamanho = request.headers.get("content-length", "")
        if not tamanho.isdigit():
            return JSONResponse(status_code=411, content={"detail": "Envio sem tamanho declarado."})
        if int(tamanho) > LIMITE_CORPO:
            return JSONResponse(status_code=413, content={"detail": f"Imagem maior que {settings.max_upload_mb:g} MB."})
    return await call_next(request)


def _ip(request: Request) -> str:
    ip = ip_do_cliente(request.headers, request.client.host if request.client else None,
                       settings.proxies_confiaveis)
    if settings.debug_ip:
        log.info("DEBUG_IP xff=%r client=%r -> ip=%s", request.headers.get("x-forwarded-for"),
                 request.client.host if request.client else None, ip)
    return ip


def _checar_codigo(codigo: str | None, ip: str):
    if settings.access_code and not hmac.compare_digest(codigo or "", settings.access_code):
        limitador_codigo.registrar(ip)  # cada erro conta; estourou -> 429 (anti força bruta)
        raise HTTPException(401, "Código de acesso inválido.")


@app.get("/api/status")
async def status():
    return {
        "ok": not problemas,
        "mock": settings.vlm_mock,
        "precisa_codigo": bool(settings.access_code),
        "modelo_deteccao": "mock" if settings.vlm_mock else settings.modelo_deteccao,
        "chamadas_restantes_hoje": orcamento.restante(),
        "problemas_config": problemas,
    }


@app.post("/api/analisar", response_model=RespostaAnalise)
async def analisar(
    request: Request,
    imagem: UploadFile = File(...),
    modo: Modo = Form(Modo.acido),
    x_access_code: str | None = Header(default=None),
):
    ip = _ip(request)
    _checar_codigo(x_access_code, ip)
    if problemas:
        raise HTTPException(503, "Servidor sem configuração do modelo. Veja /api/status.")

    # Lê no máximo limite+1 bytes para não aceitar uploads gigantes em memória
    limite = int(settings.max_upload_mb * 1024 * 1024)
    dados = await imagem.read(limite + 1)
    try:
        jpeg, data_url = preparar_imagem(dados)
    except ImagemInvalida as e:
        raise HTTPException(400, str(e))

    chave = CacheLRU.chave(jpeg, modo.value)
    if (salvo := cache.obter(chave)) is not None:
        resp = RespostaAnalise.model_validate(salvo)
        resp.meta.cache = True
        resp.meta.chamadas_vlm = 0
        return resp

    # Cache não conta no limite; análise nova conta
    limitador.registrar(ip)

    if semaforo.locked():
        log.info("Fila: aguardando vaga de processamento")
    async with semaforo:
        resp = await pipeline.analisar(data_url, modo)

    cache.salvar(chave, resp.model_dump(mode="json"))
    return resp


# ---------- front (build do Vite) ----------
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{caminho:path}", include_in_schema=False)
    async def spa(caminho: str):
        alvo = DIST / caminho
        if caminho and alvo.is_file() and DIST in alvo.resolve().parents:
            return FileResponse(alvo)
        return FileResponse(DIST / "index.html")
else:
    @app.get("/", include_in_schema=False)
    async def raiz():
        return {"msg": "API no ar. Front não compilado: rode 'npm run build' em frontend/ ou use 'npm run dev'."}
