import io
import json
import zipfile
from datetime import date

import pytest

from coletor import assuntos, camara, diario, senado
from coletor.__main__ import coletar, periodo
from coletor.rede import baixar, definir_prazo, limpar


@pytest.mark.parametrize("textos,plen,esperado", [
    (["Aprovado o Substitutivo ao Projeto de Lei nº 3.024, de 2026, ressalvados os destaques.",
      "Mantido o texto.", "Rejeitada a Emenda nº 1."], True, "Aprovado em plenário"),
    (["Aprovada a Subemenda Substitutiva ao Projeto de Lei nº 5.389, de 2019."], True, "Aprovado em plenário"),
    (["Rejeitada a Emenda do Senado Federal ao Projeto de Lei de Conversão nº 17, de 2026."], True, ""),
    (["Rejeitadas as Emendas do Senado Federal ao Projeto de Lei nº 8.841, de 2017."], True, ""),
    (["Aprovado o Requerimento. Sim: 252; Não: 167; Abstenção: 2; Total: 421."], True, ""),
    (["Aprovado o requerimento nº 3143/2015, que solicita urgência para o Projeto de Lei nº 3053"], True, ""),
    (["Aprovado o Parecer."], False, "Parecer aprovado"),
    (["Aprovada, em primeiro turno, a Proposta de Emenda à Constituição nº 1, de 2025."], True,
     "Aprovado em plenário em 1º turno"),
])
def test_rotulo_camara(textos, plen, esperado):
    assert camara.classificar(textos, plen) == esperado


@pytest.mark.parametrize("texto,sigla,esperado", [
    ("Resultado da matéria: Rejeitado o veto. O veto rejeitado vai à promulgação.", "VET", "Veto derrubado"),
    ("Resultado da matéria: Mantidos os dispositivos 26.24.01. Rejeitados os dispositivos 26.24.04.", "VET",
     "Veto derrubado em parte"),
    ("Resultado da matéria: Mantido o dispositivo 21.25.01 Votação por cédula.", "VET", "Veto mantido"),
    ("Resultado da matéria: Retirado de Pauta.", "VET", "Retirado de pauta"),
    ("Objeto: Requerimento nº 913. Resultado: Aprovado o requerimento. Resultado da matéria: Retirado de pauta.",
     "PLS", "Retirado de pauta"),
    ("Resultado da matéria: Aprovada a Emenda nº 1 (Substitutivo), fica prejudicado o projeto.", "PL",
     "Substitutivo aprovado em plenário"),
    ("Resultado da matéria: Aprovado o projeto. Objeto: Emenda nº 4. Resultado: Rejeitada a Emenda nº 4.", "PL",
     "Aprovado em plenário"),
    ("Resultado da matéria: Aprovado o PRN, na Câmara dos Deputados e no Senado Federal.", "PRN",
     "Aprovado em plenário"),
    ("Aprovada a proposta, com as Emendas, em primeiro turno. Aprovada a proposta, em segundo turno.", "PEC",
     "Aprovado em plenário em 2º turno"),
    ("Discussão adiada.", "PL", ""),
])
def test_rotulo_senado(texto, sigla, esperado):
    assert senado.classificar(texto, sigla) == esperado


def test_voto_repetido_em_apensado_nao_vira_destaque(monkeypatch):
    voto = {"data": "2026-12-16", "dataHoraRegistro": "2026-12-16T20:00:00", "siglaOrgao": "PLEN"}
    prop = {"numero": 1, "ano": 2015, "ementa": "x"}
    respostas = {
        "votacoes": [{**voto, "id": "1-1", "descricao": "Aprovado o requerimento nº 3143/2015, que solicita urgência"},
                     {**voto, "id": "2-1", "descricao": "Aprovado o Requerimento de Urgência (Art. 155 do RICD)."}],
        "proposicoes": [{**prop, "id": 1, "siglaTipo": "PL"}, {**prop, "id": 2, "siglaTipo": "REQ"}]}
    monkeypatch.setattr(camara, "paginas", lambda rota, **k: respostas[rota])
    pl, req = camara.votacoes("2026-12-16", "2026-12-16")["2026-12-16"]
    assert pl["massa"] and not req["massa"] and req["resultado"] == "Urgência aprovada"


def test_limpar_tira_html():
    assert limpar("<p><em>Emissão&nbsp;de  documentos</em></p>") == "Emissão de documentos"
    assert limpar("idade < 18 anos") == "idade < 18 anos"


def test_falha_conserva_dados_e_nao_marca_coletada(tmp_path):
    item = {"secao": "normas", "id": "n1", "massa": False}

    def quebra(ini, fim):
        raise RuntimeError("fora do ar")
    d = "2026-12-17"
    coletar({"a": lambda i, f: {d: [item]}, "b": quebra}, d, d, tmp_path, "t1")
    st = coletar({"a": quebra, "b": quebra}, d, d, tmp_path, "t2")
    dia = json.loads((tmp_path / f"{d}.json").read_text())
    assert [i["id"] for i in dia["itens"]] == ["n1"] and dia["coletadas"] == ["a"]
    assert not st["fontes"]["a"]["ok"] and st["fontes"]["a"]["ate"] == d


def test_periodo_recupera_dias_parados():
    ontem = date(2026, 12, 21)
    assert periodo({}, ontem) == date(2026, 12, 15)
    assert periodo({"fontes": {"a": {"ate": "2026-12-05"}}}, ontem) == date(2026, 12, 6)
    assert periodo({"fontes": {"a": {"ate": "2026-01-01"}}}, ontem) == date(2026, 11, 22)


def test_diario_filtra_atos():
    def art(n, tipo, cat, tit):
        return (f'<xml><article id="{n}" artType="{tipo}" artCategory="{cat}" pdfPage="http://x/{n}"><body>'
                f"<Identifica><![CDATA[<p>{tit}</p>]]></Identifica><Ementa>E</Ementa><Texto>T</Texto>"
                "</body></article></xml>")
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("1.xml", art(1, "Lei", "Atos do Poder Legislativo", "LEI Nº 1"))
        z.writestr("2.xml", art(2, "Portaria", "Ministério da Saúde/Gabinete", "PORTARIA Nº 2"))
    itens = diario.ler_zip(b.getvalue())
    assert [i["titulo"] for i in itens] == ["LEI Nº 1"] and itens[0]["url"] == "https://x/1"


def test_assunto_oficial_prevalece_e_deducao_e_marcada(monkeypatch):
    monkeypatch.setattr(assuntos, "temas_camara", lambda ids, anos: {"1": ["pen"], "2": []})
    url = "https://www.camara.leg.br/propostas-legislativas/"
    a = {"titulo": "PL 1/2026", "ementa": "Dispõe sobre escolas", "url": url + "1"}
    b = {"titulo": "PL 2/2026", "ementa": "Altera o Código Penal", "url": url + "2", "pauta": [{"titulo": "x", "url": url + "1"}]}
    assuntos.aplicar([{"itens": [a, b]}], 2026)
    assert a["assuntos"] == ["pen"] and "deduzido" not in a
    assert b["assuntos"] == ["pen"] and b["deduzido"] and b["pauta"][0]["assuntos"] == ["pen"]


def test_assunto_do_senado():
    assert assuntos.do_senado(["Jurídico / Direito Penal e Penitenciário"]) == ["pen"]
    assert assuntos.do_senado(["Política Social / Saúde / Defesa e Vigilância Sanitária"]) == ["sau"]
    assert assuntos.do_senado(["Meio Ambiente / Crimes e Infrações Ambientais"]) == ["amb", "pen"]


def test_temas_da_camara_sem_repeticao():
    temas = [t for v in assuntos.ASSUNTOS.values() for t in v[1]]
    assert len(temas) == len(set(temas)) == 32


def test_prazo_esgotado_falha_sem_consultar():
    definir_prazo(-1)
    try:
        with pytest.raises(RuntimeError, match="prazo"):
            baixar("https://exemplo.invalid")
    finally:
        definir_prazo(float("inf"))


def test_assunto_ja_conhecido_nao_e_consultado_de_novo(monkeypatch):
    monkeypatch.setattr(assuntos, "temas_camara", lambda *a: pytest.fail("consultou de novo"))
    i = {"titulo": "PL 1/2026", "ementa": "", "url": "https://www.camara.leg.br/propostas-legislativas/1"}
    assuntos.aplicar([{"itens": [i]}], 2026, {("cd", "1"): ["pen"]})
    assert i["assuntos"] == ["pen"]
