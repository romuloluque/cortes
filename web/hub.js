/* Hub: contas, publicar/agendar, posts, métricas e canais. Usa os utilitários do index.html ($, esc, api, toast…). */
(() => {
const PL = {
  tiktok:   {n: "TikTok",    c: "#ff2d55", svg: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M16.6 3c.4 2.3 1.8 3.8 4.1 4v3.2c-1.5.1-2.9-.4-4.1-1.2v6.2c0 3.4-2.6 5.8-5.8 5.8S5 18.6 5 15.3c0-3.5 3-6 6.6-5.6v3.3c-1.6-.4-3.3.6-3.3 2.3 0 1.4 1.1 2.5 2.6 2.5 1.6 0 2.6-1.2 2.6-2.8V3z"/></svg>'},
  instagram:{n: "Instagram", c: "#e1306c", svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg>'},
  youtube:  {n: "YouTube",   c: "#ff0000", svg: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M22 8.2a3 3 0 00-2.1-2.1C18 5.6 12 5.6 12 5.6s-6 0-7.9.5A3 3 0 002 8.2 31 31 0 001.6 12 31 31 0 002 15.8a3 3 0 002.1 2.1c1.9.5 7.9.5 7.9.5s6 0 7.9-.5a3 3 0 002.1-2.1c.4-1.2.4-3.8.4-3.8s0-2.6-.4-3.8zM10 15V9l5.2 3z"/></svg>'},
  facebook: {n: "Facebook",  c: "#1877f2", svg: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M14 8.5V6.8c0-.8.5-1 .9-1H17V2.1h-3c-3.3 0-4 2.5-4 4v2.4H8v3.7h2V22h4v-9.8h2.7l.4-3.7z"/></svg>'},
  x:        {n: "X",         c: "#e5e7eb", svg: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.5 3h3.2l-7 8 8.2 10h-6.4l-5-6.2L4.8 21H1.6l7.5-8.6L1.3 3h6.6l4.5 5.7zm-1.1 16.2h1.8L7 4.7H5.1z"/></svg>'},
  threads:  {n: "Threads",   c: "#e5e7eb", svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 11c-.5-3-2.5-4.5-5-4.5-3 0-5 2.2-5 5.5s2 5.5 5 5.5c2.4 0 4-1.3 4-3.2 0-2-1.8-3-4-3-1.5 0-2.7.7-2.7 1.9 0 1 .9 1.6 2 1.6 2.3 0 3.4-2 3.4-5"/></svg>'},
  linkedin: {n: "LinkedIn",  c: "#0a66c2", svg: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M4.98 3.5a2.5 2.5 0 110 5 2.5 2.5 0 010-5zM3 9.5h4V21H3zm7 0h3.8v1.6h.1c.5-1 1.8-2 3.8-2 4 0 4.8 2.6 4.8 6V21h-4v-5.1c0-1.2 0-2.8-1.7-2.8s-2 1.3-2 2.7V21h-4z"/></svg>'},
  pinterest:{n: "Pinterest", c: "#e60023", svg: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 00-3.6 19.3c-.1-.8-.2-2 0-2.9l1.3-5.4s-.3-.7-.3-1.6c0-1.5.9-2.7 2-2.7.9 0 1.4.7 1.4 1.6 0 1-.6 2.4-.9 3.7-.3 1.1.6 2 1.7 2 2 0 3.5-2.1 3.5-5.2 0-2.7-2-4.6-4.8-4.6-3.3 0-5.2 2.5-5.2 5 0 1 .4 2.1.9 2.7l.1.4-.3 1.3c0 .2-.2.3-.4.2-1.4-.7-2.3-2.7-2.3-4.4 0-3.6 2.6-6.9 7.5-6.9 3.9 0 7 2.8 7 6.6 0 3.9-2.5 7.1-5.9 7.1-1.2 0-2.2-.6-2.6-1.3l-.7 2.7c-.3 1-1 2.2-1.4 3A10 10 0 1012 2z"/></svg>'},
  bluesky:  {n: "Bluesky",   c: "#1185fe", svg: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 4c2.5 1.9 5.2 5.7 6 7.8.8-2.1 3.5-5.9 6-7.8 1.8-1.3 4.8-2.4 4.8 1 0 .7-.4 5.7-.6 6.5-.8 2.8-3.6 3.5-6.2 3.1 4.5.8 5.6 3.3 3.2 5.8-4.7 4.8-6.7-1.2-7.2-2.7-.5 1.5-2.5 7.5-7.2 2.7-2.4-2.5-1.3-5 3.2-5.8-2.6.4-5.4-.3-6.2-3.1C1.6 10.7 1.2 5.7 1.2 5c0-3.4 3-2.3 4.8-1z"/></svg>'},
};
const VIDEO_PL = ["tiktok", "instagram", "youtube", "facebook", "x", "threads", "linkedin", "pinterest", "bluesky"];
const STATUS = {
  "na fila": ["na fila", "var(--mute)"], enviando: ["enviando…", "var(--acc)"], publicando: ["publicando…", "var(--acc)"],
  agendado: ["agendado", "var(--blue)"], publicado: ["publicado", "var(--good)"], parcial: ["publicado em parte", "var(--warn)"],
  falhou: ["falhou", "var(--bad)"], cancelado: ["cancelado", "var(--mute2)"],
  processando: ["processando", "var(--acc)"], pulado: ["pulado", "var(--mute2)"],
};
const num = n => n == null ? "–" : n >= 1e6 ? (n / 1e6).toFixed(1).replace(".", ",") + " mi" : n >= 1e4 ? Math.round(n / 1e3) + " mil" : n >= 1e3 ? (n / 1e3).toFixed(1).replace(".", ",") + " mil" : String(n);
const plIcon = (p, size = 16) => `<span class="pli" style="color:${PL[p]?.c || "#aaa"};width:${size}px;height:${size}px" title="${PL[p]?.n || p}">${PL[p]?.svg || ""}</span>`;
const when = ts => new Date(ts * 1000).toLocaleString("pt-BR", {day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit"});

const css = document.createElement("style");
css.textContent = `
.pli{display:inline-grid;place-items:center;flex:none}.pli svg{width:100%;height:100%}
.hubh{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:20px}
.hubh h1{font-size:26px;letter-spacing:-.6px;margin:0}
.live{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--good);font-weight:600}
.live:before{content:"";width:7px;height:7px;border-radius:50%;background:var(--good);animation:pulse 1.6s infinite}
.cardx{background:var(--s1);border:1px solid var(--line);border-radius:var(--r2);padding:20px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.prof{display:flex;flex-direction:column;gap:14px}
.accs{display:flex;flex-wrap:wrap;gap:8px}
.acc{display:flex;align-items:center;gap:9px;background:var(--s2);border:1px solid var(--line);border-radius:12px;padding:8px 12px 8px 8px;font-size:13px}
.acc img{width:28px;height:28px;border-radius:50%;object-fit:cover;background:var(--s3)}
.acc .h{font-weight:650}.acc .w{color:var(--warn);font-size:12px}
.acc.off{opacity:.45}
.cmp{display:grid;grid-template-columns:330px 1fr;gap:22px;align-items:start}
.vpick{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-height:300px;overflow:auto;padding:2px}
.vp{position:relative;aspect-ratio:9/16;border-radius:10px;background:var(--s2) center/cover;cursor:pointer;border:2px solid transparent;overflow:hidden}
.vp:hover{border-color:var(--line2)}.vp.on{border-color:var(--acc)}
.vp span{position:absolute;left:0;right:0;bottom:0;padding:16px 6px 5px;font-size:10.5px;font-weight:600;line-height:1.2;background:linear-gradient(transparent,#000c);display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.vprev{position:relative;border-radius:16px;overflow:hidden;background:#000;aspect-ratio:9/16;max-height:520px;margin:0 auto}
.vprev video{width:100%;height:100%;display:block;object-fit:contain}
.covrow{display:flex;gap:10px;align-items:center;margin-top:10px}
.covthumb{width:54px;aspect-ratio:9/16;border-radius:8px;background:var(--s2) center/cover;border:2px solid var(--acc);flex:none}
.plsel{display:flex;flex-wrap:wrap;gap:8px}
.plb{display:flex;align-items:center;gap:8px;background:var(--s1);border:2px solid var(--line);border-radius:12px;padding:8px 12px;cursor:pointer;font-weight:600;font-size:13px;user-select:none}
.plb.on{border-color:var(--acc);background:#ffd60a10}
.plb.dis{opacity:.4;cursor:default}
.plb small{font-weight:500;color:var(--mute)}
.tags{display:flex;flex-wrap:wrap;gap:6px;background:var(--s1);border:1px solid var(--line);border-radius:11px;padding:7px;min-height:44px;align-items:center}
.tags:focus-within{border-color:var(--acc)}
.tag2{display:inline-flex;align-items:center;gap:5px;background:var(--s3);border-radius:8px;padding:4px 6px 4px 9px;font-size:13px;font-weight:600;color:var(--blue)}
.tag2 button{background:none;border:0;color:var(--mute);cursor:pointer;padding:0 2px;font-size:14px}
.tags input{border:0!important;box-shadow:none!important;background:transparent;flex:1;min-width:120px;padding:4px}
.cnt{font-size:11.5px;color:var(--mute2);text-align:right;margin-top:4px}
.cnt.over{color:var(--bad)}
details.per{background:var(--s1);border:1px solid var(--line);border-radius:12px;padding:10px 14px}
details.per summary{cursor:pointer;font-weight:600;font-size:13.5px}
.when{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.plist2{display:flex;flex-direction:column;gap:10px}
.prow{display:grid;grid-template-columns:52px 1fr auto;gap:14px;align-items:center;background:var(--s1);border:1px solid var(--line);border-radius:16px;padding:10px 14px 10px 10px}
.prow .th{width:52px;aspect-ratio:9/16;border-radius:8px;background:var(--s2) center/cover}
.prow .tt{font-weight:650;font-size:14.5px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.prow .mt{font-size:12.5px;color:var(--mute);margin-top:3px;display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.pls{display:flex;gap:6px;flex-wrap:wrap;margin-top:7px}
.plst{display:inline-flex;align-items:center;gap:6px;background:var(--s2);border-radius:9px;padding:4px 9px;font-size:12px;font-weight:600;text-decoration:none}
.plst .m{color:var(--mute);font-weight:500}
.stat{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700}
.stat:before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor}
.kpis{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}
.kpi{background:var(--s1);border:1px solid var(--line);border-radius:16px;padding:16px}
.kpi .v{font-size:26px;font-weight:800;letter-spacing:-.6px;margin-top:4px;font-variant-numeric:tabular-nums}
.kpi .l{font-size:12px;color:var(--mute);font-weight:600;display:flex;gap:6px;align-items:center}
.ptabs{display:flex;gap:6px;margin-bottom:14px;flex-wrap:wrap}
.chr{display:grid;grid-template-columns:1fr auto;gap:12px;align-items:center;background:var(--s1);border:1px solid var(--line);border-radius:16px;padding:14px 16px}
.steps3{counter-reset:s;display:flex;flex-direction:column;gap:12px;margin:16px 0}
.steps3 div{display:flex;gap:12px;align-items:flex-start;font-size:14px}
.steps3 div:before{counter-increment:s;content:counter(s);width:26px;height:26px;border-radius:50%;background:var(--acc);color:#111;font-weight:800;display:grid;place-items:center;flex:none;font-size:13px}
@media (max-width:1100px){.cmp{grid-template-columns:1fr}.grid2{grid-template-columns:1fr}}
`;
document.head.appendChild(css);

let ST = null, timerH = null, view = null;
const main = () => $("#main");
const PROV = {
  google: {n: "YouTube", pl: ["youtube"], idL: "ID do cliente (Client ID)", secL: "Chave secreta do cliente (Client secret)",
    steps: [
      `Abra <a href="https://console.cloud.google.com/projectcreate" target="_blank">console.cloud.google.com</a> e crie um projeto (ex.: “Cortes”).`,
      `Em <b>APIs e serviços → Biblioteca</b>, ative a <b>YouTube Data API v3</b>.`,
      `Em <b>Google Auth Platform</b> (tela de consentimento): tipo <b>Externo</b>, preencha nome e e-mail. Depois clique em <b>Publicar app</b> (em produção) — no modo “Teste” o acesso expira a cada 7 dias.`,
      `Em <b>Clientes → Criar cliente</b>, escolha o tipo <b>App para computador</b> (Desktop). Copie o ID e a chave secreta e cole abaixo.`,
      `Ao conectar, o Google avisa que o app não é verificado: clique em <b>Avançado → Acessar</b> (o app é seu).`]},
  meta: {n: "Instagram + Facebook", pl: ["instagram", "facebook"], idL: "ID do app", secL: "Chave secreta do app",
    steps: [
      `O Instagram precisa ser conta <b>Profissional</b> (Criador ou Empresa) e estar <b>ligado a uma Página</b> do Facebook.`,
      `Abra <a href="https://developers.facebook.com/apps/creation/" target="_blank">developers.facebook.com</a> → <b>Criar app</b> → caso de uso <b>Outro</b> → tipo <b>Empresa</b>.`,
      `Adicione o produto <b>Login do Facebook</b>. Em <b>Configurações</b>, no campo <b>URIs de redirecionamento do OAuth válidos</b>, cole o endereço abaixo.`,
      `Adicione também o produto <b>Instagram</b> (API com login do Facebook).`,
      `Em <b>Configurações do app → Básico</b>, copie o <b>ID do app</b> e a <b>Chave secreta</b>. Pode deixar o app em modo Desenvolvimento: funciona para as suas contas.`],
    redirect: "meta"},
  tiktok: {n: "TikTok", pl: ["tiktok"], idL: "Client key", secL: "Client secret",
    steps: [
      `Abra <a href="https://developers.tiktok.com/apps/" target="_blank">developers.tiktok.com</a> → <b>Manage apps → Connect an app</b>.`,
      `Em plataforma, marque <b>Desktop</b>. Adicione os produtos <b>Login Kit</b> e <b>Content Posting API</b> (ative <i>Direct Post</i> se quiser postar direto).`,
      `No Login Kit, em <b>Redirect URI</b> (Desktop), cole o endereço abaixo.`,
      `Marque os escopos <b>user.info.basic, user.info.stats, video.upload, video.publish, video.list</b>.`,
      `Em <b>Sandbox</b>, adicione sua conta do TikTok como usuário de teste. Copie <b>Client key</b> e <b>Client secret</b>.`],
    redirect: "tiktok",
    note: `Enquanto o TikTok não auditar o app, o “post direto” só sai <b>privado</b> (e a conta precisa estar privada). Por isso o padrão aqui é <b>enviar para os rascunhos</b>: o vídeo chega no app do TikTok e você publica de lá.`},
};

async function state() { ST = await api("/api/hub/state"); return ST }
const accounts = () => ST?.accounts || [];
function leave() { clearTimeout(timerH); view = null }

async function route(h) {
  clearTimeout(timerH);
  const [path, q] = h.split("?");
  view = path;
  document.title = "Hub · Cortes";
  if (path === "canais") return channelsView();
  const qs = new URLSearchParams(q || "");
  if (qs.get("ok")) { toast(`Conectado ✓ (${qs.get("ok")} conta${qs.get("ok") > 1 ? "s" : ""})`); history.replaceState(null, "", "#" + path) }
  if (qs.get("erro")) { toast("Não conectou: " + qs.get("erro")); history.replaceState(null, "", "#" + path) }
  main().innerHTML = `<div class="wrap"><div class="empty"><span class="spin"></span></div></div>`;
  try { await state() } catch (e) { main().innerHTML = `<div class="wrap"><div class="errbox">${esc(e.message)}</div></div>`; return }
  if (path === "hub/contas") return accountsView();
  if (!accounts().length && path !== "hub") return accountsView(true);
  if (path === "hub/novo") return composer(qs.get("v"));
  if (path === "hub/metricas") return metricsView();
  return postsView();
}

/* ---------------- contas ---------------- */
function accountsView(firstTime) {
  view = "hub/contas";
  const tzs = ["America/Sao_Paulo", "America/Manaus", "America/Fortaleza", "America/Recife", "America/Cuiaba", "America/Rio_Branco", "America/Noronha", "Europe/Lisbon", "America/New_York"];
  main().innerHTML = `<div class="wrap">
    <div class="hubh"><div><h1>Contas</h1><div class="meta">O app fala direto com cada rede, sem intermediários. Configure uma vez por rede e conecte suas contas.</div></div></div>
    ${firstTime ? `<div class="cardx" style="margin-bottom:16px;border-color:#ffd60a55">👋 Para publicar, conecte pelo menos uma rede abaixo. Leva uns 10 minutos por rede, uma única vez.</div>` : ""}
    <div class="prof">${Object.entries(PROV).map(([k, P]) => provCard(k, P)).join("")}</div>
    <div class="cardx" style="margin-top:22px"><div class="fgrid" style="grid-template-columns:1fr 2fr;align-items:end">
      <label class="field">Fuso horário dos agendamentos<select onchange="Hub.saveTz(this.value)">${tzs.map(t => `<option ${t === ST.timezone ? "selected" : ""}>${t}</option>`).join("")}</select></label>
      <div class="hint">As chaves e os acessos ficam salvos só neste Mac (pasta <b>data/hub</b>, fora do GitHub).</div></div></div></div>`;
}
function provCard(k, P) {
  const app = ST.apps[k] || {}, accs = accounts().filter(a => P.pl.includes(a.platform));
  const stepOpen = !app.configured;
  return `<div class="cardx">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
      <div style="display:flex;align-items:center;gap:10px">${P.pl.map(p => plIcon(p, 24)).join("")}<div><div style="font-weight:800;font-size:17px">${P.n}</div>
        <div class="hint">${app.configured ? `<span style="color:var(--good)">● app configurado</span>` : "○ app ainda não configurado"} · ${accs.length} conta${accs.length === 1 ? "" : "s"} conectada${accs.length === 1 ? "" : "s"}</div></div></div>
      ${app.configured ? `<a class="btn pri" href="/oauth/${k}/start">+ Conectar conta</a>` : ""}</div>
    ${accs.length ? `<div class="accs" style="margin-top:14px">${accs.map(a => `<div class="acc">${a.avatar ? `<img src="${esc(a.avatar)}" referrerpolicy="no-referrer" onerror="this.style.display='none'">` : ""}${plIcon(a.platform, 18)}
      <div><div class="h">${esc(a.name || a.handle || a.platform)}</div>${a.reauth ? `<div class="w">⚠ <a href="/oauth/${k}/start" style="color:inherit">reconectar</a></div>` : `<div class="hint">${PL[a.platform]?.n}</div>`}</div>
      <button class="btn sm ghost" title="desconectar" onclick="Hub.rmAcc('${a.id}')">×</button></div>`).join("")}</div>` : ""}
    ${P.note ? `<div class="hint" style="margin-top:12px;background:var(--s2);padding:10px 12px;border-radius:10px">ℹ️ ${P.note}</div>` : ""}
    <details class="per" style="margin-top:14px" ${stepOpen ? "open" : ""}><summary>${app.configured ? "Chaves do app" : "Como configurar (uma vez)"}</summary>
      <ol style="margin:12px 0 0;padding-left:20px;display:flex;flex-direction:column;gap:8px;font-size:13.5px;line-height:1.5">${P.steps.map(x => `<li>${x}</li>`).join("")}</ol>
      ${P.redirect ? `<div class="field" style="margin-top:12px">Endereço de retorno (copie e cole no app da rede)<div style="display:flex;gap:6px"><input type="text" readonly value="${esc(ST.redirects[P.redirect])}" style="flex:1;font-family:ui-monospace,monospace;font-size:12.5px"><button class="btn sm" onclick="Hub.copy('${esc(ST.redirects[P.redirect])}')">${I.copy}Copiar</button></div></div>` : ""}
      <div class="fgrid" style="grid-template-columns:1fr 1fr auto;align-items:end;margin-top:12px">
        <label class="field">${P.idL}<input type="text" id="ai_${k}" placeholder="${app.configured ? esc(app.id_hint) + "… (salvo)" : ""}" autocomplete="off" spellcheck="false"></label>
        <label class="field">${P.secL}<input type="password" id="as_${k}" placeholder="${app.configured ? "•••••• (salvo)" : ""}" autocomplete="off"></label>
        <button class="btn ${app.configured ? "" : "pri"}" onclick="Hub.saveApp('${k}')">Salvar</button></div>
      ${app.configured ? `<button class="btn sm ghost" style="margin-top:10px" onclick="Hub.rmApp('${k}')">Apagar chaves deste app</button>` : ""}
    </details></div>`;
}
async function saveApp(k) {
  const id = $("#ai_" + k).value.trim(), secret = $("#as_" + k).value.trim();
  if (!id || !secret) return toast("Preencha os dois campos");
  try { ST = await postJSON(`/api/hub/apps/${k}`, {id, secret}); toast("Chaves salvas. Agora clique em “Conectar conta”."); accountsView() } catch (e) { toast(e.message) }
}
async function rmApp(k) { if (!confirm("Apagar as chaves deste app? As contas conectadas param de funcionar.")) return; ST = await postJSON(`/api/hub/apps/${k}`, {remove: true}); accountsView() }
async function rmAcc(id) { if (!confirm("Desconectar esta conta do app? (nada é apagado na rede)")) return; await api(`/api/hub/accounts/${id}`, {method: "DELETE"}); await state(); accountsView() }
async function saveTz(t) { ST = await postJSON("/api/hub/settings", {timezone: t}); toast("Fuso salvo") }

/* ---------------- publicar ---------------- */
let C = null;
async function composer(pre) {
  const vids = await api("/api/hub/videos");
  const accs = accounts().filter(a => !a.reauth);
  // com mais de uma conta, nada vem marcado: escolher sempre evita postar no canal errado
  C = {video: null, file: null, cover: null, coverMs: null, sel: accs.length === 1 ? [accs[0].id] : [], title: "", caption: "", tags: [],
       per: {}, when: "now", sched: "", vids, tt: {}, ttInfo: {}, ck: {rights: false, music: false, transform: false}, upOrigin: {}};
  if (pre) { const k = pre.lastIndexOf(":"), p = pre.slice(0, k), c = pre.slice(k + 1); const v = vids.find(x => x.project === p && x.clip === c); if (v) pickVideo(v, true) }
  renderComposer();
  accs.filter(a => a.platform === "tiktok").forEach(a => loadTT(a.id));
}
async function loadTT(id) {
  try { C.ttInfo[id] = await api(`/api/hub/accounts/${id}/tiktok-info`) } catch (e) { C.ttInfo[id] = {error: e.message} }
  if (view === "hub/novo") renderComposer();
}
function splitCaption(text) {
  const tags = (text.match(/#[\p{L}\p{N}_]+/gu) || []).map(t => t.slice(1));
  return {text: text.replace(/#[\p{L}\p{N}_]+/gu, "").replace(/\s+$/g, "").trim(), tags};
}
function pickVideo(v, silent) {
  C.video = v; C.file = null; C.ck = {rights: false, music: false, transform: false};
  const sp = splitCaption(v.caption || "");
  C.title = v.title; C.caption = sp.text; C.tags = [...new Set(sp.tags)];
  C.cover = null; C.coverMs = null;
  if (!silent) renderComposer();
}
const selPl = () => [...new Set(accounts().filter(a => C.sel.includes(a.id)).map(a => a.platform))];
function ttPanel(a) {
  const o = C.tt[a.id] = Object.assign({mode: "inbox", privacy: "", disable_comment: false, disable_duet: false, disable_stitch: false, consent: false}, C.tt[a.id] || {});
  const info = C.ttInfo[a.id];
  const dirOk = info && !info.error;
  return `<div class="cardx" style="padding:14px"><div style="display:flex;align-items:center;gap:8px;font-weight:700">${plIcon("tiktok", 16)}TikTok · ${esc(info?.creator_nickname || a.name || "")}</div>
    <div class="seg" style="margin-top:10px"><button class="${o.mode === "inbox" ? "on" : ""}" onclick="Hub.tt('${a.id}','mode','inbox')">Enviar para rascunhos</button><button class="${o.mode === "direct" ? "on" : ""}" onclick="Hub.tt('${a.id}','mode','direct')">Postar direto</button></div>
    ${o.mode === "inbox" ? `<div class="hint" style="margin-top:8px">O vídeo chega nas notificações do app do TikTok; lá você escolhe música e publica. Funciona sem a auditoria do TikTok.</div>`
    : !dirOk ? `<div class="hint" style="margin-top:8px;color:var(--bad)">${esc(info?.error || "carregando dados da conta…")}</div>`
    : `<div style="display:flex;flex-direction:column;gap:10px;margin-top:10px">
        <label class="field">Quem pode ver<select onchange="Hub.tt('${a.id}','privacy',this.value)"><option value="">— escolha —</option>${(info.privacy_level_options || []).map(v => `<option value="${v}" ${o.privacy === v ? "selected" : ""}>${{PUBLIC_TO_EVERYONE: "Todo mundo", MUTUAL_FOLLOW_FRIENDS: "Amigos", FOLLOWER_OF_CREATOR: "Seguidores", SELF_ONLY: "Só eu"}[v] || v}</option>`).join("")}</select></label>
        <div style="display:flex;gap:16px;flex-wrap:wrap;font-size:13px">
          ${[["disable_comment", "Desativar comentários", info.comment_disabled], ["disable_duet", "Desativar dueto", info.duet_disabled], ["disable_stitch", "Desativar costura", info.stitch_disabled]].map(([k, n, forced]) =>
            `<label style="display:flex;gap:6px;align-items:center;${forced ? "opacity:.5" : ""}"><input type="checkbox" ${o[k] || forced ? "checked" : ""} ${forced ? "disabled" : ""} onchange="Hub.tt('${a.id}','${k}',this.checked)">${n}</label>`).join("")}</div>
        <label style="display:flex;gap:8px;align-items:flex-start;font-size:12.5px;color:var(--mute)"><input type="checkbox" ${o.consent ? "checked" : ""} onchange="Hub.tt('${a.id}','consent',this.checked)">Ao postar, você concorda com a <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" style="color:var(--acc)">Confirmação de Uso de Música</a> do TikTok.</label>
        <div class="hint">Enquanto o app não for auditado pelo TikTok, o post sai privado. O processamento pode levar alguns minutos.</div></div>`}</div>`;
}
function renderComposer() {
  const accs = accounts();
  const src = C.file ? URL.createObjectURL(C.file) : C.video?.url;
  const capLen = (C.caption + (C.tags.length ? "\n\n" + C.tags.map(t => "#" + t).join(" ") : "")).length;
  const minDt = new Date(Date.now() + 12 * 60000 - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const pls = selPl(), dur = C.video?.duration;
  main().innerHTML = `<div class="wrap">
    <div class="hubh"><div><h1>Publicar</h1><div class="meta">Escolha o vídeo, as contas, o texto e a capa. Publique agora ou agende.</div></div></div>
    <div class="cmp">
      <div>
        ${src ? `<div class="vprev"><video id="cv" src="${src}" ${C.video ? `poster="${C.video.thumb}"` : ""} controls playsinline preload="auto"></video></div>
          <div class="covrow">${C.cover ? `<div class="covthumb" style="background-image:url(${C.cover.url})"></div>` : ""}
            <div style="display:flex;flex-direction:column;gap:6px;flex:1"><button class="btn sm" onclick="Hub.grabCover()">📸 Usar este quadro como capa</button>
            <label class="btn sm ghost" style="justify-content:center">Enviar imagem de capa (YouTube)<input type="file" accept="image/jpeg,image/png" hidden onchange="Hub.coverFile(this.files[0])"></label></div></div>
          ${C.cover ? `<div class="hint" style="margin-top:6px">${C.coverMs != null ? `Capa no segundo ${(C.coverMs / 1000).toFixed(1)}: vale para YouTube, Instagram e TikTok.` : "Imagem própria: vale só para o YouTube (Instagram e TikTok usam um quadro do vídeo)."}</div>` : ""}
          <button class="btn sm ghost" style="margin-top:10px;width:100%;justify-content:center" onclick="Hub.changeVideo()">Trocar vídeo</button>`
        : `<div class="cardx"><div style="font-weight:700;margin-bottom:10px">Escolha um corte</div>
            ${C.vids.length ? `<div class="vpick">${C.vids.map((v, i) => `<div class="vp" style="background-image:url('${v.thumb}');${v.monetizable ? "" : "opacity:.45"}" onclick="Hub.pick(${i})" title="${esc(v.project_title)}${v.monetizable ? "" : " — fora do padrão (menos de 61 s)"}"><span>${v.monetizable ? "💰 " : "⚠ "}${esc(v.title)}</span></div>`).join("")}</div>` : `<div class="hint">Nenhum corte renderizado ainda.</div>`}
            <div class="or">ou</div>
            <label class="filebtn">${I.upload}<span>Enviar um vídeo do computador</span><input type="file" accept="video/*" hidden onchange="Hub.videoFile(this.files[0])"></label></div>`}
      </div>
      <div style="display:flex;flex-direction:column;gap:16px">
        <div class="field">Publicar em <a href="#hub/contas" class="hint" style="margin-left:auto">gerenciar contas</a><div class="plsel">${accs.map(a => `<div class="plb ${C.sel.includes(a.id) ? "on" : ""} ${a.reauth ? "dis" : ""}" onclick="${a.reauth ? "location.hash='hub/contas'" : `Hub.toggleAcc('${a.id}')`}">${plIcon(a.platform, 17)}${esc(a.name || PL[a.platform].n)}<small>${a.reauth ? "⚠ reconectar" : PL[a.platform].n}</small></div>`).join("")}
          <a class="plb" href="#hub/contas" style="text-decoration:none"><small>+ conectar</small></a></div>
          ${pls.includes("facebook") && dur > 90 ? `<div class="hint" style="color:var(--warn)">⚠ Reels do Facebook aceitam no máximo 90 s; este vídeo tem ${Math.round(dur)} s.</div>` : ""}</div>
        ${accs.filter(a => C.sel.includes(a.id) && a.platform === "tiktok").map(ttPanel).join("")}
        <label class="field">Título <span class="hint">(YouTube e Facebook)</span><input type="text" id="ct" value="${esc(C.title)}" maxlength="100"></label>
        <label class="field">Legenda do post<textarea id="cc" rows="4" placeholder="Escreva a legenda…">${esc(C.caption)}</textarea>
          <div class="cnt ${capLen > 2200 ? "over" : ""}" id="ccn">${capLen} / 2200</div></label>
        <div class="field">Hashtags<div class="tags" id="tg">${C.tags.map((t, i) => `<span class="tag2">#${esc(t)}<button onclick="Hub.rmTag(${i})">×</button></span>`).join("")}<input id="ti" placeholder="${C.tags.length ? "" : "digite e aperte Enter (ex: gta6)"}"></div></div>
        ${pls.some(k => ["instagram", "youtube"].includes(k)) ? `<details class="per" ${Object.keys(C.per).length ? "open" : ""}><summary>Ajustar por rede (opcional)</summary>
          <div style="display:flex;flex-direction:column;gap:12px;margin-top:12px">
            ${pls.includes("instagram") ? `<label class="field">${plIcon("instagram")} Legenda só no Instagram<textarea rows="2" data-per="instagram.caption" placeholder="vazio = igual à legenda">${esc(C.per.instagram?.caption || "")}</textarea></label>` : ""}
            ${pls.includes("youtube") ? `<label class="field">${plIcon("youtube")} Título no YouTube<input type="text" data-per="youtube.title" maxlength="100" placeholder="vazio = título acima" value="${esc(C.per.youtube?.title || "")}"></label>
              <label class="field">Visibilidade no YouTube<select data-per="youtube.privacy">${[["public", "Público"], ["unlisted", "Não listado"], ["private", "Privado"]].map(([v, n]) => `<option value="${v}" ${(C.per.youtube?.privacy || "public") === v ? "selected" : ""}>${n}</option>`).join("")}</select></label>` : ""}
          </div></details>` : ""}
        <div class="field">Quando<div class="when">
          <div class="seg"><button class="${C.when === "now" ? "on" : ""}" onclick="Hub.setWhen('now')">Agora</button><button class="${C.when === "sched" ? "on" : ""}" onclick="Hub.setWhen('sched')">Agendar</button></div>
          ${C.when === "sched" ? `<input type="datetime-local" id="cs" min="${minDt}" value="${C.sched || ""}" style="color-scheme:dark">
            ${[["hoje 18h", 0, 18], ["hoje 21h", 0, 21], ["amanhã 12h", 1, 12], ["amanhã 19h", 1, 19]].map(([n, d, h]) => `<span class="chip" onclick="Hub.quick(${d},${h})">${n}</span>`).join("")}` : ""}
        </div>${C.when === "sched" ? `<div class="hint">Fuso: ${esc(ST.timezone)}. ${pls.some(k => ["youtube", "facebook"].includes(k)) ? "YouTube e Facebook agendam sozinhos. " : ""}${pls.some(k => ["instagram", "tiktok"].includes(k)) ? "<b>Instagram e TikTok são publicados pelo seu Mac: deixe-o ligado com o app aberto no horário.</b>" : ""}</div>` : ""}</div>
        ${monetBlock()}
        <div style="display:flex;gap:10px;align-items:center;margin-top:4px"><button class="btn pri" id="pub" style="padding:12px 22px;font-size:15px" onclick="Hub.publish()">${C.when === "sched" ? "📅 Agendar" : "🚀 Publicar agora"}</button>
          <span class="hint">${C.sel.length ? `em ${accounts().filter(a => C.sel.includes(a.id)).map(a => PL[a.platform].n).join(", ")}` : "escolha pelo menos uma conta"}</span></div>
      </div></div></div>`;
  bindComposer();
}
function curOrigin() { return C.video ? (C.video.origin || {}) : C.upOrigin }
function ytPreview() {
  const o = curOrigin(), tags = [...C.tags.map(t => "#" + t)]; if (!tags.map(t => t.toLowerCase()).includes("#shorts")) tags.push("#shorts");
  const credit = o.rights === "autorizado" ? [o.channel ? `📺 Corte de: ${o.channel}` : "📺 Corte autorizado", o.url ? `▶️ Vídeo completo: ${o.url}` : "", o.channel_url ? `🔔 Canal original: ${o.channel_url}` : ""].filter(Boolean).join("\n")
    : o.rights === "proprio" && o.url ? `▶️ Vídeo completo: ${o.url}` : "";
  return [C.caption.trim(), credit, tags.join(" ")].filter(Boolean).join("\n\n");
}
function monetBlock() {
  const o = curOrigin(), v = C.video, ok = C.ck.rights && C.ck.music && C.ck.transform;
  const short = v && !v.monetizable;
  const item = (k, txt, tip) => `<label style="display:flex;gap:9px;align-items:flex-start;font-size:13px;line-height:1.4"><input type="checkbox" ${C.ck[k] ? "checked" : ""} onchange="Hub.ck('${k}',this.checked)" style="margin-top:2px;accent-color:var(--acc)"><span>${txt} <span class="q" data-tip="${esc(tip)}">?</span></span></label>`;
  return `<div class="cardx" style="padding:14px;border-color:${ok && !short ? "#34d39955" : "#ffd60a55"}">
    <div style="font-weight:800;margin-bottom:10px">💰 Padrão monetizável <span class="hint" style="font-weight:500">— obrigatório</span></div>
    ${short ? `<div class="hint" style="color:var(--bad);margin-bottom:10px">Este corte tem menos de 61 s. Abra no editor, use “Estender até 61 s” e renderize de novo.</div>` : ""}
    ${!C.video && C.file ? `<div class="rgrid" style="margin-bottom:10px">${[["proprio", "É meu"], ["autorizado", "Tenho autorização"]].map(([k, n]) => `<label class="ropt ${C.upOrigin.rights === k ? "on" : ""}" onclick="Hub.upRights('${k}')"><b>${n}</b></label>`).join("")}</div>
      ${C.upOrigin.rights === "autorizado" ? `<div class="fgrid" style="grid-template-columns:1fr 1fr;margin-bottom:10px"><input type="text" placeholder="Canal original (crédito)" value="${esc(C.upOrigin.channel || "")}" oninput="Hub.upO('channel',this.value)"><input type="text" placeholder="Link do vídeo original" value="${esc(C.upOrigin.url || "")}" oninput="Hub.upO('url',this.value)"></div>` : ""}` : ""}
    ${C.video && !["proprio", "autorizado"].includes(o.rights) ? `<div class="hint" style="color:var(--warn);margin-bottom:10px">⚠ A origem deste projeto não foi definida. <a href="#${C.video.project}" style="color:var(--acc)">Definir no projeto</a></div>` : ""}
    <div style="display:flex;flex-direction:column;gap:8px">
      ${item("rights", o.rights === "proprio" ? "O conteúdo é <b>meu</b>." : o.rights === "autorizado" ? `Tenho <b>autorização</b> para cortar e monetizar${o.channel ? ` o conteúdo de <b>${esc(o.channel)}</b>` : ""}.` : "Tenho os direitos ou autorização deste conteúdo.", "O YouTube recusa monetizar cortes de terceiros sem permissão (conteúdo reutilizado).")}
      ${item("music", "Não há <b>música de terceiros</b> tocando alto (ou estou ciente de que pode ser reivindicada).", "Música no fundo, inclusive trilha de jogo, costuma gerar reivindicação de direitos autorais, e a receita vai para o dono da música.")}
      ${item("transform", "O corte tem <b>edição/transformação</b> (gancho, legenda, contexto), não é só um trecho copiado.", "Cortes sem edição de outros criadores ficam fora da divisão de receita dos Shorts.")}
    </div>
    <details class="per" style="margin-top:12px"><summary>Prévia da descrição no YouTube</summary><pre style="white-space:pre-wrap;font:12.5px/1.5 -apple-system,system-ui;margin:10px 0 0;color:var(--mute)">${esc(ytPreview())}</pre></details></div>`;
}
function bindComposer() {
  const upd = () => { const n = (C.caption + (C.tags.length ? "\n\n" + C.tags.map(t => "#" + t).join(" ") : "")).length; const e = $("#ccn"); if (e) { e.textContent = `${n} / 2200`; e.classList.toggle("over", n > 2200) } };
  $("#ct").oninput = e => C.title = e.target.value;
  $("#cc").oninput = e => { C.caption = e.target.value; upd() };
  const ti = $("#ti");
  ti.onkeydown = e => {
    if ((e.key === "Enter" || e.key === "," || e.key === " ") && ti.value.trim()) {
      e.preventDefault();
      ti.value.split(/[\s,]+/).map(t => t.replace(/^#/, "").trim()).filter(Boolean).forEach(t => { if (!C.tags.includes(t)) C.tags.push(t) });
      renderComposer(); $("#ti").focus();
    } else if (e.key === "Backspace" && !ti.value && C.tags.length) { C.tags.pop(); renderComposer(); $("#ti").focus() }
  };
  $$("[data-per]").forEach(el => el.oninput = el.onchange = () => { const [pl, k] = el.dataset.per.split("."); C.per[pl] = Object.assign(C.per[pl] || {}, {[k]: el.value}) });
  const cs = $("#cs"); if (cs) cs.onchange = e => C.sched = e.target.value;
}
function grabCover() {
  const v = $("#cv"); if (!v || !v.videoWidth) return toast("Espere o vídeo carregar");
  const cv = document.createElement("canvas"); cv.width = v.videoWidth; cv.height = v.videoHeight;
  cv.getContext("2d").drawImage(v, 0, 0);
  cv.toBlob(b => { C.cover = {blob: b, url: URL.createObjectURL(b)}; C.coverMs = Math.round(v.currentTime * 1000); renderComposer(); toast("Capa definida") }, "image/jpeg", 0.92);
}
function coverFile(f) { if (!f) return; C.cover = {blob: f, url: URL.createObjectURL(f)}; C.coverMs = null; renderComposer() }
function videoFile(f) { if (!f) return; C.file = f; C.video = null; C.title = f.name.replace(/\.[^.]+$/, ""); renderComposer() }
async function publish() {
  if (!C.video && !C.file) return toast("Escolha o vídeo");
  if (!C.sel.length) return toast("Escolha pelo menos uma conta");
  if (C.when === "sched" && !C.sched) return toast("Escolha a data e a hora");
  const capLen = (C.caption + (C.tags.length ? "\n\n" + C.tags.map(t => "#" + t).join(" ") : "")).length;
  if (capLen > 2200) return toast("Legenda + hashtags passam de 2200 caracteres");
  if (C.video && !C.video.monetizable) return toast("Este corte tem menos de 61 s: estenda no editor e renderize de novo");
  if (C.video && !["proprio", "autorizado"].includes(curOrigin().rights)) return toast("Defina a origem do conteúdo no projeto antes de publicar");
  if (!C.video && !["proprio", "autorizado"].includes(C.upOrigin.rights)) return toast("Diga de onde é o vídeo: seu ou autorizado");
  if (!(C.ck.rights && C.ck.music && C.ck.transform)) return toast("Confirme os 3 itens do padrão monetizável");
  const targets = [];
  for (const a of accounts().filter(a => C.sel.includes(a.id))) {
    const t = {account: a.id};
    if (a.platform === "tiktok") {
      const o = C.tt[a.id] || {mode: "inbox"};
      if (o.mode === "direct") {
        if (!o.privacy) return toast("TikTok: escolha quem pode ver");
        if (!o.consent) return toast("TikTok: marque a confirmação de uso de música");
      }
      t.options = {mode: o.mode, privacy: o.privacy, disable_comment: o.disable_comment, disable_duet: o.disable_duet, disable_stitch: o.disable_stitch};
    }
    targets.push(t);
  }
  const data = {targets, title: C.title.trim(), caption: C.caption, hashtags: C.tags, per_platform: C.per,
    scheduled: C.when === "sched" ? C.sched + ":00" : null, timezone: ST.timezone, cover_ms: C.coverMs, checklist: C.ck,
    origin: C.video ? undefined : C.upOrigin,
    source: C.video ? {project: C.video.project, clip: C.video.clip} : null};
  const fd = new FormData(); fd.append("data", JSON.stringify(data));
  if (C.file) fd.append("video", C.file);
  if (C.cover) fd.append("cover", C.cover.blob, "capa.jpg");
  const b = $("#pub"); b.disabled = true; b.innerHTML = `<span class="spin"></span>Enviando…`;
  try { await api("/api/hub/posts", {method: "POST", body: fd}); toast(C.when === "sched" ? "Agendado ✓" : "Enviando para as redes…"); location.hash = "hub" }
  catch (e) { toast(e.message); b.disabled = false; b.textContent = C.when === "sched" ? "📅 Agendar" : "🚀 Publicar agora" }
}
function quick(d, h) { const t = new Date(); t.setDate(t.getDate() + d); t.setHours(h, 0, 0, 0); if (t < Date.now() + 12 * 60000) t.setDate(t.getDate() + 1);
  C.sched = new Date(t - t.getTimezoneOffset() * 60000).toISOString().slice(0, 16); renderComposer() }

/* ---------------- posts e agenda ---------------- */
const TST = {aguardando: ["aguardando", "var(--mute)"], enviando: ["enviando…", "var(--acc)"], processando: ["processando…", "var(--acc)"],
  agendado: ["agendado", "var(--blue)"], publicado: ["publicado", "var(--good)"], rascunho: ["nos rascunhos", "var(--violet)"],
  falhou: ["falhou", "var(--bad)"], cancelado: ["cancelado", "var(--mute2)"]};
let ptab = "todos";
async function postsView() {
  if (view !== "hub") return;
  if (selecting() && $(".plist2")) { timerH = setTimeout(postsView, 3000); return }
  let posts = [];
  try { posts = await api("/api/hub/posts") } catch (e) { toast(e.message) }
  if (view !== "hub") return;
  const groups = {todos: posts, agendados: posts.filter(p => p.status === "agendado"), publicados: posts.filter(p => ["publicado", "parcial"].includes(p.status)),
    andamento: posts.filter(p => p.status === "publicando"), falhas: posts.filter(p => p.targets.some(t => t.status === "falhou"))};
  $("#nb-posts").textContent = groups.agendados.length || "";
  const list = groups[ptab] || posts;
  const tot = k => posts.reduce((a, p) => a + p.targets.reduce((b, t) => b + ((t.metrics || {})[k] || 0), 0), 0);
  const scroll = main().scrollTop;
  main().innerHTML = `<div class="wrap">
    <div class="hubh"><div><h1>Posts e agenda</h1><div class="meta"><span class="live">ao vivo</span><span class="sep">·</span>métricas atualizadas a cada 3 min</div></div>
      <div class="pacts"><a class="btn pri" href="#hub/novo">${I.spark}Publicar</a></div></div>
    ${!accounts().length ? `<div class="cardx" style="margin-bottom:16px">Nenhuma conta conectada ainda. <a href="#hub/contas" style="color:var(--acc);font-weight:700">Conectar redes →</a></div>` : ""}
    <div class="kpis" style="margin-bottom:20px">
      ${[["Visualizações", "views"], ["Curtidas", "likes"], ["Comentários", "comments"], ["Compartilhamentos", "shares"]].map(([n, k]) => `<div class="kpi"><div class="l">${n}</div><div class="v">${num(tot(k))}</div></div>`).join("")}
      <div class="kpi"><div class="l">Agendados</div><div class="v">${groups.agendados.length}</div></div></div>
    <div class="ptabs">${[["todos", "Todos"], ["agendados", "Agendados"], ["andamento", "Enviando"], ["publicados", "Publicados"], ["falhas", "Falhas"]].map(([k, n]) => `<button class="btn sm ${ptab === k ? "pri" : ""}" onclick="Hub.tab('${k}')">${n} <span style="opacity:.6">${groups[k].length}</span></button>`).join("")}</div>
    <div class="plist2">${list.map(postRow).join("") || `<div class="empty">Nada aqui ainda. <a href="#hub/novo" style="color:var(--acc)">Publicar um corte</a></div>`}</div></div>`;
  main().scrollTop = scroll;
  timerH = setTimeout(postsView, posts.some(p => p.status === "publicando") ? 4000 : 15000);
}
function postRow(p) {
  const [sn, sc] = STATUS[p.status] || [p.status, "var(--mute)"];
  const m = k => p.targets.reduce((a, t) => a + ((t.metrics || {})[k] || 0), 0);
  const hasM = p.targets.some(t => t.metrics && Object.keys(t.metrics).length);
  const errs = p.targets.filter(t => t.error).map(t => `${PL[t.platform]?.n}: ${t.error}`);
  const warns = p.targets.filter(t => t.warning).map(t => `${PL[t.platform]?.n}: ${t.warning}`);
  return `<div class="prow"><div class="th" style="${p.thumb ? `background-image:url('${p.thumb}')` : ""}"></div>
    <div style="min-width:0"><div class="tt">${esc(p.title || p.caption || "(sem título)")}</div>
      <div class="mt"><span class="stat" style="color:${sc}">${sn}</span>
        <span>${p.scheduled_utc && ["agendado", "parcial"].includes(p.status) ? "📅 " + when(p.scheduled_utc) : when(p.created)}</span>
        ${hasM ? `<span>👁 ${num(m("views"))}</span><span>♥ ${num(m("likes"))}</span><span>💬 ${num(m("comments"))}</span>${m("shares") ? `<span>↗ ${num(m("shares"))}</span>` : ""}` : ""}</div>
      ${errs.length ? `<div class="hint" style="color:var(--bad);margin-top:4px">${esc(errs.join(" · ").slice(0, 300))}</div>` : ""}
      ${warns.length ? `<div class="hint" style="color:var(--warn);margin-top:4px">${esc(warns.join(" · ").slice(0, 300))}</div>` : ""}
      <div class="pls">${p.targets.map(t => {
        const [rn, rc] = TST[t.status] || [t.status, "var(--mute)"];
        const met = t.metrics && t.metrics.views != null ? `<span class="m">👁 ${num(t.metrics.views)}${t.metrics.likes != null ? " · ♥ " + num(t.metrics.likes) : ""}</span>` : "";
        const tag = t.url ? "a" : "span";
        return `<${tag} class="plst" ${t.url ? `href="${esc(t.url)}" target="_blank"` : ""}>${plIcon(t.platform, 14)}<span class="hint" style="color:var(--text)">${esc(t.name || "")}</span><span style="color:${rc}">${rn}</span>${met}${t.url ? " ↗" : ""}</${tag}>`;
      }).join("")}</div></div>
    <div class="pacts">
      ${p.targets.some(t => t.status === "agendado") ? `${p.targets.every(t => !t.native || t.status !== "agendado") ? `<button class="btn sm" onclick="Hub.editPost('${p.id}')">Editar</button>` : ""}<button class="btn sm ghost" onclick="Hub.cancelPost('${p.id}')">Cancelar</button>` : ""}
      ${p.targets.some(t => t.status === "falhou") ? `<button class="btn sm" onclick="Hub.retry('${p.id}')">Tentar de novo</button>` : ""}
      ${["publicado", "parcial"].includes(p.status) ? `<button class="btn sm ghost" onclick="Hub.refresh('${p.id}')" title="atualizar métricas agora">${I.redo}</button>` : ""}
      ${!["publicando", "agendado"].includes(p.status) ? `<button class="btn sm ghost" onclick="Hub.removePost('${p.id}')" title="tirar da lista (não apaga nas redes)">${I.trash}</button>` : ""}
    </div></div>`;
}
async function editPost(id) {
  const p = (await api("/api/hub/posts")).find(x => x.id === id); if (!p) return;
  modal(`<h3>Editar agendamento</h3><div class="hint">Dá para mudar data, título, legenda e hashtags (Instagram e TikTok, que o Mac publica na hora).</div>
    <div style="display:flex;flex-direction:column;gap:12px;margin-top:14px">
      <label class="field">Data e hora (${esc(ST.timezone)})<input type="datetime-local" id="ep_d" value="${(p.scheduled || "").slice(0, 16)}" style="color-scheme:dark"></label>
      <label class="field">Título<input type="text" id="ep_t" value="${esc(p.title || "")}"></label>
      <label class="field">Legenda<textarea id="ep_c" rows="4">${esc(p.caption || "")}</textarea></label>
      <label class="field">Hashtags (separadas por espaço)<input type="text" id="ep_h" value="${esc((p.hashtags || []).map(t => "#" + t.replace(/^#/, "")).join(" "))}"></label></div>
    <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px"><button class="btn ghost" onclick="closeModal()">Fechar</button><button class="btn pri" onclick="Hub.saveEdit('${id}')">Salvar</button></div>`);
}
async function saveEdit(id) {
  const body = {title: $("#ep_t").value.trim(), caption: $("#ep_c").value, hashtags: $("#ep_h").value.split(/[\s,]+/).map(t => t.replace(/^#/, "")).filter(Boolean)};
  const d = $("#ep_d").value; if (d) body.scheduled = d.length === 16 ? d + ":00" : d;
  try { await patchJSON(`/api/hub/posts/${id}`, body); closeModal(); toast("Agendamento atualizado"); postsView() } catch (e) { toast(e.message) }
}
async function cancelPost(id) { if (!confirm("Cancelar este agendamento? (no YouTube/Facebook o vídeo agendado é apagado)")) return; try { await api(`/api/hub/posts/${id}`, {method: "DELETE"}); toast("Cancelado"); postsView() } catch (e) { toast(e.message) } }
async function removePost(id) { if (!confirm("Tirar da lista? (o post continua nas redes)")) return; await api(`/api/hub/posts/${id}`, {method: "DELETE"}); postsView() }
async function retry(id) { try { await postJSON(`/api/hub/posts/${id}/retry`); toast("Reenviando…"); postsView() } catch (e) { toast(e.message) } }
async function refresh(id) { try { await postJSON(`/api/hub/posts/${id}/refresh`); toast("Atualizado"); postsView() } catch (e) { toast(e.message) } }

/* ---------------- métricas ---------------- */
async function metricsView() {
  if (view !== "hub/metricas") return;
  if (selecting() && $("#mx")) { timerH = setTimeout(metricsView, 5000); return }
  const accs = accounts(), scroll = main().scrollTop;
  main().innerHTML = `<div class="wrap"><div class="hubh"><div><h1>Métricas</h1><div class="meta"><span class="live">ao vivo</span><span class="sep">·</span>números das contas, atualizados a cada 5 min</div></div></div>
    <div class="prof" id="mx">${accs.map(a => `<div class="cardx" id="m_${a.id}"><div style="display:flex;align-items:center;gap:10px;font-weight:800;margin-bottom:12px">${plIcon(a.platform, 20)}${esc(a.name || PL[a.platform].n)}<span class="hint" style="font-weight:500">${PL[a.platform].n}</span></div><div class="hint"><span class="spin"></span></div></div>`).join("")
      || `<div class="cardx hint">Nenhuma conta conectada. <a href="#hub/contas" style="color:var(--acc)">Conectar</a></div>`}</div>
    <h3 style="margin:28px 0 12px">Seus cortes mais vistos</h3><div class="plist2" id="top"></div></div>`;
  main().scrollTop = scroll;
  const names = {followers: "Seguidores", views: "Visualizações", likes: "Curtidas", videos: "Vídeos"};
  accs.forEach(async a => {
    let m; try { m = await api(`/api/hub/accounts/${a.id}/metrics`) } catch (e) { m = {error: e.message} }
    const el = $("#m_" + a.id); if (!el) return;
    const shown = Object.entries(names).filter(([k]) => m[k] != null);
    el.lastElementChild.outerHTML = m.error ? `<div class="hint" style="color:var(--bad)">${esc(m.error)}</div>`
      : `<div class="kpis">${shown.map(([k, n]) => `<div class="kpi"><div class="l">${n}</div><div class="v">${num(m[k])}</div></div>`).join("")}</div>`;
  });
  const posts = await api("/api/hub/posts");
  const top = posts.map(p => ({p, v: p.targets.reduce((a, t) => a + ((t.metrics || {}).views || 0), 0)})).filter(x => x.v).sort((a, b) => b.v - a.v).slice(0, 10);
  if ($("#top")) $("#top").innerHTML = top.map(x => postRow(x.p)).join("") || `<div class="hint">As métricas dos posts aparecem aqui alguns minutos depois de publicar.</div>`;
  timerH = setTimeout(metricsView, 300000);
}

/* ---------------- canais ---------------- */
async function channelsView() {
  if (view !== "canais") return;
  if (selecting() && $(".plist2")) { timerH = setTimeout(channelsView, 5000); return }
  const chs = await api("/api/channels");
  if (view !== "canais") return;
  $("#nb-ch").textContent = chs.filter(c => c.enabled).length || "";
  const scroll = main().scrollTop;
  main().innerHTML = `<div class="wrap"><div class="hubh"><div><h1>Canais</h1><div class="meta">Cada vídeo ou live nova desses canais vira um projeto de cortes sozinho (verifica a cada 20 min).</div></div></div>
    <div class="cardx" style="margin-bottom:20px">
      <div class="inbox"><input type="text" id="chu" placeholder="link do canal: youtube.com/@canal, twitch.tv/canal/videos, kick.com/canal…" spellcheck="false"><button class="btn pri" id="chb" onclick="Hub.addCh()">Acompanhar</button></div>
      <div class="fgrid" style="margin-top:14px">
        <label class="field">Cortes por vídeo<input type="number" id="ch_n" value="8" min="1" max="30"></label>
        <label class="field">Duração mín. (s)<input type="number" id="ch_min" value="25"></label>
        <label class="field">Duração máx. (s)<input type="number" id="ch_max" value="60"></label>
        <label class="field">Lives longas: só as primeiras (h)<input type="number" id="ch_h" value="3" min="0" step="0.5"></label>
        <label class="field full">O que procurar <span class="hint">opcional</span><input type="text" id="ch_i" placeholder="ex: reações engraçadas e jogadas épicas"></label></div>
      <p class="hint" style="margin:10px 0 0">Os vídeos que já existem no canal são ignorados; só os novos entram. Use "Cortar o último agora" para começar já.</p></div>
    <div class="plist2">${chs.map(c => `<div class="chr"><div style="min-width:0">
        <div style="font-weight:700;display:flex;gap:10px;align-items:center"><label class="switch"><input type="checkbox" ${c.enabled ? "checked" : ""} onchange="Hub.chToggle('${c.id}',this.checked)"><i></i></label>${esc(c.name)}</div>
        <div class="hint" style="margin-top:4px">${esc(c.url)} · ${c.opts.count || 10} cortes de ${c.opts.min_s || 25}–${c.opts.max_s || 75}s${c.opts.max_hours ? ` · lives: primeiras ${c.opts.max_hours}h` : ""} · verificado ${ago(c.last_check)} · ${(c.projects || []).length} projetos criados</div>
        ${c.last_error ? `<div class="hint" style="color:var(--bad)">${esc(c.last_error)}</div>` : ""}</div>
      <div class="pacts"><button class="btn sm" onclick="Hub.chLatest('${c.id}')">Cortar o último agora</button><button class="btn sm ghost" onclick="Hub.chCheck('${c.id}')">Verificar agora</button><button class="btn sm ghost" onclick="Hub.chDel('${c.id}')">${I.trash}</button></div></div>`).join("")
      || `<div class="empty">Nenhum canal ainda.</div>`}</div></div>`;
  main().scrollTop = scroll;
  timerH = setTimeout(channelsView, 30000);
}
async function addCh() {
  const url = $("#chu").value.trim(); if (!url) return toast("Cole o link do canal");
  const b = $("#chb"); b.disabled = true; b.innerHTML = `<span class="spin"></span>Lendo o canal…`;
  try {
    await postJSON("/api/channels", {url, count: +$("#ch_n").value, min_s: +$("#ch_min").value, max_s: +$("#ch_max").value,
      max_hours: +$("#ch_h").value || null, instructions: $("#ch_i").value.trim(), style: opts.style, hook_on: opts.hook_on, cut_pauses: opts.cut_pauses, sfx: opts.sfx, auto_render: true});
    toast("Canal adicionado ✓"); channelsView();
  } catch (e) { toast(e.message); b.disabled = false; b.textContent = "Acompanhar" }
}
async function chToggle(id, on) { await patchJSON(`/api/channels/${id}`, {enabled: on}); toast(on ? "Ativado" : "Pausado") }
async function chCheck(id) { await patchJSON(`/api/channels/${id}`, {check_now: true}); toast("Verifica em até 1 minuto") }
async function chDel(id) { if (!confirm("Parar de acompanhar este canal? (os projetos criados continuam)")) return; await api(`/api/channels/${id}`, {method: "DELETE"}); channelsView() }
async function chLatest(id) { try { const p = await postJSON(`/api/channels/${id}/latest`); toast("Projeto criado"); go(p.id) } catch (e) { toast(e.message) } }

window.Hub = {route, leave, saveApp, rmApp, rmAcc, saveTz, accounts: () => accountsView(),
  ck: (k, v) => { C.ck[k] = v; renderComposer() }, upRights: r => { C.upOrigin.rights = r; renderComposer() }, upO: (k, v) => { C.upOrigin[k] = v },
  copy: t => { navigator.clipboard.writeText(t); toast("Copiado") },
  pick: i => pickVideo(C.vids[i]), videoFile, coverFile, grabCover, changeVideo: () => { C.video = null; C.file = null; renderComposer() },
  toggleAcc: id => { C.sel = C.sel.includes(id) ? C.sel.filter(x => x !== id) : [...C.sel, id]; renderComposer() },
  tt: (id, k, v) => { C.tt[id] = Object.assign(C.tt[id] || {}, {[k]: v}); renderComposer() },
  rmTag: i => { C.tags.splice(i, 1); renderComposer() }, setWhen: w => { C.when = w; renderComposer() }, quick, publish,
  tab: t => { ptab = t; clearTimeout(timerH); postsView() }, editPost, saveEdit, cancelPost, removePost, retry, refresh,
  addCh, chToggle, chCheck, chDel, chLatest};
})();
