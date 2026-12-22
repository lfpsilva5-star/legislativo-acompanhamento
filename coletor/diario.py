"""Diário Oficial da União, pelo INLABS (canal da Imprensa Nacional para uso automático).

Só roda com os segredos INLABS_EMAIL e INLABS_SENHA (cadastro gratuito).
"""
import io
import os
import re
import zipfile
from collections import defaultdict
from xml.etree import ElementTree

import requests

from .rede import AGENTE, limpar
from .senado import dias_entre

BASE = "https://inlabs.in.gov.br"
TIPOS = re.compile(r"^(lei|lei complementar|emenda constitucional|medida provisória|decreto|"
                   r"decreto legislativo|mensagem|despachos? do presidente.*|resolução)$", re.I)
ORGAOS = re.compile(r"^(atos do poder (legislativo|executivo)|atos do congresso nacional|"
                    r"atos do senado federal|presidência da república/despachos do presidente)", re.I)


def configurado():
    return bool(os.environ.get("INLABS_EMAIL") and os.environ.get("INLABS_SENHA"))


def ler_zip(conteudo):
    itens, vistos = [], set()
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        for nome in sorted(z.namelist()):
            if not nome.lower().endswith(".xml"):
                continue
            art = ElementTree.fromstring(z.read(nome)).find(".//article")
            if art is None:
                continue
            tipo, categoria = art.get("artType", "").strip(), art.get("artCategory", "")
            if not (TIPOS.match(tipo) and ORGAOS.match(categoria)):
                continue
            titulo = limpar(art.findtext(".//Identifica")) or tipo
            if titulo in vistos:
                continue
            vistos.add(titulo)
            corpo = limpar(art.findtext(".//Texto"))
            itens.append({"secao": "diario", "casa": "", "id": f"dou-{art.get('id') or nome}", "tipo": tipo,
                          "titulo": titulo, "ementa": limpar(art.findtext(".//Ementa")) or corpo[:400],
                          "massa": False, "url": art.get("pdfPage", "").replace("http://", "https://")})
    return itens


def publicacoes(ini, fim):
    s = requests.Session()
    s.headers["User-Agent"] = AGENTE
    s.post(f"{BASE}/logar.php", data={"email": os.environ["INLABS_EMAIL"],
                                      "password": os.environ["INLABS_SENHA"]}, timeout=60)
    if not s.cookies.get("inlabs_session_cookie"):
        raise RuntimeError("INLABS recusou o login")
    dias = defaultdict(list)
    for dia in dias_entre(ini, fim):
        for secao in ("DO1", "DO1E"):
            r = s.get(f"{BASE}/index.php", params={"p": dia, "dl": f"{dia}-{secao}.zip"}, timeout=120)
            if r.status_code == 404:
                continue  # sem edição nesse dia
            r.raise_for_status()
            if r.content[:2] == b"PK":
                dias[dia] += ler_zip(r.content)
            elif secao == "DO1" and "login" in r.text.lower():
                raise RuntimeError("INLABS encerrou a sessão antes do download")
    return dias


FONTES = {"diario_oficial": publicacoes}
