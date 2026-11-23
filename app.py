"""Ponto de entrada pedido no enunciado da P4.

Rodar:  uvicorn app:app --reload
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "backend"))

from fashion_critic.main import app  # noqa: E402,F401
