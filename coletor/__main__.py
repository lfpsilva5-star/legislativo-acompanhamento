"""Coleta e gravação. Uso: python -m coletor [--inicio AAAA-MM-DD] [--fim AAAA-MM-DD]"""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import assuntos, camara, diario, senado
from .rede import definir_prazo

BRASILIA = timezone(timedelta(hours=-3))
DADOS = Path(__file__).resolve().parent.parent / "site" / "dados"
JANELA, MAXIMO = 7, 30
PRAZO_FONTES, PRAZO_ASSUNTOS = 15 * 60, 5 * 60


def ler(p, padrao):
    return json.loads(p.read_text("utf-8")) if p.exists() else padrao


def gravar(p, obj):
    novo = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    if not p.exists() or p.read_text("utf-8") != novo:
        p.write_text(novo, "utf-8")


def periodo(status, ontem):
    """Sete dias, estendidos até a última coleta boa se o robô ficou parado."""
    ini = ontem - timedelta(JANELA - 1)
    for f in status.get("fontes", {}).values():
        if f.get("ate"):
            ini = min(ini, date.fromisoformat(f["ate"]) + timedelta(1))
    return max(ini, ontem - timedelta(MAXIMO - 1))


def mesclar(quadro, fonte, itens):
    """Troca os itens da fonte. Só é chamada quando ela respondeu: na falha, vale o que já havia."""
    quadro["itens"] = [i for i in quadro["itens"] if i["fonte"] != fonte] + \
                      [{**i, "fonte": fonte} for i in itens]
    quadro["coletadas"] = sorted({*quadro["coletadas"], fonte})


def coletar(fontes, ini, fim, pasta, agora, classificar=None):
    status = ler(pasta / "status.json", {"fontes": {}})
    dias = senado.dias_entre(ini, fim)
    vazio = lambda: {"itens": [], "coletadas": []}
    resumo = {d: ler(pasta / f"{d}.json", vazio()) for d in dias}
    tram = {d: ler(pasta / f"{d}-tramitacao.json", vazio()) for d in dias}

    antes = assuntos.conhecidos([*resumo.values(), *tram.values()])
    definir_prazo(PRAZO_FONTES)

    def executar(nome):
        t = time.time()
        try:
            print(f"inicia {nome}", flush=True)
            achados = fontes[nome](ini, fim)
            print(f"termina {nome}", flush=True)
            return achados, None, time.time() - t
        except Exception as e:  # uma fonte fora do ar não derruba as demais
            return None, e, time.time() - t

    with ThreadPoolExecutor(3) as ex:
        resultados = dict(zip(fontes, ex.map(executar, fontes)))
    for nome, (achados, erro, seg) in resultados.items():
        reg = status["fontes"].setdefault(nome, {})
        if erro is None:
            for d in dias:
                mesclar((tram if nome.endswith("tramitacao") else resumo)[d], nome, achados.get(d, []))
            reg.update(ok=True, ate=max(fim, reg.get("ate", "")), em=agora)
            reg.pop("erro", None)
            print(f"ok     {nome}: {sum(map(len, achados.values()))} itens em {seg:.0f}s", flush=True)
        else:
            # O detalhe do erro fica só no log: o status é publicado na página.
            reg.update(ok=False, erro=type(erro).__name__, falhou_em=agora)
            print(f"FALHOU {nome}: {erro}", flush=True)
    if classificar:
        t = time.time()
        definir_prazo(PRAZO_ASSUNTOS)
        classificar([*resumo.values(), *tram.values()], int(fim[:4]), antes)
        print(f"ok     assuntos em {time.time() - t:.0f}s", flush=True)
    status["atualizado"] = agora
    status["assuntos"] = {k: v[0] for k, v in assuntos.ASSUNTOS.items()}
    pasta.mkdir(parents=True, exist_ok=True)
    for d in dias:
        for quadro, sufixo in ((resumo, ""), (tram, "-tramitacao")):
            quadro[d]["itens"].sort(key=lambda i: (i["fonte"], i["id"]))
            gravar(pasta / f"{d}{sufixo}.json", quadro[d])
    indice = ler(pasta / "indice.json", {})
    for d in dias:
        cont = {}
        for i in resumo[d]["itens"]:
            if not i["massa"]:
                cont[i["secao"]] = cont.get(i["secao"], 0) + 1
        indice[d] = {"n": cont, "tramitacao": len(tram[d]["itens"])}
    gravar(pasta / "indice.json", indice)
    gravar(pasta / "status.json", status)
    return status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inicio")
    ap.add_argument("--fim")
    a = ap.parse_args()
    agora = datetime.now(BRASILIA)
    fim = date.fromisoformat(a.fim) if a.fim else agora.date() - timedelta(1)
    ini = date.fromisoformat(a.inicio) if a.inicio else periodo(ler(DADOS / "status.json", {}), fim)
    if ini > fim:
        ap.error("--inicio é posterior a --fim")
    fontes = {**senado.FONTES, **camara.FONTES, **(diario.FONTES if diario.configurado() else {})}
    print(f"Coletando de {ini} a {fim}", flush=True)
    st = coletar(fontes, ini.isoformat(), fim.isoformat(), DADOS, agora.isoformat(timespec="minutes"),
                 assuntos.aplicar)
    return 1 if not any(st["fontes"][f]["ok"] for f in fontes) else 0


if __name__ == "__main__":
    sys.exit(main())
