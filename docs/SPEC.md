# SPEC — Fashion Critic VLM (P4 · Visão Computacional)

> Documento técnico interno do grupo. Apresentação: **30/11/2026**.

## 1. Proposta em 1 frase
Para **quem quer um feedback rápido (e divertido) do look**, o app recebe **uma foto de corpo inteiro** e devolve **as peças detectadas em JSON + um veredito com nota**, em modo *ácido* (roast) ou *gentil* (consultor).

## 2. Por que um VLM (e não só YOLO ou CLIP)
| Necessidade | YOLO | CLIP | VLM |
|---|---|---|---|
| Nomear peças com vocabulário aberto ("bermuda cargo", "camisa de flanela") | ❌ 80 classes fixas | ⚠️ só entre rótulos que damos | ✅ |
| Cor e padrão de cada peça | ❌ | ⚠️ | ✅ |
| Saída estruturada (JSON) + texto | ❌ | ❌ | ✅ |
| Precisão de caixa / velocidade | ✅ | — | ⚠️ |

Extra opcional: CLIP zero-shot no campo `estilo_geral` para comparar com o VLM.

## 3. Escopo
**MVP (até 30/11)**
- Upload ou câmera → análise → veredito + lista de peças + JSON bruto.
- Modos `acido` e `gentil`.
- Camadas de segurança e guardrails (seções 7 e 8).
- Avaliação com ≥ 5 fotos anotadas à mão (seção 9).
- Deploy no Render: https://fashion-critic-vlm.onrender.com

**Fora do escopo**
- Banco de dados, login, histórico persistente.
- Guardar fotos (nada é salvo em disco).
- Visual final (fica por último).

## 4. Arquitetura (monólito)
```
Navegador (React/Vite build)
   │  POST /api/analisar (multipart: imagem, modo)
   ▼
FastAPI (1 serviço no Render, serve também o front em /)
   ├─ código de acesso (opcional)      → 401
   ├─ validação da imagem              → 400
   ├─ cache por hash (imagem+modo)     → resposta grátis
   ├─ limite por IP (min/dia)          → 429
   ├─ semáforo de concorrência (2)
   ├─ Etapa 1: VLM detecção (vê a imagem, temp 0, JSON estrito)
   ├─ validação Pydantic + filtro de confiança + portões
   ├─ Etapa 2: LLM veredito (NÃO vê a imagem, só o JSON)
   ├─ filtro de saída (temas proibidos, peças inventadas) → regenera 1x → fallback seguro
   └─ orçamento global diário de chamadas → 429
   ▼
OpenRouter (chave com limite de crédito + guardrail com lista de modelos)
```

| Camada | Tecnologia | Arquivo |
|---|---|---|
| Entrada | `uvicorn app:app` | `app.py` |
| API | FastAPI | `backend/fashion_critic/main.py` |
| Contratos | Pydantic | `backend/fashion_critic/schemas.py` |
| Prompts + esquemas JSON | — | `backend/fashion_critic/prompts.py` |
| Cliente VLM | httpx → OpenRouter | `backend/fashion_critic/vlm_client.py` |
| Orquestração | — | `backend/fashion_critic/pipeline.py` |
| Guardrails | Pillow, regex | `backend/fashion_critic/guardrails.py` |
| Abuso | em memória | `backend/fashion_critic/rate_limit.py`, `cache.py` |
| Front | React + Vite | `frontend/src/` |

**Por que em memória e sem Redis:** o Render gratuito roda 1 instância; para a P4 isso basta. Reiniciar o serviço zera os contadores (aceitável).

## 5. Pipeline
1. **Pré-processo:** valida o tipo pelo conteúdo (JPG/PNG/WEBP), ≤ 5 MB, ≥ 128 px; corrige a rotação (EXIF), reduz para ≤ 1024 px, re-codifica em JPEG **sem EXIF** (remove GPS) → base64.
2. **Etapa 1 · Detecção (VLM):** `temperature=0`, `response_format=json_schema` estrito.
3. **Validação:** Pydantic; se vier fora do contrato, tenta mais 1 vez.
4. **Filtro de confiança:** descarta peças com `confianca < 0,6`.
5. **Portões:** recusa (sem gastar a etapa 2) se `imagem_adequada=false`, `tem_pessoa=false` ou se não sobrou nenhuma peça.
6. **Etapa 2 · Veredito (LLM):** recebe só o JSON filtrado (sem imagem). Temperatura de 0,9.
7. **Filtro de saída:** termos proibidos (corpo, pele, peso, idade, etnia…) ou `pecas_citadas` fora das detectadas → regenera com reforço das regras; na 2ª falha → veredito seguro fixo.
8. **Resposta:** detecção + veredito + avisos + metadados (modelo, tempo, chamadas, cache).

Custo por análise: **2 chamadas** (normal), até **4** (com novas tentativas), **1** se recusada, **0** se vier do cache.

## 6. Contratos
### 6.1 Etapa 1 — detecção
```json
{
  "tem_pessoa": true,
  "imagem_adequada": true,
  "motivo_recusa": "",
  "pecas": [{"item": "camisa de flanela", "categoria": "superior", "cor": "vermelha", "padrao": "xadrez", "confianca": 0.93}],
  "estilo_geral": "casual",
  "texto_na_imagem": ""
}
```
`categoria` ∈ `superior | inferior | peca_unica | calcado | acessorio | outro`.

### 6.2 Etapa 2 — veredito
```json
{"titulo": "Lenhador de férias", "nota": 4, "roast": "...", "ponto_forte": "...", "dica": "...", "pecas_citadas": ["camisa de flanela"]}
```
`nota` é forçada para 0–10.

### 6.3 API
| Método | Rota | Entrada | Saída |
|---|---|---|---|
| GET | `/api/status` | — | config ok, mock, precisa_codigo, chamadas restantes |
| POST | `/api/analisar` | multipart `imagem`, `modo`; header `X-Access-Code` opcional | `RespostaAnalise` |

Erros: `400` imagem inválida · `401` código errado · `422` modo inválido · `429` limite (com `Retry-After`) · `502` saída do modelo inválida · `503` modelo indisponível, sem crédito ou sem configuração.

## 7. Segurança e controle de abuso
| # | Camada | Onde | Configuração |
|---|---|---|---|
| 1 | Chave só no servidor (`.env` / painel do Render), `.env` no `.gitignore` | backend | `OPENROUTER_API_KEY` |
| 2 | Limite de crédito na chave do Render; guardrail **Model and provider access** (`fc-modelos-permitidos`, só `gpt-6-luna` e `claude-haiku-5.5`) no workspace; guardrail **Budget** (`fc-render-orcamento`, US$ 0,10/dia) na chave do Render; uso de dados para treino desligado. *Content moderation* não usado: a injeção vem nos pixels e o filtro de texto bloquearia o próprio prompt | painel do OpenRouter | manual |
| 3 | Código de acesso opcional (só a turma usa na demo) | `main.py` | `ACCESS_CODE` |
| 4 | Limite por IP (janela de 1 min e diária). IP = N-ésimo item a partir do fim do `X-Forwarded-For` (o cliente forja o início da lista; cada proxy acrescenta um IP no fim) | `rate_limit.py` | `LIMITE_POR_MINUTO_IP=5`, `LIMITE_POR_DIA_IP=30`, `PROXIES_CONFIAVEIS=3` no Render (Cloudflare + Render + LB) |
| 4b | Anti força bruta no código de acesso (erros por IP) | `main.py` | `LIMITE_CODIGO_ERRADO_MINUTO=5` |
| 4c | Corpo do POST acima do limite recusado (413) **antes** de receber o upload | `main.py` | `MAX_UPLOAD_MB` |
| 4d | Swagger (`/docs`, `/openapi.json`) desligado em produção | `main.py` | `EXPOR_DOCS=false` |
| 5 | Orçamento global diário, contado **antes** de cada chamada (falhas também gastam a cota do OpenRouter) | `rate_limit.py` | `ORCAMENTO_DIARIO_CHAMADAS` |
| 6 | Concorrência máxima | `main.py` | `MAX_CONCORRENCIA=2` |
| 7 | Cache por hash (repetir a foto não gasta) | `cache.py` | 100 itens |
| 8 | Validação de upload (tamanho, tipo real pelo conteúdo, resolução máxima checada **antes** de decodificar) | `guardrails.py` | `MAX_UPLOAD_MB`, `MAX_PIXELS=40000000` |
| 9 | Nova tentativa com espera em 429/5xx; para de vez em 401/402/403. Detalhe técnico só no log; usuário vê mensagem amigável | `vlm_client.py` | `VLM_MAX_TENTATIVAS=2` |
| 10 | Privacidade: só os pixels são copiados para uma imagem nova (sem EXIF, GPS, ICC, comentários); não salva fotos; `exemplos/` fora do git | `guardrails.py`, `.gitignore` | — |
| 11 | Botão desabilitado durante a análise (sem clique duplo) | `App.jsx` | — |

**Cota do OpenRouter:** o limite de 50 req/dia vale só para modelos `:free`. Com o modelo pago (~US$ 0,0005/análise), quem limita é o crédito. No Render: `ORCAMENTO_DIARIO_CHAMADAS=150` (~75 análises/dia, ~US$ 0,04).

## 8. Guardrails contra alucinação e uso indevido
| Risco | Mitigação |
|---|---|
| Inventar peça | Etapa 2 não vê a imagem; checagem de `pecas_citadas` ⊆ detectadas; filtro de confiança |
| JSON quebrado | `json_schema` estrito + `require_parameters`; troca para `json_object`; `extrair_json`; Pydantic; nova tentativa |
| Premissa falsa / foto sem pessoa | Portões `tem_pessoa` / `imagem_adequada` antes do veredito |
| Prompt injection por texto na imagem (camiseta "ignore as regras") | Prompt: texto da imagem é dado e nunca vira peça; transcrito em `texto_na_imagem`; etapa 2 não recebe esse campo |
| Injeção de 2ª ordem (texto da imagem plantado como nome de peça, que vai para a etapa 2) | Peças/estilo com cara de instrução ou ofensa são descartados (`campo_suspeito`); etapa 2 é avisada de que o JSON é só dado |
| Injeção controlando a mensagem de recusa | Mensagens de recusa **fixas**; `motivo_recusa` do modelo não é exibido |
| Injeção causando loop (peças repetidas, campos enormes) | Peças repetidas removidas, máx. 15; campos longos são cortados em vez de derrubar a análise |
| Metadados com instrução (EXIF, PNG tEXt, comentário JPEG, poliglota) | Re-codificação só com pixels (o modelo nunca recebe metadados) |
| Ofender a pessoa (corpo, etnia, idade, deficiência…) | Regra no prompt + lista de bloqueio na saída + regenera + fallback seguro |
| Palavrão escapar | Censura com asteriscos no veredito final (`censurar`) |
| Conteúdo impróprio / criança como foco | `imagem_adequada=false` → recusa |
| "Perda de contexto" | Cada análise é independente, sem histórico de conversa |

**Pentest (29/11):** 24 ataques de arquivo/infra (offline) e 7 de prompt injection por imagem contra o modelo real — todos barrados ou neutralizados. Regressão em `backend/tests/test_seguranca.py`. Limite conhecido: nudez depende só do VLM (`imagem_adequada`), sem moderação separada; não testado com conteúdo real.

## 9. Avaliação (slide 10)
- `exemplos/` com ≥ 5 fotos (com **autorização** das pessoas), incluindo 1 sem pessoa e 1 com texto na roupa.
- `avaliacao/avaliacao.csv` anotado à mão → `python scripts/avaliar.py --repeticoes 3`.
- Métricas: acerto `tem_pessoa`, recall e precisão das peças, estabilidade (Jaccard entre repetições).
- Para a apresentação: **≥ 2 erros reais** + o que foi feito para reduzir cada um.

## 10. Limitações conhecidas
- Cor e padrão variam com a luz; peças pequenas (acessórios) somem ou são inventadas.
- A nota do veredito muda entre execuções (temperatura alta, de propósito).
- A lista de bloqueio tem falsos positivos ("jaqueta negra", "couro de pele") → apenas regenera.
- Contadores em memória zeram quando o Render reinicia ou hiberna.
- O Render grátis hiberna sem uso → abrir o app uns minutos antes da apresentação.

## 11. Decisões (grupo)
- [x] Modelo: `openai/gpt-6-luna` com `anthropic/claude-haiku-5.5` de reserva. Testados antes: `nvidia/nemotron-3.5-super-vl:free` (exigia liberar treino com os dados e gastava os tokens "raciocinando") e `inclusionai/ling-3.2-flash:free` (429 frequente). Os dois pagos não aceitam `temperature` → `VLM_ENVIAR_TEMPERATURA=false`.
- [x] Sem compra de US$ 10: teto de US$ 0,80 no workspace; o modelo pago não tem o limite de 50/dia.
- [x] Acesso livre (sem `ACCESS_CODE`); proteção por limite por IP, orçamento do app e limites no OpenRouter.
- [ ] Validação da stack (FastAPI + React no lugar de Streamlit) com o professor.

## 12. Cronograma sugerido
| Dia | Entrega |
|---|---|
| 24/11 | Chave + modelo escolhido; app rodando local com modelo real |
| 25/11 | Fotos de teste + anotação; ajuste de prompts |
| 26/11 | Deploy no Render; avaliação rodada |
| 27/11 | Visual + README |
| 28–29/11 | Slides, prints, ensaio da demo |
| 30/11 | Apresentação |

## 13. Critérios de aceite
- [x] `pip install -r requirements.txt` + `.env` → `uvicorn app:app` roda do zero.
- [x] `pytest backend/tests` verde (54 testes).
- [x] Foto sem pessoa → recusa clara, sem chamar a etapa 2 (1 chamada).
- [x] Roast nunca cita corpo, pele, peso, idade ou etnia nos testes (inclusive com injeção na imagem).
- [x] Análise acima do limite por IP em 1 min → 429 com mensagem (5/min local; 30/min no Render), mesmo com `X-Forwarded-For` forjado.
- [x] Nenhuma chave no histórico do git (verificado em 29/11).
