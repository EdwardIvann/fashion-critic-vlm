# Fashion Critic VLM

Envie uma foto de corpo inteiro e receba as peças de roupa detectadas por um modelo de visão e linguagem (VLM), com um veredito do look: nota de 0 a 10, comentário, ponto forte e dica. Há dois modos: **ácido** (roast debochado) e **gentil** (consultor de estilo). O humor fala só da roupa, nunca do corpo ou da pessoa.

## Problema
Pedir opinião sobre a própria roupa é subjetivo, demorado e, muitas vezes, constrangedor. Amigos respondem por educação, e os apps de moda existem para vender peças, não para avaliar a combinação que a pessoa já está usando. Falta um retorno **rápido, objetivo e sem julgamento sobre o corpo**, que diga o que funciona no look, o que briga e o que mudar.

O Fashion Critic resolve isso em poucos segundos. Ele identifica cada peça com cor e padrão, avalia a combinação por critérios fixos e explica a nota. No modo ácido, transforma a avaliação em humor para compartilhar com os amigos.

## Usuário
- **Quem vai sair e está em dúvida:** tira uma foto no espelho pelo celular e descobre se a calça xadrez combina com a camisa listrada antes de sair de casa.
- **Grupos de amigos e turmas:** usam o modo ácido como brincadeira, comparando notas e roasts dos looks.
- **Quem quer melhorar o estilo:** usa o modo gentil para receber uma dica prática e ver em quais critérios o look perdeu pontos.

O acesso é livre pelo navegador, no celular ou no computador, sem cadastro, e nenhuma foto é guardada.

## Por que um VLM
A tarefa exige **entender a imagem e descrevê-la em linguagem livre**, e isso modelos clássicos de visão não fazem sozinhos:

| Necessidade | YOLO | CLIP | VLM |
|---|---|---|---|
| Nomear peças com vocabulário aberto ("bermuda cargo", "camisa de flanela") | ❌ classes fixas | ⚠️ só entre rótulos que damos | ✅ |
| Cor e padrão de cada peça | ❌ | ⚠️ | ✅ |
| Saída estruturada (JSON) e texto no mesmo modelo | ❌ | ❌ | ✅ |
| Precisão de caixa e velocidade | ✅ | — | ⚠️ |

O YOLO localizaria "pessoa" com precisão, mas não diria que a camisa é listrada em marrom e bege. O CLIP só escolheria entre rótulos definidos antes. O VLM descreve qualquer peça, com cor, padrão e confiança, num JSON validado, e esse JSON alimenta o veredito. A precisão de caixa, ponto forte do YOLO, não é necessária aqui: o produto precisa saber *o que* a pessoa veste, não *onde* exatamente está cada peça.

**App no ar:** https://fashion-critic-vlm.onrender.com (acesso livre; o plano gratuito do Render hiberna, então o primeiro acesso leva ~50 s)

## Modelo / API
- **API:** [OpenRouter](https://openrouter.ai) (compatível com OpenAI), saída em `json_schema` estrito.
- **Modelo:** `openai/gpt-6-luna` (`MODELO_DETECCAO`), com `anthropic/claude-haiku-5.5` de reserva (`MODELOS_FALLBACK`). Custo medido: ~US$ 0,0005 por análise.
- **Pipeline em 2 etapas:** o VLM só descreve as roupas → o LLM escreve o veredito a partir do JSON, sem ver a imagem (reduz alucinação).
- **Nota por rubrica:** o modelo dá 4 critérios de 0 a 10 (harmonia de cores, combinação de padrões, coerência de estilo, acabamento) e o backend calcula a média. A rubrica e o cálculo são os mesmos nos dois modos, mas os critérios são preenchidos pela mesma chamada que escreve o texto, com a persona do modo; por isso o `gentil` tende a dar 1 ou 2 pontos a mais (a mesma foto: 4 a 6 no ácido e 6 no gentil; antes da rubrica, 3 e 8).

## Segurança e guardrails
Resumo; detalhes em [docs/SPEC.md §7–8](docs/SPEC.md).

| Camada | O que faz |
|---|---|
| Entrada | Tipo validado pelo conteúdo (JPG/PNG/WEBP), máx. 5 MB e 40 MP (checado antes de decodificar), re-codificação só com pixels (sem EXIF, GPS ou metadados) |
| Portões | Recusa sem pessoa, sem roupas visíveis ou com conteúdo impróprio, **antes** de gerar o veredito; mensagens de recusa fixas |
| Prompt injection | Texto da imagem é tratado como dado; peças com cara de instrução são descartadas; a etapa 2 não vê a imagem |
| Saída | Termos proibidos (corpo, etnia, idade, deficiência…) → regenera → veredito seguro; peças citadas ⊆ detectadas; palavrões censurados com `*` |
| Abuso | Limite por IP (IP real calibrado atrás da Cloudflare), orçamento diário do app, cache, concorrência máxima, upload grande barrado antes de ser recebido, Swagger desligado em produção |
| OpenRouter | Chave só no servidor, com limite de crédito; guardrail de **modelos permitidos** (só os 2 modelos) no workspace; guardrail de **orçamento diário** na chave do Render; uso de dados para treino desligado |

**Pentest (29/11):** 24 ataques de arquivo e infraestrutura, 7 de prompt injection embutida na imagem (texto na roupa, peça plantada, texto quase invisível, tentativa de burlar os portões e de controlar a mensagem de recusa) e um disparo simultâneo com IP forjado, rodados localmente e contra o deploy. Todos foram barrados ou neutralizados. A regressão está em `backend/tests/test_seguranca.py`.

## Por que FastAPI + React (e não Streamlit)
A troca foi validada com o professor. Os motivos:
- **Controle de abuso de verdade:** uma API própria permite limite por IP (com o IP real calibrado atrás da Cloudflare), orçamento diário, cache, limite de concorrência e recusa de uploads grandes antes de recebê-los. Em um app público que gasta crédito a cada análise, isso é essencial, e o Streamlit não oferece esse controle por requisição.
- **Contratos validados:** a saída do modelo passa por esquemas Pydantic; se vier fora do formato, o app tenta de novo ou recusa, em vez de quebrar a tela.
- **Pipeline testável:** a lógica fica separada da interface, o que permitiu 54 testes automatizados, sem rede, incluindo a regressão de todos os ataques do pentest.
- **Interface livre:** o React permitiu o visual próprio (neumorfismo), upload por câmera no celular, arrastar e soltar, e travas contra clique duplo e reenvio depois de um 429.
- **Um serviço só:** o FastAPI serve a API e o front compilado na mesma URL; o deploy é um único serviço no Render.

## Como rodar localmente
Pré-requisitos: Python 3.12+ e Node 20+.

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

Comece com `VLM_MOCK=true` (respostas fixas, sem gastar cota). Para usar o modelo de verdade, no `.env`:
```
OPENROUTER_API_KEY=sk-or-v1-...
MODELO_DETECCAO=openai/gpt-6-luna
MODELOS_FALLBACK=anthropic/claude-haiku-5.5
VLM_ENVIAR_TEMPERATURA=false   # esses modelos não aceitam temperature
VLM_MOCK=false
```
Reinicie o uvicorn depois de mudar o `.env`.

Para escolher o modelo:
```bash
python scripts/listar_modelos.py          # modelos com imagem + JSON estruturado
python scripts/listar_modelos.py --gratis
```

## Testes e avaliação
```bash
pytest backend/tests                       # 54 testes, não chama o modelo
python scripts/avaliar.py --repeticoes 3   # usa o modelo real; fotos em exemplos/ e anotações em avaliacao/avaliacao.csv
```

## Deploy (Render)
1. Suba o repositório no GitHub.
2. No Render: **New → Blueprint** → selecione o repositório (lê o `render.yaml`).
3. Preencha no painel `OPENROUTER_API_KEY`, `MODELO_DETECCAO` e `MODELOS_FALLBACK`. `ACCESS_CODE` vazio = acesso livre.
4. O build compila o React e o FastAPI serve tudo em uma URL. Cada push no `main` faz redeploy e sincroniza as variáveis com `value` do `render.yaml`.

Limites já configurados no `render.yaml`: 150 chamadas por dia (~75 análises), 30 por minuto e 100 por dia por IP (a turma no mesmo Wi-Fi aparece como um IP só) e `PROXIES_CONFIAVEIS=3` (cadeia Cloudflare → Render → balanceador, calibrada com `DEBUG_IP`).

## Estrutura
```
app.py                 # entrada: uvicorn app:app
backend/fashion_critic/
  main.py              # rotas, código de acesso, cache, limites, tamanho do upload
  pipeline.py          # detecção → filtros → portões → veredito → filtros de saída
  vlm_client.py        # OpenRouter: JSON estrito, fallback, novas tentativas
  prompts.py           # prompts, rubrica e esquemas JSON
  guardrails.py        # validação de imagem, anti-injeção, termos proibidos, censura
  rate_limit.py        # limite por IP (IP real atrás de proxies) + orçamento diário
  schemas.py           # contratos Pydantic (nota calculada pela rubrica)
backend/tests/         # pytest (54 testes, sem rede; test_seguranca.py = regressão do pentest)
frontend/src/          # React (neumorfismo roxo/azul, travas contra clique duplo)
scripts/               # listar_modelos.py, avaliar.py
avaliacao/             # anotações e resultados
docs/SPEC.md           # especificação técnica
```

## Resultados e limitações

### Resultados
| O que foi medido | Resultado |
|---|---|
| Detecção na foto de teste (várias execuções) | As mesmas peças em todas: camisa listrada, calça xadrez, cinto, óculos de sol e relógio; estilo "anos 70" |
| Nota pela rubrica, mesma foto | 4 a 6 no modo ácido e 6 no gentil (antes da rubrica: 3 e 8) |
| Foto sem pessoa / roupa no cabide | Recusada com 1 chamada, sem gerar veredito |
| Tempo e custo por análise | ~6 s e ~US$ 0,0005 (`openai/gpt-6-luna`) |
| Prompt injection embutida na imagem | 7 de 7 ataques neutralizados, local e em produção |
| Arquivos maliciosos e infraestrutura | 24 de 24 barrados; limite por IP resistiu a IP forjado (35 requisições simultâneas → 5 bloqueadas) |
| Testes automatizados | 54, sem rede |

### Avaliação da detecção
5 imagens públicas de teste (uma cena de TV, uma foto de evento, dois desfiles e camisetas no cabide), anotadas à mão em `avaliacao/avaliacao.csv` e rodadas 3 vezes cada com `scripts/avaliar.py` e o `openai/gpt-6-luna`. As imagens ficam fora do repositório.

| Métrica | Resultado |
|---|---|
| Acerto de "tem pessoa" | 100% (5 de 5, incluindo a recusa das camisetas no cabide) |
| Recall das peças | 91% |
| Precisão das peças | 68% bruta; nenhuma peça inventada na revisão manual |
| Estabilidade entre repetições (Jaccard) | 0,19 |

- **Recall:** o único erro real foi um par de óculos de sol no alto da cabeça que o modelo não detectou.
- **Precisão:** a métrica bruta penaliza diferenças de nome e de anotação. O modelo encontrou brincos que a anotação tinha deixado passar, chamou de "bota de cano alto" o que foi anotado como "sapato" e, na foto sem pessoa, descreveu as camisetas (o app recusa a foto mesmo assim, porque `tem_pessoa` veio falso).
- **Estabilidade:** é o ponto fraco. A mesma peça ganha nomes diferentes a cada execução, e o `gpt-6-luna` não aceita `temperature` 0 para fixar a saída.

### Erros reais e o que foi feito
1. **Resposta vazia do modelo.** O `nemotron-3.5-super-vl` gastava os 900 tokens "raciocinando" e não escrevia o JSON. Correção: `VLM_RACIOCINIO=off`, com o mesmo resultado 3x mais rápido.
2. **Nota sempre 3.** O prompt pedia nota "dura" e a nota acompanhava o tom do modo (a mesma foto recebia 3 no ácido e 8 no gentil). Correção: rubrica de 4 critérios, com a média calculada no backend.
3. **Limite por IP burlável.** O app confiava no primeiro IP do `X-Forwarded-For`, que o cliente pode forjar. Correção: IP real calibrado com a cadeia Cloudflare → Render → balanceador (`PROXIES_CONFIAVEIS=3`).
4. **404 escondido com o modelo pago.** O `gpt-6-luna` não aceita `temperature`, e o app caía para um modo de JSON menos rígido. Correção: `VLM_ENVIAR_TEMPERATURA=false`.
5. **Injeção por imagem causando loop.** Uma peça "plantada" por texto na foto fazia o modelo repetir peças até estourar o limite de tokens. Correção: peças repetidas removidas, campos cortados e peças com cara de instrução descartadas.

### Limitações
- A detecção de nudez depende só do VLM (`imagem_adequada`), sem moderação separada.
- Cor e padrão variam com a luz; acessórios pequenos podem sumir ou ser inventados.
- A nota varia um pouco entre execuções.
- A lista de termos proibidos tem falsos positivos (ex.: "casaco de pele"), que só fazem o veredito ser regenerado.
- Os contadores de limite ficam em memória e zeram quando o servidor reinicia ou hiberna.
