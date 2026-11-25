/* Conversor: qualidade/formato de vídeo e vídeo → áudio. Usa utilitários do index.html. */
(() => {
const css = document.createElement("style");
css.textContent = `
.cvgrid{display:grid;grid-template-columns:1fr 380px;gap:22px;align-items:start}
.cvin{display:flex;flex-direction:column;gap:12px}
.cvfiles{display:flex;flex-direction:column;gap:6px}
.cvf{display:flex;align-items:center;gap:10px;background:var(--s2);border-radius:10px;padding:8px 10px;font-size:13px}
.cvf span{flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.cvf button{background:none;border:0;color:var(--mute);cursor:pointer;font-size:16px}
.modeseg{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.mode{border:2px solid var(--line);border-radius:14px;padding:14px;cursor:pointer;background:var(--s1)}
.mode.on{border-color:var(--acc);background:#ffd60a0d}
.mode b{display:block;font-size:15px}.mode span{font-size:12.5px;color:var(--mute)}
.opts2{display:flex;flex-direction:column;gap:14px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chips .chip.on{border-color:var(--acc);color:var(--text);background:#ffd60a14}
.cvjob{display:grid;grid-template-columns:1fr auto;gap:12px;align-items:center;background:var(--s1);border:1px solid var(--line);border-radius:14px;padding:12px 14px}
.cvjob .t{font-weight:650;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.cvjob .m{font-size:12.5px;color:var(--mute);margin-top:3px;display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.cvjob .bar{height:5px;border-radius:9px;background:var(--s3);overflow:hidden;margin-top:8px}
.cvjob .bar i{display:block;height:100%;background:var(--acc);transition:width .4s}
.clipsel{display:grid;grid-template-columns:repeat(auto-fill,minmax(80px,1fr));gap:6px;max-height:220px;overflow:auto}
.clipsel .vp{position:relative;aspect-ratio:9/16;border-radius:9px;background:var(--s2) center/cover;cursor:pointer;border:2px solid transparent}
.clipsel .vp.on{border-color:var(--acc)}
.clipsel .vp span{position:absolute;left:0;right:0;bottom:0;padding:12px 5px 4px;font-size:10px;font-weight:600;background:linear-gradient(transparent,#000c);line-height:1.2}
@media (max-width:1100px){.cvgrid{grid-template-columns:1fr}}`;
document.head.appendChild(css);

const MB = b => b == null ? "–" : b >= 1073741824 ? (b / 1073741824).toFixed(2).replace(".", ",") + " GB" : (b / 1048576).toFixed(1).replace(".", ",") + " MB";
const VF = [["mp4", "MP4 (H.264)", "funciona em tudo"], ["mp4_hevc", "MP4 (HEVC)", "metade do tamanho, mesma qualidade"], ["mov", "MOV", "para edição no Mac"], ["webm", "WebM", "para web"]];
const AF = [["mp3", "MP3"], ["m4a", "M4A (AAC)"], ["wav", "WAV (sem perda)"], ["flac", "FLAC (sem perda)"], ["opus", "OPUS"]];
const ST = {"na fila": ["na fila", "var(--mute)"], baixando: ["baixando", "var(--acc)"], convertendo: ["convertendo", "var(--acc)"], "criando quadros (IA)": ["criando quadros com IA", "var(--violet)"], pronto: ["pronto", "var(--good)"], erro: ["erro", "var(--bad)"]};
let O = Object.assign({mode: "video", vformat: "mp4", aformat: "mp3", resolution: "original", quality: "alta", fps: "original",
  enhance: false, target_mb: "", bitrate: 192, normalize: false, mono: false}, store.get("conv", {}));
let files = [], picked = new Set(), clipsList = null, timerC = null, active = false;
const save = () => store.set("conv", O);

function leave() { active = false; clearTimeout(timerC) }
async function route() {
  active = true; document.title = "Conversor · Cortes";
  if (!clipsList) { try { clipsList = await api("/api/hub/videos") } catch { clipsList = [] } }
  render(); jobs();
}
function chipset(key, items) {
  return `<div class="chips">${items.map(([v, n]) => `<span class="chip ${String(O[key]) === String(v) ? "on" : ""}" onclick="Conv.set('${key}','${v}')">${n}</span>`).join("")}</div>`;
}
function render() {
  if (!active) return;
  const v = O.mode === "video";
  $("#main").innerHTML = `<div class="wrap"><div class="hubh"><div><h1>Conversor</h1><div class="meta">Mude a qualidade, o tamanho ou o formato de um vídeo, ou tire só o áudio.</div></div>
    <button class="btn ghost" onclick="Conv.open()">${I.folder}Abrir pasta</button></div>
    <div class="cvgrid">
      <div class="cvin">
        <div class="modeseg">
          <div class="mode ${v ? "on" : ""}" onclick="Conv.set('mode','video')"><div class="e">${I.film}</div><b>Vídeo</b><span>qualidade, resolução, tamanho, formato</span></div>
          <div class="mode ${!v ? "on" : ""}" onclick="Conv.set('mode','audio')"><div class="e"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 18v-6a9 9 0 0118 0v6"/><path d="M21 19a2 2 0 01-2 2h-1v-6h3zM3 19a2 2 0 002 2h1v-6H3z"/></svg></div><b>Vídeo → Áudio</b><span>MP3, M4A, WAV, FLAC, OPUS</span></div></div>
        <label class="filebtn" id="cvdrop">${I.upload}<span>Escolha ou solte arquivos aqui (pode ser vários)</span><input type="file" multiple accept="video/*,audio/*" hidden onchange="Conv.add(this.files)"></label>
        ${files.length ? `<div class="cvfiles">${files.map((f, i) => `<div class="cvf">📄<span>${esc(f.name)}</span><small class="hint">${MB(f.size)}</small><button onclick="Conv.rm(${i})">×</button></div>`).join("")}</div>` : ""}
        <label class="field">Ou cole links (um por linha)<textarea id="cvurl" rows="2" placeholder="https://youtube.com/watch?v=…">${esc(O._urls || "")}</textarea></label>
        ${clipsList.length ? `<details class="per" ${picked.size ? "open" : ""}><summary>Ou escolha entre os seus cortes ${picked.size ? `(${picked.size})` : ""}</summary>
          <div class="clipsel" style="margin-top:10px">${clipsList.map((c, i) => `<div class="vp ${picked.has(i) ? "on" : ""}" style="background-image:url('${c.thumb}')" onclick="Conv.pick(${i})"><span>${esc(c.title)}</span></div>`).join("")}</div></details>` : ""}
      </div>
      <div class="cardx opts2">
        ${v ? `
          <div class="field">Formato${chipset("vformat", VF.map(([k, n]) => [k, n]))}<div class="hint">${VF.find(x => x[0] === O.vformat)[2]}</div></div>
          <div class="field">Resolução${chipset("resolution", [["original", "Original"], ["2160", "4K"], ["1440", "1440p"], ["1080", "1080p"], ["720", "720p"], ["480", "480p"]])}
            <div class="hint">Acima da resolução do vídeo, só amplia: não cria detalhe novo. Ajuda em um caso: o YouTube comprime melhor vídeos enviados em 1440p/4K.</div></div>
          <div class="field">Qualidade${chipset("quality", [["maxima", "Máxima"], ["alta", "Alta"], ["equilibrada", "Equilibrada"], ["leve", "Leve"]])}</div>
          <label class="field">Ou tamanho final em MB <span class="hint">(substitui a qualidade)</span>
            <div style="display:flex;gap:6px;align-items:center"><input type="number" id="cvmb" min="1" placeholder="ex: 16" value="${esc(O.target_mb)}" style="width:110px">
            ${[["16", "WhatsApp"], ["25", "Discord"], ["50", "50 MB"]].map(([m, n]) => `<span class="chip" onclick="Conv.mb('${m}')">${n}</span>`).join("")}</div></label>
          <div class="field">Quadros por segundo${chipset("fps", [["original", "Original"], ["30", "30"], ["60", "60"], ["24", "24"]])}
            <div class="hint">${O.fps === "60" ? "De 30 para 60: a IA do Mac cria os quadros do meio, o movimento fica mais fluido. Leva alguns minutos por minuto de vídeo." : "Para aumentar (ex.: 30 → 60) a IA do Mac cria os quadros novos."}</div></div>
          <label class="switch"><input type="checkbox" ${O.enhance ? "checked" : ""} onchange="Conv.set('enhance',this.checked)"><i></i>Melhorar imagem</label>
          <div class="hint" style="margin-top:-6px">Tira os quadradinhos da compressão e o ruído, depois realça as bordas. Ajuda em vídeos baixados ou muito comprimidos; não recupera detalhe que já se perdeu.</div>`
        : `
          <div class="field">Formato${chipset("aformat", AF)}</div>
          ${["mp3", "m4a", "opus"].includes(O.aformat) ? `<div class="field">Qualidade${chipset("bitrate", [[128, "128 kbps"], [192, "192 kbps"], [256, "256 kbps"], [320, "320 kbps"]])}</div>` : `<div class="hint">Sem perda: mesma qualidade do original (arquivo maior).</div>`}
          <label class="switch"><input type="checkbox" ${O.normalize ? "checked" : ""} onchange="Conv.set('normalize',this.checked)"><i></i>Padronizar volume (−14 LUFS, igual às redes)</label>
          <label class="switch"><input type="checkbox" ${O.mono ? "checked" : ""} onchange="Conv.set('mono',this.checked)"><i></i>Mono (bom para podcast/voz)</label>`}
        <button class="btn pri" id="cvgo" style="justify-content:center;padding:12px;font-size:15px;margin-top:6px" onclick="Conv.go()">${v ? "🎬 Converter vídeo" : "🎧 Extrair áudio"}</button>
      </div></div>
    <h3 style="margin:30px 0 12px">Conversões</h3><div class="plist2" id="cvjobs"><div class="hint">carregando…</div></div></div>`;
  $("#cvurl").oninput = e => O._urls = e.target.value;
  const mb = $("#cvmb"); if (mb) mb.oninput = e => { O.target_mb = e.target.value; save() };
}
async function jobs() {
  if (!active) return;
  clearTimeout(timerC);
  if (selecting() && $("#cvjobs")?.children.length) { timerC = setTimeout(jobs, 2000); return }
  let js = []; try { js = await api("/api/convert") } catch {}
  if (!active || !$("#cvjobs")) return;
  const RUN = ["baixando", "convertendo", "criando quadros (IA)"];
  const busy = js.filter(j => ["na fila", ...RUN].includes(j.status));
  $("#nb-cv").textContent = busy.length || "";
  $("#cvjobs").innerHTML = js.map(j => {
    const [sn, sc] = ST[j.status] || [j.status, "var(--mute)"], ii = j.input_info || {}, oi = j.output_info || {};
    const desc = j.mode === "audio" ? `${(j.opts.format || "").toUpperCase()}${["mp3", "m4a", "opus"].includes(j.opts.format) ? " " + j.opts.bitrate + "k" : ""}`
      : `${(VF.find(x => x[0] === j.opts.format) || [, j.opts.format])[1]} · ${j.opts.resolution === "original" ? "resolução original" : j.opts.resolution + "p"} · ${j.opts.target_mb ? "alvo " + j.opts.target_mb + " MB" : "qualidade " + j.opts.quality}`;
    const url = j.output ? `/convert-files/${j.id}/${encodeURIComponent(j.output)}` : null;
    return `<div class="cvjob"><div style="min-width:0"><div class="t">${j.mode === "audio" ? "🎧" : "🎬"} ${esc(j.name || j.source.url || j.source.name || "arquivo")}</div>
      <div class="m"><span class="stat" style="color:${sc}">${sn}${RUN.includes(j.status) ? " " + Math.round((j.progress || 0) * 100) + "%" : ""}</span><span>${esc(desc)}</span>
        ${j.status === "pronto" ? `<span>${MB(ii.size)} → <b style="color:var(--text)">${MB(oi.size)}</b>${oi.width ? ` · ${oi.width}×${oi.height}` : ""}${oi.fps ? ` · ${oi.fps} fps` : ""}</span>` : ii.width ? `<span>original ${ii.width}×${ii.height} · ${MB(ii.size)}</span>` : ""}
        ${(j.notes || []).map(n => `<span class="hint" style="flex-basis:100%">ℹ︎ ${esc(n)}</span>`).join("")}
        ${j.error ? `<span style="color:var(--bad)">${esc(j.error.slice(0, 200))}</span>` : ""}</div>
      ${RUN.includes(j.status) ? `<div class="bar"><i style="width:${Math.round((j.progress || 0) * 100)}%"></i></div>` : ""}</div>
      <div class="pacts">${url ? `<a class="btn sm pri" href="${url}?dl=1">${I.dl}Baixar</a>` : ""}${j.status === "erro" ? `<button class="btn sm" onclick="Conv.retry('${j.id}')">Tentar de novo</button>` : ""}
        <button class="btn sm ghost" onclick="Conv.del('${j.id}')" title="apagar">${I.trash}</button></div></div>`;
  }).join("") || `<div class="hint">Nenhuma conversão ainda.</div>`;
  timerC = setTimeout(jobs, busy.length ? 1500 : 8000);
}
async function go() {
  const urls = ($("#cvurl")?.value || "").trim();
  if (!files.length && !urls && !picked.size) return toast("Escolha um arquivo, cole um link ou selecione um corte");
  const v = O.mode === "video";
  const options = v ? {mode: "video", format: O.vformat, resolution: O.resolution, quality: O.quality, fps: O.fps, enhance: O.enhance, target_mb: O.target_mb || null}
                    : {mode: "audio", format: O.aformat, bitrate: +O.bitrate, normalize: O.normalize, mono: O.mono};
  const fd = new FormData();
  fd.append("options", JSON.stringify(options)); fd.append("url", urls);
  fd.append("clips", [...picked].map(i => `${clipsList[i].project}:${clipsList[i].clip}`).join(","));
  files.forEach(f => fd.append("files", f));
  const b = $("#cvgo"); b.disabled = true; b.innerHTML = `<span class="spin"></span>${files.length ? "Enviando…" : "Criando…"}`;
  try { const r = await api("/api/convert", {method: "POST", body: fd}); toast(`${r.created.length} conversão(ões) na fila`); files = []; picked.clear(); O._urls = ""; render(); jobs() }
  catch (e) { toast(e.message); b.disabled = false; b.textContent = v ? "🎬 Converter vídeo" : "🎧 Extrair áudio" }
}
window.Conv = {route, leave,
  set: (k, v) => { O[k] = v === "true" ? true : v === "false" ? false : v; if (k === "quality") O.target_mb = ""; save(); render(); jobs() },
  mb: m => { O.target_mb = m; save(); render(); jobs() },
  add: fl => { files.push(...[...fl]); render(); jobs() }, rm: i => { files.splice(i, 1); render(); jobs() },
  pick: i => { picked.has(i) ? picked.delete(i) : picked.add(i); render(); jobs() }, go,
  retry: async id => { await postJSON(`/api/convert/${id}/retry`); jobs() },
  del: async id => { if (!confirm("Apagar esta conversão e o arquivo gerado?")) return; await api(`/api/convert/${id}`, {method: "DELETE"}); jobs() },
  open: () => postJSON("/api/convert/open"),
  isActive: () => active};
})();
