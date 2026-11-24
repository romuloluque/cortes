/* Página "Design System": mostra os tokens (lidos ao vivo do CSS) e os componentes com seus estados. Rota #design-system */
window.DSPage = (() => {
  const COLORS = [
    ["--bg", "Fundo da página"], ["--bg-sidebar", "Fundo da barra lateral"],
    ["--surface-1", "Superfície 1 (cards)"], ["--surface-2", "Superfície 2 (hover, campos)"], ["--surface-3", "Superfície 3 (menus, ativo)"],
    ["--border", "Borda"], ["--border-strong", "Borda forte"],
    ["--text", "Texto principal"], ["--text-muted", "Texto secundário"], ["--text-subtle", "Texto de apoio (dicas)"],
    ["--accent", "Destaque / ação principal"], ["--on-accent", "Texto sobre o destaque"],
    ["--violet", "Gancho / IA"], ["--success", "Sucesso"], ["--warning", "Aviso"], ["--danger", "Erro / destrutivo"], ["--info", "Informação"],
  ];
  const TYPE = [["--fs-3xl", "Título da tela inicial"], ["--fs-2xl", "Título de página"], ["--fs-xl", "Título de seção"], ["--fs-lg", "Título de card"],
    ["--fs-base", "Texto"], ["--fs-md", "Texto de controle"], ["--fs-sm", "Legenda"], ["--fs-xs", "Rótulo pequeno"], ["--fs-2xs", "Sobrelinha"]];
  const SPACE = ["--sp-1", "--sp-2", "--sp-3", "--sp-4", "--sp-5", "--sp-6", "--sp-7", "--sp-8", "--sp-9", "--sp-10"];
  const RADII = ["--r-xs", "--r-sm", "--r-md", "--r-lg", "--r-xl", "--r-full"];
  const SHADOWS = ["--shadow-sm", "--shadow-md", "--shadow-lg"];

  const v = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const lum = hex => {
    const m = /^#?([0-9a-f]{6})$/i.exec(hex); if (!m) return null;
    const c = [0, 2, 4].map(i => parseInt(m[1].slice(i, i + 2), 16) / 255).map(x => x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4);
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2];
  };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return x == null || y == null ? null : (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
  const toHex = col => { // normaliza qualquer cor do navegador para #rrggbb
    const el = document.createElement("i"); el.style.color = col; document.body.appendChild(el);
    const m = getComputedStyle(el).color.match(/[\d.]+/g); el.remove();
    return m ? "#" + m.slice(0, 3).map(n => (+n).toString(16).padStart(2, "0")).join("") : col;
  };

  function contrastRow(fg, bg, label) {
    const r = ratio(toHex(v(fg)), toHex(v(bg)));
    const ok = r >= 4.5;
    return `<tr><td>${label}</td><td><span class="dsx-sample" style="color:var(${fg});background:var(${bg})">Aa</span></td>
      <td class="mono">${r ? r.toFixed(2) : "–"}:1</td><td><span class="stat" style="color:var(${ok ? "--success" : "--danger"})">${ok ? "passa AA" : "não passa"}</span></td></tr>`;
  }

  function render() {
    document.title = "Design System · Cortes";
    const theme = document.documentElement.dataset.theme || "sistema";
    $("#main").innerHTML = `<div class="wrap dsx">
      <div class="page-head"><div><span class="pill">#design-system</span><h1 style="margin-top:10px">Design System</h1>
        <div class="meta">Tokens semânticos dos temas claro e escuro, tipografia, espaçamento e os componentes do app com seus estados. Os valores são lidos do CSS ao vivo (tema atual: <b>${theme}</b>).</div></div></div>

      <h2 class="section-title">Cores semânticas</h2>
      <div class="cardx" style="padding:0;overflow:auto"><table class="dsx-t">
        <thead><tr><th>Token</th><th>Uso</th><th>Valor atual</th></tr></thead>
        <tbody>${COLORS.map(([t, u]) => `<tr><td class="mono">${t}</td><td>${u}</td><td><span class="dsx-sw" style="background:var(${t})"></span><span class="mono">${toHex(v(t))}</span></td></tr>`).join("")}</tbody>
      </table></div>

      <h2 class="section-title">Contraste (texto)</h2>
      <div class="cardx" style="padding:0;overflow:auto"><table class="dsx-t">
        <thead><tr><th>Combinação</th><th>Amostra</th><th>Razão</th><th>WCAG</th></tr></thead>
        <tbody>
          ${contrastRow("--text", "--bg", "Texto principal sobre o fundo")}
          ${contrastRow("--text-muted", "--bg", "Texto secundário sobre o fundo")}
          ${contrastRow("--text-muted", "--surface-2", "Texto secundário sobre superfície 2")}
          ${contrastRow("--text-subtle", "--surface-1", "Texto de apoio sobre card")}
          ${contrastRow("--on-accent", "--accent", "Texto sobre o amarelo")}
        </tbody></table></div>

      <div class="dsx-2">
        <div><h2 class="section-title">Tipografia</h2><div class="cardx">
          ${TYPE.map(([t, u]) => `<div class="dsx-type"><span style="font-size:var(${t});font-weight:${t === "--fs-3xl" || t === "--fs-2xl" ? "var(--fw-black)" : "var(--fw-semibold)"}">${u}</span><span class="mono">${t} · ${v(t)}</span></div>`).join("")}
          <div class="dsx-type"><span>Pesos</span><span><b style="font-weight:var(--fw-regular)">400</b> · <b style="font-weight:var(--fw-medium)">550</b> · <b style="font-weight:var(--fw-semibold)">650</b> · <b style="font-weight:var(--fw-bold)">750</b> · <b style="font-weight:var(--fw-black)">800</b></span></div>
        </div></div>
        <div><h2 class="section-title">Espaçamento, raios e sombras</h2><div class="cardx">
          ${SPACE.map(t => `<div class="dsx-sp"><span class="mono">${t}</span><i style="width:var(${t})"></i><span class="mono">${v(t)}</span></div>`).join("")}
          <div class="dsx-row" style="margin-top:16px">${RADII.map(t => `<div class="dsx-rad" style="border-radius:var(${t})"><span class="mono">${t.replace("--r-", "")}</span></div>`).join("")}</div>
          <div class="dsx-row" style="margin-top:16px">${SHADOWS.map(t => `<div class="dsx-sh" style="box-shadow:var(${t})"><span class="mono">${t.replace("--shadow-", "")}</span></div>`).join("")}</div>
        </div></div>
      </div>

      <h2 class="section-title">Botões</h2>
      <div class="cardx"><table class="dsx-t dsx-states"><thead><tr><th></th><th>Padrão</th><th>Hover</th><th>Foco</th><th>Desabilitado</th><th>Carregando</th></tr></thead><tbody>
        ${[["pri", "Primário"], ["", "Secundário"], ["ghost", "Ghost"], ["danger", "Perigo"]].map(([c, n]) => `<tr><td>${n}</td>
          <td><button class="btn ${c}">${I.spark || ""}Criar cortes</button></td>
          <td><button class="btn ${c} is-hover">Criar cortes</button></td>
          <td><button class="btn ${c} is-focus">Criar cortes</button></td>
          <td><button class="btn ${c}" disabled>Criar cortes</button></td>
          <td><button class="btn ${c}" aria-busy="true"><span class="spin"></span>Criando…</button></td></tr>`).join("")}
        <tr><td>Tamanhos</td><td colspan="5"><span class="dsx-row"><button class="btn pri sm">Pequeno</button><button class="btn pri">Médio</button><button class="btn pri lg">Grande</button><button class="btn icon" aria-label="Ícone">${I.sliders || "⚙"}</button><button class="btn sm icon" aria-label="Ícone pequeno">${I.sliders || "⚙"}</button></span></td></tr>
      </tbody></table></div>

      <h2 class="section-title">Campos e seleção</h2>
      <div class="cardx"><div class="fgrid dsx-fg">
        <label class="field">Campo de texto<input type="text" placeholder="https://youtube.com/watch?v=…"></label>
        <label class="field">Com foco<input type="text" class="is-focus" value="podcast episódio 42"></label>
        <label class="field">Desabilitado<input type="text" disabled value="não editável"></label>
        <label class="field">Select<select><option>Melhores primeiro</option><option>Ordem do vídeo</option></select></label>
        <label class="field full">Textarea<textarea rows="2" placeholder="O que a IA deve procurar? ex.: momentos engraçados"></textarea></label>
      </div>
      <div class="dsx-row" style="margin-top:18px">
        <label class="switch"><input type="checkbox" checked><i></i>Gancho no início</label>
        <label class="switch"><input type="checkbox"><i></i>Efeitos sonoros</label>
        <div class="seg"><button class="on">Vertical</button><button>Prévia</button><button>Original</button></div>
        <span class="chips"><span class="chip on">momentos engraçados</span><span class="chip">dicas práticas</span><span class="chip"><b>10</b> cortes</span></span>
      </div>
      <div class="rgrid" style="margin-top:18px;display:grid;grid-template-columns:1fr 1fr;gap:10px">
        <label class="ropt on"><input type="radio" name="dsx-r" checked><b>É meu</b><span>live, podcast ou vídeo que eu fiz</span></label>
        <label class="ropt"><input type="radio" name="dsx-r"><b>Tenho autorização</b><span>o criador permite cortes</span></label>
      </div></div>

      <h2 class="section-title">Navegação e status</h2>
      <div class="cardx">
        <div class="tabs" style="padding:0;overflow:visible"><button class="on">Legenda</button><button>Edição</button><button>Visual</button><button>Post</button></div>
        <div class="dsx-row" style="margin-top:18px">
          <span class="pill">pill</span><span class="pill" style="position:relative">Posts e agenda <span class="badge" style="margin-left:6px">3</span></span>
          <span class="stat" style="color:var(--success)">pronto</span><span class="stat" style="color:var(--accent-text)">renderizando</span><span class="stat" style="color:var(--danger)">erro</span>
          <span><span class="dot run"></span> rodando</span><span><span class="dot ok"></span> concluído</span><span><span class="dot err"></span> falhou</span>
          <span>Atalhos: <kbd>I</kbd> <kbd>O</kbd> <kbd>Espaço</kbd></span>
          <span>Dica <span class="q" tabindex="0" data-tip="Tooltip explicativo: aparece ao passar o mouse ou focar com o teclado.">?</span></span>
        </div>
        <div style="margin-top:18px;display:grid;gap:10px;max-width:520px">
          <div class="bar"><i style="width:62%"></i></div>
          <div class="bar ind"><i></i></div>
        </div>
      </div>

      <h2 class="section-title">Avisos e estados</h2>
      <div style="display:grid;gap:10px">
        <div class="callout">${I.film || ""}<b>Neutro</b> · informação de contexto.</div>
        <div class="callout info">${I.info || ""}<b>Info</b> · o Instagram publica na hora pelo Mac.</div>
        <div class="callout ok">${I.check || ""}<b>Sucesso</b> · 10 cortes prontos.</div>
        <div class="callout warn">${I.warn || ""}<b>Aviso</b> · origem do conteúdo não definida.</div>
        <div class="callout accent">${I.spark || ""}<b>Destaque</b> · sugestão da IA.</div>
        <div class="errbox">Erro: não foi possível baixar o vídeo (HTTP 403).</div>
      </div>
      <div class="dsx-2" style="margin-top:12px">
        <div class="cardx"><div class="empty" style="padding:28px 8px">${I.film || ""}<b>Nenhum projeto ainda</b><span>Cole um link na tela inicial para criar os primeiros cortes.</span><a class="btn pri sm" href="#">Criar cortes</a></div></div>
        <div class="kpis"><div class="kpi"><div class="l">Visualizações</div><div class="v">12 mil</div></div><div class="kpi"><div class="l">Seguidores</div><div class="v">54</div></div><div class="kpi"><div class="l">Vídeos</div><div class="v">9</div></div></div>
      </div>
    </div>`;
    $$("#main .dsx-states .is-focus, #main .dsx-fg .is-focus").forEach(el => el.style.outline = "2px solid var(--accent)");
  }

  let mo;
  return {
    route() {
      render();
      // re-renderiza quando o tema muda, para os valores da tabela acompanharem
      mo && mo.disconnect();
      mo = new MutationObserver(() => location.hash === "#design-system" && render());
      mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    },
    leave() { mo && mo.disconnect(); mo = null },
  };
})();
