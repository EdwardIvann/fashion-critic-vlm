"""Controle de abuso em memória (1 instância no Render = suficiente para a P4).

- Limite por IP: janela de 1 minuto e janela diária.
- Orçamento global: nº máximo de chamadas ao OpenRouter por dia (UTC),
  para nunca estourar a cota da conta e guardar reserva para a demo.
"""
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone


class LimiteExcedido(Exception):
    def __init__(self, mensagem: str, retry_after: int):
        super().__init__(mensagem)
        self.retry_after = retry_after


def _dia_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _segundos_ate_meia_noite_utc() -> int:
    agora = datetime.now(timezone.utc)
    return int(86400 - (agora.hour * 3600 + agora.minute * 60 + agora.second))


class LimitadorIP:
    def __init__(self, por_minuto: int, por_dia: int):
        self.por_minuto = por_minuto
        self.por_dia = por_dia
        self._minuto: dict[str, deque] = defaultdict(deque)
        self._dia: dict[str, int] = defaultdict(int)
        self._dia_ref = _dia_utc()
        self._lock = threading.Lock()

    def registrar(self, ip: str) -> None:
        agora = time.monotonic()
        with self._lock:
            if _dia_utc() != self._dia_ref:
                self._dia.clear()
                self._dia_ref = _dia_utc()

            janela = self._minuto[ip]
            while janela and agora - janela[0] > 60:
                janela.popleft()

            if self._dia[ip] >= self.por_dia:
                raise LimiteExcedido("Limite diário de análises atingido para você.", _segundos_ate_meia_noite_utc())
            if len(janela) >= self.por_minuto:
                espera = int(60 - (agora - janela[0])) + 1
                raise LimiteExcedido("Muitas análises seguidas. Aguarde um pouco.", espera)

            janela.append(agora)
            self._dia[ip] += 1


class OrcamentoGlobal:
    def __init__(self, maximo_dia: int):
        self.maximo = maximo_dia
        self._usado = 0
        self._dia_ref = _dia_utc()
        self._lock = threading.Lock()

    def _virar_dia(self):
        if _dia_utc() != self._dia_ref:
            self._usado = 0
            self._dia_ref = _dia_utc()

    def consumir(self, n: int = 1) -> None:
        """Chamado ANTES de cada chamada ao OpenRouter (falhas também contam na cota da conta)."""
        with self._lock:
            self._virar_dia()
            if self._usado + n > self.maximo:
                raise LimiteExcedido("Cota diária do app esgotada. Tente amanhã.", _segundos_ate_meia_noite_utc())
            self._usado += n

    def restante(self) -> int:
        with self._lock:
            self._virar_dia()
            return max(0, self.maximo - self._usado)


def ip_do_cliente(headers, host_fallback: str | None, proxies_confiaveis: int = 1) -> str:
    """IP real do cliente para o limite por IP.

    Cada proxy ACRESCENTA à direita do X-Forwarded-For o IP de quem o chamou. O cliente pode
    escrever o que quiser à esquerda (ex.: "X-Forwarded-For: 1.2.3.4" para trocar de "IP" a cada
    requisição), então só os últimos `proxies_confiaveis` itens são confiáveis. Com 1 proxy
    (Render), o IP real é o ÚLTIMO da lista, nunca o primeiro.
    """
    if proxies_confiaveis > 0:
        ips = [p.strip() for p in headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if ips:
            return ips[-min(proxies_confiaveis, len(ips))]
    return host_fallback or "desconhecido"
