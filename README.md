# Fashion Critic VLM

> ⚠️ **As seções marcadas com ✍️ devem ser escritas pelo grupo** (o enunciado exige proposta e README autorais). As seções técnicas foram geradas com apoio de IA e estão declaradas em [docs/USO_DE_IA.md](docs/USO_DE_IA.md).

## ✍️ Problema
_Escrever: qual problema o app resolve e por que importa._

## ✍️ Usuário
_Escrever: quem usa e em que situação._

## ✍️ Por que um VLM
_Escrever com as palavras do grupo (base técnica: [docs/SPEC.md §2](docs/SPEC.md))._

## Modelo / API
- **API:** [OpenRouter](https://openrouter.ai) (compatível com OpenAI), saída em `json_schema` estrito.
- **Modelo de detecção:** `_preencher_` (variável `MODELO_DETECCAO`).
- **Pipeline em 2 etapas:** o VLM só descreve as roupas → o LLM escreve o veredito a partir do JSON, sem ver a imagem (reduz alucinação).

## ✍️ Por que FastAPI + React (e não Streamlit)
_Escrever a justificativa do grupo (base: API própria para rate limit por IP, validação Pydantic, pipeline testável, visual livre)._

## Como rodar localmente
Pré-requisitos: Python 3.11+ e Node 20+.

```bash
# 1. backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # Linux/Mac: cp .env.example .env
uvicorn app:app --reload        # http://localhost:8000/api/status

# 2. front (outro terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

Comece com `VLM_MOCK=true` (respostas fixas, sem gastar cota). Para usar o modelo de verdade: preencha `OPENROUTER_API_KEY` e `MODELO_DETECCAO`, e mude para `VLM_MOCK=false`.

Para escolher o modelo:
```bash
python scripts/listar_modelos.py          # modelos com imagem + JSON estruturado
python scripts/listar_modelos.py --gratis
```

## Testes e avaliação
```bash
pytest backend/tests                       # não chama o modelo
python scripts/avaliar.py --repeticoes 3   # usa o modelo real; fotos em exemplos/ e anotações em avaliacao/avaliacao.csv
```

## Deploy (Render)
1. Suba o repositório no GitHub.
2. No Render: **New → Blueprint** → selecione o repositório (lê o `render.yaml`).
3. Preencha `OPENROUTER_API_KEY`, `MODELO_DETECCAO` e (opcional) `ACCESS_CODE` no painel.
4. O build compila o React e o FastAPI serve tudo em uma URL.

## Estrutura
```
app.py                 # entrada: uvicorn app:app
backend/fashion_critic/
  main.py              # rotas, código de acesso, cache, limites
  pipeline.py          # detecção → portões → veredito → filtros
  vlm_client.py        # OpenRouter: JSON estrito, fallback, novas tentativas
  prompts.py           # prompts e esquemas JSON
  guardrails.py        # validação de imagem, filtros de saída
  rate_limit.py        # limite por IP + orçamento diário
  schemas.py           # contratos Pydantic
backend/tests/         # pytest (32 testes, sem rede)
frontend/src/          # React (visual básico)
scripts/               # listar_modelos.py, avaliar.py
avaliacao/             # anotações e resultados
docs/SPEC.md           # especificação técnica
```

## ✍️ Resultados e limitações
_Preencher depois de rodar `scripts/avaliar.py`: tabela de acertos e pelo menos 2 erros reais com o que foi feito._
