"""Avaliação da etapa de detecção contra anotações feitas à mão (slide 10 da P4).

1. Coloque as fotos em exemplos/
2. Preencha avaliacao/avaliacao.csv (uma linha por foto)
3. python scripts/avaliar.py --repeticoes 3

Métricas:
- acerto tem_pessoa: VLM acertou se há pessoa
- recall de peças: % das peças anotadas que o VLM encontrou
- precisão de peças: % das peças do VLM que estão na anotação (o resto = possível alucinação)
- estabilidade: semelhança (Jaccard) das peças entre repetições — mede variação entre execuções
Cada repetição gasta 1 chamada da cota.
"""
import argparse
import asyncio
import csv
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

from fashion_critic.config import settings  # noqa: E402
from fashion_critic.guardrails import normalizar, preparar_imagem  # noqa: E402
from fashion_critic.pipeline import Pipeline  # noqa: E402
from fashion_critic.rate_limit import OrcamentoGlobal  # noqa: E402
from fashion_critic.vlm_client import ClienteVLM  # noqa: E402


def bate(a: str, b: str) -> bool:
    a, b = normalizar(a), normalizar(b)
    return a == b or a in b or b in a


def jaccard(conjuntos: list[set]) -> float:
    if len(conjuntos) < 2:
        return 1.0
    uniao = set().union(*conjuntos)
    inter = set.intersection(*conjuntos)
    return len(inter) / len(uniao) if uniao else 1.0


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(RAIZ / "avaliacao" / "avaliacao.csv"))
    ap.add_argument("--repeticoes", type=int, default=1)
    ap.add_argument("--max-chamadas", type=int, default=30)
    args = ap.parse_args()

    if settings.vlm_mock:
        print("Aviso: VLM_MOCK=true -> resultados fixos. Desligue no .env para avaliar o modelo real.")

    pipe = Pipeline(ClienteVLM(OrcamentoGlobal(args.max_chamadas)))
    linhas = list(csv.DictReader(open(args.csv, encoding="utf-8")))
    saida = []
    tot = {"pessoa": 0, "recall": 0.0, "precisao": 0.0, "estab": 0.0}

    for ln in linhas:
        foto = RAIZ / "exemplos" / ln["arquivo"]
        esperadas = [p.strip() for p in ln["pecas_esperadas"].split(";") if p.strip()]
        esperado_pessoa = ln["tem_pessoa"].strip().lower() in {"1", "true", "sim"}
        _, data_url = preparar_imagem(foto.read_bytes())

        rodadas = []
        for _ in range(args.repeticoes):
            det, _, _ = await pipe.detectar(data_url)
            pecas = [p.item for p in det.pecas if p.confianca >= settings.confianca_minima]
            rodadas.append((det.tem_pessoa, pecas))

        tem_pessoa, pecas = rodadas[0]
        achadas = [e for e in esperadas if any(bate(e, p) for p in pecas)]
        corretas = [p for p in pecas if any(bate(e, p) for e in esperadas)]
        recall = len(achadas) / len(esperadas) if esperadas else 1.0
        precisao = len(corretas) / len(pecas) if pecas else (1.0 if not esperadas else 0.0)
        estab = jaccard([{normalizar(x) for x in r[1]} for r in rodadas])
        acertou = tem_pessoa == esperado_pessoa

        tot["pessoa"] += acertou
        tot["recall"] += recall
        tot["precisao"] += precisao
        tot["estab"] += estab
        saida.append({
            "arquivo": ln["arquivo"],
            "esperado": "; ".join(esperadas),
            "vlm": "; ".join(pecas),
            "acertou_pessoa": acertou,
            "recall": f"{recall:.2f}",
            "precisao": f"{precisao:.2f}",
            "estabilidade": f"{estab:.2f}",
            "possivel_alucinacao": "; ".join(p for p in pecas if p not in corretas),
        })
        print(f"{ln['arquivo']}: recall {recall:.0%} | precisão {precisao:.0%} | estab {estab:.2f}")

    n = len(linhas) or 1
    print(f"\nImagens: {len(linhas)}  |  acerto tem_pessoa: {tot['pessoa']/n:.0%}  |  "
          f"recall médio: {tot['recall']/n:.0%}  |  precisão média: {tot['precisao']/n:.0%}  |  "
          f"estabilidade média: {tot['estab']/n:.2f}")

    destino = RAIZ / "avaliacao" / "resultados.csv"
    with open(destino, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(saida[0].keys()) if saida else ["arquivo"])
        w.writeheader()
        w.writerows(saida)
    print(f"Detalhes em {destino}")


if __name__ == "__main__":
    asyncio.run(main())
