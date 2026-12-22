"""Assunto de cada item: classificação oficial das Casas e, na falta dela, palavras da ementa."""
import re

from . import camara, senado
from .rede import baixar, em_paralelo, limpar, lista

ARQUIVO = "https://dadosabertos.camara.leg.br/arquivos/proposicoesTemas/json/proposicoesTemas-{}.json"

# código: (nome, temas da Câmara, trechos da hierarquia do Senado, palavras da ementa)
ASSUNTOS = {
    "adm": ("Administração pública e servidores", {34}, ["Administração Pública"],
            r"servidor(es)? públic|licitaç|contratos? administrativ|cargos? (públic|efetiv|em comissão)|concurso públic|improbidade"),
    "agro": ("Agropecuária e questão fundiária", {64, 51}, ["Agropecuária", "Política Fundiária"],
             r"agrícol|agropecuári|rural|pesca|pecuári|reforma agrária|agricult"),
    "amb": ("Meio ambiente e animais", {48}, ["Meio Ambiente"],
            r"meio ambiente|ambienta|animais|climátic|florest|resíduos|lixões|poluiç|biodiversidade"),
    "cid": ("Cidades, moradia e saneamento", {41}, ["Desenvolvimento Urbano", "Habitação", "Saneamento Básico"],
            r"habitaç|moradia|saneamento|urban[oa]"),
    "tec": ("Ciência, tecnologia e internet", {62, 85}, ["Ciência, Tecnologia"],
            r"inteligência artificial|tecnolog|internet|digita|ciber|dados pessoais|científic"),
    "civ": ("Civil e processo civil", {42}, ["Direito Civil", "Processo Civil", "Notarial e Registral"],
            r"código civil|código de processo civil|registros? públicos|família e sucess|adoção de crianças|condomíni"),
    "com": ("Comunicações", {37}, ["Comunicações"], r"radiodifus|rádio|televis|telecomunica|telefon"),
    "con": ("Constitucional e organização do Estado", {68}, ["Direitos e Garantias", "Organização Federativa", "Fiscalização e Controle /"],
            r"altera a constituição|constituição federal para|federativ|intervenção federal"),
    "cons": ("Consumidor", {67}, ["Direito do Consumidor"], r"consumidor"),
    "cul": ("Cultura e esporte", {35, 39}, ["Política Social / Cultura", "Desporto"],
            r"cultura(l|is)?\b|esport|desport|patrimônio históric|futebol"),
    "dh": ("Direitos humanos e grupos protegidos", {44},
           ["Crianças e Adolescentes", "Direitos Humanos", "Idosos", "Mulheres", "Pessoas com Deficiência", "População Indígena"],
           r"criança|adolescente|pessoas? idosas?|mulher|deficiência|indígen|quilombol|racis|igualdade racial|autis"),
    "eco": ("Economia, empresas e turismo", {40, 66, 60},
            ["Indústria, Comércio", "Sistema Financeiro", "Linha de Crédito", "Atividade Econômica", "Desenvolvimento Regional", "Empresarial e Econômico"],
            r"microempres|empresa(s|ria|rial)\b|falência|recuperação judicial|turis|sistema financeiro|bancári|crédito rural|comércio|indústria"),
    "edu": ("Educação", {46, 86}, ["Educação"], r"educaç|escol(a|as|ar|ares)\b|ensino|universidade|professor|estudant"),
    "ele": ("Eleições e partidos", {74}, ["Direito Eleitoral", "Direitos Políticos"], r"eleitora|eleiç|partidos? políticos?|inelegib"),
    "ene": ("Energia, mineração e água", {54}, ["Minas e Energia", "Recursos Hídricos"],
            r"energia|elétric|petróleo|gás natural|combustíve|mineraç|minera(l|is)\b|recursos hídricos"),
    "fin": ("Tributos, finanças públicas e orçamento", {70}, ["Tributos", "Finanças Públicas", "Orçamento Público"],
            r"tribut|imposto|\bIR\b|\bIBS\b|\bCBS\b|isenção fiscal|orçament|crédito (suplementar|especial|extraordinário)|responsabilidade fiscal|contribuição de intervenção"),
    "hom": ("Homenagens e datas comemorativas", {72}, ["Honorífico"],
            r"dia nacional|semana nacional|denomina\b|título de capital|heróis e heroínas|medalha|homenage|data comemorativa"),
    "jus": ("Justiça e carreiras jurídicas", {76}, ["Poder Judiciário", "Funções Essenciais"],
            r"poder judiciário|tribuna(l|is) (superior|regiona|de justiça|federa)|ministério público|defensoria|advocacia|magistrad"),
    "leg": ("Funcionamento do Congresso", {53}, ["Processo Legislativo", "Poder Legislativo"],
            r"regimento interno|comissão parlamentar|frente parlamentar"),
    "pen": ("Penal e processo penal", {43}, ["Direito Penal", "Processo Penal", "Crimes e Infrações"],
            r"código penal|código de processo penal|execução penal|crimes?\b|hediondo|penas? privativ|tipificar?|penitenciári|prisão"),
    "pre": ("Previdência e assistência social", {52}, ["Previdência Social", "Assistência Social", "Calamidade", "Combate à Fome"],
            r"previd|aposentad|assistência social|benefício de prestação|bolsa família|\bINSS\b"),
    "rel": ("Relações internacionais e migração", {55}, ["Relações Internacionais", "Direito dos Estrangeiros"],
            r"tratado|acordo (entre|de cooperação)|convenção internacional|migraç|estrangeir|embaixador|república federativa do brasil e"),
    "sau": ("Saúde", {56}, ["Política Social / Saúde"], r"\bsaúde\b|\bSUS\b|medicament|hospita|vacina|doença|médic|sanitári|enferm"),
    "seg": ("Segurança pública e defesa", {57}, ["Defesa do Estado"],
            r"segurança pública|polícia|policia(l|is)|armas? de fogo|forças armadas|militar|bombeiro|facç|organizaç(ão|ões) criminosa"),
    "tra": ("Trabalho e emprego", {58}, ["Trabalho e Emprego", "Processo do Trabalho"],
            r"trabalhador|trabalhist|\bCLT\b|consolidação das leis do trabalho|jornada de trabalho|exercício da profissão|piso salarial|empregad"),
    "via": ("Transporte e trânsito", {61}, ["Viação e Transportes", "Direito de Trânsito", "Marítimo, Aeronáutico"],
            r"trânsito|transporte|rodovi|ferrovi|aeroport|aéreo|portuári|veículo|habilitação"),
}
POR_TEMA = {t: k for k, (_, temas, _, _) in ASSUNTOS.items() for t in temas}
PALAVRAS = {k: re.compile(v[3], re.I) for k, v in ASSUNTOS.items()}


def do_senado(classes):
    return sorted({k for k, (_, _, trechos, _) in ASSUNTOS.items()
                   if any(t.lower() in f"{c} /".lower() for c in classes for t in trechos)})


def da_ementa(texto):
    return sorted(k for k, r in PALAVRAS.items() if r.search(texto or ""))


def referencia(item):
    """Identifica a proposta ou norma pelo link oficial do item."""
    for casa, trecho in (("cd", "propostas-legislativas/"), ("sf", "/materia/"), ("n", "/norma/")):
        if trecho in (item.get("url") or ""):
            return casa, item["url"].rsplit("/", 1)[1]
    return None


def temas_camara(ids, anos):
    achados = {}

    def arquivo(ano):
        try:
            return baixar(ARQUIVO.format(ano), tentativas=2, espera=120)["dados"]
        except RuntimeError:
            return []  # o arquivo do ano pode não existir ainda; vale a consulta individual
    for dados in em_paralelo(arquivo, anos, 2):
        for t in dados:
            i = t["uriProposicao"].rsplit("/", 1)[1]
            if i in ids and t["codTema"] in POR_TEMA:
                achados.setdefault(i, set()).add(POR_TEMA[t["codTema"]])

    def consultar(i):
        try:
            ts = baixar(f"{camara.API}/proposicoes/{i}/temas", tentativas=2)["dados"]
        except RuntimeError:
            ts = []
        return i, {POR_TEMA[t["codTema"]] for t in ts if t["codTema"] in POR_TEMA}
    achados.update(em_paralelo(consultar, sorted(ids - achados.keys()), 8))
    return {i: sorted(a) for i, a in achados.items()}


def classes_senado(codigo):
    try:
        if codigo in senado.CLASSES:
            return codigo, do_senado(senado.CLASSES[codigo])
        for p in baixar(f"{senado.API}/processo", {"codigoMateria": codigo}, tentativas=2)[:1]:
            det = baixar(f"{senado.API}/processo/{p['id']}", tentativas=2)
            return codigo, do_senado([c["descricaoHierarquia"] for c in lista(det.get("classificacoes"))])
    except (RuntimeError, KeyError, TypeError):
        pass
    return codigo, []


def classes_norma(i):
    try:
        docs = baixar(f"{senado.API}/legislacao/{i}", tentativas=2)["DetalheDocumento"]["documentos"]
        return i, do_senado([limpar(c) for d in lista(docs["documento"])
                             for c in lista((d.get("classes") or {}).get("classe"))])
    except (RuntimeError, KeyError, TypeError):
        return i, []


def conhecidos(quadros):
    """Assuntos oficiais já gravados, para não consultar de novo."""
    return {referencia(a): a["assuntos"] for q in quadros for i in q["itens"] for a in (i, *i.get("pauta", []))
            if a.get("assuntos") and not a.get("deduzido") and referencia(a)}


def aplicar(quadros, ano, oficiais=None):
    """Preenche `assuntos` nos itens e nas pautas; `deduzido` marca o que não veio de fonte oficial."""
    alvos = [(a, i) for q in quadros for i in q["itens"] for a in (i, *i.get("pauta", []))]
    oficiais, faltam = {**(oficiais or {}), **conhecidos(quadros)}, {}
    for a, dono in alvos:
        r = referencia(a)
        if r and r not in oficiais and not dono.get("massa"):
            faltam.setdefault(r[0], set()).add(r[1])
    if faltam.get("cd"):
        oficiais.update({("cd", i): t for i, t in temas_camara(faltam["cd"], range(ano - 3, ano + 1)).items()})
    for casa, f in (("sf", classes_senado), ("n", classes_norma)):
        oficiais.update({(casa, i): t for i, t in em_paralelo(f, sorted(faltam.get(casa, ())))})
    for a, _ in alvos:
        achado = oficiais.get(referencia(a))
        a.pop("deduzido", None)
        a["assuntos"] = achado or da_ementa(f"{a.get('titulo', '')} {a.get('ementa', '')}")
        if a["assuntos"] and not achado:
            a["deduzido"] = True
