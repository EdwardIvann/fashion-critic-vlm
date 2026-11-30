# Declaração de uso de IA

O enunciado da P4 permite IA no código e exige que a proposta e o README sejam autorais, com declaração do que foi gerado.

| Parte | Gerado por IA? | Observação |
|---|---|---|
| Estrutura inicial do código (backend, front, testes, scripts) | Sim (Claude, Anthropic) | Revisado e ajustado pelo grupo |
| `docs/SPEC.md` (rascunho técnico) | Sim, com decisões do grupo | Escolha da proposta e da stack feita pelo grupo |
| Prompts (`prompts.py`) | Rascunho por IA | _Grupo: descrever ajustes feitos nos testes_ |
| Correção do raciocínio de modelos "thinking" (`VLM_RACIOCINIO`, `VLM_MAX_TOKENS` em `vlm_client.py`) | Sim (Claude), a partir de erro real com o Nemotron | O modelo gastava os 900 tokens raciocinando e devolvia resposta vazia |
| Visual do front (neumorfismo roxo/azul/branco) e travas contra clique duplo (`App.jsx`, `App.css`, `api.js`) | Sim (Claude), com estilo e paleta escolhidos pelo grupo | Testado em navegador headless: 3 cliques = 1 requisição; contagem após 429 |
| Rubrica da nota, censura de palavrões, pentest e correções de segurança (`test_seguranca.py`) | Sim (Claude), com decisões do grupo | Pentest com imagens de ataque geradas localmente; achados e correções revisados pelo grupo |
| Upload no celular: galeria separada da câmera (`App.jsx`) | Sim (Claude) | `capture` forçava a câmera e escondia a galeria |
| Tom do modo ácido mais satírico (`_ESTILO_ACIDO` em `prompts.py`) | Sim (Claude), a pedido do grupo | O modelo final deixava o roast leve demais; técnicas de deboche explícitas, sem xingamentos |
| Proposta, problema, usuário, justificativas do README | **Não** | Escrito pelo grupo |
| Slides e apresentação | _Preencher_ | |

_Grupo: atualizem esta tabela conforme o projeto evoluir._
