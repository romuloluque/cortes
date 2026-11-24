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

let S = null, PROFILES = null, timerH = null, view = null;
const main = () => $("#main");

async function ensure() {
  S = await api("/api/hub/settings");
  if (!S.connected) return false;
  if (!PROFILES) { try { PROFILES = await api("/api/hub/profiles") } catch (e) { PROFILES = []; toast(e.message) } }
  return true;
}
const profile = u => (PROFILES || []).find(p => p.username === u);
const connected = p => Object.entries(p?.social_accounts || {}).filter(([k, v]) => v && typeof v === "object").map(([k, v]) => [k, v]);

function leave() { clearTimeout(timerH); view = null }

async function route(h) {
  clearTimeout(timerH);
  const [path, q] = h.split("?");
  view = path;
  document.title = "Hub · Cortes";
  if (path === "canais") return channelsView();
  main().innerHTML = `<div class="wrap"><div class="empty"><span class="spin"></span></div></div>`;
  let ok; try { ok = await ensure() } catch (e) { main().innerHTML = `<div class="wrap"><div class="errbox">${esc(e.message)}</div></div>`; return }
  if (!ok) return onboarding();
  if (path === "hub/contas") return accountsView();
  if (path === "hub/novo") return composer(new URLSearchParams(q || "").get("v"));
  if (path === "hub/metricas") return metricsView();
  return postsView();
}

/* ---------------- conectar (uma vez) ---------------- */
function onboarding() {
  main().innerHTML = `<div class="wrap"><div class="hero" style="max-width:620px;text-align:left">
    <h1 style="text-align:center">Todas as suas redes,<br><em>um login só.</em></h1>
    <p style="text-align:center">Publique, agende e acompanhe TikTok, Instagram, YouTube e outras redes daqui. A ponte oficial com as redes é o Upload-Post.</p>
    <div class="cardx"><div class="steps3">
      <div>Crie sua conta grátis em <a href="https://app.upload-post.com" target="_blank" style="color:var(--acc);font-weight:700">upload-post.com</a> (o plano grátis permite 10 envios por mês).</div>
      <div>No painel deles, abra <b>API Keys</b> e copie sua chave.</div>
      <div>Cole aqui. Ela fica salva só no seu Mac.</div></div>
      <div class="inbox"><input type="text" id="hk" placeholder="cole a chave da API aqui" autocomplete="off" spellcheck="false"><button class="btn pri" id="hkb" onclick="Hub.saveKey()">Conectar</button></div>
      <p class="hint" style="margin:12px 0 0">Depois disso você conecta o TikTok, Instagram, YouTube… uma única vez, pela aba Contas.</p></div>
  </div></div>`;
  $("#hk").onkeydown = e => e.key === "Enter" && saveKey();
}
async function saveKey() {
  const k = $("#hk").value.trim(); if (!k) return;
  const b = $("#hkb"); b.disabled = true; b.innerHTML = `<span class="spin"></span>Verificando…`;
  try { await postJSON("/api/hub/settings", {api_key: k}); PROFILES = null; toast("Conectado ✓"); location.hash = "hub/contas" }
  catch (e) { toast(e.message); b.disabled = false; b.textContent = "Conectar" }
}

/* ---------------- contas ---------------- */
async function accountsView(force) {
  if (force) PROFILES = await api("/api/hub/profiles?force=true");
  const tzs = ["America/Sao_Paulo", "America/Manaus", "America/Fortaleza", "America/Recife", "America/Cuiaba", "America/Rio_Branco", "America/Noronha", "Europe/Lisbon", "America/New_York"];
  main().innerHTML = `<div class="wrap">
    <div class="hubh"><div><h1>Contas</h1><div class="meta">Cada perfil junta um conjunto de redes (por exemplo: um perfil por canal ou cliente).</div></div>
      <div class="pacts"><button class="btn" onclick="Hub.accounts(true)">${I.redo}Atualizar</button><button class="btn" onclick="Hub.newProfile()">+ Novo perfil</button></div></div>
    <div class="prof">${(PROFILES || []).map(p => {
      const accs = connected(p);
      return `<div class="cardx"><div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
          <div><div style="font-weight:800;font-size:17px">${esc(p.display_name || p.username)}</div><div class="hint">perfil: ${esc(p.username)}${S.default_profile === p.username ? " · padrão" : ""}</div></div>
          <div class="pacts">${S.default_profile !== p.username ? `<button class="btn sm ghost" onclick="Hub.setDefault('${esc(p.username)}')">Tornar padrão</button>` : ""}
            <button class="btn sm pri" onclick="Hub.connect('${esc(p.username)}')">Conectar redes</button></div></div>
        <div class="accs" style="margin-top:14px">${accs.length ? accs.map(([k, a]) => `<div class="acc">${a.social_images ? `<img src="${esc(a.social_images)}" referrerpolicy="no-referrer" onerror="this.style.display='none'">` : ""}${plIcon(k, 18)}<div><div class="h">${esc(a.handle || a.display_name || PL[k]?.n || k)}</div>${a.reauth_required ? `<div class="w">⚠ reconectar</div>` : `<div class="hint">${PL[k]?.n || k}</div>`}</div></div>`).join("")
          : `<div class="hint">Nenhuma rede conectada ainda. Clique em <b>Conectar redes</b>.</div>`}</div></div>`;
    }).join("") || `<div class="cardx"><div class="hint">Nenhum perfil ainda.</div><button class="btn pri" style="margin-top:10px" onclick="Hub.newProfile()">Criar o primeiro perfil</button></div>`}</div>
    <div class="cardx" style="margin-top:22px"><h4 style="margin:0 0 12px;font-size:12px;text-transform:uppercase;letter-spacing:.6px;color:var(--mute2)">Configurações</h4>
      <div class="fgrid" style="grid-template-columns:1fr 1fr auto;align-items:end">
        <label class="field">Fuso horário dos agendamentos<select id="tz" onchange="Hub.saveTz(this.value)">${tzs.map(t => `<option ${t === S.timezone ? "selected" : ""}>${t}</option>`).join("")}</select></label>
        <div class="field">Chave da API<div style="padding:9px 0;color:var(--text)">${esc(S.key_hint)} <span class="hint">· salva só neste Mac</span></div></div>
        <button class="btn ghost" onclick="Hub.disconnect()">Desconectar</button></div></div></div>`;
}
async function connectProfile(u) {
  const w = window.open("about:blank", "_blank");
  try { const r = await postJSON(`/api/hub/profiles/${encodeURIComponent(u)}/connect`); if (w) w.location = r.url; else location.href = r.url;
    toast("Conecte as redes na janela que abriu e depois clique em Atualizar") }
  catch (e) { w && w.close(); toast(e.message) }
}
function newProfile() {
  modal(`<h3>Novo perfil</h3><div class="hint">Um perfil agrupa redes (ex.: "canal-gta", "cliente-x"). O nome não pode ser trocado depois.</div>
    <div class="fgrid" style="grid-template-columns:1fr 1fr;margin-top:14px">
      <label class="field">Identificador<input type="text" id="np_u" placeholder="ex: meu-canal"></label>
      <label class="field">Nome para exibir<input type="text" id="np_d" placeholder="ex: Meu Canal"></label></div>
    <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px"><button class="btn ghost" onclick="closeModal()">Cancelar</button><button class="btn pri" onclick="Hub.createProfile()">Criar</button></div>`);
}
async function createProfile() {
  try { await postJSON("/api/hub/profiles", {username: $("#np_u").value.trim(), display_name: $("#np_d").value.trim()}); closeModal(); toast("Perfil criado"); accountsView(true) }
  catch (e) { toast(e.message) }
}
async function setDefault(u) { S = await postJSON("/api/hub/settings", {default_profile: u}); accountsView() }
async function saveTz(t) { S = await postJSON("/api/hub/settings", {timezone: t}); toast("Fuso salvo") }
async function disconnect() { if (!confirm("Desconectar a conta do Upload-Post deste app? (os posts já feitos continuam nas redes)")) return; await postJSON("/api/hub/settings", {api_key: ""}); PROFILES = null; route("hub") }

/* ---------------- publicar ---------------- */
let C = null;   // estado do compositor
async function composer(pre) {
  const vids = await api("/api/hub/videos");
  const prof = profile(S.default_profile) ? S.default_profile : (PROFILES[0]?.username || "");
  C = {video: null, file: null, cover: null, coverMs: null, profile: prof, platforms: [], title: "", caption: "", tags: [], per: {}, when: "now", sched: "", vids};
  if (pre) { const [p, c] = pre.split(":"); const v = vids.find(x => x.project === p && x.clip === c); if (v) pickVideo(v, true) }
  renderComposer();
}
function splitCaption(text) {     // separa hashtags do texto gerado pela IA
  const tags = (text.match(/#[\p{L}\p{N}_]+/gu) || []).map(t => t.slice(1));
  return {text: text.replace(/#[\p{L}\p{N}_]+/gu, "").replace(/\s+$/g, "").trim(), tags};
}
function pickVideo(v, silent) {
  C.video = v; C.file = null;
  const sp = splitCaption(v.caption || "");
  C.title = v.title; C.caption = sp.text; C.tags = [...new Set(sp.tags)];
  C.cover = null; C.coverMs = null;
  if (!silent) renderComposer();
}
function renderComposer() {
  const p = profile(C.profile), accs = Object.fromEntries(connected(p));
  if (!C.platforms.length) C.platforms = ["tiktok", "instagram", "youtube"].filter(k => accs[k] && !accs[k].reauth_required);
  C.platforms = C.platforms.filter(k => accs[k]);
  const src = C.file ? URL.createObjectURL(C.file) : C.video?.url;
  const capLen = (C.caption + (C.tags.length ? "\n\n" + C.tags.map(t => "#" + t).join(" ") : "")).length;
  const minDt = new Date(Date.now() + 5 * 60000 - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  main().innerHTML = `<div class="wrap">
    <div class="hubh"><div><h1>Publicar</h1><div class="meta">Escolha o vídeo, ajuste o texto e a capa, e publique agora ou agende.</div></div></div>
    <div class="cmp">
      <div>
        ${src ? `<div class="vprev"><video id="cv" src="${src}" ${C.video ? `poster="${C.video.thumb}"` : ""} controls playsinline preload="auto"></video></div>
          <div class="covrow">${C.cover ? `<div class="covthumb" style="background-image:url(${C.cover.url})"></div>` : ""}
            <div style="display:flex;flex-direction:column;gap:6px;flex:1"><button class="btn sm" onclick="Hub.grabCover()">📸 Usar este quadro como capa</button>
            <label class="btn sm ghost" style="justify-content:center">Enviar imagem de capa<input type="file" accept="image/*" hidden onchange="Hub.coverFile(this.files[0])"></label></div></div>
          ${C.cover ? `<div class="hint" style="margin-top:6px">Capa definida${C.coverMs != null ? ` no segundo ${(C.coverMs / 1000).toFixed(1)}` : ""}. Vai para Instagram, YouTube e TikTok (quando a conta permite).</div>` : ""}
          <button class="btn sm ghost" style="margin-top:10px;width:100%;justify-content:center" onclick="Hub.changeVideo()">Trocar vídeo</button>`
        : `<div class="cardx"><div style="font-weight:700;margin-bottom:10px">Escolha um corte</div>
            ${C.vids.length ? `<div class="vpick">${C.vids.map((v, i) => `<div class="vp" style="background-image:url('${v.thumb}')" onclick="Hub.pick(${i})" title="${esc(v.project_title)}"><span>${esc(v.title)}</span></div>`).join("")}</div>` : `<div class="hint">Nenhum corte renderizado ainda.</div>`}
            <div class="or">ou</div>
            <label class="filebtn">${I.upload}<span>Enviar um vídeo do computador</span><input type="file" accept="video/*" hidden onchange="Hub.videoFile(this.files[0])"></label></div>`}
      </div>
      <div style="display:flex;flex-direction:column;gap:16px">
        <label class="field">Perfil<select id="cp" onchange="Hub.setProf(this.value)">${PROFILES.map(x => `<option value="${esc(x.username)}" ${x.username === C.profile ? "selected" : ""}>${esc(x.display_name || x.username)}</option>`).join("")}</select></label>
        <div class="field">Redes<div class="plsel">${VIDEO_PL.map(k => {
          const a = accs[k];
          return `<div class="plb ${C.platforms.includes(k) ? "on" : ""} ${a ? "" : "dis"}" onclick="${a ? `Hub.togglePl('${k}')` : `location.hash='hub/contas'`}" title="${a ? "" : "conectar na aba Contas"}">${plIcon(k, 17)}${PL[k].n}${a ? (a.reauth_required ? `<small style="color:var(--warn)">⚠ reconectar</small>` : `<small>${esc(a.handle ? "@" + a.handle.replace(/^@/, "") : "")}</small>`) : "<small>conectar</small>"}</div>`;
        }).join("")}</div></div>
        <label class="field">Título <span class="hint">(YouTube e capa)</span><input type="text" id="ct" value="${esc(C.title)}" maxlength="100"></label>
        <label class="field">Legenda do post<textarea id="cc" rows="4" placeholder="Escreva a legenda…">${esc(C.caption)}</textarea>
          <div class="cnt ${capLen > 2200 ? "over" : ""}" id="ccn">${capLen} / 2200</div></label>
        <div class="field">Hashtags<div class="tags" id="tg">${C.tags.map((t, i) => `<span class="tag2">#${esc(t)}<button onclick="Hub.rmTag(${i})">×</button></span>`).join("")}<input id="ti" placeholder="${C.tags.length ? "" : "digite e aperte Enter (ex: gta6)"}"></div></div>
        <details class="per" ${Object.keys(C.per).length ? "open" : ""}><summary>Ajustar por rede (opcional)</summary>
          <div style="display:flex;flex-direction:column;gap:12px;margin-top:12px">
            ${C.platforms.includes("tiktok") ? `<label class="field">${plIcon("tiktok")} Legenda só no TikTok<textarea rows="2" data-per="tiktok.caption" placeholder="vazio = igual à legenda">${esc(C.per.tiktok?.caption || "")}</textarea></label>` : ""}
            ${C.platforms.includes("instagram") ? `<label class="field">${plIcon("instagram")} Legenda só no Instagram<textarea rows="2" data-per="instagram.caption" placeholder="vazio = igual à legenda">${esc(C.per.instagram?.caption || "")}</textarea></label>` : ""}
            ${C.platforms.includes("youtube") ? `<label class="field">${plIcon("youtube")} Título no YouTube<input type="text" data-per="youtube.title" maxlength="100" placeholder="vazio = título acima" value="${esc(C.per.youtube?.title || "")}"></label>
              <label class="field">Visibilidade no YouTube<select data-per="youtube.privacy">${[["public", "Público"], ["unlisted", "Não listado"], ["private", "Privado"]].map(([v, n]) => `<option value="${v}" ${(C.per.youtube?.privacy || "public") === v ? "selected" : ""}>${n}</option>`).join("")}</select></label>` : ""}
            ${!C.platforms.some(k => ["tiktok", "instagram", "youtube"].includes(k)) ? `<div class="hint">Escolha TikTok, Instagram ou YouTube para ajustes por rede.</div>` : ""}
          </div></details>
        <div class="field">Quando<div class="when">
          <div class="seg"><button class="${C.when === "now" ? "on" : ""}" onclick="Hub.setWhen('now')">Agora</button><button class="${C.when === "sched" ? "on" : ""}" onclick="Hub.setWhen('sched')">Agendar</button></div>
          ${C.when === "sched" ? `<input type="datetime-local" id="cs" min="${minDt}" value="${C.sched || ""}" style="color-scheme:dark">
            ${[["hoje 18h", 0, 18], ["hoje 21h", 0, 21], ["amanhã 12h", 1, 12], ["amanhã 19h", 1, 19]].map(([n, d, h]) => `<span class="chip" onclick="Hub.quick(${d},${h})">${n}</span>`).join("")}` : ""}
        </div>${C.when === "sched" ? `<div class="hint">Fuso: ${esc(S.timezone)}</div>` : ""}</div>
        <div style="display:flex;gap:10px;align-items:center;margin-top:4px"><button class="btn pri" id="pub" style="padding:12px 22px;font-size:15px" onclick="Hub.publish()">${C.when === "sched" ? "📅 Agendar" : "🚀 Publicar agora"}</button>
          <span class="hint">${C.platforms.length ? `em ${C.platforms.map(k => PL[k].n).join(", ")}` : "escolha pelo menos uma rede"}</span></div>
      </div></div></div>`;
  bindComposer();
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
  if (!C.platforms.length) return toast("Escolha pelo menos uma rede");
  if (C.when === "sched" && !C.sched) return toast("Escolha a data e a hora");
  const capLen = (C.caption + (C.tags.length ? "\n\n" + C.tags.map(t => "#" + t).join(" ") : "")).length;
  if (capLen > 2200) return toast("Legenda + hashtags passam de 2200 caracteres");
  const data = {profile: C.profile, platforms: C.platforms, title: C.title.trim(), caption: C.caption, hashtags: C.tags,
    per_platform: C.per, scheduled: C.when === "sched" ? C.sched + ":00" : null, timezone: S.timezone, cover_ms: C.coverMs,
    source: C.video ? {project: C.video.project, clip: C.video.clip} : null};
  const fd = new FormData(); fd.append("data", JSON.stringify(data));
  if (C.file) fd.append("video", C.file);
  if (C.cover) fd.append("cover", C.cover.blob, "capa.jpg");
  const b = $("#pub"); b.disabled = true; b.innerHTML = `<span class="spin"></span>${C.file ? "Enviando o vídeo…" : "Enviando…"}`;
  try { await api("/api/hub/posts", {method: "POST", body: fd}); toast(C.when === "sched" ? "Agendado ✓" : "Enviando para as redes…"); location.hash = "hub" }
  catch (e) { toast(e.message); b.disabled = false; b.textContent = C.when === "sched" ? "📅 Agendar" : "🚀 Publicar agora" }
}
function quick(d, h) { const t = new Date(); t.setDate(t.getDate() + d); t.setHours(h, 0, 0, 0); if (t < Date.now() + 5 * 60000) t.setDate(t.getDate() + 1);
  C.sched = new Date(t - t.getTimezoneOffset() * 60000).toISOString().slice(0, 16); renderComposer() }

/* ---------------- posts e agenda ---------------- */
let ptab = "todos";
async function postsView() {
  if (view !== "hub") return;
  if (selecting() && $(".plist2")) { timerH = setTimeout(postsView, 3000); return }
  let posts = [];
  try { posts = await api("/api/hub/posts") } catch (e) { toast(e.message) }
  if (view !== "hub") return;
  const groups = {todos: posts, agendados: posts.filter(p => p.status === "agendado"), publicados: posts.filter(p => ["publicado", "parcial"].includes(p.status)),
    andamento: posts.filter(p => ["na fila", "enviando", "publicando"].includes(p.status)), falhas: posts.filter(p => p.status === "falhou")};
  $("#nb-posts").textContent = groups.agendados.length || "";
  const list = groups[ptab] || posts;
  const tot = k => posts.reduce((a, p) => a + Object.values(p.results || {}).reduce((b, r) => b + ((r.metrics || {})[k] || 0), 0), 0);
  const scroll = main().scrollTop;
  main().innerHTML = `<div class="wrap">
    <div class="hubh"><div><h1>Posts e agenda</h1><div class="meta"><span class="live">ao vivo</span><span class="sep">·</span>atualiza sozinho</div></div>
      <div class="pacts"><a class="btn pri" href="#hub/novo">${I.spark}Publicar</a></div></div>
    <div class="kpis" style="margin-bottom:20px">
      ${[["Visualizações", "views"], ["Curtidas", "likes"], ["Comentários", "comments"], ["Compartilhamentos", "shares"]].map(([n, k]) => `<div class="kpi"><div class="l">${n}</div><div class="v">${num(tot(k))}</div></div>`).join("")}
      <div class="kpi"><div class="l">Agendados</div><div class="v">${groups.agendados.length}</div></div></div>
    <div class="ptabs">${[["todos", "Todos"], ["agendados", "Agendados"], ["andamento", "Enviando"], ["publicados", "Publicados"], ["falhas", "Falhas"]].map(([k, n]) => `<button class="btn sm ${ptab === k ? "pri" : ""}" onclick="Hub.tab('${k}')">${n} <span style="opacity:.6">${groups[k].length}</span></button>`).join("")}</div>
    <div class="plist2">${list.map(postRow).join("") || `<div class="empty">Nada aqui ainda. <a href="#hub/novo" style="color:var(--acc)">Publicar um corte</a></div>`}</div></div>`;
  main().scrollTop = scroll;
  timerH = setTimeout(postsView, posts.some(p => ["na fila", "enviando", "publicando"].includes(p.status)) ? 5000 : 15000);
}
function postRow(p) {
  const [sn, sc] = STATUS[p.status] || [p.status, "var(--mute)"];
  const m = k => Object.values(p.results || {}).reduce((a, r) => a + ((r.metrics || {})[k] || 0), 0);
  const hasM = Object.values(p.results || {}).some(r => r.metrics);
  return `<div class="prow"><div class="th" style="${p.thumb ? `background-image:url('${p.thumb}')` : ""}"></div>
    <div style="min-width:0"><div class="tt">${esc(p.title || p.caption || "(sem título)")}</div>
      <div class="mt"><span class="stat" style="color:${sc}">${sn}</span>
        <span>${p.status === "agendado" && p.scheduled_utc ? "📅 " + when(p.scheduled_utc) : when(p.created)}</span>
        <span>perfil ${esc(p.profile)}</span>
        ${hasM ? `<span>👁 ${num(m("views"))}</span><span>♥ ${num(m("likes"))}</span><span>💬 ${num(m("comments"))}</span><span>↗ ${num(m("shares"))}</span>` : ""}
        ${p.error ? `<span style="color:var(--bad)">${esc(p.error.slice(0, 160))}</span>` : ""}
        ${(p.warnings || []).length ? `<span style="color:var(--warn)" title="${esc(p.warnings.join(" · "))}">⚠ avisos</span>` : ""}</div>
      <div class="pls">${(p.platforms || []).map(pl => {
        const r = (p.results || {})[pl] || {}; const [rn, rc] = STATUS[r.status] || [p.status === "agendado" ? "agendado" : "aguardando", "var(--mute)"];
        const met = r.metrics ? `<span class="m">👁 ${num(r.metrics.views)} · ♥ ${num(r.metrics.likes)}</span>` : "";
        const tag = r.url ? "a" : "span";
        return `<${tag} class="plst" ${r.url ? `href="${esc(r.url)}" target="_blank"` : ""} title="${esc(r.error || (r.inbox ? "foi para os rascunhos do TikTok (limite diário)" : ""))}">${plIcon(pl, 14)}<span style="color:${rc}">${r.inbox ? "rascunho" : rn}</span>${met}${r.url ? " ↗" : ""}</${tag}>`;
      }).join("")}</div></div>
    <div class="pacts">
      ${p.status === "agendado" ? `<button class="btn sm" onclick="Hub.editPost('${p.id}')">Editar</button><button class="btn sm ghost" onclick="Hub.cancelPost('${p.id}')">Cancelar</button>` : ""}
      ${p.status === "falhou" ? `<button class="btn sm" onclick="Hub.retry('${p.id}')">Tentar de novo</button>` : ""}
      ${["publicado", "parcial", "publicando"].includes(p.status) ? `<button class="btn sm ghost" onclick="Hub.refresh('${p.id}')" title="atualizar métricas agora">${I.redo}</button>` : ""}
      ${["falhou", "cancelado", "publicado", "parcial"].includes(p.status) ? `<button class="btn sm ghost" onclick="Hub.removePost('${p.id}')" title="tirar da lista (não apaga nas redes)">${I.trash}</button>` : ""}
    </div></div>`;
}
async function editPost(id) {
  const p = (await api("/api/hub/posts")).find(x => x.id === id); if (!p) return;
  const dt = p.scheduled ? p.scheduled.slice(0, 16) : "";
  modal(`<h3>Editar agendamento</h3><div class="hint">Dá para mudar data, título, legenda e hashtags. Para trocar o vídeo ou as redes, cancele e agende de novo.</div>
    <div style="display:flex;flex-direction:column;gap:12px;margin-top:14px">
      <label class="field">Data e hora (${esc(S.timezone)})<input type="datetime-local" id="ep_d" value="${dt}" style="color-scheme:dark"></label>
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
async function cancelPost(id) { if (!confirm("Cancelar este agendamento? O crédito volta para a sua conta.")) return; try { await api(`/api/hub/posts/${id}`, {method: "DELETE"}); toast("Cancelado"); postsView() } catch (e) { toast(e.message) } }
async function removePost(id) { if (!confirm("Tirar da lista? (o post continua nas redes)")) return; await api(`/api/hub/posts/${id}`, {method: "DELETE"}); postsView() }
async function retry(id) { try { await postJSON(`/api/hub/posts/${id}/retry`); toast("Reenviando…"); postsView() } catch (e) { toast(e.message) } }
async function refresh(id) { try { await postJSON(`/api/hub/posts/${id}/refresh`); toast("Atualizado"); postsView() } catch (e) { toast(e.message) } }

/* ---------------- métricas ---------------- */
let mprof = null;
async function metricsView() {
  if (view !== "hub/metricas") return;
  if (selecting() && $("#mx")) { timerH = setTimeout(metricsView, 5000); return }
  mprof = mprof && profile(mprof) ? mprof : (S.default_profile || PROFILES[0]?.username);
  const p = profile(mprof), plats = connected(p).map(([k]) => k);
  const scroll = main().scrollTop;
  main().innerHTML = `<div class="wrap"><div class="hubh"><div><h1>Métricas</h1><div class="meta"><span class="live">ao vivo</span><span class="sep">·</span>dados das redes, atualizados a cada 5 min</div></div>
    <label class="field" style="min-width:220px">Perfil<select onchange="Hub.mp(this.value)">${PROFILES.map(x => `<option value="${esc(x.username)}" ${x.username === mprof ? "selected" : ""}>${esc(x.display_name || x.username)}</option>`).join("")}</select></label></div>
    <div id="mx"><div class="empty"><span class="spin"></span></div></div></div>`;
  main().scrollTop = scroll;
  let data = {}, posts = [];
  try { [data, posts] = await Promise.all([plats.length ? api(`/api/hub/analytics/${encodeURIComponent(mprof)}?platforms=${plats.join(",")}`) : {}, api("/api/hub/posts")]) }
  catch (e) { $("#mx").innerHTML = `<div class="errbox">${esc(e.message)}</div>` }
  if (view !== "hub/metricas") return;
  const fields = [["followers", "Seguidores"], ["views", "Visualizações"], ["reach", "Alcance"], ["impressions", "Impressões"], ["likes", "Curtidas"], ["comments", "Comentários"], ["shares", "Compart."], ["profileViews", "Visitas ao perfil"]];
  const cards = plats.map(k => {
    const d = data[k] || {}; const shown = fields.filter(([f]) => d[f] != null);
    return `<div class="cardx"><div style="display:flex;align-items:center;gap:10px;font-weight:800;margin-bottom:12px">${plIcon(k, 20)}${PL[k]?.n || k}</div>
      ${shown.length ? `<div class="kpis">${shown.map(([f, n]) => `<div class="kpi"><div class="l">${n}</div><div class="v">${num(d[f])}</div></div>`).join("")}</div>`
        : `<div class="hint">${d.error || d.message ? esc(d.error || d.message) : "Essa rede não devolveu métricas de conta."}</div>`}</div>`;
  }).join("");
  const mine = posts.filter(x => x.profile === mprof && Object.values(x.results || {}).some(r => r.metrics))
    .map(x => ({x, v: Object.values(x.results).reduce((a, r) => a + ((r.metrics || {}).views || 0), 0)})).sort((a, b) => b.v - a.v).slice(0, 10);
  $("#mx").innerHTML = `${plats.length ? `<div class="prof">${cards}</div>` : `<div class="cardx hint">Esse perfil não tem redes conectadas. <a href="#hub/contas" style="color:var(--acc)">Conectar</a></div>`}
    <h3 style="margin:28px 0 12px">Seus cortes mais vistos</h3>
    <div class="plist2">${mine.map(({x}) => postRow(x)).join("") || `<div class="hint">As métricas dos posts aparecem aqui alguns minutos depois de publicar.</div>`}</div>`;
  timerH = setTimeout(metricsView, 60000);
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

window.Hub = {route, leave, saveKey, accounts: accountsView, connect: connectProfile, newProfile, createProfile, setDefault, saveTz, disconnect,
  pick: i => pickVideo(C.vids[i]), videoFile, coverFile, grabCover, changeVideo: () => { C.video = null; C.file = null; renderComposer() },
  setProf: u => { C.profile = u; C.platforms = []; renderComposer() }, togglePl: k => { C.platforms = C.platforms.includes(k) ? C.platforms.filter(x => x !== k) : [...C.platforms, k]; renderComposer() },
  rmTag: i => { C.tags.splice(i, 1); renderComposer() }, setWhen: w => { C.when = w; renderComposer() }, quick, publish,
  tab: t => { ptab = t; clearTimeout(timerH); postsView() }, editPost, saveEdit, cancelPost, removePost, retry, refresh,
  mp: u => { mprof = u; clearTimeout(timerH); metricsView() }, addCh, chToggle, chCheck, chDel, chLatest};
})();
