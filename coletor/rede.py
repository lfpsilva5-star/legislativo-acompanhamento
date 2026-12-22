"""Acesso HTTP com novas tentativas e paralelismo moderado."""
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from html import unescape

import requests

AGENTE = "legislativo-por-dia/1.0"
_local = threading.local()
_limite = float("inf")


def definir_prazo(segundos):
    """Depois do prazo, novas consultas falham na hora e a fonte fica para a próxima coleta."""
    global _limite
    _limite = time.monotonic() + segundos


def sessao():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
        _local.s.headers.update({"User-Agent": AGENTE, "Accept": "application/json"})
    return _local.s


def baixar(url, params=None, tentativas=4, espera=30):
    erro = None
    for n in range(tentativas):
        if time.monotonic() > _limite:
            raise RuntimeError(f"{url}: prazo da coleta esgotado")
        try:
            r = sessao().get(url, params=params, timeout=(15, espera))
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            erro = e
            resp = getattr(e, "response", None)
            if resp is not None and 400 <= resp.status_code < 500 and resp.status_code != 429:
                break
            if n < tentativas - 1:
                time.sleep(2 ** (n + 1))
    raise RuntimeError(f"{url}: {erro}")


def em_paralelo(funcao, itens, trabalhadores=6):
    with ThreadPoolExecutor(trabalhadores) as ex:
        return list(ex.map(funcao, itens))


def lista(x):
    """O Senado devolve objeto, lista ou vazio conforme a quantidade."""
    if not x:
        return []
    return x if isinstance(x, list) else [x]


def limpar(t):
    return " ".join(unescape(re.sub(r"</?[a-zA-Z][^>]*>", " ", str(t or ""))).split())
