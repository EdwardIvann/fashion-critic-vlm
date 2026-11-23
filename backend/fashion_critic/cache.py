"""Cache LRU em memória: mesma foto + mesmo modo = não paga de novo."""
import hashlib
import threading
from collections import OrderedDict


class CacheLRU:
    def __init__(self, maximo: int = 100):
        self.maximo = maximo
        self._dados: OrderedDict[str, dict] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def chave(imagem: bytes, modo: str) -> str:
        return hashlib.sha256(imagem).hexdigest() + ":" + modo

    def obter(self, chave: str) -> dict | None:
        with self._lock:
            if chave not in self._dados:
                return None
            self._dados.move_to_end(chave)
            return self._dados[chave]

    def salvar(self, chave: str, valor: dict) -> None:
        with self._lock:
            self._dados[chave] = valor
            self._dados.move_to_end(chave)
            while len(self._dados) > self.maximo:
                self._dados.popitem(last=False)
