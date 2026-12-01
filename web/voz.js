/* Narração por IA (Qwen3-TTS no Mac): vozes criadas por descrição ou clonadas, texto → áudio. Usa utilitários do index.html. */
(() => {
const css = document.createElement("style");
css.textContent = `
.vz{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:22px;align-items:start}
.vz textarea.big{width:100%;min-height:230px;font-size:16px;line-height:1.55;resize:vertical}
.vz .bar2{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.vlist{display:flex;flex-direction:column;gap:8px}
.vcard{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;padding:10px 12px;border:1.5px solid var(--border);border-radius:var(--r-md);background:var(--surface-1);cursor:pointer}
.vcard.on{border-color:var(--accent);background:var(--accent-softer)}
.vcard .av{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;background:var(--surface-3);font-weight:800;font-size:13px}
.vcard .n{font-weight:650;font-size:14px}.vcard .d{font-size:12px;color:var(--text-subtle);overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.njob{display:grid;grid-template-columns:1fr auto;gap:10px;align-items:center;padding:12px 14px;border:1px solid var(--border);border-radius:var(--r-md);background:var(--surface-1)}
.njob .t{font-weight:600;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.njob .m{font-size:12.5px;color:var(--text-muted);display:flex;gap:10px;flex-wrap:wrap;margin-top:3px}
.njob audio{width:100%;height:34px;margin-top:8px}
.pbar{height:5px;border-radius:9px;background:var(--surface-3);overflow:hidden;margin-top:8px}.pbar i{display:block;height:100%;background:var(--accent);transition:width .4s}
.presets{display:flex;flex-wrap:wrap;gap:6px}
@media (max-width:1050px){.vz{grid-template-columns:1fr}}`;
document.head.appendChild(css);

let active = false, timer = null, V = {voices: [], presets: [], installed: true}, J = [];
let O = Object.assign({voice: null, speed: 1, text: ""}, store.get("voz", {}));
const saveO = () => store.set("voz", O);
const initials = n => (n || "?").split(/\s+/).map(w => w[0]).slice(0, 2).join("").toUpperCase();
// comandos no texto: [pausa 2], [devagar]…[/devagar], palavra{pronúncia} — não contam como fala
const CMD_RE = /\[\s*\/?\s*[^\]\d\/][^\]\d]*?\s*(?:([+-]?\d+(?:[.,]\d+)?)\s*(?:s|seg|segundos?)?)?\s*\]/gi;
const plainText = t => (t || "").replace(/([\w'’-]+)\{[^{}]+\}/g, "$1").replace(CMD_RE, " ");
const pauses = t => [...(t || "").matchAll(/\[\s*(?:pausa|espera|esperar|silêncio|silencio|pare)\s*(\d+(?:[.,]\d+)?)?\s*(?:s|seg|segundos?)?\s*\]/gi)]
  .reduce((a, m) => a + (m[1] ? parseFloat(m[1].replace(",", ".")) : 1), 0)
  + ((t || "").match(/\[\s*(?:short\s+pause|pausa\s+curta)\s*\]/gi) || []).length * 0.4
  + ((t || "").match(/\[\s*(?:long\s+pause|pausa\s+longa)\s*\]/gi) || []).length * 1.5;
const secs = t => plainText(t).replace(/\s+/g, " ").trim().split(" ").filter(Boolean).length / 2.6 + pauses(t);   // ~2,6 palavras por segundo
const CMDS = [
  ["Pausa", "[pausa 1]", null, "Silêncio exato. Troque o número: [pausa 0,5], [pausa 3] (até 10 s)"],
  ["Devagar", "[devagar]", "[/devagar]", "Fala mais lenta (0,85×) no trecho selecionado"],
  ["Rápido", "[rápido]", "[/rápido]", "Fala mais rápida (1,15×) no trecho selecionado"],
  ["Velocidade", "[velocidade 1,2]", "[/velocidade]", "Velocidade exata do trecho, de 0,5 a 2"],
  ["Baixo", "[baixo]", "[/baixo]", "Volume mais baixo (−6 dB) no trecho"],
  ["Alto", "[alto]", "[/alto]", "Volume mais alto (+4 dB) no trecho"],
  
  ["Pergunta", "[question]", "[/question]", "Cada frase do trecho termina com “?”, para a voz entonar como pergunta"],
  ["Pronúncia", "", "{como fala}", "Selecione uma palavra: Nando{Nândo}. Vale só nesse ponto"],
];

let player, playingId = null;
const playIcons = () => $$("[data-listen]").forEach(b => { const on = b.dataset.listen === playingId; b.textContent = on ? "⏸" : "▶"; b.title = on ? "Pausar amostra" : "Ouvir amostra" });
const stopAll = except => { $$("audio").forEach(a => a !== except && a.pause()); if (player && player !== except) player.pause() };
// tocar um áudio pausa os outros (amostras, opções de voz, narrações)
document.addEventListener("play", e => { if (e.target.tagName === "AUDIO") stopAll(e.target) }, true);
// pausar e voltar continua de onde parou: a lista é redesenhada enquanto algo gera (o <audio> é recriado), então a
// posição de cada áudio fica guardada pelo endereço (e no navegador, vale depois de recarregar a página)
const POS = store.get("vozpos", {});
const posKey = a => { try { return new URL(a.currentSrc || a.src, location.href).pathname } catch { return "" } };
let posSaved = 0;
const savePos = () => { const k = Object.keys(POS); k.slice(0, Math.max(0, k.length - 200)).forEach(x => delete POS[x]); store.set("vozpos", POS) };
document.addEventListener("timeupdate", e => {
  const a = e.target; if (a.tagName !== "AUDIO" || !a.currentTime) return;
  POS[posKey(a)] = a.currentTime;
  if (Date.now() - posSaved > 3000) { posSaved = Date.now(); savePos() }
}, true);
document.addEventListener("pause", e => { const a = e.target; if (a.tagName === "AUDIO" && a.currentTime && !a.ended) { POS[posKey(a)] = a.currentTime; savePos() } }, true);
document.addEventListener("ended", e => { if (e.target.tagName === "AUDIO") { delete POS[posKey(e.target)]; savePos() } }, true);
document.addEventListener("play", e => {
  const a = e.target, t = a.tagName === "AUDIO" && POS[posKey(a)];
  if (t && a.currentTime < 0.2) {
    if (a.readyState >= 1) a.currentTime = t;
    else a.addEventListener("loadedmetadata", () => { a.currentTime = t }, {once: true});
  }
}, true);
// não redesenha uma lista enquanto um áudio dela está tocando (redesenhar cortaria o som)
const playingIn = el => !!el && [...el.querySelectorAll("audio")].some(a => !a.paused);
function leave() { active = false; clearTimeout(timer); stopAll() }
async function route() {
  active = true; document.title = "Narração · Cortes";
  $("#main").innerHTML = `<div class="wrap"><div class="hint">Carregando…</div></div>`;
  await load(); render(); poll();
}
let PR = {};
async function load() {
  try { V = await api("/api/voz/voices") } catch {}
  try { PR = await api("/api/voz/pronuncias") } catch {}
  try { J = await api("/api/voz/jobs") } catch {}
  if (!V.voices.find(v => v.id === O.voice && v.status === "pronta")) O.voice = (V.voices.find(v => v.status === "pronta") || {}).id || null;
}
function voiceCard(v) {
  const st = v.status || "pronta";
  const kind = {clonada: "clonada", brasileira: "🇧🇷 brasileira", criada: "criada"}[v.kind] || "criada";
  const g = v.gender ? ` · ${v.gender}` : "";
  const cands = st === "escolher" || (st === "criando" && (v.candidates || []).length) ? `<div style="grid-column:1/-1;display:flex;flex-direction:column;gap:6px;margin-top:6px" onclick="event.stopPropagation()">
      <div class="hint">Ouça e escolha a que ficou melhor (sotaque, timbre):</div>
      ${(v.candidates || []).map((c, n) => `<div style="display:flex;gap:6px;align-items:center"><audio controls preload="none" src="/api/voz/voices/${v.id}/cand/${c.file}" style="height:30px;flex:1;min-width:0"></audio>
        <span class="hint">${c.gender}</span><button class="btn sm pri" onclick="Voz.choose('${v.id}','${c.file}',this)">Usar</button></div>`).join("")}
      ${st === "escolher" ? `<button class="btn sm ghost" onclick="Voz.more('${v.id}')">Nenhuma ficou boa: gerar outras</button>` : ""}</div>` : "";
  return `<div class="vcard ${O.voice === v.id ? "on" : ""}" onclick="Voz.pick('${v.id}')" style="${cands ? "grid-template-columns:auto 1fr auto" : ""}">
    <div class="av">${esc(initials(v.name))}</div>
    <div style="min-width:0"><div class="n">${esc(v.name)} <span class="hint">· ${kind}${g}</span></div>
      <div class="d">${st === "criando" ? `${esc(v.step || "gerando opções")}… ${Math.round((v.progress || 0) * 100)}%` : st === "escolher" ? "escolha uma das opções abaixo" : st === "erro" ? `<span style="color:var(--danger)">erro: ${esc(v.error || "")}</span>` : (v.ref_pick && v.ref_pick.tested > 1 ? `<span title="O app gerou uma frase de teste com cada trecho e ficou com o mais natural e parecido">melhor de ${v.ref_pick.tested} trechos testados · </span>` : "") + esc(v.instruct || v.ref_text || "")}</div></div>
    <div style="display:flex;gap:2px">${st === "pronta" ? `<button class="btn sm icon ghost" title="Ouvir amostra" data-listen="${v.id}" onclick="event.stopPropagation();Voz.listen('${v.id}')">${playingId === v.id ? "⏸" : "▶"}</button>` : ""}
      <button class="btn sm icon ghost" title="Renomear" onclick="event.stopPropagation();Voz.rename('${v.id}')">✎</button>
      <button class="btn sm icon ghost" title="Apagar voz" onclick="event.stopPropagation();Voz.delVoice('${v.id}')">${I.trash}</button></div>${cands}</div>`;
}
function jobRow(j) {
  const run = ["na fila", "gerando", "finalizando"].includes(j.status);
  const v = V.voices.find(x => x.id === j.voice);
  const df = j.diff || [];
  const acc = j.accuracy == null ? "" : (j.diff ? !df.length : j.accuracy >= 0.999)
    ? `<span style="color:var(--success)">✓ 100% igual ao texto</span>`
    : `<span style="color:var(--warning, var(--orange))">⚠ ${df.length ? `${df.length} ${df.length > 1 ? "pontos diferentes" : "ponto diferente"} do texto` : `a fala bateu ${Math.round(j.accuracy * 100)}% com o texto`}</span>`;
  const dl = df.length ? `<div class="hint" style="margin-top:6px;font-size:12.5px">${df.slice(0, 8).map(d => `escrito <b>${esc(d.want || "—")}</b> → ouvido <b>${esc(d.got || "(faltou)")}</b>`).join(" · ")}${df.length > 8 ? " …" : ""}
      <button class="btn sm ghost" style="margin-left:6px" onclick="Voz.redo('${j.id}')">Gerar de novo</button></div>` : "";
  return `<div class="njob"><div style="min-width:0"><div class="t">${esc(j.title)}</div>
    <div class="m"><span>${esc(v ? v.name : "voz apagada")}</span>${j.duration ? `<span>${dur(j.duration)}</span>` : ""}<span>${ago(j.created)}</span>
      ${run ? `<b style="color:var(--accent-text)">${j.status} ${Math.round((j.progress || 0) * 100)}%</b>` : ""}${acc}
      ${j.status === "erro" ? `<span style="color:var(--danger)">${esc(j.error || "erro")}</span>` : ""}</div>${dl}
    ${run ? `<div class="pbar"><i style="width:${Math.round((j.progress || 0) * 100)}%"></i></div>` : ""}
    ${j.file ? `<audio controls preload="none" src="/voz-files/${j.file}"></audio>` : ""}</div>
    <div style="display:flex;flex-direction:column;gap:6px">${j.file ? `<a class="btn sm" href="/voz-files/${j.file}?dl=1">${I.dl}Baixar</a>
      <button class="btn sm pri" onclick="Voz.toEditor('${j.id}')">${I.film}Usar no editor</button>` : ""}
      <button class="btn sm ghost" onclick="Voz.reuse('${j.id}')" title="Copiar o texto para a caixa">${I.redo}Refazer</button>
      <button class="btn sm ghost" onclick="Voz.delJob('${j.id}')">${I.trash}</button></div></div>`;
}
function render() {
  if (!active) return;
  const ready = V.voices.filter(v => (v.status || "pronta") === "pronta");
  const s = secs(O.text);
  $("#main").innerHTML = `<div class="wrap">
    <div style="margin-bottom:18px"><span class="overline">Narração por IA · no seu Mac, sem limite</span>
      <h1 style="margin:6px 0 4px">Texto vira voz</h1>
      <p class="hint" style="font-size:14px">Crie vozes descrevendo como devem soar, ou clone a sua. Tudo roda no Mac: sem créditos, sem limite, e pode monetizar (modelo Qwen3-TTS, licença Apache 2.0).</p></div>
    ${V.installed ? "" : `<div class="surface" style="padding:14px;margin-bottom:16px;border-color:var(--danger-border)">A voz por IA não está instalada. No Terminal, rode <code>cd ~/cortes && ./setup.sh</code>.</div>`}
    <div class="vz"><div style="display:flex;flex-direction:column;gap:14px">
      <section class="surface" style="padding:16px">
        <textarea class="big" id="vztext" placeholder="Escreva ou cole o roteiro aqui.&#10;&#10;Dica: pontuação manda no ritmo. Vírgula = pausa curta, ponto = pausa, linha em branco = pausa longa. Escreva números por extenso quando quiser controlar a leitura.">${esc(O.text)}</textarea>
        <div class="bar2" style="margin-top:8px;gap:6px"><span class="hint" style="font-size:12.5px">Comandos:</span>
          ${CMDS.map((c, n) => `<button class="btn sm ghost" title="${esc(c[3])}" onmousedown="event.preventDefault()" onclick="Voz.cmd(${n})">${c[0]}</button>`).join("")}
          <button class="btn sm icon ghost" title="Como usar os comandos" onclick="$('#vzhelp').style.display=$('#vzhelp').style.display==='none'?'block':'none'">?</button></div>
        <div id="vzhelp" class="hint" style="display:none;margin-top:6px;font-size:12.5px;line-height:1.7;background:var(--surface-2);padding:10px;border-radius:10px">
          <b>[pausa]</b> 1 s de silêncio · <b>[pausa 2]</b> ou <b>[pausa 0,5]</b> o tempo que quiser (até 10 s)<br>
          <b>[devagar]</b>…<b>[/devagar]</b> · <b>[rápido]</b>…<b>[/rápido]</b> · <b>[velocidade 1,3]</b>…<b>[/velocidade]</b> velocidade só no trecho<br>
          <b>[baixo]</b>…<b>[/baixo]</b> · <b>[alto]</b>…<b>[/alto]</b> volume só no trecho · <b>[normal]</b> volta tudo ao padrão<br>
          <b>[question]</b>…<b>[/question]</b> frases do trecho terminam com “?” (entonação de pergunta) · [serious], [calm], [curious] são aceitos mas não mudam a voz (mexer na melodia deixava robótico)<br>
          <b>palavra{como fala}</b> pronúncia só naquele ponto, ex.: Nando{Nândo}<br>
          Sem o fechamento, o comando vale até o fim do texto. Os comandos não são falados e não contam na conferência.</div>
        <div class="bar2" style="margin-top:10px">
          <span class="hint" id="vzcount">${plainText(O.text).trim().length} letras · ~${dur(s)} de áudio · gera em ~${eta(s * 3 + 20)}</span>
          <span style="flex:1"></span>
          <label class="hint" style="display:flex;gap:6px;align-items:center">Velocidade <select id="vzspeed" onchange="Voz.set('speed',+this.value)">${[0.85, 0.9, 1, 1.1, 1.2, 1.3].map(x => `<option value="${x}" ${O.speed == x ? "selected" : ""}>${x}×</option>`).join("")}</select></label>
          <button class="btn ghost" onclick="Voz.spoken()" title="Mostra números, datas e siglas já escritos como vão ser falados">Ver como vai ser falado</button>
          <button class="btn pri" onclick="Voz.go()" ${ready.length ? "" : "disabled"}>${I.spark}Gerar narração</button></div>
        <div id="vzspoken" class="hint" style="margin-top:8px;display:none;white-space:pre-wrap;background:var(--surface-2);padding:10px;border-radius:10px"></div>
        ${ready.length ? "" : `<div class="hint" style="margin-top:8px">Crie uma voz ao lado primeiro (leva 1–3 minutos, uma vez só).</div>`}
      </section>
      <div><h3 style="margin:6px 0 10px">Narrações</h3><div style="display:flex;flex-direction:column;gap:8px" id="vzjobs">${J.map(jobRow).join("") || `<div class="hint">Nenhuma narração ainda.</div>`}</div></div>
    </div>
    <aside style="display:flex;flex-direction:column;gap:14px">
      <section class="surface" style="padding:14px"><div style="display:flex;align-items:center;margin-bottom:10px"><h3 style="margin:0">Vozes</h3></div>
        <div class="vlist" id="vzvoices">${V.voices.map(voiceCard).join("") || `<div class="hint">Nenhuma voz ainda.</div>`}</div></section>
      <section class="surface" style="padding:14px"><h4 style="margin:0 0 4px">🇧🇷 Vozes brasileiras prontas</h4>
        <div class="hint" style="margin-bottom:8px">Sotaque brasileiro garantido. Fica pronta em segundos.</div>
        <div style="display:flex;flex-direction:column;gap:6px">${(V.bases || []).map(b => `<button class="btn block" onclick="Voz.br('${b.key}',this)">${esc(b.name)}</button>`).join("")}</div></section>
      <section class="surface" style="padding:14px"><h4 style="margin:0 0 4px">Criar voz por descrição</h4>
        <div class="hint" style="margin-bottom:8px">A IA gera várias tentativas, descarta as que saírem com o gênero errado e mostra ${3} opções para você ouvir e escolher. Leva 3–6 min.</div>
        <div class="presets" style="margin-bottom:8px">${V.presets.map((p, i) => `<span class="chip" onclick="Voz.preset(${i})">${esc(p.name)}</span>`).join("")}</div>
        <label class="field">Nome<input id="vdname" placeholder="ex: Narrador do canal"></label>
        <label class="field" style="margin-top:8px">Como a voz deve soar<textarea id="vdins" rows="3" placeholder="gênero, idade, tom, ritmo, sotaque, emoção…"></textarea></label>
        <button class="btn block" style="margin-top:10px" onclick="Voz.design()">${I.spark}Criar voz</button></section>
      <section class="surface" style="padding:14px"><h4 style="margin:0 0 4px">Pronúncias</h4>
        <div class="hint" style="margin-bottom:8px">Ensine como falar nomes, marcas e gírias. Vale para todas as narrações.</div>
        <div id="vzpron" style="display:flex;flex-direction:column;gap:6px">${Object.entries(PR).map(([k, v]) => `<div style="display:grid;grid-template-columns:1fr auto 1fr auto;gap:6px;align-items:center"><span style="font-size:13px">${esc(k)}</span><span class="hint">→</span><span style="font-size:13px">${esc(v)}</span><button class="btn sm icon ghost" onclick="Voz.rmPron('${esc(k).replace(/'/g, "\\'")}')">×</button></div>`).join("") || `<div class="hint">Nenhuma ainda. Ex.: Nando → Nândo · Ragnarök → Rágnarok</div>`}</div>
        <div style="display:grid;grid-template-columns:1fr 1fr auto;gap:6px;margin-top:8px"><input id="prk" placeholder="escrito"><input id="prv" placeholder="falado"><button class="btn sm" onclick="Voz.addPron()">Adicionar</button></div></section>
      <section class="surface" style="padding:14px"><h4 style="margin:0 0 4px">Clonar uma voz</h4>
        <div class="hint" style="margin-bottom:8px">Envie de 10 s a 1 min de áudio ou vídeo com a pessoa falando sozinha, sem música. O app escolhe o melhor trecho.</div>
        <label class="field">Nome<input id="vcname" placeholder="ex: Minha voz"></label>
        <input type="file" id="vcfile" accept="audio/*,video/*" style="margin-top:8px">
        <label class="switch" style="margin-top:10px;font-size:13px"><input type="checkbox" id="vcok"><i></i>A voz é minha, ou tenho autorização da pessoa</label>
        <button class="btn block" style="margin-top:10px" onclick="Voz.clone(this)">${I.upload}Clonar</button></section>
    </aside></div></div>`;
  const ta = $("#vztext");
  ta.oninput = () => { O.text = ta.value; saveO(); const s2 = secs(O.text); $("#vzcount").textContent = `${plainText(O.text).trim().length} letras · ~${dur(s2)} de áudio · gera em ~${eta(s2 * 3 + 20)}` };
}
async function poll() {
  clearTimeout(timer);
  if (!active) return;
  const busy = J.some(j => ["na fila", "gerando", "finalizando"].includes(j.status)) || V.voices.some(v => v.status === "criando");
  if (busy) {
    const before = JSON.stringify([J.map(j => [j.status, j.progress]), V.voices.map(v => [v.status, v.progress, (v.candidates || []).length])]);
    await load();
    if (JSON.stringify([J.map(j => [j.status, j.progress]), V.voices.map(v => [v.status, v.progress, (v.candidates || []).length])]) !== before && !selecting()) {
      $("#vzjobs") && !playingIn($("#vzjobs")) && ($("#vzjobs").innerHTML = J.map(jobRow).join(""));
      $("#vzvoices") && !playingIn($("#vzvoices")) && ($("#vzvoices").innerHTML = V.voices.map(voiceCard).join(""));
      if (V.voices.some(v => v.status === "pronta") && $(".vz .btn.pri[disabled]")) render();
    }
  }
  timer = setTimeout(poll, busy ? 1500 : 4000);
}
window.Voz = {route, leave,
  set(k, v) { O[k] = v; saveO() },
  pick(id) { const v = V.voices.find(x => x.id === id); if (v && (v.status || "pronta") === "pronta") { O.voice = id; saveO(); $("#vzvoices").innerHTML = V.voices.map(voiceCard).join("") } },
  listen(id) {
    if (playingId === id) { player?.pause(); return }          // mesmo botão: pausa
    stopAll(); const a = player && player.dataset.id === id ? player : new Audio(`/api/voz/voices/${id}/ref.wav`);
    a.dataset.id = id; player = a; playingId = id;
    a.onpause = a.onended = () => { if (player === a) { playingId = null; playIcons() } };
    a.play().catch(() => { if (player === a) { playingId = null; playIcons() } }); playIcons();
  },
  async br(key, btn) {
    btn.disabled = true; btn.textContent = "Criando…";
    try { const v = await postJSON("/api/voz/voices/brasileira", {key}); O.voice = v.id; saveO(); toast("Voz pronta. Ouça no ▶"); await load(); render() }
    catch (e) { toast(e.message); btn.disabled = false }
  },
  async choose(id, file, btn) {
    btn.disabled = true; btn.textContent = "…";
    try { const v = await postJSON(`/api/voz/voices/${id}/pick`, {file}); O.voice = v.id; saveO(); toast("Voz escolhida"); await load(); render() } catch (e) { toast(e.message); btn.disabled = false }
  },
  async more(id) { try { await postJSON(`/api/voz/voices/${id}/more`); toast("Gerando outras opções…"); await load(); render(); poll() } catch (e) { toast(e.message) } },
  cmd(n) {
    const [, open, close] = CMDS[n], ta = $("#vztext");
    let a = ta.selectionStart, b = ta.selectionEnd;
    while (a < b && /\s/.test(ta.value[a])) a++;           // espaços nas pontas ficam fora do comando
    while (b > a && /\s/.test(ta.value[b - 1])) b--;
    const sel = ta.value.slice(a, b);
    let ins, cur;
    if (close && open === "") {                          // pronúncia: palavra{…}
      if (!sel.trim()) return toast("Selecione a palavra primeiro");
      ins = sel + "{" + sel + "}"; cur = [a + sel.length + 1, a + sel.length * 2 + 1];
    } else if (close) { ins = open + sel + close; cur = sel ? [a, a + ins.length] : [a + open.length, a + open.length] }
    else { const pre = a && !/\s$/.test(ta.value.slice(0, a)) ? " " : ""; ins = pre + open + (/^\s/.test(ta.value.slice(b)) ? "" : " "); cur = [a + pre.length + 7, a + pre.length + 8] }
    ta.setRangeText(ins, a, b, "end"); ta.focus(); ta.setSelectionRange(...cur); ta.oninput();
  },
  async spoken() {
    const t = $("#vztext").value.trim(); if (!t) return toast("Escreva o texto");
    let r; try { r = await postJSON("/api/voz/texto", {text: t}) } catch (e) { return toast(e.message) }
    const el = $("#vzspoken"); el.style.display = "block";
    el.innerHTML = "<b>Como a voz vai ler:</b>\n" + esc(r.spoken);
  },
  async addPron() {
    const k = $("#prk").value.trim(), v = $("#prv").value.trim(); if (!k || !v) return toast("Preencha os dois campos");
    PR[k] = v; PR = await api("/api/voz/pronuncias", {method: "PUT", body: JSON.stringify(PR)}); render(); toast("Pronúncia salva");
  },
  async rmPron(k) { delete PR[k]; PR = await api("/api/voz/pronuncias", {method: "PUT", body: JSON.stringify(PR)}); render() },
  preset(i) { const p = V.presets[i]; $("#vdname").value = p.name; $("#vdins").value = p.instruct },
  async design() {
    const name = $("#vdname").value.trim(), ins = $("#vdins").value.trim();
    if (ins.length < 8) return toast("Descreva como a voz deve soar");
    try { await postJSON("/api/voz/voices/design", {name, instruct: ins}); toast("Gerando as opções… leva de 3 a 6 minutos"); await load(); render(); poll() } catch (e) { toast(e.message) }
  },
  async clone(btn) {
    const f = $("#vcfile").files[0];
    if (!f) return toast("Escolha um arquivo de áudio ou vídeo");
    if (!$("#vcok").checked) return toast("Confirme que a voz é sua ou que você tem autorização");
    const fd = new FormData(); fd.append("file", f); fd.append("name", $("#vcname").value.trim() || "Minha voz"); fd.append("consent", "1");
    btn.disabled = true; btn.textContent = "Enviando…";
    try { await api("/api/voz/voices/clone", {method: "POST", body: fd}); toast("Testando os melhores trechos do áudio… leva 1 a 2 min"); await load(); render(); poll() }
    catch (e) { toast(e.message); btn.disabled = false; btn.innerHTML = `${I.upload}Clonar` }
  },
  async rename(id) {
    const v = V.voices.find(x => x.id === id); const n = prompt("Nome da voz", v?.name || ""); if (!n) return;
    await patchJSON(`/api/voz/voices/${id}`, {name: n}); await load(); render();
  },
  async delVoice(id) { if (!confirm("Apagar essa voz? As narrações já feitas continuam.")) return; await api(`/api/voz/voices/${id}`, {method: "DELETE"}); await load(); render() },
  async go() {
    const text = $("#vztext").value.trim();
    if (!text) return toast("Escreva o texto");
    if (!O.voice) return toast("Escolha uma voz");
    try { await postJSON("/api/voz/jobs", {text, voice: O.voice, speed: O.speed}); toast("Gerando a narração…"); await load(); render(); poll() } catch (e) { toast(e.message) }
  },
  async redo(id) {
    const j = J.find(x => x.id === id); if (!j) return;
    try { await postJSON("/api/voz/jobs", {text: j.text, voice: j.voice, speed: j.speed}); toast("Gerando de novo…"); await load(); render(); poll() } catch (e) { toast(e.message) }
  },
  reuse(id) { const j = J.find(x => x.id === id); if (!j) return; O.text = j.text; O.voice = j.voice; saveO(); render(); $("#vztext").focus() },
  async delJob(id) { await api(`/api/voz/jobs/${id}`, {method: "DELETE"}); await load(); render() },
  async toEditor(id) {
    try {
      const m = await postJSON("/api/studio/media/import", {from: "voz", job: id});
      const p = await postJSON("/api/studio/projects", {name: "Narração " + new Date().toLocaleDateString("pt-BR"), ratio: "9:16", add: [m.id]});
      location.hash = "estudio/" + p.id;
    } catch (e) { toast(e.message) }
  },
};
})();
