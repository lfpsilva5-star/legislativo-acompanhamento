"use strict";
const $ = s => document.querySelector(s);
const SECOES = [
  ["normas", "Normas novas", "Pela data de assinatura. A publicação no Diário Oficial pode sair no dia seguinte."],
  ["diario", "Diário Oficial da União", "Atos do Legislativo e do Executivo, pela data de publicação."],
  ["votado", "Aprovado e votado", "Parecer aprovado em comissão pode ser favorável ou contrário ao projeto."],
  ["discutido", "Discutido", "Sessões de plenário e reuniões de comissão, com a pauta."],
  ["apresentado", "Apresentado", "Propostas que começaram a tramitar em cada Casa."],
];
const FONTES = {
  senado_normas: "normas", senado_plenario: "plenário do Senado e do Congresso", senado_comissoes: "comissões do Senado",
  senado_apresentadas: "propostas no Senado", senado_tramitacao: "tramitação no Senado",
  camara_votacoes: "votações da Câmara", camara_sessoes: "sessões da Câmara",
  camara_apresentadas: "propostas na Câmara", camara_tramitacao: "tramitação na Câmara",
  diario_oficial: "Diário Oficial",
};
const CASAS = { CD: "Câmara", SF: "Senado", CN: "Congresso" };
// As cúpulas do Congresso: a da Câmara é aberta para cima, a do Senado, para baixo.
const CUPULA = {
  CD: "M2 5h20a10 10 0 0 1-20 0zM1 16h22v2H1z", SF: "M2 14h20a10 10 0 0 0-20 0zM1 16h22v2H1z",
  CN: "M0 13h11a5.5 5.5 0 0 0-11 0zM13 8h11a5.5 5.5 0 0 1-11 0zM0 16h24v2H0z",
};
const ORDEM = ["Emenda constitucional", "Lei complementar", "Lei", "Medida provisória", "Mensagem de veto", "Decreto"];
const LOTE = 40;
const cache = new Map();
let indice = {}, dias = [], atual = "", mesVisto = "", status = { fontes: {} }, geracao = 0;
let escolhidos = new Set();
try { escolhidos = new Set(JSON.parse(localStorage.getItem("assuntos") || "[]")); } catch { /* navegador sem armazenamento */ }

function el(tag, attrs = {}, ...filhos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? "" : v);
  }
  n.append(...filhos.flat().filter(f => f != null && f !== ""));
  return n;
}
const norm = t => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const comoData = d => new Date(d + "T12:00:00");
const porExtenso = (d, o = { weekday: "long", day: "numeric", month: "long", year: "numeric" }) => {
  const t = comoData(d).toLocaleDateString("pt-BR", o); return t[0].toUpperCase() + t.slice(1);
};
const curta = d => d.split("-").reverse().join("/");
const num = n => n.toLocaleString("pt-BR");
const plural = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;

async function ler(nome) {
  if (!cache.has(nome)) {
    const p = fetch(`dados/${nome}.json`, { cache: "no-cache" }).then(r => {
      if (!r.ok) throw new Error(r.status); return r.json();
    });
    cache.set(nome, p); p.catch(() => cache.delete(nome));
  }
  return cache.get(nome);
}

function link(texto, url) {
  return /^https:\/\//.test(url || "") ? el("a", { href: url, target: "_blank", rel: "noopener" }, texto) : texto;
}
function marca(casa) {
  const m = el("div", { class: "casa" });
  if (!CUPULA[casa]) return m;
  const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
  s.setAttribute("viewBox", "0 0 24 18"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", CUPULA[casa]);
  s.append(p); m.append(s, CASAS[casa]); return m;
}
function cor(r) {
  if (/rejeitad|derrubado/i.test(r)) return "nao";
  return /^(aprovad|substitutivo aprovado|urgência aprovada)/i.test(r) ? "sim" : "neutro";
}
const curto = (t, n = 420) => t.length > n ? t.slice(0, t.lastIndexOf(" ", n)) + "…" : t;

function item(i) {
  const c = el("div");
  c.append(el("p", { class: "t" }, link(i.titulo, i.url)));
  if (i.secao === "votado") {
    const r = i.resultado || (i.passos.length === 1 && i.passos[0].length < 130 ? i.passos[0] : "");
    c.append(el("p", {}, r ? el("span", { class: "r " + cor(r) }, r) : "", /plenário/i.test(r) && i.plenario ? "" : (r ? ", " : "") + i.orgao));
  }
  const meta = [];
  if (i.secao === "discutido") meta.push([i.tipo, i.hora && "às " + i.hora].filter(Boolean).join(" "), i.situacao);
  meta.push(i.autoria, i.nota);
  if (i.assuntos?.length) meta.push("Assunto: " + i.assuntos.map(a => status.assuntos?.[a] || a).join("; ").toLowerCase() + (i.deduzido ? " (deduzido da ementa)" : ""));
  if (i._dia) meta.push(curta(i._dia));
  if (i.ementa && i.ementa !== i.titulo) c.append(el("p", {}, curto(i.ementa[0].toUpperCase() + i.ementa.slice(1))));
  const m = meta.filter(Boolean).join(". ");
  if (m) c.append(el("p", { class: "meta" }, m));
  if (i.passos && (i.passos.length > 1 || i.passos[0]?.length >= 130))
    c.append(el("details", {}, el("summary", {}, i.passos.length > 1 ? `Ver ${i.passos.length} deliberações` : "Ver resultado completo"),
      el("ol", {}, i.passos.map(p => el("li", {}, p)))));
  const pauta = escolhidos.size && !temAssunto(i) ? (i.pauta || []).filter(temAssunto) : i.pauta;
  if (pauta?.length)
    c.append(el("details", {}, el("summary", {}, pauta.length < i.pauta.length ? `Ver ${plural(pauta.length, "item", "itens")} da pauta nesses assuntos, de ${i.pauta.length}`
      : `Ver pauta com ${plural(pauta.length, "item", "itens")}`),
      el("ul", {}, pauta.map(p => el("li", {}, link(p.titulo || "Item", p.url), p.ementa && p.ementa !== p.titulo ? ": " + curto(p.ementa, 220) : "",
        p.situacao ? el("div", { class: "meta" }, p.situacao) : "")))));
  if (i.movs) {
    c.append(el("p", {}, i.movs[0][0] ? i.movs[0][0] + ": " : "", curto(i.movs[0][1], 300)));
    if (i.movs.length > 1) c.append(el("details", {}, el("summary", {}, `Ver ${i.movs.length} movimentações`),
      el("ol", {}, i.movs.map(([o, t]) => el("li", {}, o ? o + ": " : "", t)))));
  }
  return el("li", { class: "item" }, i.casa ? marca(i.casa) : el("div", { class: "casa" }, i.tipo), c);
}
function lista(itens) {
  const ul = el("ul", { class: "lista" }), caixa = el("div", {}, ul);
  let n = 0;
  const botao = el("button", { class: "mais", type: "button", onclick: () => mostrar() });
  function mostrar() {
    ul.append(...itens.slice(n, n += LOTE).map(item));
    if (n < itens.length) { botao.textContent = `Mostrar mais ${Math.min(LOTE, itens.length - n)} de ${num(itens.length - n)}`; caixa.append(botao); }
    else botao.remove();
  }
  mostrar();
  return caixa;
}
function peso(i) {
  if (i.secao === "normas") { const p = ORDEM.indexOf(i.tipo); return p < 0 ? 99 : p; }
  if (i.secao === "votado") return (i.plenario ? 0 : 10) + (/plenário|veto/i.test(i.resultado) ? 0 : /urgência/i.test(i.resultado) ? 1 : i.resultado ? 2 : 3);
  if (i.secao === "discutido") return i.plenario ? 0 : 1;
  return ["PEC", "MPV", "VET", "PLP", "PL"].indexOf(i.tipo) + 1 || 9;
}
const ordenar = a => a.sort((x, y) => (y._dia || "").localeCompare(x._dia || "") || peso(x) - peso(y) ||
  (x.hora || "").localeCompare(y.hora || "") || x.titulo.localeCompare(y.titulo, "pt-BR", { numeric: true }));

function textoDe(i) {
  return i._t ??= norm([i.titulo, i.ementa, i.tipo, i.orgao, i.autoria, i.resultado, ...(i.passos || []),
    ...(i.pauta || []).flatMap(p => [p.titulo, p.ementa]), ...(i.movs || []).map(m => m[1])].join(" "));
}
function filtro() {
  const termos = norm($("#busca").value).split(/\s+/).filter(Boolean), casa = $("#casa").value;
  return { ativo: !!(termos.length || casa || escolhidos.size), termos, casa,
    passa: i => (!casa || i.casa === casa) && (!escolhidos.size || doAssunto(i)) && termos.every(t => textoDe(i).includes(t)) };
}
const temAssunto = i => (i.assuntos || []).some(a => escolhidos.has(a));
const doAssunto = i => temAssunto(i) || (i.pauta || []).some(temAssunto);
function opcoes(itens) {
  const q = {};
  for (const i of itens) if (!i.massa)
    for (const a of new Set([...(i.assuntos || []), ...(i.pauta || []).flatMap(p => p.assuntos || [])])) q[a] = (q[a] || 0) + 1;
  const foco = document.activeElement?.closest?.("#opcoes") && document.activeElement.value;
  $("#opcoes").replaceChildren(...Object.entries(status.assuntos || {}).sort((a, b) => a[1].localeCompare(b[1], "pt-BR")).map(([k, nome]) => {
    const c = el("input", { type: "checkbox", value: k, onchange: () => { if (c.checked) escolhidos.add(k); else escolhidos.delete(k); trocarAssuntos(); } });
    c.checked = escolhidos.has(k);
    return el("label", {}, c, nome, el("span", { class: "q" }, String(q[k] || 0)));
  }));
  if (foco) $(`#opcoes input[value="${foco}"]`)?.focus();
  tituloAssuntos();
}
function tituloAssuntos() {
  const nomes = [...escolhidos].map(k => status.assuntos?.[k]).filter(Boolean);
  $("#assuntos-titulo").textContent = nomes.length ? "Assuntos: " + nomes.join("; ") : "Filtrar por assunto";
  $("#limpar").hidden = !nomes.length;
}
function trocarAssuntos() {
  try { localStorage.setItem("assuntos", JSON.stringify([...escolhidos])); } catch { /* segue sem salvar */ }
  tituloAssuntos(); desenhar();
}
function secao(id, titulo, explica, itens, f) {
  const s = el("section", { id }, el("h2", {}, titulo), el("p", { class: "explica" }, explica));
  const vis = ordenar(itens.filter(f.passa)), foco = f.termos.length ? vis : vis.filter(i => !i.massa), massa = f.termos.length ? [] : vis.filter(i => i.massa);
  if (foco.length) s.append(lista(foco));
  else if (!massa.length) s.append(el("p", { class: "vazio" }, f.ativo ? "Nada nesta seção com esse filtro." : "Nenhum registro neste dia."));
  if (massa.length) {
    const nomes = { normas: "decretos legislativos de rádio e TV", votado: "requerimentos e outras votações acessórias", discutido: "sessões canceladas", apresentado: "requerimentos, indicações e outorgas de rádio" };
    const d = el("details", { class: "massa" }, el("summary", {}, `Ver ${num(massa.length)} ${nomes[id] || "outros"}`));
    d.addEventListener("toggle", () => { if (d.open && !d.dataset.ok) { d.dataset.ok = 1; d.append(lista(massa)); } });
    s.append(d);
  }
  return s;
}

function resumo(itens) {
  // Um mesmo veto pode ser votado em partes: conta por proposta.
  const n = f => new Set(itens.filter(i => !i.massa && f(i)).map(i => i.secao === "votado" ? i.casa + i.titulo : i.id)).size;
  const partes = [
    ["normas", n(i => i.secao === "normas" && !/STF|Ato do|veto/.test(i.tipo)), "norma nova", "normas novas"],
    ["votado", n(i => i.secao === "votado" && /^(Substitutivo a|A)provado em plenário/.test(i.resultado)), "proposta aprovada em plenário", "propostas aprovadas em plenário"],
    ["votado", n(i => /^Veto derrubado/.test(i.resultado || "")), "veto derrubado, no todo ou em parte", "vetos derrubados, no todo ou em parte"],
    ["discutido", n(i => i.secao === "discutido"), "sessão ou reunião", "sessões e reuniões"],
    ["apresentado", n(i => i.secao === "apresentado"), "proposta apresentada", "propostas apresentadas"],
  ].filter(p => p[1]);
  const r = $("#resumo"); r.replaceChildren();
  partes.forEach(([id, q, um, v], k) => r.append(k ? (k === partes.length - 1 ? " e " : "; ") : "", el("a", { href: "#" + id, onclick: e => { e.preventDefault(); document.getElementById(id)?.scrollIntoView(); } }, plural(q, um, v))));
  if (partes.length) r.append(".");
}

function calendario() {
  const [a, m] = mesVisto.split("-").map(Number), max = Math.max(1, ...dias.map(total));
  const meses = [...new Set(dias.map(d => d.slice(0, 7)))], k = meses.indexOf(mesVisto);
  const ir = p => el("button", { type: "button", "aria-label": p < 0 ? "Mês anterior" : "Mês seguinte", disabled: !meses[k + p], onclick: () => { mesVisto = meses[k + p]; calendario(); } }, p < 0 ? "‹" : "›");
  const g = el("div", { class: "grade" }, ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"].map(d => el("span", {}, d)));
  for (let i = new Date(a, m - 1, 1).getDay(); i--;) g.append(el("span"));
  for (let d = 1; d <= new Date(a, m, 0).getDate(); d++) {
    const iso = `${mesVisto}-${String(d).padStart(2, "0")}`, ha = iso in indice;
    g.append(el("button", { type: "button", disabled: !ha, style: `--v:${ha ? Math.sqrt(total(iso) / max) : 0}`, "aria-current": iso === atual && "date",
      "aria-label": porExtenso(iso) + (ha ? `, ${plural(total(iso), "registro", "registros")}` : ", sem coleta"), onclick: () => { location.hash = iso; } }, String(d)));
  }
  $("#mes").replaceChildren(el("div", { class: "mes-topo" }, ir(-1), el("strong", {}, porExtenso(mesVisto + "-01", { month: "long", year: "numeric" })), ir(1)), g,
    el("p", { class: "nota-mes" }, "A barra mostra o volume do dia."));
}
const total = d => Object.values(indice[d]?.n || {}).reduce((a, b) => a + b, 0);

function fontes() {
  const q = new Date(status.atualizado), ruins = Object.keys(status.fontes).filter(f => !status.fontes[f].ok);
  $("#fontes").replaceChildren(`Atualizado em ${q.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })}, com dados abertos da Câmara e do Senado. `,
    ruins.length ? `Não responderam na última coleta: ${ruins.map(f => FONTES[f] || f).join(", ")}.` : "Todas as fontes responderam.");
}
function aviso(coletadas) {
  const faltam = Object.keys(status.fontes).filter(f => f !== "diario_oficial" && !coletadas.includes(f));
  const a = $("#aviso"); a.hidden = !faltam.length;
  a.textContent = faltam.length ? `Dia incompleto. Ainda faltam: ${faltam.map(f => FONTES[f] || f).join(", ")}. A próxima coleta tenta de novo.` : "";
}

async function desenhar() {
  const g = ++geracao, alvo = $("#secoes"), f = filtro(), tudo = $("#todos").checked && f.ativo;
  try {
    if (tudo) {
      alvo.replaceChildren(el("p", { class: "vazio", role: "status" }, "Buscando em todos os dias…"));
      const todos = [];
      for (let k = 0; k < dias.length; k += 6) {
        const r = await Promise.all(dias.slice(k, k + 6).map(async d => (await ler(d)).itens.map(i => { i._dia = d; return i; })));
        if (g !== geracao) return;
        todos.push(...r.flat());
      }
      opcoes(todos);
      const achados = todos.filter(f.passa);
      alvo.replaceChildren(el("p", { role: "status" }, `${plural(achados.length, "resultado", "resultados")} em ${plural(dias.length, "dia", "dias")}, sem contar a tramitação, que só é buscada dia a dia.`),
        ...SECOES.filter(([id]) => achados.some(i => i.secao === id)).map(([id, t, e]) => secao(id, t, e, achados.filter(i => i.secao === id), f)));
      return;
    }
    const d = await ler(atual);
    if (g !== geracao) return;
    d.itens.forEach(i => { delete i._dia; });
    resumo(d.itens); opcoes(d.itens);
    const t = await ler(atual + "-tramitacao").catch(() => null);
    if (g !== geracao) return;
    aviso([...d.coletadas, ...(t?.coletadas || [])]);
    alvo.replaceChildren(...SECOES.filter(([id]) => id !== "diario" || d.coletadas.includes("diario_oficial"))
      .map(([id, ti, e]) => secao(id, ti, e, d.itens.filter(i => i.secao === id), f)));
    const s = el("section", { id: "tramitacao" }, el("h2", {}, "Toda a tramitação"), el("p", { class: "explica" }, "Cada passo dos projetos, inclusive despachos, prazos e designação de relator."));
    if (!t) s.append(el("p", { class: "vazio" }, "Não foi possível carregar a tramitação. Recarregue a página."));
    else {
      const v = ordenar(t.itens.filter(f.passa));
      if (!v.length) s.append(el("p", { class: "vazio" }, f.ativo ? "Nada nesta seção com esse filtro." : "Nenhum registro neste dia."));
      else {
        const det = el("details", { class: "massa" }, el("summary", {}, `Ver ${plural(v.length, "projeto com movimentação", "projetos com movimentação")}`));
        det.addEventListener("toggle", () => { if (det.open && !det.dataset.ok) { det.dataset.ok = 1; det.append(lista(v)); } });
        s.append(det);
      }
    }
    alvo.append(s);
  } catch {
    if (g === geracao) alvo.replaceChildren(el("p", { class: "aviso", role: "alert" }, "Os dados não carregaram. Verifique a conexão e recarregue a página."));
  }
}
function abrir(d) {
  atual = d; mesVisto = d.slice(0, 7);
  $("#data").textContent = porExtenso(d);
  document.title = `${curta(d)} | Legislativo por dia`;
  const k = dias.indexOf(d);
  $("#anterior").disabled = k <= 0; $("#seguinte").disabled = k >= dias.length - 1;
  calendario(); desenhar();
}
const doEndereco = () => { const h = location.hash.slice(1); return h in indice ? h : null; };

(async () => {
  try {
    [indice, status] = await Promise.all([ler("indice"), ler("status")]);
    dias = Object.keys(indice).sort();
    if (!dias.length) throw new Error("vazio");
  } catch {
    $("#data").textContent = "Dados indisponíveis";
    $("#resumo").textContent = "O painel não conseguiu carregar os dados. Recarregue a página em alguns minutos.";
    return;
  }
  fontes();
  if (matchMedia("(max-width:60rem)").matches) $("#calendario").open = false;
  $("#anterior").onclick = () => { location.hash = dias[dias.indexOf(atual) - 1]; };
  $("#seguinte").onclick = () => { location.hash = dias[dias.indexOf(atual) + 1]; };
  let espera;
  $("#busca").oninput = () => { clearTimeout(espera); espera = setTimeout(desenhar, 200); };
  $("#limpar").onclick = () => { escolhidos.clear(); document.querySelectorAll("#opcoes input").forEach(c => { c.checked = false; }); trocarAssuntos(); $("#assuntos-titulo").focus(); };
  $("#casa").onchange = $("#todos").onchange = desenhar;
  $("#filtros").onsubmit = e => { e.preventDefault(); desenhar(); };
  addEventListener("hashchange", () => { const d = doEndereco(); if (d && d !== atual) { abrir(d); scrollTo(0, 0); } });
  abrir(doEndereco() || [...dias].reverse().find(d => total(d) > 0) || dias.at(-1));
})();
