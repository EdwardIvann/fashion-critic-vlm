"""Lista modelos do OpenRouter que aceitam IMAGEM e suportam saída JSON estruturada.

Uso:  python scripts/listar_modelos.py            (todos)
      python scripts/listar_modelos.py --gratis   (só :free)
"""
import argparse

import httpx

URL = "https://openrouter.ai/api/v1/models"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gratis", action="store_true", help="só modelos gratuitos")
    ap.add_argument("--top", type=int, default=30)
    args = ap.parse_args()

    modelos = httpx.get(URL, timeout=30).json()["data"]
    linhas = []
    for m in modelos:
        entrada = m.get("architecture", {}).get("input_modalities", [])
        params = m.get("supported_parameters", []) or []
        if "image" not in entrada:
            continue
        preco = m.get("pricing", {})
        p_in = float(preco.get("prompt", 0) or 0) * 1e6
        p_out = float(preco.get("completion", 0) or 0) * 1e6
        gratis = m["id"].endswith(":free") or (p_in == 0 and p_out == 0)
        if args.gratis and not gratis:
            continue
        linhas.append((
            p_in + p_out, m["id"], p_in, p_out,
            "sim" if "structured_outputs" in params else "não",
            "sim" if "response_format" in params else "não",
        ))

    linhas.sort()
    print(f"{'modelo':55} {'US$/M in':>9} {'US$/M out':>9}  schema  json")
    for _, mid, pi, po, sch, js in linhas[: args.top]:
        print(f"{mid:55} {pi:9.3f} {po:9.3f}  {sch:6}  {js}")
    print("\nPrefira modelos com schema=sim. Coloque o escolhido em MODELO_DETECCAO no .env.")


if __name__ == "__main__":
    main()
