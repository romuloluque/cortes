/* Estúdio: editor de vídeo com linha do tempo. Prévia no navegador (proxies), render final no servidor. */
(() => {
const css = document.createElement("style");
css.textContent = `
@font-face{font-family:"MontserratV";src:url(/fonts/Montserrat.ttf);font-weight:100 900}
@font-face{font-family:"AntonF";src:url(/fonts/Anton.ttf)}
@font-face{font-family:"PoppinsBlack";src:url(/fonts/Poppins-Black.ttf)}
@font-face{font-family:"PoppinsXB";src:url(/fonts/Poppins-ExtraBold.ttf)}
.st-home .pgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.st-home .pc{border:1px solid var(--border);border-radius:var(--r-lg);background:var(--surface-1);padding:14px;cursor:pointer;display:flex;flex-direction:column;gap:6px}
.st-home .pc:hover{border-color:var(--border-strong)}
.st-home .fmts{display:flex;gap:10px;flex-wrap:wrap}
.st-home .fmt{border:1.5px solid var(--border);border-radius:var(--r-md);padding:12px 14px;cursor:pointer;display:flex;gap:10px;align-items:center;background:var(--surface-1)}
.st-home .fmt:hover{border-color:var(--accent)}
.st-home .fmt i{display:block;border:2px solid currentColor;border-radius:3px;color:var(--text-muted)}
#main.st-full{padding:0;overflow:hidden}
@media (min-width:1001px){.app.st-focus{grid-template-columns:0 1fr}.app.st-focus .sidebar{visibility:hidden;overflow:hidden}}
.se{display:grid;grid-template-rows:auto minmax(0,1fr) auto;height:100%;min-height:0;background:var(--bg)}
.se-top{display:flex;align-items:center;gap:8px;padding:8px 12px;border-bottom:1px solid var(--border);background:var(--surface-1)}
.se-top input.nm{font-weight:700;font-size:15px;border:1px solid transparent;background:transparent;padding:5px 8px;border-radius:8px;min-width:120px;max-width:340px}
.se-top input.nm:hover,.se-top input.nm:focus{border-color:var(--border)}
.se-mid{display:grid;grid-template-columns:300px minmax(0,1fr) 290px;min-height:0}
.se-left,.se-right{border-right:1px solid var(--border);background:var(--surface-1);display:flex;flex-direction:column;min-height:0}
.se-right{border-right:0;border-left:1px solid var(--border)}
.se-tabs{display:flex;gap:2px;padding:6px;border-bottom:1px solid var(--border);flex-wrap:wrap}
.se-tabs button{flex:1;border:0;background:transparent;color:var(--text-muted);padding:7px 4px;border-radius:8px;font-size:12px;font-weight:600;cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:3px;min-width:52px}
.se-tabs button svg{width:17px;height:17px}
.se-tabs button.on{background:var(--surface-3);color:var(--text)}
.se-pane{overflow:auto;padding:12px;display:flex;flex-direction:column;gap:10px;min-height:0;flex:1}
.mgrid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.mcard{position:relative;border-radius:10px;overflow:hidden;background:var(--surface-3);aspect-ratio:16/10;cursor:grab;border:1px solid var(--border)}
.mcard img{width:100%;height:100%;object-fit:cover;display:block}
.mcard .au{display:grid;place-items:center;height:100%;font-size:22px;color:var(--text-muted)}
.mcard .lb{position:absolute;left:0;right:0;bottom:0;padding:14px 6px 4px;font-size:10.5px;font-weight:600;color:#fff;background:linear-gradient(transparent,#000b);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mcard .du{position:absolute;right:5px;top:5px;font-size:10px;background:#000a;color:#fff;border-radius:5px;padding:1px 5px}
.mcard .tx{position:absolute;left:5px;top:5px;font-size:10px;background:#000a;color:#fff;border-radius:5px;padding:1px 5px}
.mcard .rm{position:absolute;right:4px;bottom:4px;opacity:0;background:#000a;color:#fff;border:0;border-radius:6px;cursor:pointer;width:22px;height:22px}
.mcard:hover .rm{opacity:1}
.se-stage{display:flex;flex-direction:column;min-width:0;min-height:0;background:var(--surface-sunken,var(--bg))}
.se-view{flex:1;min-height:0;display:grid;place-items:center;padding:14px;position:relative}
.se-view canvas{max-width:100%;max-height:100%;background:#000;box-shadow:var(--shadow-media,0 4px 30px #0005);border-radius:4px;touch-action:none}
.se-trans{display:flex;align-items:center;gap:8px;justify-content:center;padding:6px 10px;border-top:1px solid var(--border)}
.se-trans .tc{font-family:var(--font-mono);font-size:13px;min-width:150px;text-align:center;color:var(--text-muted)}
.se-tl{border-top:1px solid var(--border);background:var(--surface-1);display:flex;flex-direction:column;height:300px;min-height:160px;position:relative}
.se-tl .grip{position:absolute;top:-4px;left:0;right:0;height:8px;cursor:ns-resize;z-index:5}
.tl-bar{display:flex;align-items:center;gap:4px;padding:5px 10px;border-bottom:1px solid var(--border);flex-wrap:wrap}
.tl-bar .sep{width:1px;height:20px;background:var(--border);margin:0 4px}
.tl-body{display:grid;grid-template-columns:132px minmax(0,1fr);flex:1;min-height:0;overflow:auto;position:relative}
.tl-heads{position:sticky;left:0;z-index:4;background:var(--surface-1);border-right:1px solid var(--border)}
.tl-heads .rh{height:26px;border-bottom:1px solid var(--border)}
.tl-head{display:flex;align-items:center;gap:2px;padding:0 6px;border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--text-muted)}
.tl-head span{flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.tl-head button{border:0;background:transparent;color:var(--text-subtle);cursor:pointer;padding:2px 3px;border-radius:5px;font-size:12px;line-height:1}
.tl-head button.off{color:var(--danger)}
.tl-lanes{position:relative;min-width:100%}
.tl-ruler{height:26px;border-bottom:1px solid var(--border);position:sticky;top:0;z-index:3;background:var(--surface-1);cursor:pointer}
.tl-ruler canvas{position:absolute;left:0;top:0}
.tl-lane{position:relative;border-bottom:1px solid var(--border)}
.tl-lane.drop{background:var(--accent-softer)}
.tl-item{position:absolute;top:3px;bottom:3px;border-radius:7px;overflow:hidden;cursor:grab;border:1.5px solid #0004;font-size:11px;color:#fff;font-weight:600;user-select:none;background-repeat:repeat-x}
.tl-item.video{background-color:#3d5afe}.tl-item.image{background-color:#7c4dff}.tl-item.audio{background-color:#00a383}
.tl-item.text{background-color:#ff8f00}.tl-item.caption{background-color:#e0457b}
.tl-item.sel{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent)}
.tl-item .nm{position:absolute;left:6px;top:2px;right:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-shadow:0 1px 2px #000a;z-index:2;pointer-events:none}
.tl-item canvas.wv{position:absolute;left:0;bottom:0;pointer-events:none;opacity:.85}
.tl-item .h{position:absolute;top:0;bottom:0;width:8px;cursor:ew-resize;z-index:3}
.tl-item .h.l{left:0}.tl-item .h.r{right:0}
.tl-item .h:hover{background:#fff5}
.tl-item .fx{position:absolute;right:6px;bottom:2px;font-size:10px;opacity:.9;z-index:2;pointer-events:none}
.tl-ph{position:absolute;top:0;bottom:0;width:2px;background:var(--playhead,#ff3b30);z-index:6;pointer-events:none}
.tl-ph::before{content:"";position:absolute;top:0;left:-6px;border:7px solid transparent;border-top:9px solid var(--playhead,#ff3b30)}
.tl-snap{position:absolute;top:0;bottom:0;width:1px;background:var(--accent);z-index:5;pointer-events:none;display:none}
.insp .row{display:grid;grid-template-columns:86px 1fr 46px;gap:8px;align-items:center;font-size:12.5px;color:var(--text-muted)}
.insp .row input[type=range]{width:100%}
.insp .row .v{font-family:var(--font-mono);font-size:11.5px;text-align:right;color:var(--text)}
.insp h4{margin:6px 0 2px;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--text-subtle)}
.insp .seg2{display:flex;gap:4px;flex-wrap:wrap}
.insp .seg2 button{flex:1;border:1px solid var(--border);background:var(--surface-2);color:var(--text-muted);border-radius:7px;padding:5px 6px;font-size:12px;cursor:pointer;white-space:nowrap}
.insp .seg2 button.on{border-color:var(--accent);color:var(--text);background:var(--accent-softer)}
.tpl{border:1px solid var(--border);border-radius:10px;padding:12px;cursor:pointer;background:#111;text-align:center;color:#fff}
.tpl:hover{border-color:var(--accent)}
.words{line-height:2;font-size:14px;max-height:56vh;overflow:auto;padding:4px;user-select:none}
.words span{padding:2px 3px;border-radius:4px;cursor:pointer}
.words span:hover{background:var(--surface-3)}
.words span.cut{text-decoration:line-through;color:var(--danger);background:var(--danger-soft)}
.words span.fill{color:var(--orange,#f80)}
.words i.gap{display:inline-block;padding:0 4px;margin:0 2px;border-radius:4px;background:var(--surface-3);font-style:normal;font-size:11px;color:var(--text-subtle);cursor:pointer}
.words i.gap.cut{background:var(--danger-soft);color:var(--danger);text-decoration:line-through}
@media (max-width:1250px){.se-mid{grid-template-columns:260px minmax(0,1fr) 250px}}
@media (max-width:980px){.se-mid{grid-template-columns:1fr}.se-left,.se-right{max-height:260px}}`;
document.head.appendChild(css);

const SVG = p => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;
const IC = {
  media: SVG('<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>'),
  text: SVG('<path d="M4 7V4h16v3M9 20h6M12 4v16"/>'),
  cc: SVG('<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M10 10.5a2 2 0 100 3M17 10.5a2 2 0 100 3"/>'),
  mic: SVG('<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0014 0M12 17v5"/>'),
  music: SVG('<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>'),
  play: SVG('<path d="M6 4l14 8-14 8z" fill="currentColor"/>'), pause: SVG('<path d="M7 4v16M17 4v16" stroke-width="3.2"/>'),
  split: SVG('<path d="M12 2v20M5 7l-3 5 3 5M19 7l3 5-3 5"/>'), undo: SVG('<path d="M9 14L4 9l5-5"/><path d="M4 9h11a5 5 0 010 10h-3"/>'),
  redo: SVG('<path d="M15 14l5-5-5-5"/><path d="M20 9H9a5 5 0 000 10h3"/>'), magnet: SVG('<path d="M6 3v8a6 6 0 0012 0V3M6 7h4M14 7h4"/>'),
  dup: SVG('<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M4 16V5a1 1 0 011-1h11"/>'),
  scissor: SVG('<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4L8.1 15.9M14.5 14.5L20 20M8.1 8.1L12 12"/>'),
  wand: SVG('<path d="M15 4V2M15 16v-2M8 9h2M20 9h2M17.8 11.8L19 13M17.8 6.2L19 5M3 21l9-9M12.2 6.2L11 5"/>'),
  eye: SVG('<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8S1 12 1 12z"/><circle cx="12" cy="12" r="3"/>'),
  vol: SVG('<path d="M11 5L6 9H2v6h4l5 4zM15.5 8.5a5 5 0 010 7"/>'),
  back: SVG('<path d="M15 18l-6-6 6-6"/>'), plus: SVG('<path d="M12 5v14M5 12h14"/>'),
  zin: SVG('<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3M11 8v6M8 11h6"/>'), zout: SVG('<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3M8 11h6"/>'),
  full: SVG('<path d="M8 3H5a2 2 0 00-2 2v3M21 8V5a2 2 0 00-2-2h-3M3 16v3a2 2 0 002 2h3M16 21h3a2 2 0 002-2v-3"/>'),
};
const FONTMAP = {"Montserrat Black": ["MontserratV", 900], "Montserrat Bold": ["MontserratV", 700], "Montserrat": ["MontserratV", 500],
  "Anton": ["AntonF", 400], "Poppins Black": ["PoppinsBlack", 400], "Poppins ExtraBold": ["PoppinsXB", 400]};
const CAPSTYLES = {   // espelho de app/captions.py (para a prévia)
  classico: {font: ["MontserratV", 900], size: 84, fill: "#fff", active: "#ffde00", stroke: 9, upper: true, box: null, max: 3},
  verde: {font: ["MontserratV", 800], size: 80, fill: "#fff", active: "#fff", stroke: 8, upper: true, box: "#23c85a", max: 3},
  impacto: {font: ["AntonF", 400], size: 110, fill: "#fff", active: "#3ce6ff", stroke: 10, upper: true, box: null, max: 2},
  limpo: {font: ["PoppinsXB", 400], size: 70, fill: "#fff", active: "#ffd60a", stroke: 0, upper: false, box: "#000", max: 5, shadow: true},
};
const CAPNAMES = {classico: "Clássico", verde: "Verde", impacto: "Impacto", limpo: "Limpo"};
const FILLER = /^(hã+|ha+n|hum+|hmm+|ahn+|éé+|ã+|é{2,}|tipo|né)[.,!?…]*$/i;
const TEXT_TPL = [["Título", {text: "TÍTULO AQUI", font: "Anton", size: 120, color: "#ffffff", stroke: 8, y: -0.32, anim: "pop"}],
  ["Destaque amarelo", {text: "VOCÊ NÃO VAI ACREDITAR", font: "Montserrat Black", size: 86, color: "#ffd60a", stroke: 9, y: -0.3, anim: "pop"}],
  ["Caixa", {text: "Dica rápida", font: "Poppins ExtraBold", size: 70, color: "#111111", box: true, box_color: "#ffffff", y: -0.3, anim: "slide"}],
  ["Subtítulo", {text: "Escreva aqui", font: "Montserrat Bold", size: 60, color: "#ffffff", shadow: true, y: 0.3, anim: "fade"}],
  ["Máquina de escrever", {text: "Era uma vez...", font: "Montserrat Bold", size: 70, color: "#ffffff", stroke: 6, y: 0, anim: "typewriter"}],
  ["Chamada final", {text: "SIGA PARA A PARTE 2", font: "Montserrat Black", size: 80, color: "#ffffff", box: true, box_color: "#e0245e", y: 0.25, anim: "pop"}]];
const COLOR_PRESETS = [["Normal", {bright: 0, contrast: 1, sat: 1, temp: 0, vignette: false}], ["Vivo", {bright: 0.03, contrast: 1.12, sat: 1.35, temp: 0.05}],
  ["Cinema", {bright: -0.04, contrast: 1.18, sat: 0.85, temp: 0.2, vignette: true}], ["Quente", {temp: 0.55, sat: 1.1, contrast: 1.05}],
  ["Frio", {temp: -0.5, sat: 0.95, contrast: 1.05}], ["P&B", {sat: 0, contrast: 1.2, bright: 0}], ["Clarear", {bright: 0.15, contrast: 1.05}]];
const uid = () => "i_" + Math.random().toString(36).slice(2, 10);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const tc = t => { t = Math.max(0, t); const m = Math.floor(t / 60), s = Math.floor(t % 60), f = Math.floor((t % 1) * 30); return `${m}:${String(s).padStart(2, "0")}.${String(f).padStart(2, "0")}` };

let active = false, P = null, M = {}, sel = new Set(), T = 0, playing = false, pps = 60, snap = true, tab = "media";
let undoS = [], redoS = [], saveT = null, saving = false, pollT = null, raf = null, playT0 = 0, playP0 = 0;
let els = {}, imgs = {}, clipboard = null, canvas, ctx, lastDraw = 0, hist = null;

const len = i => i.type === "text" || i.type === "caption" ? +i.dur || 3 : i.type === "image" ? +i.dur || 5 : Math.max(0.04, (i.out - i.in) / (+i.speed || 1));
const end = i => i.start + len(i);
const total = () => Math.max(0, ...P.items.map(end));
const trackOf = id => P.tracks.find(t => t.id === id);
const fitsTrack = (it, tr) => tr && (tr.kind === "video" ? ["video", "image"].includes(it.type) : tr.kind === "audio" ? it.type === "audio" : ["text", "caption"].includes(it.type));
const FPS = () => P.format.fps || 30;

/* ---------- lista de projetos ---------- */
function leave() {
  active = false; stop(); clearTimeout(pollT); cancelAnimationFrame(raf);
  Object.values(els).forEach(e => { try { e.pause(); e.removeAttribute("src"); e.load() } catch {} }); els = {};
  $("#main").classList.remove("st-full"); $("#app").classList.remove("st-focus"); removeEventListener("keydown", onKey);
  if (saveT) { clearTimeout(saveT); saveNow() }
}
async function route(h) {
  leave(); active = true;
  const sid = (h.split("/")[1] || "").split("?")[0];
  if (sid) return openProject(sid);
  document.title = "Editor · Cortes";
  let ps = [];
  try { ps = await api("/api/studio/projects") } catch {}
  if (!active) return;
  const F = [["9:16", "Vertical", "TikTok, Reels, Shorts", 18, 32], ["16:9", "Horizontal", "YouTube", 32, 18], ["1:1", "Quadrado", "Feed", 24, 24], ["4:5", "Retrato", "Instagram feed", 22, 27]];
  $("#main").innerHTML = `<div class="wrap st-home">
    <span class="overline">Editor de vídeo</span><h1 style="margin:6px 0 4px">Edite tudo aqui</h1>
    <p class="hint" style="font-size:14px;margin-bottom:18px">Linha do tempo com várias faixas, legendas automáticas, narração por IA, edição pelo texto e corte de silêncios. Roda no seu Mac.</p>
    <h3 style="margin:0 0 10px">Novo projeto</h3>
    <div class="fmts">${F.map(([r, n, d, w, hh]) => `<div class="fmt" onclick="Studio.create('${r}')"><i style="width:${w}px;height:${hh}px"></i><div><b>${n}</b> <span class="hint">${r}</span><div class="hint">${d}</div></div></div>`).join("")}</div>
    <h3 style="margin:26px 0 10px">Projetos</h3>
    <div class="pgrid">${ps.map(p => `<div class="pc" onclick="location.hash='estudio/${p.id}'">
      <b style="overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${esc(p.name)}</b>
      <span class="hint">${p.format.ratio || ""} · ${dur(p.duration)} · ${p.n} ite${p.n === 1 ? "m" : "ns"} · ${ago(p.updated)}</span>
      ${(p.exports || []).length ? `<span class="hint" style="color:var(--success)">✓ ${p.exports.length} exportaç${p.exports.length > 1 ? "ões" : "ão"}</span>` : ""}
      <div style="display:flex;gap:6px;margin-top:4px"><button class="btn sm ghost" onclick="event.stopPropagation();Studio.delProject('${p.id}')">${I.trash}Apagar</button></div></div>`).join("") || `<div class="hint">Nenhum projeto ainda.</div>`}</div></div>`;
}

/* ---------- abrir projeto ---------- */
async function openProject(sid) {
  try { P = await api("/api/studio/projects/" + sid) } catch (e) { toast(e.message); location.hash = "estudio"; return }
  await loadMedia();
  if (!active) return;
  undoS = []; redoS = []; sel = new Set(); T = 0;
  document.title = P.name + " · Editor";
  $("#main").classList.add("st-full"); $("#app").classList.toggle("st-focus", store.get("st.focus", true));
  renderShell();
  addEventListener("keydown", onKey);
  loop(); poll();
}
async function loadMedia() {
  const ms = await api("/api/studio/media");
  const old = M; M = {};
  ms.forEach(m => { M[m.id] = Object.assign(old[m.id] || {}, m); if (old[m.id]?.words && m.words_n) M[m.id].words = old[m.id].words });
}
async function words(mid) {
  const m = M[mid];
  if (!m) return [];
  if (!m.words && m.words_n) { const full = await api("/api/studio/media/" + mid); m.words = full.words || [] }
  return m.words || [];
}
function renderShell() {
  const r = P.format;
  $("#main").innerHTML = `<div class="se">
    <div class="se-top">
      <button class="btn sm icon ghost" onclick="Studio.focus()" title="Mostrar/esconder o menu lateral">☰</button>
      <a class="btn sm icon ghost" href="#estudio" title="Projetos">${IC.back}</a>
      <input class="nm" value="${esc(P.name)}" onchange="Studio.rename(this.value)" aria-label="Nome do projeto">
      <span class="hint" id="savest"></span>
      <span style="flex:1"></span>
      <select onchange="Studio.ratio(this.value)" title="Formato" style="width:auto">${["9:16", "16:9", "1:1", "4:5"].map(x => `<option ${r.ratio === x ? "selected" : ""}>${x}</option>`).join("")}</select>
      <button class="btn sm icon ghost" onclick="Studio.undo()" title="Desfazer (⌘Z)">${IC.undo}</button>
      <button class="btn sm icon ghost" onclick="Studio.redo()" title="Refazer (⇧⌘Z)">${IC.redo}</button>
      <button class="btn sm ghost" onclick="Studio.keys()" title="Atalhos">${I.kb || "⌨"}</button>
      <button class="btn sm pri" onclick="Studio.exportBox()">${I.dl}Exportar</button>
    </div>
    <div class="se-mid">
      <div class="se-left"><div class="se-tabs">${[["media", "Mídia", IC.media], ["texto", "Texto", IC.text], ["legenda", "Legendas", IC.cc], ["voz", "Narração", IC.mic], ["audio", "Áudio", IC.music]]
        .map(([k, n, ic]) => `<button class="${tab === k ? "on" : ""}" onclick="Studio.tab('${k}')">${ic}${n}</button>`).join("")}</div>
        <div class="se-pane" id="lpane"></div></div>
      <div class="se-stage"><div class="se-view" id="view"><canvas id="cv"></canvas></div>
        <div class="se-trans">
          <button class="btn sm icon ghost" onclick="Studio.seek(0)" title="Início (Home)">⏮</button>
          <button class="btn sm icon ghost" onclick="Studio.step(-1)" title="Quadro anterior (←)">‹</button>
          <button class="btn icon pri" id="playb" onclick="Studio.toggle()" title="Tocar/pausar (espaço)">${IC.play}</button>
          <button class="btn sm icon ghost" onclick="Studio.step(1)" title="Próximo quadro (→)">›</button>
          <span class="tc" id="tcode"></span></div></div>
      <div class="se-right"><div class="se-pane insp" id="rpane"></div></div>
    </div>
    <div class="se-tl" id="tl"><div class="grip" id="tlgrip"></div>
      <div class="tl-bar">
        <button class="btn sm ghost" onclick="Studio.split()" title="Dividir na agulha (S)">${IC.split}Dividir</button>
        <button class="btn sm ghost" onclick="Studio.del()" title="Apagar (Delete) · ⇧Delete apaga e fecha o buraco">${I.trash}Apagar</button>
        <button class="btn sm ghost" onclick="Studio.dup()" title="Duplicar (⌘D)">${IC.dup}Duplicar</button>
        <span class="sep"></span>
        <button class="btn sm ghost" onclick="Studio.textEdit()" title="Ver a transcrição e cortar apagando palavras">${IC.scissor}Editar pelo texto</button>
        <button class="btn sm ghost" onclick="Studio.silences()" title="Remove pausas e hesitações do vídeo selecionado">${IC.wand}Tirar silêncios</button>
        <span style="flex:1"></span>
        <button class="btn sm icon ghost ${snap ? "" : "off"}" id="snapb" onclick="Studio.snap()" title="Ímã: grudar nas bordas (N)" style="${snap ? "color:var(--accent-text)" : ""}">${IC.magnet}</button>
        <button class="btn sm icon ghost" onclick="Studio.zoom(1/1.4)" title="Afastar (-)">${IC.zout}</button>
        <button class="btn sm icon ghost" onclick="Studio.zoom(1.4)" title="Aproximar (+)">${IC.zin}</button>
        <button class="btn sm ghost" onclick="Studio.fit()" title="Ver tudo (Z)">Ver tudo</button>
      </div>
      <div class="tl-body" id="tlbody"><div class="tl-heads" id="tlheads"></div><div class="tl-lanes" id="lanes"></div></div></div></div>`;
  canvas = $("#cv"); ctx = canvas.getContext("2d");
  canvas.width = r.w; canvas.height = r.h;
  fitCanvas(); new ResizeObserver(fitCanvas).observe($("#view"));
  canvasEvents(); tlEvents();
  const h = store.get("st.tlh", 300); $("#tl").style.height = h + "px";
  renderLeft(); renderTL(); renderInsp(); draw();
}
function fitCanvas() {
  const v = $("#view"); if (!v || !canvas) return;
  const W = v.clientWidth - 28, H = v.clientHeight - 28, r = P.format.w / P.format.h;
  let w = W, h = W / r; if (h > H) { h = H; w = H * r }
  canvas.style.width = Math.max(50, w) + "px"; canvas.style.height = Math.max(50, h) + "px";
}

/* ---------- histórico e salvamento ---------- */
function snapshot() { return JSON.stringify({items: P.items, tracks: P.tracks, format: P.format, bg: P.bg, duck: P.duck, loudness: P.loudness}) }
function commit(fn, redraw = true) {   // toda mudança passa por aqui: entra no desfazer e salva
  undoS.push(snapshot()); if (undoS.length > 200) undoS.shift(); redoS = [];
  fn && fn();
  changed(redraw);
}
function changed(redraw = true) {
  if (redraw) { renderTL(); renderInsp(); draw() }
  $("#savest") && ($("#savest").textContent = "salvando…");
  clearTimeout(saveT); saveT = setTimeout(saveNow, 700);
}
async function saveNow() {
  saveT = null; if (!P) return;
  const body = Object.fromEntries(Object.entries(P).filter(([k]) => !["render", "exports"].includes(k)));
  try { await api("/api/studio/projects/" + P.id, {method: "PUT", body: JSON.stringify(body)}); $("#savest") && ($("#savest").textContent = "salvo") }
  catch (e) { $("#savest") && ($("#savest").textContent = "erro ao salvar: " + e.message) }
}
function restore(s) { const o = JSON.parse(s); Object.assign(P, o); sel = new Set([...sel].filter(id => P.items.some(i => i.id === id))) }

/* ---------- reprodução e desenho ---------- */
function elFor(it) {
  const m = M[it.media]; if (!m) return null;
  if (m.kind === "image") {
    if (!imgs[m.id]) { const im = new Image(); im.src = "/studio-media/" + m.file; im.onload = () => draw(); imgs[m.id] = im }
    return imgs[m.id];
  }
  let e = els[it.id];
  const src = "/studio-media/" + (m.proxy || m.file);
  if (!e || e.dataset.src !== src) {
    e = document.createElement(m.kind === "audio" ? "audio" : "video");
    e.preload = "auto"; e.playsInline = true; e.dataset.src = src; e.src = src; e.crossOrigin = "anonymous";
    e.addEventListener("seeked", () => !playing && draw());
    e.addEventListener("loadeddata", () => !playing && draw());
    els[it.id] = e;
  }
  return e;
}
function syncMedia(force) {
  const t = T;
  const live = new Set();
  for (const it of P.items) {
    if (!["video", "audio"].includes(it.type)) continue;
    const tr = trackOf(it.track); const on = t >= it.start - 0.001 && t < end(it);
    const soon = !on && it.start > t && it.start - t < 2;
    if (!on && !soon) continue;
    const e = elFor(it); if (!e) continue;
    live.add(it.id);
    const sp = +it.speed || 1, want = on ? it.in + (t - it.start) * sp : it.in;
    e.muted = !!tr?.muted || (+it.volume === 0);
    e.volume = clamp(+(it.volume ?? 1), 0, 1);
    if (Math.abs(e.playbackRate - sp) > 0.001) e.playbackRate = sp;
    if (on && playing) {
      if (e.paused) { if (Math.abs(e.currentTime - want) > 0.05) e.currentTime = want; e.play().catch(() => {}) }
      else if (Math.abs(e.currentTime - want) > 0.25) e.currentTime = want;
    } else {
      if (!e.paused) e.pause();
      if ((force || Math.abs(e.currentTime - want) > 0.02) && !e.seeking) e.currentTime = want;
    }
  }
  for (const [id, e] of Object.entries(els)) if (!live.has(id) && !e.paused) e.pause();
}
function loop() {
  cancelAnimationFrame(raf);
  const tick = () => {
    if (!active) return;
    if (playing) {
      T = playP0 + (performance.now() - playT0) / 1000;
      if (T >= total()) { T = total(); stop() }
      syncMedia(); draw(); movePH();
    }
    raf = requestAnimationFrame(tick);
  };
  raf = requestAnimationFrame(tick);
}
function play() { if (playing) return; if (T >= total() - 0.05) T = 0; playing = true; playT0 = performance.now(); playP0 = T; syncMedia(true); $("#playb") && ($("#playb").innerHTML = IC.pause) }
function stop() { playing = false; Object.values(els).forEach(e => e.pause()); $("#playb") && ($("#playb").innerHTML = IC.play) }
function seek(t) { T = clamp(t, 0, Math.max(total(), 0)); if (playing) { playT0 = performance.now(); playP0 = T } syncMedia(true); draw(); movePH() }

function boxOf(it, W, H) {   // retângulo (centro, tamanho) do vídeo/imagem na tela
  const m = M[it.media] || {}, sw = m.width || W, sh = m.height || H;
  const s = (it.fit === "contain" ? Math.min : Math.max)(W / sw, H / sh) * (+it.scale || 1);
  return {cx: W / 2 + (+it.x || 0) * W, cy: H / 2 + (+it.y || 0) * H, w: sw * s, h: sh * s};
}
let keyCv = null;
function keyed(src, it) {   // fundo verde (ou outra cor) vira transparente na prévia
  const w0 = src.videoWidth || src.naturalWidth || 640, h0 = src.videoHeight || src.naturalHeight || 360, k = Math.min(1, 480 / Math.max(w0, h0));
  const w = Math.round(w0 * k), h = Math.round(h0 * k);
  keyCv = keyCv || document.createElement("canvas"); if (keyCv.width !== w || keyCv.height !== h) { keyCv.width = w; keyCv.height = h }
  const g = keyCv.getContext("2d", {willReadFrequently: true}); g.clearRect(0, 0, w, h); g.drawImage(src, 0, 0, w, h);
  const d = g.getImageData(0, 0, w, h), px = d.data, hex = (it.chroma_color || "#00ff00").slice(1);
  const kr = parseInt(hex.slice(0, 2), 16), kg = parseInt(hex.slice(2, 4), 16), kb = parseInt(hex.slice(4, 6), 16);
  const sim = (+it.chroma_sim || 0.32) * 441, soft = 0.08 * 441;
  for (let i = 0; i < px.length; i += 4) {
    const dd = Math.hypot(px[i] - kr, px[i + 1] - kg, px[i + 2] - kb);
    if (dd < sim) px[i + 3] = 0; else if (dd < sim + soft) px[i + 3] = 255 * (dd - sim) / soft;
  }
  g.putImageData(d, 0, 0); return keyCv;
}
function alphaAt(it, lt, L) {
  let a = +(it.opacity ?? 1);
  if (it.fadein > 0 && lt < it.fadein) a *= lt / it.fadein;
  if (it.fadeout > 0 && L - lt < it.fadeout) a *= (L - lt) / it.fadeout;
  return clamp(a, 0, 1);
}
function draw() {
  if (!ctx || !P) return;
  const W = P.format.w, H = P.format.h, t = T;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1;
  ctx.fillStyle = P.bg || "#000"; ctx.fillRect(0, 0, W, H);
  const order = Object.fromEntries(P.tracks.map((tr, n) => [tr.id, n]));
  const vis = P.items.filter(i => ["video", "image"].includes(i.type) && !trackOf(i.track)?.hidden && t >= i.start && t < end(i))
    .sort((a, b) => order[b.track] - order[a.track] || a.start - b.start);
  for (const it of vis) {
    const e = elFor(it); if (!e) continue;
    if (e.tagName === "VIDEO" && e.readyState < 2) continue;
    if (e.tagName === "IMG" && !e.complete) continue;
    const L = len(it), lt = t - it.start, b = boxOf(it, W, H);
    let k = 1;
    if (it.type === "image" && it.anim === "kenburns") k = 1 + 0.12 * lt / L;
    ctx.save(); ctx.globalAlpha = alphaAt(it, lt, L);
    ctx.translate(b.cx, b.cy); if (+it.rot) ctx.rotate(+it.rot * Math.PI / 180); ctx.scale(k, k);
    const bri = +it.bright || 0, con = +(it.contrast ?? 1), sat = +(it.sat ?? 1);
    if (bri || con !== 1 || sat !== 1) ctx.filter = `brightness(${1 + bri}) contrast(${con}) saturate(${sat})`;
    try { ctx.drawImage(it.chroma ? keyed(e, it) : e, -b.w / 2, -b.h / 2, b.w, b.h) } catch {}
    ctx.filter = "none";
    if (+it.temp) { ctx.globalCompositeOperation = "overlay"; ctx.globalAlpha *= Math.min(0.45, Math.abs(+it.temp) * 0.35); ctx.fillStyle = +it.temp > 0 ? "#ff8a1e" : "#2f7bff"; ctx.fillRect(-b.w / 2, -b.h / 2, b.w, b.h); ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = alphaAt(it, lt, L) }
    if (it.vignette) { const g = ctx.createRadialGradient(0, 0, Math.min(b.w, b.h) * 0.3, 0, 0, Math.hypot(b.w, b.h) / 2); g.addColorStop(0, "#0000"); g.addColorStop(1, "#000a"); ctx.fillStyle = g; ctx.fillRect(-b.w / 2, -b.h / 2, b.w, b.h) }
    ctx.restore();
  }
  const txt = P.items.filter(i => ["text", "caption"].includes(i.type) && !trackOf(i.track)?.hidden && t >= i.start && t < end(i))
    .sort((a, b) => order[b.track] - order[a.track]);
  for (const it of txt) it.type === "text" ? drawText(it, t - it.start) : drawCaption(it, t - it.start);
  for (const id of sel) { const it = P.items.find(i => i.id === id); if (it && t >= it.start && t < end(it)) drawSel(it) }
  const tcode = $("#tcode"); if (tcode) tcode.textContent = `${tc(t)} / ${tc(total())}`;
}
function fontOf(name, size) { const [f, w] = FONTMAP[name] || FONTMAP["Montserrat Black"]; return `${w} ${size}px "${f}"` }
function textLayout(it) {
  const W = P.format.w, k = W / 1080, size = (+it.size || 90) * k * (+it.scale || 1);
  ctx.font = fontOf(it.font, size);
  let txt = it.text || ""; if (it.upper) txt = txt.toUpperCase();
  const maxw = W * 0.88, lines = [];
  for (const para of txt.split("\n")) { let cur = ""; for (const w of para.split(" ")) { const tt = (cur + " " + w).trim(); if (cur && ctx.measureText(tt).width > maxw) { lines.push(cur); cur = w } else cur = tt } lines.push(cur) }
  const lh = size * 1.2, tw = Math.max(1, ...lines.map(l => ctx.measureText(l).width));
  const padx = it.box ? size * 0.35 : 0, pady = it.box ? size * 0.18 : 0;
  return {size, lines, lh, tw, padx, pady, w: tw + padx * 2, h: lh * lines.length + pady * 2, k};
}
function textAnim(it, t, L) {
  const a = it.anim || "pop"; let sc = 1, al = 1, dy = 0, ch = 1;
  if (a === "pop") { const u = Math.min(1, t / 0.14); sc = 0.75 + 0.25 * (1 - (1 - u) ** 3) + 0.06 * Math.sin(Math.min(1, t / 0.22) * Math.PI) }
  else if (a === "fade") al = Math.min(1, t / 0.25, Math.max(0, (L - t) / 0.25));
  else if (a === "slide") { const u = Math.min(1, t / 0.3); dy = 0.06 * (1 - u) ** 3; al = u }
  else if (a === "typewriter") ch = Math.min(1, t / Math.max(0.3, Math.min(L * 0.6, 0.05 * (it.text || "").length)));
  if (a !== "fade" && L - t < 0.12) al = Math.max(0, (L - t) / 0.12);
  return {sc, al, dy, ch};
}
function drawText(it, lt) {
  const W = P.format.w, H = P.format.h, L = len(it), an = textAnim(it, lt, L);
  const it2 = an.ch < 1 ? {...it, text: (it.text || "").slice(0, Math.floor((it.text || "").length * an.ch)) || " "} : it;
  const lay = textLayout(it2);
  const cx = W / 2 + (+it.x || 0) * W, cy = (0.5 + (+it.y || 0) + an.dy) * H;
  ctx.save(); ctx.globalAlpha = an.al * +(it.opacity ?? 1); ctx.translate(cx, cy); ctx.scale(an.sc, an.sc);
  ctx.font = fontOf(it.font, lay.size); ctx.textBaseline = "top"; ctx.lineJoin = "round";
  if (it.box) { ctx.fillStyle = (it.box_color || "#000000") + "d2"; ctx.beginPath(); ctx.roundRect(-lay.w / 2, -lay.h / 2, lay.w, lay.h, lay.size * 0.28); ctx.fill() }
  lay.lines.forEach((l, n) => {
    const lw = ctx.measureText(l).width, al = it.align || "center";
    const x = -lay.tw / 2 + (al === "left" ? 0 : al === "right" ? lay.tw - lw : (lay.tw - lw) / 2), y = -lay.h / 2 + lay.pady + n * lay.lh + lay.size * 0.08;
    if (it.shadow) { ctx.save(); ctx.shadowColor = "#000b"; ctx.shadowBlur = lay.size * 0.08; ctx.shadowOffsetX = ctx.shadowOffsetY = lay.size * 0.05; ctx.fillStyle = "#000"; ctx.fillText(l, x, y); ctx.restore() }
    if (+it.stroke) { ctx.strokeStyle = it.stroke_color || "#000"; ctx.lineWidth = +it.stroke * lay.k * 2 * (+it.scale || 1); ctx.strokeText(l, x, y) }
    ctx.fillStyle = it.color || "#fff"; ctx.fillText(l, x, y);
  });
  ctx.restore();
}
function capChunks(ws, st) {
  const S = CAPSTYLES[st] || CAPSTYLES.classico, clean = w => w.replace(/^["'“”(\[]+|["'“”)\],.;:…]+$/g, "");
  ws = ws.filter(w => clean(w.w)); const chunks = []; let cur = [];
  ws.forEach((w, i) => {
    cur.push(w); const nx = ws[i + 1], tl = cur.reduce((a, x) => a + clean(x.w).length + 1, 0);
    if (cur.length >= S.max || tl > 18 || /[.!?…,;:]$/.test(w.w.trim()) || (nx && nx.s - w.e > 0.45) || !nx) { chunks.push(cur); cur = [] }
  });
  return chunks.map((c, i) => { let e = c[c.length - 1].e; const nx = chunks[i + 1]; if (nx && nx[0].s - e < 0.5) e = nx[0].s; return {s: c[0].s, e, words: c} });
}
function drawCaption(it, lt) {
  const S = CAPSTYLES[it.style] || CAPSTYLES.classico, W = P.format.w, H = P.format.h, t = it.start + lt;
  if (!it._ch || it._chk !== JSON.stringify([it.words?.length, it.style, it.words?.[0]?.s])) { it._ch = capChunks(it.words || [], it.style); it._chk = JSON.stringify([it.words?.length, it.style, it.words?.[0]?.s]) }
  const c = it._ch.find(c => c.s <= t && t < c.e); if (!c) return;
  let act = 0; c.words.forEach((w, i) => { if (t >= w.s) act = i });
  const k = Math.min(W, H) / 1080 * (+it.scale || 1), size = S.size * k, age = t - c.s, sc = 0.82 + 0.18 * Math.min(1, age / 0.09);
  ctx.save(); ctx.translate(W / 2 + (+it.x || 0) * W, (+it.y || 0.72) * H); ctx.scale(sc, sc);
  ctx.font = `${S.font[1]} ${size}px "${S.font[0]}"`; ctx.textBaseline = "middle"; ctx.lineJoin = "round";
  const texts = c.words.map(w => { let x = w.w.replace(/^["'“”(\[]+|["'“”)\],.;:…]+$/g, ""); return S.upper ? x.toUpperCase() : x });
  const sp = ctx.measureText(" ").width, maxw = 940 * k, lines = []; let line = [], lw = 0;
  texts.forEach((tx, i) => { const tw = ctx.measureText(tx).width; if (line.length && lw + sp + tw > maxw) { lines.push(line); line = []; lw = 0 } line.push([i, tx, tw]); lw += (line.length > 1 ? sp : 0) + tw });
  if (line.length) lines.push(line);
  const lh = size * 1.25, H0 = lh * lines.length;
  if (S.box && !S.stroke) { const mw = Math.max(...lines.map(l => l.reduce((a, x) => a + x[2], 0) + sp * (l.length - 1))); ctx.fillStyle = "#0009"; ctx.beginPath(); ctx.roundRect(-mw / 2 - 24, -H0 / 2 - 10, mw + 48, H0 + 20, 24 * k); ctx.fill() }
  lines.forEach((l, n) => {
    const w = l.reduce((a, x) => a + x[2], 0) + sp * (l.length - 1); let x = -w / 2; const y = -H0 / 2 + lh * (n + 0.5);
    for (const [i, tx, tw] of l) {
      const on = i === act;
      if (S.box && S.stroke && on) { ctx.fillStyle = S.box; ctx.beginPath(); ctx.roundRect(x - 14 * k, y - lh / 2 + 4, tw + 28 * k, lh - 2, 18 * k); ctx.fill() }
      if (S.stroke) { ctx.strokeStyle = "#000"; ctx.lineWidth = S.stroke * 2 * k; ctx.strokeText(tx, x, y) }
      ctx.fillStyle = on ? S.active : S.fill; ctx.fillText(tx, x, y); x += tw + sp;
    }
  });
  ctx.restore();
}
function selBox(it) {
  const W = P.format.w, H = P.format.h;
  if (["video", "image"].includes(it.type)) { const b = boxOf(it, W, H); return {x: b.cx - b.w / 2, y: b.cy - b.h / 2, w: b.w, h: b.h} }
  if (it.type === "text") { const l = textLayout(it); const cx = W / 2 + (+it.x || 0) * W, cy = (0.5 + (+it.y || 0)) * H; return {x: cx - l.w / 2, y: cy - l.h / 2, w: l.w, h: l.h} }
  const k = Math.min(W, H) / 1080 * (+it.scale || 1); return {x: W / 2 + (+it.x || 0) * W - 470 * k, y: (+it.y || 0.72) * H - 70 * k, w: 940 * k, h: 140 * k};
}
function drawSel(it) {
  if (it.type === "audio") return;
  const b = selBox(it), s = P.format.w / 400;
  ctx.save(); ctx.strokeStyle = "#ffd60a"; ctx.lineWidth = s; ctx.setLineDash([s * 4, s * 3]); ctx.strokeRect(b.x, b.y, b.w, b.h);
  ctx.setLineDash([]); ctx.fillStyle = "#ffd60a"; const hs = s * 7;
  [[b.x, b.y], [b.x + b.w, b.y], [b.x, b.y + b.h], [b.x + b.w, b.y + b.h]].forEach(([x, y]) => ctx.fillRect(x - hs / 2, y - hs / 2, hs, hs));
  ctx.restore();
}

/* ---------- arrastar na prévia: mover e redimensionar ---------- */
function canvasEvents() {
  const toC = e => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) / r.width * P.format.w, (e.clientY - r.top) / r.height * P.format.h] };
  canvas.onpointerdown = e => {
    const [x, y] = toC(e), t = T;
    const cand = P.items.filter(i => i.type !== "audio" && t >= i.start && t < end(i) && !trackOf(i.track)?.hidden);
    const order = Object.fromEntries(P.tracks.map((tr, n) => [tr.id, n]));
    cand.sort((a, b) => order[a.track] - order[b.track]);
    let hit = null, mode = "move";
    for (const it of cand) {
      const b = selBox(it), hs = P.format.w / 400 * 14;
      if (sel.has(it.id) && [[b.x + b.w, b.y + b.h], [b.x, b.y], [b.x + b.w, b.y], [b.x, b.y + b.h]].some(([hx, hy]) => Math.abs(x - hx) < hs && Math.abs(y - hy) < hs)) { hit = it; mode = "scale"; break }
      if (x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) { hit = it; break }
    }
    if (!hit) { sel.clear(); renderTL(); renderInsp(); draw(); return }
    if (!sel.has(hit.id)) { sel = new Set([hit.id]); renderTL(); renderInsp() }
    const W = P.format.w, H = P.format.h, x0 = +hit.x || 0, y0 = hit.type === "caption" ? +(hit.y ?? 0.72) : +hit.y || 0, s0 = +hit.scale || 1;
    const b0 = selBox(hit), c0 = [b0.x + b0.w / 2, b0.y + b0.h / 2], d0 = Math.hypot(x - c0[0], y - c0[1]) || 1;
    let pushed = false;
    canvas.setPointerCapture(e.pointerId);
    canvas.onpointermove = ev => {
      const [nx, ny] = toC(ev);
      if (!pushed) { undoS.push(snapshot()); redoS = []; pushed = true }
      if (mode === "move") {
        let vx = x0 + (nx - x) / W, vy = y0 + (ny - y) / H;
        if (hit.type !== "caption" && Math.abs(vx) < 0.012) vx = 0;               // gruda no centro
        if (hit.type !== "caption" && Math.abs(vy) < 0.012) vy = 0;
        hit.x = +vx.toFixed(4); hit.y = +vy.toFixed(4);
      } else hit.scale = +clamp(s0 * Math.hypot(nx - c0[0], ny - c0[1]) / d0, 0.05, 8).toFixed(3);
      draw();
    };
    canvas.onpointerup = () => { canvas.onpointermove = canvas.onpointerup = null; if (pushed) changed(true) };
  };
  canvas.onwheel = e => {
    const it = [...sel].map(id => P.items.find(i => i.id === id)).find(i => i && i.type !== "audio"); if (!it) return;
    e.preventDefault(); commit(() => { it.scale = +clamp((+it.scale || 1) * (e.deltaY < 0 ? 1.04 : 1 / 1.04), 0.05, 8).toFixed(3) });
  };
}

/* ---------- linha do tempo ---------- */
const TRH = {video: 54, audio: 44, text: 34};
function renderTL() {
  if (!$("#lanes")) return;
  const dur = Math.max(total() + 10, 30), W = dur * pps;
  $("#tlheads").innerHTML = `<div class="rh"></div>` + P.tracks.map(tr => `<div class="tl-head" style="height:${TRH[tr.kind]}px">
    <span title="${esc(tr.name)}">${esc(tr.name)}</span>
    ${tr.kind !== "text" ? `<button class="${tr.muted ? "off" : ""}" onclick="Studio.trk('${tr.id}','muted')" title="${tr.muted ? "Ativar som" : "Silenciar faixa"}">${tr.muted ? "🔇" : "🔊"}</button>` : ""}
    ${tr.kind !== "audio" ? `<button class="${tr.hidden ? "off" : ""}" onclick="Studio.trk('${tr.id}','hidden')" title="${tr.hidden ? "Mostrar" : "Esconder faixa"}">${tr.hidden ? "◌" : "◉"}</button>` : ""}
    <button onclick="Studio.trackMenu('${tr.id}')" title="Mais">⋯</button></div>`).join("") +
    `<div style="padding:6px"><button class="btn sm ghost block" onclick="Studio.addTrack()">${IC.plus}Faixa</button></div>`;
  $("#lanes").style.width = W + "px";
  $("#lanes").innerHTML = `<div class="tl-ruler" id="ruler"><canvas id="rc"></canvas></div>` + P.tracks.map(tr => `<div class="tl-lane" data-t="${tr.id}" style="height:${TRH[tr.kind]}px">${
    P.items.filter(i => i.track === tr.id).map(itemHTML).join("")}</div>`).join("") + `<div class="tl-snap" id="snapl"></div><div class="tl-ph" id="ph"></div>`;
  const rc = $("#rc"), dpr = devicePixelRatio || 1; rc.width = W * dpr; rc.height = 26 * dpr; rc.style.width = W + "px"; rc.style.height = "26px";
  const g = rc.getContext("2d"); g.scale(dpr, dpr); g.fillStyle = getComputedStyle(document.body).getPropertyValue("--text-subtle") || "#888"; g.font = "10px system-ui";
  const step = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300].find(s => s * pps >= 70) || 600;
  for (let s = 0; s <= dur; s += step / 5) { const x = s * pps, major = Math.abs(s / step - Math.round(s / step)) < 1e-6; g.fillRect(x, major ? 14 : 20, 1, major ? 12 : 6); if (major) g.fillText(dur > 3600 ? fmt(s, 0) : `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`, x + 3, 11) }
  $$(".tl-item canvas.wv").forEach(drawWave);
  movePH();
}
function itemHTML(it) {
  const m = M[it.media] || {}, L = len(it), w = Math.max(4, L * pps), x = it.start * pps;
  let bg = "", name = "";
  if (it.type === "video" && m.strip) { const th = 48, tw = th * (m.width || 16) / (m.height || 9); bg = `background-image:url(/studio-media/${m.strip});background-size:${tw * m.strip_n}px ${th}px;background-position:${-((it.in / (m.strip_step * m.strip_n)) * tw * m.strip_n)}px 0`; name = m.name }
  else if (it.type === "image") { bg = m.thumb ? `background-image:url(/studio-media/${m.thumb});background-size:auto 100%` : ""; name = m.name }
  else if (it.type === "audio") name = m.name;
  else if (it.type === "text") name = "T  " + (it.text || "");
  else if (it.type === "caption") name = "Legenda · " + (CAPNAMES[it.style] || "") + ` · ${(it.words || []).length} palavras`;
  const fx = [+it.speed && +it.speed !== 1 ? `${+it.speed}×` : "", +it.volume === 0 && it.type === "video" ? "🔇" : "", it.fadein > 0 || it.fadeout > 0 ? "◢◣" : ""].filter(Boolean).join(" ");
  const wave = (it.type === "audio" || it.type === "video") && m.wave ? `<canvas class="wv" data-i="${it.id}" height="${it.type === "audio" ? 30 : 18}"></canvas>` : "";
  return `<div class="tl-item ${it.type} ${sel.has(it.id) ? "sel" : ""}" data-i="${it.id}" style="left:${x}px;width:${w}px;${bg}">
    <div class="h l"></div><div class="nm">${esc(name)}</div>${wave}${fx ? `<div class="fx">${fx}</div>` : ""}<div class="h r"></div></div>`;
}
const waveCache = {};
function drawWave(cv) {
  const it = P.items.find(i => i.id === cv.dataset.i), m = M[it?.media]; if (!it || !m?.wave) return;
  const pk = waveCache[m.id] || (waveCache[m.id] = Uint8Array.from(atob(m.wave), c => c.charCodeAt(0)));
  const w = Math.max(4, Math.min(16000, len(it) * pps)), h = +cv.getAttribute("height"); cv.width = w; cv.style.width = w + "px";
  const g = cv.getContext("2d"); g.fillStyle = it.type === "audio" ? "#ffffffc0" : "#ffffff80";
  const vol = clamp(+(it.volume ?? 1), 0, 2), sp = +it.speed || 1;
  for (let x = 0; x < w; x += 2) {
    const s = it.in + (x / pps) * sp, i = Math.floor(s * 25); const v = (pk[i] || 0) / 255 * Math.min(1.4, vol);
    const bh = Math.max(1, v * h); g.fillRect(x, h - bh, 1.5, bh);
  }
}
function movePH() { const ph = $("#ph"); if (ph) ph.style.left = T * pps + "px"; const tcode = $("#tcode"); if (tcode) tcode.textContent = `${tc(T)} / ${tc(total())}` }
function tlEvents() {
  const body = $("#tlbody"), lanes = $("#lanes");
  const tAt = e => (e.clientX - lanes.getBoundingClientRect().left) / pps;
  const g = $("#tlgrip");
  g.onpointerdown = e => { const y0 = e.clientY, h0 = $("#tl").offsetHeight; g.setPointerCapture(e.pointerId);
    g.onpointermove = ev => { const h = clamp(h0 - (ev.clientY - y0), 150, innerHeight * 0.75); $("#tl").style.height = h + "px"; fitCanvas() };
    g.onpointerup = () => { g.onpointermove = null; store.set("st.tlh", $("#tl").offsetHeight) } };
  lanes.onpointerdown = e => {
    const itEl = e.target.closest(".tl-item");
    if (!itEl) {   // régua ou vazio: mexe a agulha
      if (!e.target.closest(".tl-ruler")) { sel.clear(); renderTL(); renderInsp(); draw() }
      seek(tAt(e)); lanes.setPointerCapture(e.pointerId);
      lanes.onpointermove = ev => seek(tAt(ev)); lanes.onpointerup = () => { lanes.onpointermove = lanes.onpointerup = null };
      return;
    }
    const id = itEl.dataset.i, it = P.items.find(i => i.id === id);
    if (e.shiftKey || e.metaKey || e.ctrlKey) { sel.has(id) ? sel.delete(id) : sel.add(id) } else if (!sel.has(id)) sel = new Set([id]);
    $$(".tl-item").forEach(el => el.classList.toggle("sel", sel.has(el.dataset.i))); renderInsp(); draw();
    const mode = e.target.classList.contains("l") ? "l" : e.target.classList.contains("r") ? "r" : "move";
    const x0 = e.clientX, y0 = e.clientY, orig = JSON.parse(JSON.stringify(P.items.filter(i => sel.has(i.id)))), o = orig.find(i => i.id === id);
    const m = M[it.media] || {}; let pushed = false, moved = false;
    const edges = [0, T, ...P.items.filter(i => !sel.has(i.id)).flatMap(i => [i.start, end(i)])];
    const snapT = (t, ...alts) => { if (!snap) return [t, null]; const th = 8 / pps; let best = null;
      for (const a of [t, ...alts]) for (const ed of edges) { const d = ed - a; if (Math.abs(d) < th && (!best || Math.abs(d) < Math.abs(best[0]))) best = [d, ed] }
      return best ? [t + best[0], best[1]] : [t, null] };
    itEl.setPointerCapture(e.pointerId);
    itEl.onpointermove = ev => {
      const dx = (ev.clientX - x0) / pps; if (!moved && Math.abs(ev.clientX - x0) < 3 && Math.abs(ev.clientY - y0) < 3) return;
      moved = true; if (!pushed) { undoS.push(snapshot()); redoS = []; pushed = true }
      let sl = null;
      if (mode === "move") {
        const L = len(o); let [ns, s1] = snapT(Math.max(0, o.start + dx));
        const [ne, s2] = snapT(ns + L); if (s2 != null && s1 == null) { ns = ne - L; sl = s2 } else sl = s1;
        const d = Math.max(-Math.min(...orig.map(i => i.start)), ns - o.start);
        for (const oi of orig) P.items.find(i => i.id === oi.id).start = +(oi.start + d).toFixed(3);
        const lane = document.elementFromPoint(ev.clientX, ev.clientY)?.closest(".tl-lane");   // trocar de faixa
        if (lane && orig.length === 1 && lane.dataset.t !== it.track && fitsTrack(it, trackOf(lane.dataset.t))) it.track = lane.dataset.t;
      } else if (mode === "l") {
        let [ns, s] = snapT(o.start + dx); sl = s; const sp = +o.speed || 1;
        if (["text", "caption", "image"].includes(it.type)) { ns = clamp(ns, 0, o.start + len(o) - 0.1); it.dur = +(len(o) - (ns - o.start)).toFixed(3); it.start = +ns.toFixed(3) }
        else { const minS = o.start - o.in / sp; ns = clamp(ns, Math.max(0, minS), end(o) - 0.1); it.in = +(o.in + (ns - o.start) * sp).toFixed(3); it.start = +ns.toFixed(3) }
      } else {
        let [ne, s] = snapT(end(o) + dx); sl = s; const sp = +o.speed || 1;
        if (["text", "caption", "image"].includes(it.type)) it.dur = +Math.max(0.1, ne - o.start).toFixed(3);
        else it.out = +clamp(o.out + (ne - end(o)) * sp, o.in + 0.1, m.duration || 1e9).toFixed(3);
      }
      const snl = $("#snapl"); if (snl) { snl.style.display = sl != null ? "block" : "none"; if (sl != null) snl.style.left = sl * pps + "px" }
      renderTLItems(); draw();
    };
    itEl.onpointerup = () => { itEl.onpointermove = itEl.onpointerup = null; $("#snapl") && ($("#snapl").style.display = "none"); if (pushed) changed(true); else if (!moved && mode === "move") seekIfOutside(it) };
  };
  body.onwheel = e => { if (e.ctrlKey || e.metaKey) { e.preventDefault(); zoomAt(e.deltaY < 0 ? 1.15 : 1 / 1.15, e.clientX) } };
  lanes.ondragover = e => { e.preventDefault(); $$(".tl-lane").forEach(l => l.classList.toggle("drop", l === e.target.closest(".tl-lane"))) };
  lanes.ondragleave = () => $$(".tl-lane").forEach(l => l.classList.remove("drop"));
  lanes.ondrop = e => { e.preventDefault(); $$(".tl-lane").forEach(l => l.classList.remove("drop")); const mid = e.dataTransfer.getData("text/mid"); if (mid) addMedia(mid, Math.max(0, tAt(e)), e.target.closest(".tl-lane")?.dataset.t) };
}
function seekIfOutside(it) { if (T < it.start || T >= end(it)) seek(it.start) }
function renderTLItems() {   // redesenho rápido durante o arraste
  P.tracks.forEach(tr => { const lane = $(`.tl-lane[data-t="${tr.id}"]`); if (lane) { const keep = [...lane.children].filter(c => !c.classList.contains("tl-item")); lane.innerHTML = P.items.filter(i => i.track === tr.id).map(itemHTML).join(""); keep.forEach(k => lane.appendChild(k)) } });
  $$(".tl-item canvas.wv").forEach(drawWave);
}
function zoomAt(f, clientX) {
  const body = $("#tlbody"), lanes = $("#lanes"); const r = lanes.getBoundingClientRect();
  const t = clientX != null ? (clientX - r.left) / pps : T, off = clientX != null ? clientX - body.getBoundingClientRect().left - 132 : 200;
  pps = clamp(pps * f, 2, 600); renderTL(); body.scrollLeft = t * pps - off;
}

/* ---------- operações ---------- */
function addItem(it, select = true) { P.items.push(it); if (select) sel = new Set([it.id]) }
function freeTrack(kind, start, L, pref) {
  const cands = P.tracks.filter(t => t.kind === kind); if (pref && cands.find(t => t.id === pref)) cands.unshift(cands.find(t => t.id === pref));
  const ok = tr => !P.items.some(i => i.track === tr.id && i.start < start + L - 0.01 && end(i) > start + 0.01);
  const free = cands.find(ok);
  if (free) return free.id;
  // nenhuma faixa livre nesse trecho: cria outra (em cima das do mesmo tipo; áudio embaixo)
  const n = P.tracks.filter(t => t.kind === kind).length + 1, base = cands[0];
  const t = {id: "t_" + Math.random().toString(36).slice(2, 8), kind, name: {video: "Vídeo", audio: "Áudio", text: "Texto"}[kind] + " " + n};
  if (kind === "audio") t.role = base?.role || "voice";
  const idx = kind === "audio" ? P.tracks.indexOf(base) + 1 : Math.max(0, P.tracks.findIndex(x => x.kind === kind));
  P.tracks.splice(idx < 0 ? P.tracks.length : idx, 0, t);
  return t.id;
}
async function addMedia(mid, at, trackId) {
  const m = M[mid]; if (!m) return;
  if (m.status === "preparando") toast("A mídia ainda está sendo preparada; a prévia pode demorar alguns segundos");
  const kind = m.kind === "audio" ? "audio" : "video";
  let tr = trackOf(trackId); if (!tr || tr.kind !== kind) tr = null;
  const L = m.kind === "image" ? 5 : m.duration || 5;
  if (at == null) {   // sem posição: no fim da faixa principal (vídeo) ou na agulha
    if (kind === "video" && !P.items.some(i => i.track === "t_v1")) at = 0;
    else at = kind === "video" && !tr ? Math.max(0, ...P.items.filter(i => i.track === "t_v1").map(end)) : T;
  }
  const role = /narra/i.test(m.name) ? "voice" : null;
  const tid = tr?.id || freeTrack(kind, at, L, kind === "video" ? "t_v1" : role === "voice" ? "t_voz" : P.tracks.find(t => t.role === "voice")?.id);
  const it = {id: uid(), track: tid, type: m.kind, media: mid, start: +at.toFixed(3), in: 0, out: m.kind === "image" ? 5 : m.duration, speed: 1, volume: 1, x: 0, y: 0, scale: 1, fit: "cover", opacity: 1};
  if (m.kind === "image") { it.dur = 5; it.anim = "kenburns" }
  commit(() => addItem(it));
  return it;
}
function split() {
  const t = T, targets = (sel.size ? P.items.filter(i => sel.has(i.id)) : P.items).filter(i => i.start < t - 0.02 && end(i) > t + 0.02);
  if (!targets.length) return toast("Ponha a agulha em cima de um item para dividir");
  commit(() => { for (const it of targets) {
    const b = JSON.parse(JSON.stringify(it)); b.id = uid(); const cut = t - it.start;
    if (["text", "caption", "image"].includes(it.type)) { it.dur = +cut.toFixed(3); b.start = +t.toFixed(3); b.dur = +(len(b) - cut).toFixed(3) }
    else { const sp = +it.speed || 1, src = it.in + cut * sp; b.in = +src.toFixed(3); it.out = +src.toFixed(3); b.start = +t.toFixed(3); it.fadeout = 0; b.fadein = 0 }
    P.items.push(b); delete it._ch; sel.add(b.id);
  } });
}
function del(ripple) {
  if (!sel.size) return;
  commit(() => {
    const gone = P.items.filter(i => sel.has(i.id));
    P.items = P.items.filter(i => !sel.has(i.id));
    if (ripple) for (const g of gone.sort((a, b) => b.start - a.start)) { const L = len(g); P.items.forEach(i => { if (i.track === g.track && i.start >= end(g) - 0.01) i.start = +(i.start - L).toFixed(3) }) }
    sel.clear();
  });
}
function dup() {
  if (!sel.size) return;
  commit(() => { const nw = []; for (const it of P.items.filter(i => sel.has(i.id))) { const b = JSON.parse(JSON.stringify(it)); b.id = uid(); delete b._ch; b.start = +end(it).toFixed(3); b.track = freeTrack(trackOf(it.track).kind, b.start, len(b), it.track); nw.push(b) } P.items.push(...nw); sel = new Set(nw.map(b => b.id)) });
}
function selected() { return P.items.find(i => sel.has(i.id)) }

/* corte por texto / silêncios: troca um item por vários trechos (mantém a ordem, fecha os buracos) */
function keepRanges(it, ranges) {
  const sp = +it.speed || 1, L0 = len(it);
  const parts = ranges.filter(([a, b]) => b - a > 0.05).map(([a, b]) => ({...JSON.parse(JSON.stringify(it)), id: uid(), in: +a.toFixed(3), out: +b.toFixed(3), fadein: 0, fadeout: 0}));
  if (!parts.length) return toast("Isso apagaria tudo");
  let t = it.start; parts.forEach(p => { p.start = +t.toFixed(3); t += (p.out - p.in) / sp });
  const removed = L0 - (t - it.start), oldEnd = it.start + L0;
  // tempo antigo da linha do tempo → tempo novo (null = caiu num trecho cortado)
  const map = x => {
    if (x < it.start + 0.001) return x;
    if (x >= oldEnd - 0.001) return x - removed;
    const s = it.in + (x - it.start) * sp, p = parts.find(p => s >= p.in - 0.001 && s <= p.out + 0.001);
    return p ? p.start + (s - p.in) / sp : null;
  };
  P.items = P.items.filter(i => i.id !== it.id);
  for (const i of P.items) {
    if (i.type === "caption" && i.words?.length && end(i) > it.start && i.start < oldEnd + 0.5) {
      // legenda: cada palavra acompanha o corte; as que estavam no trecho cortado saem
      i.words = i.words.map(w => { const s = map(w.s), e = map(Math.max(w.s, w.e - 0.001)); return s == null || e == null ? null : {...w, s: +s.toFixed(3), e: +Math.max(s + 0.04, e).toFixed(3)} }).filter(Boolean);
      const ns = map(i.start) ?? i.start, ne = map(end(i)) ?? end(i) - removed;
      i.start = +ns.toFixed(3); i.dur = +Math.max(0.1, ne - ns).toFixed(3); delete i._ch;
    } else if (i.start >= oldEnd - 0.01) i.start = +(i.start - removed).toFixed(3);   // tudo depois anda junto
  }
  P.items.push(...parts); sel = new Set(parts.map(p => p.id));
  return removed;
}
async function silences() {
  const it = selected();
  if (!it || !["video", "audio"].includes(it.type)) return toast("Selecione um vídeo ou áudio com fala");
  const ws = await words(it.media);
  if (!ws.length) return txMissing(it);
  modal(`<h3>Tirar silêncios</h3><p class="hint">Remove pausas e hesitações (hã, éé…) do item selecionado. As partes seguintes da faixa andam para trás.</p>
    <div class="field" style="margin-top:10px">Cortar pausas maiores que
      <div class="seg2 insp" id="gapseg">${[["0.3", "0,3 s (bem rápido)"], ["0.5", "0,5 s"], ["0.8", "0,8 s"], ["1.2", "1,2 s (leve)"]].map(([v, n]) => `<button class="${v === "0.5" ? "on" : ""}" data-v="${v}" onclick="$$('#gapseg button').forEach(b=>b.classList.toggle('on',b===this))">${n}</button>`).join("")}</div></div>
    <label class="switch" style="margin-top:12px"><input type="checkbox" id="fillok" checked><i></i>Tirar hesitações (hã, hum, éé)</label>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px"><button class="btn" onclick="closeModal()">Cancelar</button><button class="btn pri" onclick="Studio._silApply()">Aplicar</button></div>`);
}
async function silApply() {
  const it = selected(); const gap = +($("#gapseg .on")?.dataset.v || 0.5), fill = $("#fillok").checked; closeModal();
  const ws = (await words(it.media)).filter(w => w.e > it.in && w.s < it.out && !(fill && FILLER.test(w.w.trim())));
  if (!ws.length) return toast("Não achei fala nesse trecho");
  const r = []; let s = Math.max(it.in, ws[0].s - 0.1), e = ws[0].e;
  for (const w of ws.slice(1)) { if (w.s - e > gap) { r.push([s, Math.min(it.out, e + 0.15)]); s = Math.max(it.in, w.s - 0.1) } e = Math.max(e, w.e) }
  r.push([s, Math.min(it.out, e + 0.15)]);
  const merged = []; for (const x of r) { if (merged.length && x[0] <= merged[merged.length - 1][1] + 0.02) merged[merged.length - 1][1] = x[1]; else merged.push([...x]) }
  if (merged[0][0] - it.in < 0.3) merged[0][0] = it.in; if (it.out - merged[merged.length - 1][1] < 0.3) merged[merged.length - 1][1] = it.out;
  let removed = 0; commit(() => { removed = keepRanges(it, merged) || 0 });
  toast(`Tirei ${removed.toFixed(1).replace(".", ",")} s de silêncio em ${merged.length} trechos`);
}
function txMissing(it) {
  const m = M[it.media];
  if (m?.tx === "transcrevendo" || m?.tx === "na fila") return toast("Ainda transcrevendo essa mídia… tente em alguns segundos");
  if (!m?.has_audio) return toast("Essa mídia não tem áudio");
  api(`/api/studio/media/${m.id}/transcribe`, {method: "POST"}).then(() => { m.tx = "na fila"; toast("Transcrevendo… tente de novo em instantes") }).catch(e => toast(e.message));
}
async function textEdit() {
  const it = selected();
  if (!it || !["video", "audio"].includes(it.type)) return toast("Selecione um vídeo ou áudio com fala");
  const all = await words(it.media); if (!all.length) return txMissing(it);
  const ws = all.map((w, n) => ({...w, n})).filter(w => w.e > it.in + 0.02 && w.s < it.out - 0.02);
  if (!ws.length) return toast("Não achei fala nesse trecho");
  const cut = new Set(); let anchor = null;
  const html = () => ws.map((w, k) => { const g = k ? w.s - ws[k - 1].e : 0; return (g > 0.6 ? `<i class="gap ${cut.has("g" + k) ? "cut" : ""}" data-g="${k}">${g.toFixed(1).replace(".", ",")}s</i>` : "") +
    `<span data-k="${k}" class="${cut.has(k) ? "cut" : ""} ${FILLER.test(w.w.trim()) ? "fill" : ""}">${esc(w.w)}</span>` }).join(" ");
  modal(`<h3>Editar pelo texto</h3><p class="hint">Clique nas palavras (ou nas pausas cinzas) que quer tirar. Shift+clique marca um trecho inteiro. Laranja = hesitação.</p>
    <div style="display:flex;gap:6px;margin:8px 0"><button class="btn sm" id="te-fill">Marcar hesitações</button><button class="btn sm" id="te-gaps">Marcar pausas longas</button><button class="btn sm ghost" id="te-clear">Limpar</button><span class="hint" id="te-n" style="margin-left:auto;align-self:center"></span></div>
    <div class="words surface" id="te-w">${html()}</div>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" onclick="closeModal()">Cancelar</button><button class="btn pri" id="te-ok">Cortar o que está riscado</button></div>`);
  $("#mbox").style.maxWidth = "820px";
  const upd = () => { $("#te-w").innerHTML = html(); const n = [...cut].filter(x => typeof x === "number").length; $("#te-n").textContent = n ? `${n} palavra(s) marcadas` : "" };
  $("#te-w").onclick = e => {
    const s = e.target.closest("span[data-k]"), g = e.target.closest("i[data-g]");
    if (g) { const key = "g" + g.dataset.g; cut.has(key) ? cut.delete(key) : cut.add(key); return upd() }
    if (!s) return; const k = +s.dataset.k;
    if (e.shiftKey && anchor != null) { const [a, b] = [Math.min(anchor, k), Math.max(anchor, k)]; const on = !cut.has(k); for (let x = a; x <= b; x++) on ? cut.add(x) : cut.delete(x) }
    else cut.has(k) ? cut.delete(k) : cut.add(k);
    anchor = k; upd();
  };
  $("#te-fill").onclick = () => { ws.forEach((w, k) => FILLER.test(w.w.trim()) && cut.add(k)); upd() };
  $("#te-gaps").onclick = () => { ws.forEach((w, k) => k && w.s - ws[k - 1].e > 0.6 && cut.add("g" + k)); upd() };
  $("#te-clear").onclick = () => { cut.clear(); upd() };
  $("#te-ok").onclick = () => {
    const rm = [];   // trechos da fonte a remover
    ws.forEach((w, k) => { if (cut.has(k)) rm.push([k ? Math.max(ws[k - 1].e, w.s - 0.04) : Math.max(it.in, w.s - 0.04), w.e + 0.02]) });
    ws.forEach((w, k) => { if (cut.has("g" + k)) rm.push([ws[k - 1].e + 0.15, w.s - 0.1]) });
    if (!rm.length) return closeModal();
    rm.sort((a, b) => a[0] - b[0]);
    const keep = []; let c = it.in;
    for (const [a, b] of rm) { if (a > c) keep.push([c, a]); c = Math.max(c, b) }
    if (c < it.out) keep.push([c, it.out]);
    closeModal(); let removed = 0; commit(() => { removed = keepRanges(it, keep) || 0 });
    toast(`Cortei ${removed.toFixed(1).replace(".", ",")} s`);
  };
  upd();
}

/* legendas automáticas: palavras de todos os vídeos/áudios com fala, no tempo da linha do tempo */
async function autoCaptions(style) {
  const src = P.items.filter(i => ["video", "audio"].includes(i.type) && !trackOf(i.track)?.muted && +(i.volume ?? 1) > 0 && M[i.media]?.has_audio && trackOf(i.track)?.role !== "music" && trackOf(i.track)?.role !== "sfx");
  if (!src.length) return toast("Ponha um vídeo ou narração com fala na linha do tempo");
  const pend = src.filter(i => !M[i.media].words_n && M[i.media].tx !== "pronto");
  if (pend.length) { pend.forEach(i => txMissing(i)); return toast("Transcrevendo as mídias… clique de novo em alguns segundos") }
  let out = [];
  for (const it of src) { const sp = +it.speed || 1; for (const w of await words(it.media)) if (w.s >= it.in - 0.05 && w.e <= it.out + 0.05) out.push({w: w.w, s: +(it.start + (w.s - it.in) / sp).toFixed(3), e: +(it.start + (w.e - it.in) / sp).toFixed(3)}) }
  out.sort((a, b) => a.s - b.s);
  out = out.filter((w, i) => !i || w.s >= out[i - 1].s + 0.01 || w.w !== out[i - 1].w);
  if (!out.length) return toast("Não achei fala nos itens");
  commit(() => {
    P.items = P.items.filter(i => i.type !== "caption" || !i.auto);
    let tr = P.tracks.find(t => t.role === "captions")?.id;
    if (!tr) { tr = "t_cap" + Math.random().toString(36).slice(2, 6); P.tracks.unshift({id: tr, kind: "text", name: "Legenda", role: "captions"}) }
    P.items = P.items.filter(i => !(i.track === tr && i.type === "caption"));
    const s = Math.max(0, out[0].s - 0.05);
    addItem({id: uid(), track: tr, type: "caption", auto: true, start: +s.toFixed(3), dur: +(out[out.length - 1].e + 0.3 - s).toFixed(3), style: style || "classico", y: P.format.h > P.format.w ? 0.70 : 0.82, x: 0, scale: 1, words: out});
  });
  toast(`Legenda com ${out.length} palavras criada`);
}

/* ---------- painel esquerdo ---------- */
function renderLeft() {
  const el = $("#lpane"); if (!el) return;
  if (tab === "media") {
    const ms = Object.values(M).sort((a, b) => b.created - a.created);
    el.innerHTML = `<label class="btn pri block">${I.upload}Enviar arquivos<input type="file" multiple hidden accept="video/*,audio/*,image/*" onchange="Studio.upload(this.files)"></label>
      <button class="btn block" onclick="Studio.fromCortes()">${I.film}Trazer um corte pronto</button>
      <div class="hint">Arraste para a linha do tempo ou clique para pôr no fim. Arquivos podem ser soltos em qualquer lugar.</div>
      <div class="mgrid">${ms.map(m => `<div class="mcard" draggable="true" ondragstart="event.dataTransfer.setData('text/mid','${m.id}')" onclick="Studio.add('${m.id}')" title="${esc(m.name)}">
        ${m.thumb ? `<img src="/studio-media/${m.thumb}" loading="lazy" alt="">` : `<div class="au">${m.kind === "audio" ? "♪" : m.status === "preparando" ? "…" : "▦"}</div>`}
        ${m.kind !== "image" ? `<span class="du">${dur(m.duration || 0)}</span>` : ""}
        ${m.status === "preparando" ? `<span class="tx">preparando…</span>` : m.status === "erro" ? `<span class="tx" style="background:var(--danger)">erro</span>` : m.tx === "transcrevendo" || m.tx === "na fila" ? `<span class="tx">transcrevendo…</span>` : ""}
        <span class="lb">${esc(m.name)}</span><button class="rm" onclick="event.stopPropagation();Studio.rmMedia('${m.id}')" title="Tirar da biblioteca">×</button></div>`).join("")}</div>`;
  } else if (tab === "texto") {
    const T0 = TEXT_TPL;
    el.innerHTML = `<div class="hint">Clique para pôr na agulha. Depois edite à direita e arraste na prévia.</div>` +
      T0.map(([n, o], k) => `<div class="tpl" onclick="Studio.addText(${k})"><div style="font:${(FONTMAP[o.font] || [, 900])[1]} 19px '${(FONTMAP[o.font] || ["MontserratV"])[0]}';color:${o.box ? o.color : o.color};${o.box ? `background:${o.box_color};display:inline-block;padding:3px 10px;border-radius:8px` : `-webkit-text-stroke:${o.stroke ? 1 : 0}px #000`}">${esc(o.text)}</div><div class="hint" style="margin-top:4px">${n}</div></div>`).join("");
  } else if (tab === "legenda") {
    el.innerHTML = `<div class="hint">Transcreve a fala de todos os vídeos e narrações da linha do tempo e cria a legenda palavra por palavra (a mesma dos cortes).</div>
      ${Object.entries(CAPNAMES).map(([k, n]) => `<button class="tpl" style="text-align:left" onclick="Studio.captions('${k}')"><b style="font:${CAPSTYLES[k].font[1]} 18px '${CAPSTYLES[k].font[0]}';color:${CAPSTYLES[k].fill};${CAPSTYLES[k].stroke ? "-webkit-text-stroke:1px #000" : ""}">${CAPSTYLES[k].upper ? "OLHA SÓ " : "Olha só "}<span style="color:${CAPSTYLES[k].active};${k === "verde" ? "background:#23c85a;padding:0 4px;border-radius:4px" : ""}">${CAPSTYLES[k].upper ? "ISSO" : "isso"}</span></b><div class="hint" style="margin-top:3px">${n}</div></button>`).join("")}
      <div class="hint">Para corrigir uma palavra: selecione a legenda na linha do tempo e edite o texto à direita.</div>`;
  } else if (tab === "voz") renderVozPane(el);
  else if (tab === "audio") {
    el.innerHTML = `<h4 style="margin:0">Efeitos sonoros</h4><div class="hint">Gerados pelo app (sem direitos autorais). Entram na agulha.</div>
      <div class="mgrid">${[["whoosh", "Whoosh"], ["swish", "Swish"], ["pop", "Pop"], ["boom", "Impacto"], ["ding", "Ding"]].map(([k, n]) => `<button class="btn" onclick="Studio.sfx('${k}')">${n}</button>`).join("")}</div>
      <h4 style="margin:10px 0 0">Música</h4><div class="hint">Envie músicas livres de direitos (ex.: Biblioteca de Áudio do YouTube). Vão para a faixa Música, que abaixa sozinha quando alguém fala.</div>
      <label class="btn block">${IC.music}Enviar música<input type="file" accept="audio/*" hidden onchange="Studio.upload(this.files,'music')"></label>
      <label class="switch" style="margin-top:6px"><input type="checkbox" ${P.duck !== false ? "checked" : ""} onchange="Studio.setP('duck',this.checked)"><i></i>Abaixar a música quando houver fala</label>
      <div class="field" style="margin-top:6px">Volume final (padrão das redes)<select onchange="Studio.setP('loudness',+this.value)">${[[-14, "-14 LUFS · TikTok/YouTube/Reels"], [-16, "-16 LUFS · podcast"], [-11, "-11 LUFS · bem alto"]].map(([v, n]) => `<option value="${v}" ${(P.loudness ?? -14) == v ? "selected" : ""}>${n}</option>`).join("")}</select></div>`;
  }
}
let vozV = null, vozJ = [];
async function renderVozPane(el) {
  if (!vozV) { try { vozV = await api("/api/voz/voices") } catch { vozV = {voices: []} } }
  try { vozJ = (await api("/api/voz/jobs")).filter(j => j.project === P.id) } catch {}
  const ready = vozV.voices.filter(v => (v.status || "pronta") === "pronta"), vo = store.get("st.voice", ready[0]?.id);
  el.innerHTML = `<div class="hint">Escreva o roteiro: a IA narra no Mac e a narração entra na faixa Narração, já com o tempo de cada palavra para a legenda.</div>
    ${ready.length ? `<select id="svv" onchange="store.set('st.voice',this.value)">${ready.map(v => `<option value="${v.id}" ${v.id === vo ? "selected" : ""}>${esc(v.name)}</option>`).join("")}</select>` : `<div class="hint" style="color:var(--danger)">Nenhuma voz criada ainda. <a href="#voz">Criar uma voz</a></div>`}
    <textarea id="svt" rows="7" placeholder="Roteiro da narração…" style="width:100%"></textarea>
    <button class="btn pri block" onclick="Studio.speak()" ${ready.length ? "" : "disabled"}>${IC.mic}Gerar e pôr na agulha</button>
    <a class="hint" href="#voz">Gerenciar vozes e clonar a sua →</a>
    <div style="display:flex;flex-direction:column;gap:6px">${vozJ.map(j => `<div class="surface" style="padding:8px 10px;font-size:12.5px"><b style="display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${esc(j.title)}</b>
      ${["na fila", "gerando", "finalizando"].includes(j.status) ? `<span class="hint">${j.status} ${Math.round((j.progress || 0) * 100)}%</span>` : j.status === "erro" ? `<span style="color:var(--danger)">${esc(j.error || "erro")}</span>` :
      `<span class="hint">${dur(j.duration || 0)}</span> ${j.added ? `<span class="hint">· na linha do tempo</span>` : `<button class="btn sm" onclick="Studio.addVoz('${j.id}')">Adicionar</button>`}`}</div>`).join("")}</div>`;
}

/* ---------- inspetor (direita) ---------- */
function rng(label, key, min, max, step, val, fmtv = v => v) {
  return `<div class="row"><span>${label}</span><input type="range" min="${min}" max="${max}" step="${step}" value="${val}" oninput="Studio.prop('${key}',+this.value,true);this.parentNode.querySelector('.v').textContent=(${fmtv.toString()})(+this.value)" onchange="Studio.prop('${key}',+this.value)"><span class="v">${fmtv(val)}</span></div>`;
}
function segs(key, opts, val) { return `<div class="seg2">${opts.map(([v, n]) => `<button class="${String(val) === String(v) ? "on" : ""}" onclick="Studio.prop('${key}',${typeof v === "string" ? `'${v}'` : v})">${n}</button>`).join("")}</div>` }
function renderInsp() {
  const el = $("#rpane"); if (!el) return;
  const its = P.items.filter(i => sel.has(i.id));
  if (its.length !== 1) {
    el.innerHTML = its.length > 1 ? `<div class="hint">${its.length} itens selecionados. Arraste para mover juntos, Delete apaga.</div>` : `
      <h4>Projeto</h4>
      <div class="row"><span>Fundo</span><input type="color" value="${P.bg || "#000000"}" onchange="Studio.setP('bg',this.value)"><span></span></div>
      <div class="row"><span>Quadros/s</span><select onchange="Studio.fps(+this.value)">${[24, 30, 60].map(f => `<option ${P.format.fps == f ? "selected" : ""}>${f}</option>`).join("")}</select><span></span></div>
      <div class="hint" style="margin-top:8px">Duração: <b>${dur(total())}</b> (${total().toFixed(1).replace(".", ",")} s)${P.format.h > P.format.w ? (total() >= 61 ? ` · <span style="color:var(--success)">monetizável</span>` : ` · abaixo de 61 s (o TikTok só paga acima de 1 min)`) : ""}</div>
      <h4 style="margin-top:14px">Dicas</h4><div class="hint" style="line-height:1.7">Espaço toca/pausa · S divide · Delete apaga (⇧ fecha o buraco) · ⌘D duplica · ⌘C/⌘V copia · ←/→ quadro a quadro · ⌘+roda dá zoom · arraste na prévia para mover, a alça do canto muda o tamanho.</div>`;
    return;
  }
  const it = its[0], m = M[it.media] || {}, pc = v => Math.round(v * 100) + "%";
  let h = `<div style="display:flex;align-items:center;gap:6px"><b style="flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${esc(it.type === "text" ? "Texto" : it.type === "caption" ? "Legenda" : m.name || "")}</b>
    <button class="btn sm icon ghost" onclick="Studio.del()" title="Apagar">${I.trash}</button></div>`;
  if (it.type === "text") {
    h += `<textarea rows="3" style="width:100%" oninput="Studio.prop('text',this.value,true)" onchange="Studio.prop('text',this.value)">${esc(it.text || "")}</textarea>
      <div class="row"><span>Fonte</span><select onchange="Studio.prop('font',this.value)">${Object.keys(FONTMAP).map(f => `<option ${it.font === f ? "selected" : ""}>${f}</option>`).join("")}</select><span></span></div>
      ${rng("Tamanho", "size", 20, 260, 1, it.size || 90)}
      <div class="row"><span>Cor</span><input type="color" value="${it.color || "#ffffff"}" onchange="Studio.prop('color',this.value)"><span></span></div>
      ${rng("Contorno", "stroke", 0, 20, 1, it.stroke || 0)}
      <div class="row"><span>Cor contorno</span><input type="color" value="${it.stroke_color || "#000000"}" onchange="Studio.prop('stroke_color',this.value)"><span></span></div>
      <label class="switch" style="font-size:13px"><input type="checkbox" ${it.box ? "checked" : ""} onchange="Studio.prop('box',this.checked)"><i></i>Caixa atrás</label>
      ${it.box ? `<div class="row"><span>Cor caixa</span><input type="color" value="${it.box_color || "#000000"}" onchange="Studio.prop('box_color',this.value)"><span></span></div>` : ""}
      <label class="switch" style="font-size:13px"><input type="checkbox" ${it.shadow ? "checked" : ""} onchange="Studio.prop('shadow',this.checked)"><i></i>Sombra</label>
      <label class="switch" style="font-size:13px"><input type="checkbox" ${it.upper ? "checked" : ""} onchange="Studio.prop('upper',this.checked)"><i></i>MAIÚSCULAS</label>
      <h4>Alinhamento</h4>${segs("align", [["left", "Esq."], ["center", "Centro"], ["right", "Dir."]], it.align || "center")}
      <h4>Animação</h4>${segs("anim", [["pop", "Pop"], ["fade", "Surgir"], ["slide", "Subir"], ["typewriter", "Digitando"], ["none", "Nenhuma"]], it.anim || "pop")}
      <h4>Tempo</h4>${rng("Duração", "dur", 0.3, 30, 0.1, len(it), v => v.toFixed(1) + "s")}
      <h4>Posição</h4>${rng("Horizontal", "x", -0.5, 0.5, 0.005, +it.x || 0, pc)}${rng("Vertical", "y", -0.5, 0.5, 0.005, +it.y || 0, pc)}${rng("Opacidade", "opacity", 0, 1, 0.01, +(it.opacity ?? 1), pc)}`;
  } else if (it.type === "caption") {
    h += `<h4>Estilo</h4>${segs("style", Object.entries(CAPNAMES), it.style || "classico")}
      ${rng("Altura", "y", 0.05, 0.95, 0.005, +(it.y ?? 0.72), pc)}${rng("Tamanho", "scale", 0.5, 2, 0.01, +it.scale || 1, pc)}
      <h4>Texto (corrija palavras)</h4><textarea rows="8" style="width:100%;font-size:12.5px" onchange="Studio.capText(this.value)">${esc((it.words || []).map(w => w.w).join(" "))}</textarea>
      <div class="hint">Troque palavras mantendo a mesma quantidade (cada palavra guarda seu tempo). Se mudar a quantidade, o tempo é redistribuído.</div>`;
  } else {
    const isV = it.type === "video" || it.type === "image";
    if (isV) h += `<h4>Enquadramento</h4>${segs("fit", [["cover", "Preencher"], ["contain", "Caber inteiro"]], it.fit || "cover")}
      ${rng("Tamanho", "scale", 0.1, 4, 0.01, +it.scale || 1, pc)}${rng("Horizontal", "x", -1, 1, 0.005, +it.x || 0, pc)}${rng("Vertical", "y", -1, 1, 0.005, +it.y || 0, pc)}
      ${rng("Girar", "rot", -180, 180, 1, +it.rot || 0, v => v + "°")}${rng("Opacidade", "opacity", 0, 1, 0.01, +(it.opacity ?? 1), pc)}
      <div class="seg2"><button onclick="Studio.preset('full')">Tela cheia</button><button onclick="Studio.preset('pip')">Janela no canto</button><button onclick="Studio.preset('top')">Metade de cima</button><button onclick="Studio.preset('bottom')">Metade de baixo</button></div>`;
    if (it.type === "image") h += `<h4>Tempo e movimento</h4>${rng("Duração", "dur", 0.3, 60, 0.1, len(it), v => v.toFixed(1) + "s")}${segs("anim", [["kenburns", "Zoom lento"], ["none", "Parada"]], it.anim || "none")}`;
    if (it.type !== "image") {
      h += `<h4>Velocidade</h4>${segs("speed", [[0.5, "0,5×"], [0.75, "0,75×"], [1, "1×"], [1.25, "1,25×"], [1.5, "1,5×"], [2, "2×"], [4, "4×"]], +it.speed || 1)}`;
      if (m.has_audio) h += `<h4>Som</h4>${rng("Volume", "volume", 0, 2, 0.01, +(it.volume ?? 1), pc)}
        <label class="switch" style="font-size:13px"><input type="checkbox" ${it.voice_fx ? "checked" : ""} onchange="Studio.prop('voice_fx',this.checked)"><i></i>Voz de estúdio (no export)</label>
        <label class="switch" style="font-size:13px"><input type="checkbox" ${it.denoise ? "checked" : ""} onchange="Studio.prop('denoise',this.checked)"><i></i>Tirar ruído de fundo (no export)</label>`;
    }
    if (isV) h += `<h4>Cor</h4><div class="seg2">${COLOR_PRESETS.map(([n], k) => `<button onclick="Studio.look(${k})">${n}</button>`).join("")}</div>
      ${rng("Brilho", "bright", -0.5, 0.5, 0.01, +it.bright || 0, v => (v > 0 ? "+" : "") + Math.round(v * 100))}${rng("Contraste", "contrast", 0.5, 1.6, 0.01, +(it.contrast ?? 1), pc)}
      ${rng("Saturação", "sat", 0, 2, 0.01, +(it.sat ?? 1), pc)}${rng("Temperatura", "temp", -1, 1, 0.01, +it.temp || 0, v => v > 0.01 ? "quente" : v < -0.01 ? "fria" : "0")}
      <label class="switch" style="font-size:13px"><input type="checkbox" ${it.vignette ? "checked" : ""} onchange="Studio.prop('vignette',this.checked)"><i></i>Vinheta (bordas escuras)</label>
      <label class="switch" style="font-size:13px"><input type="checkbox" ${it.chroma ? "checked" : ""} onchange="Studio.prop('chroma',this.checked)"><i></i>Remover fundo verde</label>
      ${it.chroma ? `<div class="row"><span>Cor do fundo</span><input type="color" value="${it.chroma_color || "#00ff00"}" onchange="Studio.prop('chroma_color',this.value)"><span></span></div>${rng("Tolerância", "chroma_sim", 0.05, 0.7, 0.01, +it.chroma_sim || 0.32, pc)}` : ""}`;
    h += `<h4>Transição</h4>${rng("Entrar", "fadein", 0, 3, 0.05, +it.fadein || 0, v => v.toFixed(2) + "s")}${rng("Sair", "fadeout", 0, 3, 0.05, +it.fadeout || 0, v => v.toFixed(2) + "s")}`;
    if (m.has_audio && it.type !== "image") h += `<h4>Fala</h4><div class="seg2"><button onclick="Studio.textEdit()">Editar pelo texto</button><button onclick="Studio.silences()">Tirar silêncios</button></div>
      <div class="hint">${m.tx === "pronto" || m.words_n ? `Transcrito: ${m.words_n || (m.words || []).length} palavras` : m.tx === "erro" ? "Erro ao transcrever" : "Transcrevendo…"}</div>`;
    h += `<div class="hint" style="margin-top:8px">Trecho da fonte: ${fmt(it.in || 0)} → ${fmt(it.out || len(it))}</div>`;
  }
  el.innerHTML = h;
}

/* ---------- teclado ---------- */
function onKey(e) {
  if (!active || $("#modal").classList.contains("on")) return;
  const tag = (e.target.tagName || "").toLowerCase(); if (["input", "textarea", "select"].includes(tag)) return;
  const mod = e.metaKey || e.ctrlKey, k = e.key.toLowerCase();
  if (k === " ") { e.preventDefault(); playing ? stop() : play() }
  else if (mod && k === "z") { e.preventDefault(); e.shiftKey ? Studio.redo() : Studio.undo() }
  else if (mod && k === "y") { e.preventDefault(); Studio.redo() }
  else if (mod && k === "d") { e.preventDefault(); dup() }
  else if (mod && k === "c") { if (sel.size) { clipboard = JSON.parse(JSON.stringify(P.items.filter(i => sel.has(i.id)))); toast("Copiado") } }
  else if (mod && k === "v") { if (clipboard) { const t0 = Math.min(...clipboard.map(i => i.start)); commit(() => { const nw = clipboard.map(i => ({...JSON.parse(JSON.stringify(i)), id: uid(), start: +(T + i.start - t0).toFixed(3)})); nw.forEach(i => { i.track = freeTrack(trackOf(i.track)?.kind || "video", i.start, len(i), i.track) }); P.items.push(...nw); sel = new Set(nw.map(i => i.id)) }) } }
  else if (mod && k === "a") { e.preventDefault(); sel = new Set(P.items.map(i => i.id)); renderTL(); renderInsp(); draw() }
  else if (k === "s" || (mod && k === "b")) { e.preventDefault(); split() }
  else if (k === "delete" || k === "backspace") { e.preventDefault(); del(e.shiftKey) }
  else if (k === "arrowleft") { e.preventDefault(); seek(T - (e.shiftKey ? 1 : 1 / FPS())) }
  else if (k === "arrowright") { e.preventDefault(); seek(T + (e.shiftKey ? 1 : 1 / FPS())) }
  else if (k === "home") seek(0);
  else if (k === "end") seek(total());
  else if (k === "+" || k === "=") zoomAt(1.4);
  else if (k === "-") zoomAt(1 / 1.4);
  else if (k === "z" && !mod) Studio.fit();
  else if (k === "n") Studio.snap();
  else if (k === "escape") { sel.clear(); renderTL(); renderInsp(); draw() }
  else if (k === "j") seek(T - 5); else if (k === "l") seek(T + 5);
}

/* ---------- export ---------- */
async function exportBox() {
  await saveNow();
  const o = store.get("st.exp", {res: "1080", fps: P.format.fps || 30, quality: "alta"});
  const r = await api(`/api/studio/projects/${P.id}/render`);
  const vert = P.format.h > P.format.w, d = total();
  modal(`<h3>Exportar vídeo</h3>
    <div class="field">Resolução<div class="seg2 insp" id="xres">${[["720", "720p"], ["1080", "1080p"], ["1440", "1440p"], ["2160", "4K"]].map(([v, n]) => `<button class="${o.res === v ? "on" : ""}" data-v="${v}">${n}</button>`).join("")}</div></div>
    <div class="field" style="margin-top:10px">Quadros por segundo<div class="seg2 insp" id="xfps">${[24, 30, 60].map(v => `<button class="${o.fps == v ? "on" : ""}" data-v="${v}">${v}</button>`).join("")}</div></div>
    <div class="field" style="margin-top:10px">Qualidade<div class="seg2 insp" id="xq">${[["maxima", "Máxima"], ["alta", "Alta"], ["equilibrada", "Equilibrada"], ["leve", "Leve"]].map(([v, n]) => `<button class="${o.quality === v ? "on" : ""}" data-v="${v}">${n}</button>`).join("")}</div></div>
    <div class="hint" style="margin-top:10px">${dur(d)} · ${P.format.ratio}${vert && d < 61 ? ` · <span style="color:var(--danger)">abaixo de 61 s: não entra no padrão monetizável do Hub</span>` : ""}</div>
    <div id="xst" style="margin-top:12px"></div>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" onclick="closeModal()">Fechar</button><button class="btn pri" id="xgo">${I.dl}Renderizar</button></div>`);
  $$("#mbox .seg2").forEach(s => s.onclick = e => { const b = e.target.closest("button"); if (!b) return; $$("button", s).forEach(x => x.classList.toggle("on", x === b)) });
  const status = async () => {
    if (!$("#xst")) return;
    let st; try { st = await api(`/api/studio/projects/${P.id}/render`) } catch { return }
    const R = st.render || {}, run = ["na fila", "renderizando"].includes(R.status);
    $("#xst").innerHTML = (run ? `<div><b>${R.status}</b> ${Math.round((R.progress || 0) * 100)}%</div><div class="pbar" style="height:6px;border-radius:9px;background:var(--surface-3);overflow:hidden;margin-top:6px"><i style="display:block;height:100%;width:${Math.round((R.progress || 0) * 100)}%;background:var(--accent)"></i></div>` : R.status === "erro" ? `<div style="color:var(--danger)">${esc(R.error || "erro")}</div>` : "") +
      (st.exports || []).slice().reverse().slice(0, 4).map(x => `<div style="display:flex;gap:8px;align-items:center;margin-top:8px;font-size:13px"><span style="flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${esc(x.file)}</span><span class="hint">${x.w}×${x.h} · ${(x.size / 1048576).toFixed(1).replace(".", ",")} MB</span>
        <a class="btn sm" href="/studio-exports/${P.id}/${encodeURIComponent(x.file)}?dl=1">${I.dl}Baixar</a><a class="btn sm pri" href="#hub/novo?v=${encodeURIComponent("studio:" + P.id + ":" + x.file)}" onclick="closeModal()">Publicar</a></div>`).join("");
    $("#xgo").disabled = run;
    if (run && $("#modal").classList.contains("on")) setTimeout(status, 800);
  };
  $("#xgo").onclick = async () => {
    const res = $("#xres .on").dataset.v, fps = +$("#xfps .on").dataset.v, quality = $("#xq .on").dataset.v; store.set("st.exp", {res, fps, quality});
    try { await postJSON(`/api/studio/projects/${P.id}/render`, {res: +res, fps, quality}); status() } catch (e) { toast(e.message) }
  };
  status();
}

/* ---------- atualizações do servidor (mídia sendo preparada, narrações) ---------- */
async function poll() {
  clearTimeout(pollT); if (!active || !P) return;
  const busy = Object.values(M).some(m => m.status === "preparando" || ["transcrevendo", "na fila"].includes(m.tx));
  let changedM = false;
  if (busy) { const before = JSON.stringify(Object.values(M).map(m => [m.status, m.tx, m.proxy])); await loadMedia(); changedM = before !== JSON.stringify(Object.values(M).map(m => [m.status, m.tx, m.proxy])) }
  let vbusy = false;
  try {
    const js = (await api("/api/voz/jobs")).filter(j => j.project === P.id);
    vbusy = js.some(j => ["na fila", "gerando", "finalizando"].includes(j.status));
    for (const j of js) if (j.status === "pronto" && !store.get("st.added." + j.id) && store.get("st.auto." + j.id) != null) await addVoz(j.id, store.get("st.auto." + j.id));
    if (tab === "voz" && JSON.stringify(js.map(j => [j.status, j.progress])) !== JSON.stringify(vozJ.map(j => [j.status, j.progress]))) renderLeft();
  } catch {}
  if (changedM) { if (tab === "media") renderLeft(); renderTL(); renderInsp(); draw() }
  pollT = setTimeout(poll, busy || vbusy ? 1500 : 5000);
}
async function addVoz(jid, at) {
  store.set("st.added." + jid, 1);
  const m = await postJSON("/api/studio/media/import", {from: "voz", job: jid});
  M[m.id] = m; m.words = (await api("/api/studio/media/" + m.id)).words; m.words_n = m.words?.length;
  const tr = P.tracks.find(t => t.role === "voice")?.id || freeTrack("audio", at ?? T, m.duration);
  const it = {id: uid(), track: freeTrack("audio", at ?? T, m.duration, tr), type: "audio", media: m.id, start: +(at ?? T).toFixed(3), in: 0, out: m.duration, speed: 1, volume: 1};
  commit(() => addItem(it)); renderLeft(); toast("Narração adicionada");
}

window.Studio = {route, leave,
  async create(ratio) { const p = await postJSON("/api/studio/projects", {name: "Projeto " + new Date().toLocaleDateString("pt-BR"), ratio}); location.hash = "estudio/" + p.id },
  async delProject(id) { if (!confirm("Apagar esse projeto e as exportações dele? A mídia continua na biblioteca.")) return; await api("/api/studio/projects/" + id, {method: "DELETE"}); route("estudio") },
  rename(v) { P.name = v.trim() || "Projeto sem nome"; document.title = P.name + " · Editor"; changed(false) },
  ratio(r) { const F = {"9:16": [1080, 1920], "16:9": [1920, 1080], "1:1": [1080, 1080], "4:5": [1080, 1350]}[r]; commit(() => { P.format = {...P.format, w: F[0], h: F[1], ratio: r} }); canvas.width = F[0]; canvas.height = F[1]; fitCanvas(); draw() },
  fps(f) { commit(() => { P.format.fps = f }, false) },
  setP(k, v) { commit(() => { P[k] = v }, k === "bg") },
  undo() { if (!undoS.length) return; redoS.push(snapshot()); restore(undoS.pop()); changed() },
  redo() { if (!redoS.length) return; undoS.push(snapshot()); restore(redoS.pop()); changed() },
  tab(k) { tab = k; $$(".se-tabs button").forEach((b, n) => b.classList.toggle("on", ["media", "texto", "legenda", "voz", "audio"][n] === k)); renderLeft() },
  toggle() { playing ? stop() : play() }, seek, step(d) { seek(T + d / FPS()) },
  split, del, dup, silences, textEdit, _silApply: silApply,
  snap() { snap = !snap; const b = $("#snapb"); if (b) b.style.color = snap ? "var(--accent-text)" : ""; toast(snap ? "Ímã ligado" : "Ímã desligado") },
  zoom(f) { zoomAt(f) },
  fit() { const w = $("#tlbody").clientWidth - 160; pps = clamp(w / Math.max(5, total() + 2), 2, 600); renderTL(); $("#tlbody").scrollLeft = 0 },
  add(mid) { addMedia(mid) },
  async upload(files, role) {
    if (!files?.length) return; const fd = new FormData(); [...files].forEach(f => fd.append("files", f));
    toast(`Enviando ${files.length} arquivo(s)…`);
    try { const ms = await api("/api/studio/media", {method: "POST", body: fd}); ms.forEach(m => M[m.id] = m); renderLeft(); poll();
      if (role === "music") for (const m of ms) { const tr = P.tracks.find(t => t.role === "music")?.id; commit(() => addItem({id: uid(), track: tr, type: "audio", media: m.id, start: 0, in: 0, out: m.duration, speed: 1, volume: 0.35, fadein: 0.5, fadeout: 2})) }
      else if (P.items.length === 0 && ms.length === 1) addMedia(ms[0].id, 0);
    } catch (e) { toast(e.message) }
  },
  async rmMedia(mid) { if (P.items.some(i => i.media === mid)) return toast("Essa mídia está na linha do tempo: tire de lá primeiro"); if (!confirm("Tirar da biblioteca?")) return; await api("/api/studio/media/" + mid, {method: "DELETE"}); delete M[mid]; renderLeft() },
  async fromCortes() {
    let vs = []; try { vs = await api("/api/hub/videos") } catch {}
    modal(`<h3>Trazer um corte pronto</h3><div class="mgrid" style="grid-template-columns:repeat(auto-fill,minmax(110px,1fr));max-height:60vh;overflow:auto">${vs.map((v, n) => `<div class="mcard" style="aspect-ratio:9/16" onclick="Studio._imp(${n})"><img src="${v.thumb}" alt=""><span class="du">${dur(v.duration)}</span><span class="lb">${esc(v.title)}</span></div>`).join("") || `<div class="hint">Nenhum corte renderizado ainda.</div>`}</div>`);
    Studio._vs = vs;
  },
  async _imp(n) { const v = Studio._vs[n]; closeModal(); toast("Importando…"); try { const m = await postJSON("/api/studio/media/import", {from: "corte", project: v.project, clip: v.clip}); M[m.id] = m; renderLeft(); poll(); addMedia(m.id) } catch (e) { toast(e.message) } },
  addText(k) { const o = TEXT_TPL[k][1]; const it = {id: uid(), track: P.tracks.find(t => t.kind === "text").id, type: "text", start: +T.toFixed(3), dur: 3, x: 0, scale: 1, opacity: 1, ...o};
    it.track = freeTrack("text", it.start, 3); commit(() => addItem(it)) },
  captions(style) { autoCaptions(style) },
  capText(v) { const it = selected(); const nw = v.trim().split(/\s+/).filter(Boolean); commit(() => {
    const ws = it.words || []; if (nw.length === ws.length) it.words = ws.map((w, n) => ({...w, w: nw[n]}));
    else { const s = ws[0]?.s ?? it.start, e = ws[ws.length - 1]?.e ?? end(it), step = (e - s) / Math.max(1, nw.length); it.words = nw.map((w, n) => ({w, s: +(s + n * step).toFixed(3), e: +(s + (n + 1) * step - 0.02).toFixed(3)})) }
    delete it._ch }) },
  prop(k, v, live) {
    const it = selected(); if (!it) return;
    if (live) { if (!Studio._lp) { undoS.push(snapshot()); redoS = []; Studio._lp = true } setProp(it, k, v); draw(); if (["dur", "speed"].includes(k)) renderTLItems(); return }
    if (Studio._lp) { Studio._lp = false; setProp(it, k, v); changed(true); return }
    commit(() => setProp(it, k, v));
  },
  preset(kind) { const it = selected(); if (!it) return; commit(() => Object.assign(it, {full: {x: 0, y: 0, scale: 1, fit: "cover", rot: 0}, pip: {x: 0.27, y: -0.3, scale: 0.36, fit: "contain", rot: 0}, top: {x: 0, y: -0.25, scale: 1, fit: "cover"}, bottom: {x: 0, y: 0.25, scale: 1, fit: "cover"}}[kind])) },
  look(k) { const its = P.items.filter(i => sel.has(i.id) && ["video", "image"].includes(i.type)); commit(() => its.forEach(i => Object.assign(i, {bright: 0, contrast: 1, sat: 1, temp: 0, vignette: false}, COLOR_PRESETS[k][1]))) },
  trk(id, k) { const tr = trackOf(id); commit(() => { tr[k] = !tr[k] }) },
  trackMenu(id) {
    const tr = trackOf(id);
    modal(`<h3>Faixa: ${esc(tr.name)}</h3><label class="field">Nome<input id="trn" value="${esc(tr.name)}"></label>
      ${tr.kind === "audio" ? `<div class="field" style="margin-top:10px">Tipo de som<div class="seg2 insp" id="trr">${[["voice", "Fala"], ["music", "Música"], ["sfx", "Efeitos"]].map(([v, n]) => `<button class="${tr.role === v ? "on" : ""}" data-v="${v}">${n}</button>`).join("")}</div><div class="hint">Música abaixa sozinha quando há fala.</div></div>` : ""}
      <div style="display:flex;gap:8px;margin-top:14px"><button class="btn sm" onclick="Studio._mvTrack('${id}',-1)">Subir</button><button class="btn sm" onclick="Studio._mvTrack('${id}',1)">Descer</button><span style="flex:1"></span>
      <button class="btn sm danger" onclick="Studio._rmTrack('${id}')">${I.trash}Apagar faixa</button><button class="btn sm pri" onclick="Studio._saveTrack('${id}')">Salvar</button></div>`);
    $$("#trr button").forEach(b => b.onclick = () => $$("#trr button").forEach(x => x.classList.toggle("on", x === b)));
  },
  _saveTrack(id) { const tr = trackOf(id); commit(() => { tr.name = $("#trn").value.trim() || tr.name; const r = $("#trr .on"); if (r) tr.role = r.dataset.v }); closeModal() },
  _mvTrack(id, d) { const n = P.tracks.findIndex(t => t.id === id), m = n + d; if (m < 0 || m >= P.tracks.length) return; commit(() => { const [t] = P.tracks.splice(n, 1); P.tracks.splice(m, 0, t) }); closeModal() },
  _rmTrack(id) { if (P.items.some(i => i.track === id) && !confirm("A faixa tem itens. Apagar tudo?")) return; commit(() => { P.items = P.items.filter(i => i.track !== id); P.tracks = P.tracks.filter(t => t.id !== id) }); closeModal() },
  addTrack() {
    modal(`<h3>Nova faixa</h3><div class="seg2 insp">${[["video", "Vídeo/imagem"], ["audio", "Áudio"], ["text", "Texto"]].map(([k, n]) => `<button onclick="Studio._newTrack('${k}')">${n}</button>`).join("")}</div>`);
  },
  _newTrack(kind) { closeModal(); commit(() => { const n = P.tracks.filter(t => t.kind === kind).length + 1, t = {id: "t_" + Math.random().toString(36).slice(2, 8), kind, name: {video: "Vídeo", audio: "Áudio", text: "Texto"}[kind] + " " + n}; if (kind === "audio") t.role = "voice"; const idx = kind === "audio" ? P.tracks.length : P.tracks.findIndex(x => x.kind === kind); P.tracks.splice(Math.max(0, idx), 0, t) }) },
  async sfx(name) {
    let mid = store.get("st.sfx." + name); if (!M[mid]) { const m = await postJSON("/api/studio/media/import", {from: "sfx", name}); M[m.id] = m; mid = m.id; store.set("st.sfx." + name, mid); await new Promise(r => setTimeout(r, 600)); await loadMedia() }
    const m = M[mid], tr = P.tracks.find(t => t.role === "sfx")?.id;
    commit(() => addItem({id: uid(), track: freeTrack("audio", T, m.duration || 1, tr), type: "audio", media: mid, start: +T.toFixed(3), in: 0, out: m.duration || 1, speed: 1, volume: 0.8}));
  },
  async speak() {
    const text = $("#svt").value.trim(), voice = $("#svv")?.value; if (!text) return toast("Escreva o roteiro");
    try { const j = await postJSON("/api/voz/jobs", {text, voice, project: P.id, title: text.slice(0, 60)}); store.set("st.auto." + j.id, T); toast("Gerando a narração… ela entra sozinha na agulha quando ficar pronta"); renderLeft(); poll() } catch (e) { toast(e.message) }
  },
  addVoz(jid) { addVoz(jid, T) },
  keys() { modal(`<h3>Atalhos do editor</h3><div class="hint" style="line-height:2;font-size:14px">
    <b>Espaço</b> tocar/pausar · <b>J / L</b> voltar/avançar 5 s · <b>← →</b> quadro a quadro (⇧ = 1 s) · <b>Home/End</b> início/fim<br>
    <b>S</b> ou <b>⌘B</b> dividir · <b>Delete</b> apagar · <b>⇧Delete</b> apagar e fechar o buraco · <b>⌘D</b> duplicar · <b>⌘C / ⌘V</b> copiar/colar na agulha · <b>⌘A</b> tudo<br>
    <b>⌘Z / ⇧⌘Z</b> desfazer/refazer · <b>+ / −</b> ou <b>⌘+roda</b> zoom · <b>Z</b> ver tudo · <b>N</b> ímã · <b>Esc</b> tirar seleção<br>
    Na prévia: arraste para mover, a alça do canto muda o tamanho, a roda do mouse também.</div>`) },
  exportBox,
  dropFiles(files) { Studio.upload(files) },
  focus() { const on = !$("#app").classList.contains("st-focus"); $("#app").classList.toggle("st-focus", on); store.set("st.focus", on); setTimeout(() => { fitCanvas(); renderTL() }, 50) },
};
function setProp(it, k, v) {
  if (k === "dur") { it.dur = +v; return }
  if (k === "speed") { const L = len(it); it.speed = v; return }
  it[k] = v; if (k === "style") delete it._ch;
}
})();
