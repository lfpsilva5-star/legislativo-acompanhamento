"""Dados abertos do Senado Federal, que também cobrem o Congresso Nacional e as normas."""
import re
from collections import defaultdict
from datetime import date, timedelta

from .camara import RADIO
from .rede import baixar, em_paralelo, limpar, lista

API = "https://legis.senado.leg.br/dadosabertos"
PRINCIPAIS = {"PL", "PEC", "PLP", "PDL", "MPV", "PLV", "PRS", "PLN", "PRN", "VET", "PLS", "PLC", "PDS"}
NORMAS = {
    "EMC": "Emenda constitucional", "LCP": "Lei complementar", "LEI": "Lei",
    "MPV": "Medida provisória", "DEC": "Decreto", "MSV": "Mensagem de veto", "MSVP": "Mensagem de veto",
    "MSVT": "Mensagem de veto", "DLG": "Decreto legislativo", "RSF": "Resolução do Senado",
    "RCN": "Resolução do Congresso", "RCD": "Resolução da Câmara",
    "APN": "Ato do presidente do Congresso", "ADI": "Decisão do STF sobre norma",
    "ADPF": "Decisão do STF sobre norma", "ADCon": "Decisão do STF sobre norma",
    "ADO": "Decisão do STF sobre norma",
}
CLASSES = {}  # classificação temática colhida junto com a tramitação
OUTORGA = re.compile(r"outorga|autorização|concessão|permissão", re.I)


def dias_entre(ini, fim):
    a, b = date.fromisoformat(ini), date.fromisoformat(fim)
    return [(a + timedelta(n)).isoformat() for n in range((b - a).days + 1)]


def iso(br):
    d, m, a = br.split("/")
    return f"{a}-{m}-{d}"


def url_materia(codigo):
    return f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{codigo}" if codigo else ""


def normas(ini, fim):
    dias = defaultdict(list)
    for ano in range(int(ini[:4]), int(fim[:4]) + 1):
        docs = (baixar(f"{API}/legislacao/lista", {"ano": ano})["ListaDocumento"]["documentos"] or {})
        for d in lista(docs.get("documento")):
            dia = iso(d["dataassinatura"])
            if not ini <= dia <= fim:
                continue
            sigla = d["tipo"].split("-")[0]
            em = limpar(d.get("ementa"))
            dias[dia].append({
                "secao": "normas", "casa": "", "id": f"n-{d['id']}", "sigla": sigla,
                "tipo": NORMAS.get(sigla, d["descricao"]), "titulo": limpar(d["normaNome"]),
                "ementa": em, "massa": sigla == "DLG" and bool(OUTORGA.search(em) and (
                    RADIO.search(em) or re.search(r"\brádio\b|associação|fundação", em, re.I))),
                "url": f"https://legis.senado.leg.br/norma/{d['id']}",
            })
    return dias


def classificar(texto, sigla):
    """Rótulo tirado do trecho "Resultado da matéria"; sem trecho reconhecido, fica em branco."""
    t = limpar(texto)
    partes = re.split(r"Resultado da matéria:", t, flags=re.I)[1:] or [t]
    if all(re.match(r"\s*retirad[oa] de pauta", p, re.I) for p in partes):
        return "Retirado de pauta"
    t = " ".join(partes)
    if sigla == "VET":
        rej = re.search(r"rejeitados? os? (?:veto|dispositivo)|dispositivos? rejeitados?|veto rejeitado", t, re.I)
        man = re.search(r"mantidos? os? (?:veto|dispositivo)|dispositivos? mantidos?|veto mantido", t, re.I)
        if rej and man:
            return "Veto derrubado em parte"
        return "Veto derrubado" if rej else "Veto mantido" if man else ""
    if re.search(r"\baprovada a emenda nº \d+[^.;,]*\(substitutivo\)", t, re.I):
        return "Substitutivo aprovado em plenário"
    m = re.search(r"\b(aprovad|rejeitad)[oa] [oa] (?:projeto|proposta|substitutivo|medida|matéria|PRN|PLN|PLV)\b", t, re.I)
    if not m:
        return ""
    turnos = re.findall(r"aprovada a proposta[^.]*?(primeiro|segundo) turno", t, re.I)
    fim = f" em {'2º' if turnos[-1].lower() == 'segundo' else '1º'} turno" if turnos else ""
    return ("Aprovado" if m[1].lower() == "aprovad" else "Rejeitado") + " em plenário" + fim


def plenario(ini, fim):
    """Sessões do Senado e do Congresso, com o resultado de cada item."""
    dias = defaultdict(list)
    ds = dias_entre(ini, fim)
    for dia, r in zip(ds, em_paralelo(lambda d: baixar(f"{API}/plenario/resultado/{d.replace('-', '')}"), ds, 3)):
        for s in lista(((r.get("ResultadoPlenario") or {}).get("Sessoes") or {}).get("Sessao")):
            casa = s.get("siglaCasa") or "SF"
            pauta = []
            for i in lista((s.get("Itens") or {}).get("Item")):
                nome = limpar(i.get("identificacao"))
                sigla = i.get("siglaMateria") or ""
                num = str(i.get("numeroMateria") or "").lstrip("0")
                tit = f"{sigla} {num}/{i.get('anoMateria')}" if sigla and num else nome
                em = limpar(i.get("ementaPapeleta")) or nome
                texto = limpar(i.get("textoResultado"))
                url = url_materia(i.get("codigoMateria"))
                pauta.append({"titulo": tit, "ementa": em, "situacao": "", "url": url})
                if texto:
                    rot = classificar(i.get("textoResultado"), sigla)
                    dias[dia].append({
                        "secao": "votado", "casa": casa, "id": f"{casa}-v-{s['codigoSessao']}-{i.get('codigoItem')}",
                        "titulo": tit, "ementa": em, "orgao": "Plenário", "plenario": True,
                        "resultado": rot, "passos": [texto], "url": url,
                        "massa": bool(sigla) and sigla not in PRINCIPAIS,
                    })
            dias[dia].append({
                "secao": "discutido", "casa": casa, "id": f"{casa}-s-{s['codigoSessao']}",
                "titulo": "Plenário do Congresso" if casa == "CN" else "Plenário",
                "tipo": limpar(s.get("descricaoTipoSessao")), "ementa": "",
                "hora": s.get("horaSessao") or "", "situacao": "", "plenario": True, "pauta": pauta,
                "massa": False,
                "url": "https://www25.senado.leg.br/web/atividade/sessao-plenaria/-/pauta/" + str(s["codigoSessao"]),
            })
    return dias


def comissoes(ini, fim):
    dias = defaultdict(list)
    ds = dias_entre(ini, fim)
    for dia, r in zip(ds, em_paralelo(lambda d: baixar(f"{API}/comissao/agenda/{d.replace('-', '')}"), ds, 3)):
        reunioes = (r.get("AgendaReuniao") or {}).get("reunioes") or {}
        for u in lista(reunioes.get("reuniao")):
            col = u.get("colegiadoCriador") or {}
            casa, sigla = col.get("siglaCasa") or "SF", col.get("sigla") or ""
            pauta = []
            for parte in lista(u.get("partes")):
                for i in lista(parte.get("itens")):
                    doma = i.get("doma") or {}
                    nome = limpar(i.get("nome") or i.get("descricao"))
                    em = limpar(i.get("ementa") or doma.get("ementa") or (i.get("textosPauta") or {}).get("descricao"))
                    res = limpar(i.get("descricaoResultado") or i.get("siglaResultado"))
                    cod = doma.get("codigoMateria") or i.get("codigoMateria")
                    pauta.append({"titulo": nome, "ementa": em, "situacao": res, "url": url_materia(cod)})
                    if res and str(i.get("apreciado")).lower() == "true":
                        tipo = nome.split(" ")[0]
                        dias[dia].append({
                            "secao": "votado", "casa": casa, "id": f"{casa}-c-{u['codigo']}-{i.get('codigo')}",
                            "titulo": nome, "ementa": em, "orgao": sigla, "plenario": False,
                            "resultado": "", "passos": [res], "url": url_materia(cod),
                            "massa": tipo not in PRINCIPAIS,
                        })
            sit = limpar(u.get("situacao"))
            dias[dia].append({
                "secao": "discutido", "casa": casa, "id": f"{casa}-r-{u['codigo']}",
                "titulo": f"{col.get('nome', 'Comissão')} ({sigla})", "tipo": limpar(u.get("titulo")),
                "ementa": "; ".join(dict.fromkeys(limpar(p.get("nome")) for p in lista(u.get("partes")) if p.get("nome"))),
                "hora": (u.get("dataInicio") or "")[11:16], "situacao": sit, "plenario": False,
                "pauta": pauta, "massa": "cancelad" in sit.lower(),
                "url": f"https://legis.senado.leg.br/comissoes/reuniao?reuniao={u['codigo']}",
            })
    return dias


def apresentadas(ini, fim):
    dias = defaultdict(list)
    for p in baixar(f"{API}/processo", {"dataInicioApresentacao": ini, "dataFimApresentacao": fim}):
        sigla = p["identificacao"].split(" ")[0]
        casa = "CN" if p.get("casaIdentificadora") == "CN" else "SF"
        em = limpar(p.get("ementa"))
        url = url_materia(p.get("codigoMateria"))
        dias[p["dataApresentacao"][:10]].append({
            "secao": "apresentado", "casa": casa, "id": f"sf-p-{p['id']}",
            "titulo": limpar(p["identificacao"]), "tipo": sigla, "ementa": em,
            "autoria": limpar(p.get("autoria")),
            "nota": "Recebido da Câmara para revisão" if p.get("objetivo") == "Revisora" else "",
            "massa": sigla not in PRINCIPAIS or (sigla == "PDL" and bool(RADIO.search(em))), "url": url,
        })
    return dias


def tramitacao(ini, fim):
    n = min((date.today() - date.fromisoformat(ini)).days + 1, 30)
    ps = [p for p in baixar(f"{API}/processo", {"numdias": n}, espera=120)
          if p["identificacao"].split(" ")[0] in PRINCIPAIS
          and (p.get("tramitando") == "Sim" or (p.get("dataSituacaoAtual") or "") >= ini)]

    def montar(p):
        det = baixar(f"{API}/processo/{p['id']}")
        CLASSES[str(p.get("codigoMateria"))] = [c["descricaoHierarquia"] for c in lista(det.get("classificacoes"))
                                                if c.get("descricaoHierarquia")]
        por_dia = defaultdict(list)
        for a in lista(det.get("autuacoes")):
            for i in sorted(lista(a.get("informesLegislativos")), key=lambda i: i.get("data") or ""):
                dia = (i.get("data") or "")[:10]
                if ini <= dia <= fim:
                    por_dia[dia].append([(i.get("colegiado") or {}).get("sigla") or
                                         (i.get("enteAdministrativo") or {}).get("sigla") or "",
                                         limpar(i.get("descricao"))])
        return p, por_dia
    dias = defaultdict(list)
    for p, por_dia in em_paralelo(montar, ps):
        for dia, movs in por_dia.items():
            dias[dia].append({
                "secao": "tramitacao", "casa": "CN" if p.get("casaIdentificadora") == "CN" else "SF",
                "id": f"sf-t-{p['id']}", "titulo": limpar(p["identificacao"]),
                "tipo": p["identificacao"].split(" ")[0], "ementa": limpar(p.get("ementa")),
                "movs": movs, "url": url_materia(p.get("codigoMateria"))})
    return dias


FONTES = {"senado_normas": normas, "senado_plenario": plenario, "senado_comissoes": comissoes,
          "senado_apresentadas": apresentadas, "senado_tramitacao": tramitacao}
