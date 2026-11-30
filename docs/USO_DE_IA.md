# Declaração de Uso de IA

Conforme a *Política de Uso — Assistentes de IA e LLMs* da disciplina (Visão Computacional · CESAR School · 2026.2).

## Identificação da atividade

| Campo | Valor |
|---|---|
| Disciplina | Visão Computacional — VC001 |
| Data | 30/11/2026 |
| Alunos | Ivan Edward · Davi Melo · Elizabete Barbosa |
| Atividade | Prática 4 — Sua Aplicação com VLM (Fashion Critic VLM) |
| Repositório | https://github.com/EdwardIvann/fashion-critic-vlm |

---

## Seção A — Uso de LLM / assistente de IA

**Utilizou IA?** Sim.

### Modelo(s) usado(s)

| Ferramenta | Modelo | Uso |
|---|---|---|
| Claude (claude.ai, com acesso a arquivos e ao GitHub) | Claude Opus 5.5 (Anthropic) | Análise do enunciado, escolha da proposta e da stack, spec, estrutura inicial do código, configuração do OpenRouter, slides e roteiro |
| Claude Code (VS Code) | Claude Opus 5.5 (Anthropic) | Desenvolvimento a partir da estrutura inicial: prompts, rubrica, visual, pentest e correções, deploy no Render |

Os commits feitos com IA estão marcados no histórico do git com `Co-Authored-By: Claude Opus 5.5`.

> Os modelos `openai/gpt-6-luna` e `anthropic/claude-haiku-5.5`, chamados pelo OpenRouter, são parte do **produto** (o VLM do app), não ferramentas de elaboração da entrega.

### Resposta gerada (o que foi incorporado à entrega)

| Parte da entrega | Gerado por IA | Onde |
|---|---|---|
| Comparação das propostas (análise médica × roast de roupas) e da stack (Streamlit × FastAPI + React) | Análise e recomendação | Conversa |
| Especificação técnica | Rascunho completo | `docs/SPEC.md` (ver Seção C) |
| Estrutura inicial do código: backend FastAPI, pipeline em 2 etapas, cliente do OpenRouter, guardrails, limite por IP, cache, front React, testes, scripts | Código | Commit `9a6defc` e seguintes |
| Ajustes posteriores: raciocínio desligado, visual neumórfico, censura de palavrões, rubrica de 4 critérios, correções do pentest, suporte a modelos sem `temperature`, IP real atrás de proxies | Código | Commits `b2ab48a` a `654211d` |
| Upload no celular: galeria separada da câmera | Código | `frontend/src/App.jsx` (commit `330f2fa`) |
| Tom do modo ácido mais satírico, sem xingamentos (a pedido do grupo) | Prompt | `backend/fashion_critic/prompts.py` (commit `22c9a97`) |
| Passo a passo do OpenRouter (workspace, chave, limites, guardrails) e escolha dos modelos | Orientação | Conversa |
| Seções técnicas do README (como rodar, estrutura, segurança, resultados) | Texto | `README.md` |
| Slides da apresentação (16 slides, com notas do apresentador) | Deck completo, a partir do roteiro do grupo | `docs/slides_P4_fashion_critic_vlm.pdf` |
| Roteiro de falas por slide e perguntas prováveis | Texto | Documento compartilhado (fora do repositório) |
| Desfoque do print de recusa | Edição de imagem | `docs/prints/01_recusa_imagem_inadequada.png` |

### Adaptações realizadas

- **Decisões do grupo:** a proposta (roast de roupas), a stack (FastAPI + React no Render, monólito, sem banco) e o uso do OpenRouter foram escolhidos pelo grupo depois de comparar as opções. A troca do Streamlit por FastAPI + React foi validada com o professor.
- **Proposta e README:** as seções de problema, usuário e justificativas do README foram escritas pelo grupo.
- **Validação com testes reais:** o grupo testou os modelos gratuitos (Nemotron VL e Ling 3.2 Flash), identificou falhas reais (resposta vazia, erro 429, 404 por `temperature`) e decidiu pelo `gpt-6-luna` com o `claude-haiku-5.5` de reserva.
- **Questionamento da IA:** o grupo contestou a afirmação de que "o modo muda o tom, não a nota"; a verificação no código confirmou que o modo gentil tende a dar nota maior, e o slide e o README foram corrigidos.
- **Slides:** identidade visual, nomes e conteúdo aprovados pelo grupo; o PDF final foi revisado antes da entrega.

---

## Seção B — Uso de skill (Claude Code / SKILL.md)

**Utilizou skill?** Sim.

Skill utilizada: `slides` (tipo de artefato Slides do Claude), usada para montar o deck da apresentação.

---

## Seção C — Uso de SDD (System Design Document)

**Utilizou SDD?** Sim.

| Campo | Valor |
|---|---|
| Arquivo SDD | [`docs/SPEC.md`](SPEC.md) |

---

## Declaração de responsabilidade

Declaramos que:

- As informações prestadas nesta declaração são verdadeiras e completas.
- Compreendemos e somos responsáveis por todo o conteúdo entregue, incluindo as partes geradas com auxílio de IA.
- Estamos cientes de que a omissão do uso de IA configura conduta academicamente desonesta.

Ivan Edward · Davi Melo · Elizabete Barbosa — 30/11/2026
