"""Dados abertos da Câmara dos Deputados."""
import re
from collections import defaultdict

from .rede import baixar, em_paralelo, limpar

API = "https://dadosabertos.camara.leg.br/api/v2"
PRINCIPAIS = ("PL", "PEC", "PLP", "PDL", "MPV", "PLV", "PRC")
TRAMITAM = ("PL", "PEC", "PLP", "PDL", "MPV", "PLV")
TEXTO = r"(projeto|proposta de emenda|substitutivo|medida provisória|redação final|subemenda substitutiva)"
RADIO = re.compile(r"radiodifus|rádio comunitária|sons e imagens", re.I)


def url_prop(i):
    return f"https://www.camara.leg.br/propostas-legislativas/{i}"


def titulo(p):
    ano = p.get("ano")
    return f"{p['siglaTipo']} {p['numero']}" + (f"/{ano}" if ano else "")


def paginas(rota, **params):
    params = {"itens": 100, **params}
    pagina, saida = 1, []
    while True:
        r = baixar(f"{API}/{rota}", {**params, "pagina": pagina})
        saida += r["dados"]
        if not any(l["rel"] == "next" for l in r.get("links", [])):
            return saida
        pagina += 1


def classificar(descricoes, plenario):
    """Rótulo do resultado. Só afirma aprovação do texto quando a fonte a afirma."""
    achado = ""
    for d in descricoes:
        m = re.match(rf"(aprovad|rejeitad)[oa]s?\b(.*?)\b(?:o|a)s? {TEXTO}", d, re.I)
        if m and not re.search(r"requerimento|destaque de|emenda d", d[: m.end()], re.I):
            verbo = "Aprovado" if m[1].lower() == "aprovad" else "Rejeitado"
            turno = re.search(r"(primeiro|segundo) turno", d, re.I)
            onde = " em plenário" if plenario else " na comissão"
            achado = verbo + onde
            if turno:
                achado += " em " + ("1º" if turno[1].lower() == "primeiro" else "2º") + " turno"
        elif re.match(r"(aprovado|rejeitado) o parecer", d, re.I) and not achado:
            achado = "Parecer " + d.split()[0].lower()
    return achado


REFLEXO = re.compile(r"(aprovado|rejeitado) o requerimento nº .*urgência|alteração do regime de tramitação|"
                     r"realizar o encaminhamento|dispensada a leitura", re.I)


def urgencia(descricoes):
    for d in descricoes:
        m = re.match(r"(aprovado|rejeitado)\b.*?requerimento de urgência", d, re.I)
        if m:
            return "Urgência " + ("aprovada" if m[1].lower() == "aprovado" else "rejeitada")
    return ""


def votacoes(ini, fim):
    brutas = paginas("votacoes", dataInicio=ini, dataFim=fim)
    ids = sorted({v["id"].split("-")[0] for v in brutas})
    lotes = [ids[i:i + 50] for i in range(0, len(ids), 50)]
    props = {}
    for ps in em_paralelo(lambda l: paginas("proposicoes", id=",".join(l)), lotes):
        props.update({str(p["id"]): p for p in ps})
    grupos = defaultdict(list)
    for v in sorted(brutas, key=lambda v: (v["dataHoraRegistro"] or "", v["id"])):
        grupos[(v["data"], v["siglaOrgao"], v["id"].split("-")[0])].append(v)
    dias = defaultdict(list)
    for (dia, orgao, pid), vs in grupos.items():
        p = props.get(pid)
        plen = orgao == "PLEN"
        desc = [limpar(v["descricao"]) for v in vs]
        principal = bool(p) and p["siglaTipo"] in PRINCIPAIS
        rotulo = classificar(desc, plen) if principal else urgencia(desc) if plen else ""
        # A base repete o voto de um requerimento em cada projeto apensado.
        so_reflexo = not rotulo and all(REFLEXO.match(d) for d in desc)
        dias[dia].append({
            "secao": "votado", "casa": "CD", "id": f"cd-v-{dia}-{orgao}-{pid}",
            "titulo": titulo(p) if p else "Votação sem proposição identificada",
            "ementa": limpar(p["ementa"]) if p else "",
            "orgao": "Plenário" if plen else orgao, "plenario": plen,
            "resultado": rotulo,
            "passos": desc, "massa": so_reflexo or not (principal or rotulo), "url": url_prop(pid),
        })
    return dias


def sessoes(ini, fim):
    evs = paginas("eventos", dataInicio=ini, dataFim=fim)

    def montar(e):
        pauta = []
        if "Deliberativa" in e["descricaoTipo"] and "Não" not in e["descricaoTipo"] \
                and "Cancelad" not in e["situacao"]:
            for i in baixar(f"{API}/eventos/{e['id']}/pauta")["dados"]:
                p = i.get("proposicaoRelacionada_") or i.get("proposicao_") or {}
                if not p.get("id"):
                    p = i.get("proposicao_") or {}
                pauta.append({"titulo": limpar(i.get("titulo")), "ementa": limpar(p.get("ementa")),
                              "situacao": limpar(i.get("situacaoItem")),
                              "url": url_prop(p["id"]) if p.get("id") else ""})
        orgs = e.get("orgaos") or []
        return e["dataHoraInicio"][:10], {
            "secao": "discutido", "casa": "CD", "id": f"cd-e-{e['id']}",
            "titulo": " / ".join(o["nomeResumido"] or o["sigla"] for o in orgs) or "Câmara dos Deputados",
            "tipo": e["descricaoTipo"], "ementa": limpar(e["descricao"]),
            "hora": e["dataHoraInicio"][11:16], "situacao": e["situacao"],
            "plenario": any(o["sigla"] == "PLEN" for o in orgs), "pauta": pauta,
            "massa": "Cancelad" in e["situacao"],
            "url": f"https://www.camara.leg.br/evento-legislativo/{e['id']}",
        }
    dias = defaultdict(list)
    for dia, item in em_paralelo(montar, evs):
        dias[dia].append(item)
    return dias


def apresentadas(ini, fim):
    ps = paginas("proposicoes", dataApresentacaoInicio=ini, dataApresentacaoFim=fim,
                 siglaTipo=",".join(PRINCIPAIS))

    def montar(p):
        aut = [a["nome"] for a in baixar(f"{API}/proposicoes/{p['id']}/autores")["dados"]]
        autoria = ", ".join(aut[:3]) + (f" e outros {len(aut) - 3}" if len(aut) > 3 else "")
        em = limpar(p["ementa"])
        return p["dataApresentacao"][:10], {
            "secao": "apresentado", "casa": "CD", "id": f"cd-p-{p['id']}",
            "titulo": titulo(p), "tipo": p["siglaTipo"], "ementa": em, "autoria": autoria,
            "massa": p["siglaTipo"] == "PDL" and bool(RADIO.search(em)), "url": url_prop(p["id"]),
        }
    dias = defaultdict(list)
    for dia, item in em_paralelo(montar, ps):
        dias[dia].append(item)
    return dias


def tramitacao(ini, fim):
    ps = {p["id"]: p for p in paginas("proposicoes", dataInicio=ini, dataFim=fim,
                                      siglaTipo=",".join(TRAMITAM))}

    def montar(p):
        ts = baixar(f"{API}/proposicoes/{p['id']}/tramitacoes",
                    {"dataInicio": ini, "dataFim": fim})["dados"]
        por_dia = defaultdict(list)
        for t in sorted(ts, key=lambda t: t["sequencia"]):
            texto = limpar(t.get("despacho")) or limpar(t.get("descricaoTramitacao"))
            por_dia[t["dataHora"][:10]].append([t.get("siglaOrgao") or "", texto])
        return p, por_dia
    dias = defaultdict(list)
    for p, por_dia in em_paralelo(montar, ps.values(), 8):
        for dia, movs in por_dia.items():
            dias[dia].append({"secao": "tramitacao", "casa": "CD", "id": f"cd-t-{p['id']}",
                              "titulo": titulo(p), "tipo": p["siglaTipo"],
                              "ementa": limpar(p["ementa"]), "movs": movs, "url": url_prop(p["id"])})
    return dias


FONTES = {"camara_votacoes": votacoes, "camara_sessoes": sessoes,
          "camara_apresentadas": apresentadas, "camara_tramitacao": tramitacao}
