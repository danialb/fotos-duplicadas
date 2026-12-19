// Visor de fotos repetidas. Todo lo que viene de los ficheros entra con textContent, nunca como HTML. No hay ninguna orden de borrar.
"use strict";
(async () => {
  const $ = (i) => document.getElementById(i);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const btn = (text, fn, cls) => { const b = el("button", cls, text); b.type = "button"; b.onclick = fn; return b; };
  const SVG = (tag, at) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in at) e.setAttribute(k, at[k]); return e; };
  const num = (n) => n.toLocaleString("es-ES");
  const size = (n) => { let i = 0; while (n >= 1024 && i < 3) { n /= 1024; i++; } return n.toLocaleString("es-ES", { maximumFractionDigits: i > 1 && n < 100 ? 1 : 0 }) + " " + ["B", "KB", "MB", "GB"][i]; };
  const day = (t) => new Date(t * 1000).toLocaleDateString("es-ES", { day: "numeric", month: "short", year: "numeric" });
  const secs = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const plural = (n, a, b) => `${num(n)} ${n === 1 ? a : b}`;

  // ---- tema ----
  const root = document.documentElement;
  const ask = async (what, body) => { const r = await fetch(what, { method: "POST", headers: { "X-Fotos": "1" }, body: JSON.stringify(body || {}) }); if (!r.ok) throw new Error("el programa no responde"); return r.json(); };
  const S = await (await fetch("estado")).json(), keep = (d) => ask("guardar", d).catch(() => { $("sum").textContent = "No se ha podido guardar: ¿se ha cerrado la ventana del programa?"; });
  const setTheme = (t, save) => { root.dataset.theme = t; if (save) keep({ tema: t }); };
  setTheme(S.tema || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  $("theme").onclick = () => { setTheme(root.dataset.theme === "dark" ? "light" : "dark", true); draw(true); };

  // ---- datos ----
  const D = await (await fetch("datos.json")).json(), F = D.f, N = F.length;
  const d_ = 0, n_ = 1, s_ = 2, m_ = 3, k_ = 4, w_ = 5, h_ = 6, t_ = 7, cam_ = 8, fl_ = 9, sh_ = 10, li_ = 11, sec_ = 12;
  const PIC = 1, PLAY = 2, GPS = 4, SHOT = 8, CONV = 16, DOC = 32, PDF = 64, SND = 128;
  const isPic = (i) => F[i][fl_] & PIC, isVid = (i) => F[i][fl_] & PLAY, canSee = (i) => F[i][fl_] & (PIC | PLAY | DOC | PDF | SND);
  const sepr = D.raices[0].includes("\\") ? "\\" : "/";
  const join = (d, n) => (d.endsWith(sepr) ? d : d + sepr) + n;
  const path = (i) => join(D.carpetas[F[i][d_]], F[i][n_]);
  const many = D.raices.length > 1, R0 = D.raices[0];
  const rel = (p) => { if (many) { const r = D.raices.find((x) => p === x || p.startsWith(join(x, ""))); return r ? r.split(sepr).pop() + p.slice(r.length) : p; } return p === R0 ? "(la carpeta principal)" : p.startsWith(R0) ? p.slice(R0.length).replace(/^[\\/]/, "") : p; };
  const fname = (n) => rel(D.carpetas[n]);
  const when = (i) => F[i][t_] || F[i][m_];
  const cls = (k) => (k === "imagen" ? 0 : k === "vídeo" ? 1 : 2), CLS = ["Fotos", "Vídeos", "Documentos y otros"], VAR = ["--s1", "--s2", "--s3"];
  const tone = (v) => getComputedStyle(root).getPropertyValue(v).trim();
  const T = D.carpetas.map(() => ({ own: 0, n: 0, sum: 0, nn: 0, kids: [], files: [] }));
  F.forEach((f, i) => { const t = T[f[d_]]; t.own += f[s_]; t.n++; t.files.push(i); });
  D.padre.forEach((p, i) => { if (p >= 0) T[p].kids.push(i); });
  for (let i = T.length - 1; i >= 0; i--) { T[i].sum += T[i].own; T[i].nn += T[i].n; }
  { const depth = (i) => { let d = 0; while (D.padre[i] >= 0) { i = D.padre[i]; d++; } return d; };
    const order = T.map((_, i) => i).sort((a, b) => depth(b) - depth(a));
    for (const i of order) { const p = D.padre[i]; if (p >= 0) { T[p].sum += T[i].sum; T[p].nn += T[i].nn; } } }
  const tops = T.map((_, i) => i).filter((i) => D.padre[i] < 0);
  const inside = (f, top) => { while (f >= 0) { if (f === top) return true; f = D.padre[f]; } return false; };

  // ---- estado ----
  let gone = new Set(), view = "resumen", shown = 1, marksOnly = false, minHeavy = 10, sortBy = "s", sortUp = false, mapAt = null, galSort = "fecha", galSize = 150, span = "año";
  const Q = { text: "", folder: "", kind: "", year: "", min: 0, month: "", ext: "", pair: null };
  // carpeta buena (lo de dentro siempre se queda), favoritas y proyectos de programación
  const GOOD = new Set(S.buenas), STAR = new Set(S.estrellas), YES = new Set(S.si), NOPE = new Set(S.noes), PROOT = new Set(D.proyectos); let pMode = S.proyectos || "no", freed = S.borrado || 0, PROJ, GOODF, WF = null; const dead = new Set();
  const spread = (on) => { const r = new Int8Array(T.length).fill(-1); for (let n = 0; n < T.length; n++) { const up = []; let d = n, v = 0; while (d >= 0) { if (r[d] >= 0) { v = r[d]; break; } up.push(d); const q = on(d); if (q !== null) { v = q; break; } d = D.padre[d]; } for (const x of up) r[x] = v; } return r; };
  const ext = (i) => { const n = F[i][n_], p = n.lastIndexOf("."); return p > 0 ? n.slice(p + 1).toLowerCase() : ""; };
  const guarded = (i) => GOODF[F[i][d_]] === 1 || (STAR.size > 0 && STAR.has(path(i)));
  function arrange() {                                                   // la propuesta de cada grupo, contando con lo que ha dicho la persona
    PROJ = spread((n) => (YES.has(D.carpetas[n]) ? 1 : NOPE.has(D.carpetas[n]) ? 0 : PROOT.has(n) ? 1 : null)); GOODF = spread((n) => (GOOD.has(D.carpetas[n]) ? 1 : null)); WF = null;
    for (const g of D.grupos) { g.f0 ||= g.f; g.why0 ??= g.why; const l = g.f0; let k = STAR.size ? l.find((i) => STAR.has(path(i))) : undefined, w = "la elegiste como favorita"; if (k == null && GOOD.size) { k = l.find((i) => GOODF[F[i][d_]]); w = "está en tu carpeta buena"; } if (k == null && PROJ[F[l[0]][d_]]) { k = l.find((i) => !PROJ[F[i][d_]]); w = "la otra es de un proyecto de programación"; }
      if (k == null || k === l[0]) { g.f = l; g.why = k != null && k === l[0] && (STAR.has(path(k)) || GOODF[F[k][d_]]) ? w : g.why0; } else { g.f = [k, ...l.filter((i) => i !== k)]; g.why = w; } g.b = g.f.slice(1).reduce((s, i) => s + F[i][s_], 0); }
  }
  const M = new Set(S.marcas), NO = new Set(S.no), SEEN = new Set(S.vistos || []), DONE = new Set(S.cribadas || []); let saving = null, showNo = false;
  const later = () => { clearTimeout(saving); saving = setTimeout(() => keep({ marcas: [...M], no: [...NO], vistos: [...SEEN], cribadas: [...DONE], buenas: [...GOOD], estrellas: [...STAR], si: [...YES], noes: [...NOPE], borrado: freed }), 400); };
  const store = () => { later(); foot(); };
  const gkey = (g) => (g.key ||= g.c + "|" + g.f.map(path).sort().join("|").split("").reduce(([x, y], c) => { const n = c.charCodeAt(0); return [Math.imul(x ^ n, 2654435761), Math.imul(y ^ n, 1597334677)]; }, [3735928559, 1103547991]).map((v) => (v >>> 0).toString(36)).join("-") + "-" + g.f.length);
  const marked = () => !M.size ? [] : F.map((_, i) => i).filter((i) => M.has(path(i)) && !gone.has(i));
  const foot = () => { const a = marked(); $("foot").hidden = !a.length; $("marks").textContent = `${plural(a.length, "marcado", "marcados")} · ${size(a.reduce((s, i) => s + F[i][s_], 0))}`; };
  const year = (i) => new Date(when(i) * 1000).getFullYear(), month = (i) => { const d = new Date(when(i) * 1000); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
  const words = () => Q.text.toLowerCase().split(/\s+/).filter(Boolean);
  function passer(code) {                                               // code: también los proyectos de programación
    const w = words(), fo = Q.folder === "" ? null : +Q.folder, ok = fo === null ? null : T.map((_, i) => inside(i, fo));
    return (i) => { const f = F[i]; return !gone.has(i) && (code || pMode === "todo" || PROJ[f[d_]] === (pMode === "solo" ? 1 : 0)) && (!Q.ext || ext(i) === Q.ext) && (!ok || ok[f[d_]]) && (!Q.kind || f[k_] === Q.kind) && (!Q.min || f[s_] >= Q.min * 1048576)
      && (!Q.year || year(i) === +Q.year) && (!Q.month || month(i) === Q.month) && (!w.length || (() => { const p = path(i).toLowerCase(); return w.every((x) => p.includes(x)); })()); };
  }
  const left = (g) => g.f.filter((i) => !gone.has(i));
  const CATS = {
    identicas: ["Idénticas", "El mismo fichero, igual byte a byte, aunque tenga otro nombre. Puedes borrar las que sobran sin perder nada."],
    misma: ["Misma foto", "La misma imagen en otro fichero: otro tamaño, otra calidad o reenviada. Te proponemos quedarte la mejor, pero échale un vistazo."],
    videos: ["Mismo vídeo", "Duran lo mismo y enseñan el mismo fotograma, así que casi seguro son el mismo vídeo reenviado o recomprimido. Reprodúcelos antes de decidir: uno podría estar recortado."],
    audios: ["Mismo audio", "Duran lo mismo y suenan igual al principio, así que casi seguro son la misma canción o nota de voz con otra calidad o formato. Escúchalos antes de decidir."],
    parecidas: ["Parecidas", "Fotos casi iguales, como las ráfagas. No son copias: mira cuál ha salido mejor antes de quitar ninguna."],
    capturas: ["Capturas casi iguales", "Capturas de pantalla que cambian muy poco. Puede ser una línea o un mensaje: compáralas en «Diferencias»."],
  };
  const groupsOf = (c) => { const ok = passer(), p = Q.pair; return D.grupos.filter((g) => { if (c && g.c !== c) return false; if (NO.has(gkey(g)) !== showNo) return false; const l = left(g); if (l.length < 2 || !l.some(ok)) return false;
    return !p || (l.some((i) => F[i][d_] === p[0]) && l.some((i) => F[i][d_] === p[1])); }); };
  const spare = (gs) => gs.reduce((s, g) => s + left(g).slice(1).reduce((a, i) => a + F[i][s_], 0), 0);
  const VIEWS = [["resumen", "Resumen"],
    ["limpiar", "Por dónde empezar", 0, "Limpiar"], ["decidir", "Decidir por carpetas"], ["rapido", "Modo rápido"], ["criba", "Criba rápida"], ["objetivo", "Objetivo de espacio"], ["reglas", "Marcar con reglas"], ["marcadas", "Borrar lo marcado"], ["diario", "Diario de lo quitado"],
    ["identicas", CATS.identicas[0], 1, "Repetidas"], ["misma", CATS.misma[0], 1], ["videos", CATS.videos[0], 1], ["audios", CATS.audios[0], 1], ["parecidas", CATS.parecidas[0], 1], ["capturas", CATS.capturas[0], 1],
    ["turnos", "Revisar por turnos"], ["pesados", "Grandes repetidos"], ["iguales", "Carpetas repetidas"], ["zips", "ZIP ya descomprimidos"], ["versiones", "Versiones de documentos"], ["nombres", "Mismo nombre, distinto"],
    ["gemelos", "Copias de un proyecto", 0, "Proyectos y datos"], ["repos", "Repositorios"], ["modulos", "Carpetas node_modules"], ["series", "Series por fecha o número"], ["instaladores", "Instaladores"],
    ["comparar", "¿Puedo quitar esta copia?", 0, "Copias de seguridad"], ["solas", "Sin copia"], ["paralelo", "Comparar dos carpetas"], ["discos", "Otros discos"], ["salud", "Ficheros estropeados"], ["danados", "Dañados"],
    ["galeria", "Galería", 0, "Ver y buscar"], ["favoritas", "Favoritas"], ["momentos", "Por días y viajes"], ["reenviadas", "WhatsApp y reenviadas"], ["textos", "Texto de las capturas"], ["caducas", "Capturas caducadas"], ["arbol", "Árbol de carpetas"], ["mapa", "Mapa de espacio"], ["extensiones", "Por extensión"], ["antiguas", "Por antigüedad"], ["ficheros", "Todos los ficheros"], ["revisar", "Para revisar"]];
  const go = (v, hold) => { if (v !== view) last = null; view = v; shown = 1; showNo = false; if (!hold) { Q.pair = null; marksOnly = false; } draw(); $("main").focus({ preventScroll: true }); };

  // ---- ayudas de la página ----
  const tip = $("tip");
  const hint = (node, text) => { const on = (x, y) => { tip.textContent = typeof text === "function" ? text() : text; tip.hidden = false; const b = tip.getBoundingClientRect(); tip.style.left = Math.max(6, Math.min(x + 14, innerWidth - b.width - 8)) + "px"; tip.style.top = (y + 18 + b.height > innerHeight ? y - b.height - 10 : y + 18) + "px"; };
    node.addEventListener("pointermove", (e) => on(e.clientX, e.clientY)); node.addEventListener("pointerleave", () => { tip.hidden = true; });
    node.addEventListener("focus", () => { const b = node.getBoundingClientRect(); on(b.left, b.bottom - 14); }); node.addEventListener("blur", () => { tip.hidden = true; }); };
  const post = async (what, i) => { const r = await fetch(`${what}/${i}`, { method: "POST", headers: { "X-Fotos": "1" } }); if (!r.ok && what === "abrir") { gone.add(i); draw(true); } };
  const where = (i) => btn("Ver en su carpeta", () => post("abrir", i));
  function markBox(i, g, after) {
    const l = el("label", "mk"), x = el("input"); x.type = "checkbox"; x.checked = M.has(path(i)); if (guarded(i) && !x.checked) { x.disabled = true; l.append(x, STAR.has(path(i)) ? "Favorita" : "Carpeta buena"); hint(l, "Protegida: no se puede marcar"); return l; }
    x.onchange = () => { x.checked ? M.add(path(i)) : M.delete(path(i)); store(); after?.(x.checked); if (x.checked && g && left(g).every((j) => M.has(path(j)))) alert("Ojo: has marcado TODAS las de este grupo. Deja al menos una sin marcar."); };
    l.append(x, "Me sobra"); return l;
  }
  // ---- botón derecho sobre cualquier fichero o carpeta ----
  const menu = $("menu"); let back = null;
  const copy = async (t) => { try { await navigator.clipboard.writeText(t); } catch { const a = el("textarea"); a.value = t; document.body.append(a); a.select(); document.execCommand("copy"); a.remove(); } };
  const star = (i) => { const p = path(i); if (STAR.has(p)) STAR.delete(p); else { STAR.add(p); M.delete(p); } arrange(); store(); $("big").hidden ? draw(true) : show(); };
  const filesUnder = (n) => { const out = [], st = [n]; while (st.length) { const d = st.pop(); out.push(...T[d].files); st.push(...T[d].kids); } return out; };
  const unmenu = (focus) => { if (menu.hidden) return; menu.hidden = true; menu.replaceChildren(); if (focus) back?.focus?.({ preventScroll: true }); };
  function openMenu(x, y, i, f) {                                        // i: un fichero · f: una carpeta
    unpeek(); tip.hidden = true; back = document.activeElement; menu.replaceChildren(); const small = $("big").hidden;
    const it = (t, fn) => { const b = btn(t, () => { unmenu(true); fn(); }); b.setAttribute("role", "menuitem"); menu.append(b); };
    if (i != null) {
      menu.append(el("div", "name", F[i][n_])); const here = !gone.has(i), ms = kin().mates(i);
      if (here) it("Abrir la ubicación", () => post("abrir", i)); else menu.append(el("div", "small", "Ya no está en su sitio"));
      if (here && small && canSee(i)) it("Ver en grande", () => look([i], 0));
      if (ms.length && small) it(`Ver sus copias (${num(ms.length)})`, () => look([i, ...ms], 0));
      if (here) it(STAR.has(path(i)) ? "Quitar de favoritas" : "Añadir a favoritas", () => star(i));
      if (here && (M.has(path(i)) || !guarded(i))) it(M.has(path(i)) ? "Quitar la marca «Me sobra»" : "Marcar «Me sobra»", () => { M.has(path(i)) ? M.delete(path(i)) : M.add(path(i)); store(); small ? draw(true) : show(); });
      it("Copiar la ruta", () => copy(path(i))); it("Copiar el nombre", () => copy(F[i][n_]));
      if (small) it("Ver todo lo de su carpeta", () => { setFilter("folder", String(F[i][d_])); go("ficheros"); });
    } else {
      menu.append(el("div", "name", fname(f))); it("Abrir la carpeta", () => post("carpeta", f)); it("Ver en el árbol", () => { let d = f; while (d >= 0) { openT.add(d); d = D.padre[d]; } go("arbol"); document.querySelector(`.tree [data-f="${f}"]`)?.scrollIntoView({ block: "center" }); }); it("Ver sus ficheros", () => { setFilter("folder", String(f)); go("ficheros"); });
      it(GOOD.has(D.carpetas[f]) ? "Ya no es mi carpeta buena" : "Es mi carpeta buena: quedarme lo de aquí", () => { const p = D.carpetas[f]; GOOD.has(p) ? GOOD.delete(p) : GOOD.add(p); if (GOOD.has(p)) filesUnder(f).forEach((i) => M.delete(path(i))); arrange(); store(); draw(true); });
      it(PROJ[f] ? "No es un proyecto de programación" : "Es un proyecto de programación", () => { const p = D.carpetas[f], was = PROJ[f]; YES.delete(p); NOPE.delete(p); (was ? NOPE : YES).add(p); arrange(); store(); draw(true); });
      it("¿Puedo quitarla?", () => { cmpA = String(f); cmpB = ""; cmpShow = null; go("comparar"); }); it("Copiar la ruta", () => copy(D.carpetas[f]));
    }
    menu.hidden = false; const b = menu.getBoundingClientRect(); menu.style.left = Math.max(6, Math.min(x, innerWidth - b.width - 6)) + "px"; menu.style.top = Math.max(6, Math.min(y, innerHeight - b.height - 6)) + "px";
    menu.querySelector("button").focus({ preventScroll: true });
  }
  addEventListener("contextmenu", (e) => {                                // con Mayúsculas sale el menú normal del navegador
    if (menu.contains(e.target)) return e.preventDefault(); const n = e.target.closest?.("[data-i],[data-f]"); if (!n || e.shiftKey) return unmenu(); e.preventDefault();
    const r = n.getBoundingClientRect(), key = !e.clientX && !e.clientY, x = key ? r.left + 20 : e.clientX, y = key ? r.top + 20 : e.clientY; if (n.dataset.i != null) openMenu(x, y, +n.dataset.i); else openMenu(x, y, null, +n.dataset.f);
  });
  addEventListener("pointerdown", (e) => { if (!menu.contains(e.target)) unmenu(); }, true); addEventListener("blur", () => unmenu()); addEventListener("wheel", (e) => { if (!menu.contains(e.target)) unmenu(); }, { passive: true });
  menu.addEventListener("keydown", (e) => { const b = [...menu.querySelectorAll("button")], p = b.indexOf(document.activeElement), to = { ArrowDown: p + 1, ArrowUp: p - 1, Home: 0, End: b.length - 1 }[e.key]; e.stopPropagation(); if (to != null) { e.preventDefault(); b[(to + b.length) % b.length].focus(); } if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); unmenu(true); } });

  function thumb(i, cl = "pic") {
    const b = el("button", cl); b.type = "button"; b.dataset.i = i; b.setAttribute("aria-label", "Ver en grande " + F[i][n_]);
    if (isPic(i)) { const m = el("img"); m.loading = "lazy"; m.decoding = "async"; m.alt = ""; m.src = "mini/" + i; m.onerror = () => { m.remove(); b.append("Sin vista previa"); }; b.append(m); }
    else if (isVid(i) || F[i][k_] === "vídeo") { const m = el("img"), t = isVid(i) ? "▶ " + (F[i][sec_] ? secs(F[i][sec_]) : "vídeo") : F[i][k_]; m.loading = "lazy"; m.alt = ""; m.src = "mini/" + i; m.onerror = () => m.remove(); b.append(m, el("span", "v", t)); }
    else if (F[i][fl_] & (DOC | PDF | SND)) b.textContent = (F[i][fl_] & SND ? "♪ " : "") + (F[i][n_].split(".").pop() || "").toUpperCase();
    else b.textContent = isVid(i) ? "▶ " + (F[i][sec_] ? secs(F[i][sec_]) : "Vídeo") : F[i][k_][0].toUpperCase() + F[i][k_].slice(1);
    peek(b, i); return b;
  }
  // ---- vista previa al pasar el ratón: la foto en grande, o el vídeo en marcha y sin sonido ----
  const pv = $("pv"), calm = matchMedia("(prefers-reduced-motion: reduce)"); let pvOn = S.previa !== false, pvT = null, pvAt = -1;
  const canPeek = (i) => isPic(i) || F[i][k_] === "vídeo" || F[i][fl_] & (DOC | PDF);
  function paper(i, small) {                                             // un documento: el PDF con el lector del navegador, lo demás en sencillo
    if (F[i][fl_] & PDF) { const f = el("iframe"); f.title = F[i][n_]; f.src = `pdf/${i}#` + (small ? "toolbar=0&navpanes=0&view=FitH" : "view=FitH"); return f; }
    const b = el("div", "paper", "Abriendo…"); if (!small) b.tabIndex = 0;
    fetch("doc/" + i).then((r) => r.json()).then((d) => { b.textContent = ""; if (d.nota) b.append(el("p", "note", d.nota)); if (d.tipo === "texto") b.append(el("pre", "", small ? d.texto.slice(0, 2500) : d.texto));
      if (d.tipo === "tabla") { const t = el("table"); d.filas.slice(0, small ? 25 : 300).forEach((f) => { const r = el("tr"); (small ? f.slice(0, 8) : f).forEach((c) => r.append(el("td", "", c))); t.append(r); }); b.append(t); } }).catch(() => { b.textContent = "No se puede enseñar."; }); return b;
  }
  const stopVideo = (box) => box.querySelectorAll("video,audio").forEach((v) => { v.onerror = v.onloadedmetadata = null; v.pause(); v.removeAttribute("src"); v.load(); });
  const unpeek = () => { clearTimeout(pvT); if (pv.hidden) return; stopVideo(pv); pv.hidden = true; pv.replaceChildren(); pvAt = -1; };
  function player(i, opts = {}) {                                        // si el navegador no lo entiende, lo convierte ffmpeg sobre la marcha
    const v = el("video"); let conv = false; v.playsInline = true; Object.assign(v, opts); v.offset = 0;
    const convert = (t) => { if (!D.tiras) return; conv = true; v.offset = Math.floor(t); v.src = `convertido/${i}/${v.offset}`; if (v.autoplay) v.play().catch(() => {}); };
    v.onerror = () => { if (!conv) convert(0); }; v.onloadedmetadata = () => { if (!conv && !v.videoWidth) convert(0); };
    v.jump = (t) => { if (conv) { v.autoplay = true; convert(t); } else { v.currentTime = t; } };
    if (F[i][fl_] & CONV) convert(0); else v.src = "video/" + i; return v;
  }
  function film(i, onpick) {                                             // momentos del vídeo, de principio a fin
    if (!D.tiras || !F[i][sec_]) return null; const s = el("div", "strip"), src = "tira/" + i;
    for (let n = 0; n < D.tiras; n++) { const c = el(onpick ? "button" : "div"), m = el("img"), t = F[i][sec_] * (n + .5) / D.tiras; m.alt = ""; m.src = src; m.onload = () => { const w = m.naturalWidth / D.tiras * (c.clientHeight / m.naturalHeight); m.style.left = `${(c.clientWidth - w) / 2 - n * w}px`; m.style.clipPath = `inset(0 ${(D.tiras - 1 - n) * 100 / D.tiras}% 0 ${n * 100 / D.tiras}%)`; }; m.onerror = () => s.remove(); c.append(m); if (onpick) { c.type = "button"; c.setAttribute("aria-label", "Ir a " + secs(t)); hint(c, secs(t)); c.onclick = () => onpick(t); } s.append(c); } return s;
  }
  function peekNow(i, box) {
    if (!$("big").hidden || !menu.hidden || gone.has(i)) return; unpeek(); pvAt = i; tip.hidden = true; const m = el("div", "m");
    pv.className = F[i][fl_] & (DOC | PDF) ? "doc" : ""; if (F[i][fl_] & (DOC | PDF)) m.append(paper(i, true));
    else if (F[i][k_] === "vídeo" && isVid(i) && !calm.matches) { const v = player(i, { muted: true, loop: true, autoplay: true, poster: "mini/" + i }); m.append(v); }
    else { const a = el("img"); a.alt = ""; a.src = "mini/" + i; m.append(a); const b = new Image(); b.onload = () => { if (pvAt === i) a.src = b.src; }; b.src = "medio/" + i; }
    pv.append(m); if (F[i][k_] === "vídeo") { const f = film(i); if (f) pv.append(f); } pv.append(el("div", "name", F[i][n_]), el("div", "", facts(i)), el("div", "path", fname(F[i][d_]))); pv.hidden = false;
    const w = pv.offsetWidth, h = pv.offsetHeight, right = box.right + 12 + w <= innerWidth, left = box.left - 12 - w >= 0; pv.style.left = (right ? box.right + 12 : left ? box.left - 12 - w : Math.max(6, innerWidth - w - 6)) + "px"; pv.style.top = Math.max(6, Math.min(box.top, innerHeight - h - 6)) + "px";
  }
  const peek = (node, i) => { if (!canPeek(i)) return; node.addEventListener("pointerenter", (e) => { if (!pvOn || e.pointerType !== "mouse") return; clearTimeout(pvT); pvT = setTimeout(() => node.isConnected && peekNow(i, node.getBoundingClientRect()), 280); }); node.addEventListener("pointerleave", unpeek); node.addEventListener("pointerdown", unpeek); };
  const peekLabel = () => { $("peek").setAttribute("aria-pressed", pvOn); $("peek").textContent = "Vista previa al pasar el ratón: " + (pvOn ? "sí" : "no"); }; peekLabel();
  $("peek").onclick = () => { pvOn = !pvOn; keep({ previa: pvOn }); peekLabel(); unpeek(); }; addEventListener("scroll", unpeek, { passive: true });
  const facts = (i) => [F[i][w_] ? `${F[i][w_]}×${F[i][h_]}` : "", F[i][sec_] ? secs(F[i][sec_]) : "", size(F[i][s_]), day(when(i))].filter(Boolean).join(" · ");
  // cuántos se enseñan de cada cosa: se elige arriba, vale para todas las listas y se recuerda
  const STEPS = [15, 30, 45, 60, 100, 200, 500]; let PER = STEPS.includes(S.cuantos) ? S.cuantos : 15;
  const moreBar = (n, total, add, all, less) => { const b = el("div", "bar more"); if (total > n) b.append(btn(`Ver ${num(Math.min(PER, total - n))} más`, add)); if (total > n && total <= 2000) b.append(btn(`Ver los ${num(total)}`, all)); if (n > PER) b.append(btn("Ver menos", less, "quiet")); b.append(el("span", "soft small", `Se ven ${num(Math.min(n, total))} de ${num(total)}`)); return b; };
  const more = (m, total, per = PER) => { if (total > PER && total > per || shown > 1) m.append(moreBar(shown * per, total, () => { shown++; draw(true); }, () => { shown = Math.ceil(total / per); draw(true); }, () => { shown = 1; draw(); })); };
  function pager(box, L, render) {                                       // una lista dentro de otra cosa: se amplía sin redibujar lo demás
    let n = PER; const body = el("div"), tail = el("div"); box.append(body, tail);
    const paint = () => { body.replaceChildren(render(L.slice(0, n))); tail.replaceChildren(); if (L.length > PER) tail.append(moreBar(n, L.length, () => { n += PER; paint(); }, () => { n = L.length; paint(); }, () => { n = PER; paint(); })); }; paint();
  }
  const none = (m, t) => m.append(el("p", "soft", t));

  // ---- filtros (una fila, para todo) ----
  function filters() {
    const f = $("filters"); f.onsubmit = (e) => e.preventDefault();
    const s = el("input"); s.type = "search"; s.placeholder = "Buscar por nombre o carpeta"; s.setAttribute("aria-label", s.placeholder); let t;
    s.oninput = () => { clearTimeout(t); t = setTimeout(() => { Q.text = s.value; shown = 1; draw(true); }, 250); };
    const pick = (label, key, opts) => { const x = el("select"); x.setAttribute("aria-label", label); x.append(new Option(label, "")); opts.forEach(([v, n]) => x.append(new Option(n, v))); x.onchange = () => { Q[key] = key === "min" ? +x.value : x.value; if (key === "year") Q.month = ""; shown = 1; draw(true); }; x.dataset.k = key; return x; };
    const big = T.map((_, i) => i).filter((i) => D.padre[i] >= 0 && T[i].nn).sort((a, b) => T[b].sum - T[a].sum).slice(0, 400).sort((a, b) => fname(a).localeCompare(fname(b)));
    const years = [...new Set(F.map((_, i) => year(i)))].filter((y) => y > 1980 && y < 2100).sort((a, b) => b - a), kinds = [...new Set(F.map((x) => x[k_]))];
    f.append(s, pick("Todas las carpetas", "folder", [...(many ? tops.map((i) => [i, fname(i)]) : []), ...big.map((i) => [i, fname(i)])]), pick("Todos los tipos", "kind", kinds.map((k) => [k, k[0].toUpperCase() + k.slice(1)])),
      pick("Cualquier año", "year", years.map((y) => [y, y])), pick("Cualquier tamaño", "min", [1, 10, 50, 100, 500, 1000].map((x) => [x, `Más de ${x >= 1000 ? "1 GB" : x + " MB"}`])),
      ...(D.proyectos.length || YES.size ? [(() => { const x = el("select"); x.id = "proj"; x.setAttribute("aria-label", "Proyectos de programación"); [["no", "Sin proyectos de programación"], ["todo", "Con proyectos también"], ["solo", "Solo los proyectos"]].forEach(([v, n]) => x.append(new Option(n, v))); x.value = pMode; x.onchange = () => { pMode = x.value; WF = null; shown = 1; keep({ proyectos: pMode }); draw(true); }; return x; })()] : []),
      (() => { const b = btn("", () => { Q.ext = ""; draw(true); }); b.id = "extb"; b.hidden = true; return b; })(),
      (() => { const l = el("label", "many", "Mostrar"), x = el("select"); STEPS.forEach((n) => x.append(new Option(n, n))); x.value = PER; x.setAttribute("aria-label", "Cuántos se muestran de cada cosa"); x.onchange = () => { PER = +x.value; shown = 1; keep({ cuantos: PER }); draw(true); }; l.append(x); return l; })(),
      btn("Quitar filtros", () => { Object.assign(Q, { text: "", folder: "", kind: "", year: "", min: 0, month: "", ext: "", pair: null }); marksOnly = false; s.value = ""; f.querySelectorAll("select[data-k]").forEach((x) => { x.value = ""; }); draw(true); }, "quiet"));
  }
  const setFilter = (key, v) => { Q[key] = v; const x = $("filters").querySelector(`[data-k=${key}]`); if (x) x.value = v; };

  // ---- gráficos ----
  function columns(items, { onpick, picked, unit, label }) {                   // una serie: un solo color, sin leyenda
    const W = 900, H = 220, L = 46, B = 26, max = Math.max(1, ...items.map((x) => x.v)), step = (() => { const p = 10 ** Math.floor(Math.log10(max / 4 || 1)); return Math.max(1, [1, 2, 5, 10].map((k) => k * p).find((k) => max / k <= 5)); })();
    const s = SVG("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Gráfico de ${unit}` }), y = (v) => H - B - (v / (Math.ceil(max / step) * step)) * (H - B - 14), slot = (W - L) / items.length, bw = Math.min(24, Math.max(2, slot - 2));
    for (let v = 0; v <= max + step * .99; v += step) { s.append(SVG("line", { class: "grid", x1: L, x2: W, y1: y(v), y2: y(v) })); const t = SVG("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }); t.textContent = num(v); s.append(t); }
    const every = Math.ceil(items.length / 14);
    items.forEach((x, i) => { const cx = L + slot * (i + .5), top = y(x.v), h = H - B - top, r = Math.min(4, bw / 2, h);
      const hit = SVG("rect", { class: "hit", x: L + slot * i, y: 0, width: slot, height: H - B, tabindex: 0, role: "button", "aria-label": `${x.l}: ${num(x.v)} ${unit}` }); hit.onclick = () => onpick(x); hit.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onpick(x); } }; hint(hit, label ? label(x) : `${x.l}\n${num(x.v)} ${unit}${x.s ? " · " + size(x.s) : ""}`);
      s.append(hit); if (x.v) s.append(SVG("path", { class: "col" + (picked && picked !== x.k ? " off" : ""), "pointer-events": "none", d: `M${cx - bw / 2},${H - B}v${-(h - r)}q0,${-r} ${r},${-r}h${bw - 2 * r}q${r},0 ${r},${r}v${h - r}z` }));
      if (i % every === 0) { const t = SVG("text", { x: cx, y: H - 8, "text-anchor": "middle" }); t.textContent = x.short || x.l; s.append(t); } });
    return s;
  }
  function timeline(list, onpick) {
    const c = el("section", "card"), by = new Map(), key = span === "año" ? year : month;
    for (const i of list) { const k = key(i), v = by.get(k) || [0, 0]; v[0]++; v[1] += F[i][s_]; by.set(k, v); }
    const ks = [...by.keys()].sort(), items = []; const name = (k) => (span === "año" ? String(k) : new Date(k + "-15").toLocaleDateString("es-ES", { month: "long", year: "numeric" }));
    if (ks.length) { if (span === "año") for (let y = Math.max(+ks[0], +ks.at(-1) - 40); y <= +ks.at(-1); y++) items.push(y); else { let [y, m] = ks[0].split("-").map(Number); const end = ks.at(-1); for (let z = 0; z < 600; z++) { const k = `${y}-${String(m).padStart(2, "0")}`; items.push(k); if (k === end) break; if (++m > 12) { m = 1; y++; } } } }
    const it = (span === "año" ? items : items.slice(-120)).map((k) => ({ k, l: name(k), short: span === "año" ? String(k) : new Date(k + "-15").toLocaleDateString("es-ES", { month: "short", year: "2-digit" }), v: by.get(k)?.[0] || 0, s: by.get(k)?.[1] || 0 }));
    const h = el("div", "bar"); h.append(el("h3", "", `Fotos y vídeos por ${span}`)); for (const k of ["año", "mes"]) { const b = btn("Por " + k, () => { span = k; draw(true); }); b.setAttribute("aria-pressed", span === k); h.append(b); }
    c.append(h); it.length ? c.append(columns(it, { onpick, picked: span === "año" ? +Q.year || null : Q.month || null, unit: "fotos y vídeos" }), el("p", "soft small", "Pulsa una columna para ver solo esas fotos." + (items.length > 120 && span === "mes" ? " Se ven los últimos 120 meses." : ""))) : none(c, "Sin fechas que enseñar.");
    return c;
  }
  function typeBar(list) {
    const c = el("section", "card"), v = [0, 0, 0], k = {}; for (const i of list) { v[cls(F[i][k_])] += F[i][s_]; const x = (k[F[i][k_]] ||= [0, 0]); x[0]++; x[1] += F[i][s_]; }
    const tot = v[0] + v[1] + v[2] || 1, bar = el("div", "seg"), leg = el("div", "legend");
    v.forEach((x, n) => { if (!x) return; const p = x * 100 / tot, i = el("i", "s" + (n + 1), p > 7 ? Math.round(p) + " %" : ""); i.style.flexGrow = x; i.style.flexBasis = 0; i.tabIndex = 0; i.setAttribute("aria-label", `${CLS[n]}: ${size(x)}`); hint(i, `${CLS[n]}\n${size(x)} · ${p.toFixed(1).replace(".", ",")} %`); bar.append(i); const l = el("span"); l.append(el("i", "s" + (n + 1)), CLS[n]); leg.append(l); });
    const t = el("table"), hd = el("tr"); ["Tipo", "Ficheros", "Ocupan"].forEach((x, n) => hd.append(el("th", n ? "n" : "", x))); t.append(hd);
    for (const [a, b] of Object.entries(k).sort((x, y) => y[1][1] - x[1][1])) { const r = el("tr"); r.append(el("td", "", a[0].toUpperCase() + a.slice(1)), el("td", "n", num(b[0])), el("td", "n", size(b[1]))); t.append(r); }
    c.append(el("h3", "", "Qué tipo de ficheros ocupan el espacio"), bar, leg, t); return c;
  }
  function folderBars(ok) {
    const c = el("section", "card"), v = T.map((t, i) => [i, t.files.reduce((s, f) => s + (ok(f) ? F[f][s_] : 0), 0)]).filter((x) => x[1]).sort((a, b) => b[1] - a[1]), max = v[0]?.[1] || 1; c.append(el("h3", "", "Las carpetas que más ocupan"));
    pager(c, v, (L) => { const g = el("div", "hb"); for (const [i, s] of L) { const b = el("div", "b"), bar = el("i"); bar.style.width = `calc((100% - 76px) * ${s / max})`; b.append(bar, el("span", "", size(s))); hint(b, `${fname(i)}\n${size(s)} · ${num(T[i].n)} ficheros`); const q = btn(fname(i), () => { setFilter("folder", String(i)); go("ficheros"); }); q.dataset.f = i; g.append(q, b); } return g; });
    c.append(el("p", "soft small", "Solo los ficheros que están directamente en cada una, sin contar sus subcarpetas.")); return c;
  }

  // ---- apartados ----
  const P = {};
  P.resumen = (m) => {
    const ok = passer(), list = F.map((_, i) => i).filter(ok), tot = list.reduce((s, i) => s + F[i][s_], 0), dup = groupsOf("identicas"), t = el("div", "tiles");
    const tile = (a, b, c) => { const x = el("div", "tile"); x.append(el("span", "soft small", a), el("b", "", b), el("span", "soft small", c)); t.append(x); };
    tile("Espacio que ocupan", size(tot), plural(list.length, "fichero", "ficheros")); tile("Fotos", num(list.filter((i) => F[i][k_] === "imagen").length), size(list.filter((i) => F[i][k_] === "imagen").reduce((s, i) => s + F[i][s_], 0)));
    tile("Vídeos", num(list.filter((i) => F[i][k_] === "vídeo").length), size(list.filter((i) => F[i][k_] === "vídeo").reduce((s, i) => s + F[i][s_], 0))); tile("De más, seguro", size(spare(dup)), plural(dup.reduce((s, g) => s + left(g).length - 1, 0), "copia idéntica", "copias idénticas"));
    const rep = el("div", "bar"); rep.append(btn("Revisar por turnos", () => go("turnos"), "main"), btn("Guardar un informe", () => { const a = el("a"); a.href = "informe"; a.download = ""; a.click(); }), el("span", "soft small", "Con el botón derecho sobre cualquier fichero puedes abrir su ubicación y más.")); m.append(t, rep);
    const c = el("section", "card"); c.append(el("h3", "", "Por dónde empezar"));
    for (const [k, why] of [["identicas", "Lo más seguro: son iguales byte a byte."], ["misma", "La misma imagen con otra calidad o tamaño."], ["videos", "Vídeos que parecen el mismo."], ["audios", "Canciones o notas de voz que suenan igual."], ["parecidas", "Ráfagas y fotos casi iguales: hay que mirarlas."], ["capturas", "Capturas que cambian muy poco."]]) {
      const g = groupsOf(k); if (!g.length) continue; const r = el("div", "todo"), x = el("div"); x.append(el("b", "", `${CATS[k][0]}: ${plural(g.length, "grupo", "grupos")}, sobrarían ${size(spare(g))}`), el("div", "soft small", why)); r.append(x, btn("Verlas", () => go(k))); c.append(r); }
    if (!c.querySelector(".todo")) none(c, "No hay nada repetido."); m.append(c);
    if (D.antes) { const a = D.antes, n = el("section", "card"), dn = N - a.n, all = T.reduce((s, x) => s + x.own, 0), ds = all - a.s, ch = D.carpetas.map((p, i) => [i, T[i].own - (a.c[p] || 0)]).filter((x) => Math.abs(x[1]) > 1048576).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])), sg = (x, f) => (x >= 0 ? "+" : "−") + f(Math.abs(x));
      n.append(el("h3", "", `Desde la última vez (${a.fecha})`), el("p", "", `${sg(dn, num)} ficheros · ${sg(ds, size)}`)); if (ch.length) pager(n, ch, (L) => { const g = el("div"); L.forEach(([i, s]) => { const x = el("div", "small", `${sg(s, size)}  ${fname(i)}`); x.dataset.f = i; g.append(x); }); return g; }); m.append(n); }
    if (D.historia.length > 1) {
      const n = el("section", "card"), [u, k] = Math.max(...D.historia.map((x) => x[2])) >= 2 ** 31 ? ["GB", 2 ** 30] : ["MB", 2 ** 20], it = D.historia.map(([d, c, s], z) => ({ k: z, l: d, short: d.slice(0, 5), v: Math.round(s / k * 10) / 10, s, n: c }));
      n.append(el("h3", "", `Cómo crece el espacio, en ${u}`), columns(it, { onpick: () => {}, unit: u, label: (x) => `${x.l}\n${size(x.s)} · ${num(x.n)} ficheros` }), el("p", "soft small", "Una columna por cada vez que has analizado estas mismas carpetas (las 12 últimas).")); m.append(n);
    }
    { const c2 = el("section", "card"); c2.append(el("h3", "", "Los ficheros más grandes")); if (list.length) { const big = [...list].sort((a, b) => F[b][s_] - F[a][s_]); pager(c2, big, (L) => table(L)); } else none(c2, "No hay ficheros con estos filtros."); m.append(c2); }
    m.append(timeline(list.filter((i) => F[i][k_] === "imagen" || F[i][k_] === "vídeo"), (x) => { span === "año" ? setFilter("year", String(x.k)) : (Q.month = x.k); go("galeria", true); }));
    const two = el("div", "cols"); two.append(typeBar(list), folderBars(ok)); m.append(two);
  };

  function card(g, i, k) {
    const c = el("div", "c" + (k === 0 ? " keep" : "") + (M.has(path(i)) ? " mark" : "") + (gone.has(i) ? " gone" : "")), b = thumb(i); c.dataset.i = i;
    if (canSee(i)) b.onclick = () => compare(g, i); else b.disabled = true;
    c.append(b, el("span", "tag", gone.has(i) ? "Ya no está" : k === 0 ? (g.c === "versiones" ? "La más reciente" : "Quédate esta") : { identicas: "Copia idéntica", misma: "Misma foto", videos: "Mismo vídeo", audios: "Mismo audio", versiones: "Otra versión" }[g.c] || "Parecida"));
    if (k === 0 && g.why) c.append(el("div", "small", g.why[0].toUpperCase() + g.why.slice(1)));
    c.append(el("div", "name", F[i][n_]), el("div", "small soft", facts(i)), el("div", "path", fname(F[i][d_])));
    if (!gone.has(i)) { const a = el("div", "act"); a.append(where(i), markBox(i, g, (on) => c.classList.toggle("mark", on))); c.append(a); } return c;
  }
  const setAside = (g) => { const z = el("div", "bar"); z.style.margin = "12px 0 0"; z.append(btn(showNo ? "Volver a enseñarlo" : g.c === "identicas" ? "Las quiero todas: no lo enseñes más" : "No son repetidas: no lo enseñes más", () => { showNo ? NO.delete(gkey(g)) : NO.add(gkey(g)); later(); draw(true); }, "quiet")); return z; };
  for (const k of Object.keys(CATS)) P[k] = (m) => {
    const L = groupsOf(k), bar = el("div", "bar"); m.append(el("p", "lead", CATS[k][1]));
    if (Q.pair) bar.append(el("b", "", `Entre ${fname(Q.pair[0])} y ${fname(Q.pair[1])}`), btn("Ver de todas las carpetas", () => { Q.pair = null; draw(); }));
    bar.append(el("span", "soft", L.length ? `${plural(L.length, "grupo", "grupos")} · sobrarían ${size(spare(L))}` : ""));
    if (k === "identicas" && L.length) bar.append(btn("Marcar todas las copias idénticas", () => { const ok = passer(), ids = []; for (const g of L) { const l = left(g); M.delete(path(l[0])); ids.push(...l.slice(1).filter(ok)); } markSafe(ids, true); draw(true); }));
    if (L.length) bar.append(btn("Guardar en Excel (CSV)", () => csv(L, k))); const aside = D.grupos.filter((g) => g.c === k && NO.has(gkey(g))).length;
    if (aside || showNo) bar.append(btn(showNo ? "Volver a las repetidas" : `Ver las descartadas (${num(aside)})`, () => { showNo = !showNo; shown = 1; draw(); }, "quiet")); m.append(bar); if (!L.length) none(m, "No hay ninguna con estos filtros.");
    for (const g of L.slice(0, shown * PER)) { const s = el("section", "card"), l = left(g), r = el("div", "row"); s.append(el("h3", "", `${l.length} ${{ identicas: "iguales", misma: "de la misma foto", videos: "del mismo vídeo", audios: "del mismo audio" }[k] || "parecidas"} · sobrarían ${size(l.slice(1).reduce((a, i) => a + F[i][s_], 0))}`)); g.f.slice(0, 40).forEach((i, n) => r.append(card(g, i, n))); s.append(r, setAside(g)); if (g.f.length > 40) none(s, `Y ${g.f.length - 40} más en este grupo.`); m.append(s); }
    more(m, L.length);
  };

  P.pesados = (m) => {
    m.append(el("p", "lead", "Ficheros grandes de cualquier tipo (vídeos, PDF, ZIP, fotos…) que están más de una vez, iguales byte a byte. Primero, los que más espacio dejarían libre."));
    const all = groupsOf("identicas"), L = all.filter((g) => F[g.f[0]][s_] >= minHeavy * 1048576), bar = el("div", "bar");
    for (const k of [1, 10, 50, 100, 500]) { const b = btn(`Más de ${k} MB`, () => { minHeavy = k; shown = 1; draw(true); }); b.setAttribute("aria-pressed", minHeavy === k); bar.append(b); }
    bar.append(el("span", "soft", L.length ? `${plural(L.length, "fichero repetido", "ficheros repetidos")} · sobran ${size(spare(L))}` : "")); m.append(bar);
    if (!L.length) none(m, all.length ? "No hay ninguno tan grande. Prueba con un tamaño menor." : "No hay ficheros repetidos.");
    for (const g of L.slice(0, shown * PER)) { const l = left(g), s = el("section", "card"), t = el("table"), z = el("div", "scroll"); s.append(el("h3", "", `${F[l[0]][n_]} · ${l.length} copias de ${size(F[l[0]][s_])} · sobran ${size(F[l[0]][s_] * (l.length - 1))}`));
      l.forEach((i, n) => { const r = el("tr"); r.dataset.i = i; const a = el("td", "f"), q = el("td"), w = el("td"); a.append(el("div", "name", F[i][n_]), el("div", "path", fname(F[i][d_]))); w.append(markBox(i, g)); q.append(where(i)); const e = el("td"), th = el("td", "t"), tb = thumb(i); if (canSee(i)) tb.onclick = () => look([i], 0); else tb.disabled = true; th.append(tb); e.append(el("span", "tag", n ? "Copia" : "Quédate esta")); r.append(th, e, a, el("td", "n soft", day(F[i][m_])), w, q); t.append(r); }); z.append(t); s.append(z, setAside(g)); m.append(s); }
    more(m, L.length);
  };

  P.iguales = (m) => {
    m.append(el("p", "lead", "Carpetas que comparten ficheros. Si el 100 % de una ya está en la otra, probablemente es una copia de seguridad que te sobra. Cuenta las idénticas y las que son la misma foto."));
    const at = new Map(D.carpetas.map((p, n) => [p, n])), seen2 = (p) => pMode === "todo" || PROJ[at.get(p)] === (pMode === "solo" ? 1 : 0), L = D.iguales.filter((x) => seen2(x.a) || seen2(x.b)); if (!L.length) return none(m, "Ninguna carpeta comparte ficheros con otra.");
    const c = el("section", "card"), z = el("div", "scroll"), t = el("table"), h = el("tr"); ["Carpeta", "Está en", "Comparten", "Cuánto de la primera", ""].forEach((x, n) => h.append(el("th", n === 2 ? "n" : "", x))); t.append(h);
    for (const x of L.slice(0, shown * PER)) { const flip = x.pb > x.pa, a = flip ? x.b : x.a, b = flip ? x.a : x.b, p = Math.max(x.pa, x.pb), r = el("tr"), q = el("td"), me = el("div", "meter"), i = el("i"), o = el("td"); i.style.width = p + "%"; me.append(i); q.append(el("div", "small", `${p} %`), me);
      const ia = at.get(x.a), ib = at.get(x.b); o.append(btn("Ver cuáles", () => { Q.pair = [ia, ib]; const k = groupsOf("identicas").length ? "identicas" : "misma"; go(k, true); })); r.append(el("td", "f name", rel(a)), el("td", "f", rel(b)), el("td", "n", `${num(x.n)} · ${size(x.s)}`), q, o); t.append(r); }
    z.append(t); c.append(z); m.append(c); more(m, L.length);
  };

  // ---- mapa de espacio (treemap) ----
  function squarify(items, x, y, w, h, put) {
    const total = items.reduce((s, i) => s + i.v, 0); if (!total || w < 1 || h < 1) return; const k = w * h / total; let i = 0;
    while (i < items.length && w > .5 && h > .5) { const side = Math.min(w, h); let row = [], sum = 0, worst = Infinity;
      for (let j = i; j < items.length; j++) { const a = items[j].v * k, s = sum + a, mx = Math.max(a, row[0]?.a || 0), mn = a, q = Math.max(side * side * mx / (s * s), s * s / (side * side * mn)); if (q > worst) break; row.push({ it: items[j], a }); sum = s; worst = q; }
      const th = sum / side; let p = 0; for (const r of row) { const len = r.a / th; w >= h ? put(r.it, x, y + p, th, len) : put(r.it, x + p, y, len, th); p += len; }
      if (w >= h) { x += th; w -= th; } else { y += th; h -= th; } i += row.length; } }
  P.mapa = (m) => {
    m.append(el("p", "lead", "Cada rectángulo es un fichero y su tamaño es lo que ocupa. Deja el ratón encima para verlo. Pulsa una carpeta para entrar, o un fichero para verlo."));
    const ok = passer(), V = T.map(() => 0); for (let i = 0; i < N; i++) if (ok(i)) { let f = F[i][d_]; while (f >= 0) { V[f] += F[i][s_]; f = D.padre[f]; } }
    if (mapAt === null || !T[mapAt]) mapAt = tops.length === 1 ? tops[0] : -1; const c = el("section", "card"), cr = el("div", "crumb"), chain = []; let a = mapAt; while (a >= 0) { chain.unshift(a); a = D.padre[a]; } if (tops.length > 1) chain.unshift(-1);
    chain.forEach((f, n) => { if (n) cr.append("›"); cr.append(btn(f < 0 ? "Todas" : n && D.padre[f] >= 0 ? D.carpetas[f].split(sepr).pop() : D.carpetas[f].split(sepr).pop() || fname(f), () => { mapAt = f; draw(true); })); });
    const val = mapAt < 0 ? tops.reduce((s, f) => s + V[f], 0) : V[mapAt]; cr.append(el("span", "soft", size(val))); const leg = el("div", "legend"); CLS.forEach((x, n) => { const l = el("span"); l.append(el("i", "s" + (n + 1)), x); leg.append(l); });
    const cv = el("canvas"); cv.id = "map"; cv.setAttribute("role", "img"); cv.setAttribute("aria-label", "Mapa de espacio. Debajo está la misma información en una tabla."); c.append(cr, leg, cv); m.append(c);
    const kids = (f) => (f < 0 ? tops : T[f].kids).filter((k) => V[k]).map((k) => ({ f: k, v: V[k] })); const hits = [];
    const paint = () => { const W = cv.clientWidth, H = cv.clientHeight, dp = devicePixelRatio || 1; cv.width = W * dp; cv.height = H * dp; const g = cv.getContext("2d"); g.scale(dp, dp); const col = VAR.map(tone), bg = tone("--card"), ink = tone("--ink"), soft = tone("--bg"), rest = tone("--rest"); g.fillStyle = bg; g.fillRect(0, 0, W, H); hits.length = 0; g.textBaseline = "middle";
      const fill = (f, x, y, w, h, deep) => { let own = f < 0 ? [] : T[f].files.filter(ok).sort((p, q) => F[q][s_] - F[p][s_]), cut = Math.max(20, Math.min(900, Math.floor(w * h / 60))), tail = own.slice(cut); const items = [...kids(f), ...own.slice(0, cut).map((i) => ({ i, v: F[i][s_] || 1 }))]; if (tail.length) items.push({ tail, v: tail.reduce((s, i) => s + F[i][s_], 0) || 1 }); items.sort((p, q) => q.v - p.v);
        squarify(items, x, y, w, h, (it, X, Y, A, B) => { if (it.f != null) { hits.push({ x: X, y: Y, w: A, h: B, f: it.f });
            if (A > 64 && B > 44 && deep < 7) { g.fillStyle = soft; g.fillRect(X + 1, Y + 1, A - 2, B - 2); g.font = "600 12.5px Segoe UI, sans-serif"; g.fillStyle = ink; const t = `${D.carpetas[it.f].split(sepr).pop()} · ${size(it.v)}`; let s = t; while (s.length > 2 && g.measureText(s).width > A - 12) s = s.slice(0, -2); if (s.length > 4) g.fillText(s === t ? t : s + "…", X + 6, Y + 11); fill(it.f, X + 3, Y + 21, A - 6, B - 24, deep + 1); }
            else { const v = [0, 0, 0], st = [it.f]; while (st.length) { const z = st.pop(); for (const i of T[z].files) if (ok(i)) v[cls(F[i][k_])] += F[i][s_]; st.push(...T[z].kids); } g.fillStyle = col[v.indexOf(Math.max(...v))]; g.fillRect(X + 1, Y + 1, Math.max(.5, A - 2), Math.max(.5, B - 2)); } return; }
          const gap = A > 5 && B > 5 ? 1 : .25; g.fillStyle = it.tail ? rest : col[cls(F[it.i][k_])]; g.fillRect(X + gap, Y + gap, Math.max(.5, A - 2 * gap), Math.max(.5, B - 2 * gap)); if (A * B > 12) hits.push({ x: X, y: Y, w: A, h: B, i: it.i, tail: it.tail });
          if (it.i != null && A > 90 && B > 22) { g.font = "12px Segoe UI, sans-serif"; g.fillStyle = "#191919"; let s = F[it.i][n_]; const full = s; while (s.length > 3 && g.measureText(s).width > A - 12) s = s.slice(0, -2); g.fillText(s === full ? s : s + "…", X + 6, Y + 12); } }); };
      fill(mapAt, 0, 0, W, H, 0); };
    const at = (e) => { const b = cv.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; for (let n = hits.length - 1; n >= 0; n--) { const h = hits[n]; if (x >= h.x && x < h.x + h.w && y >= h.y && y < h.y + h.h) return h; } return null; };
    let cur = null; hint(cv, () => (!cur ? "" : cur.f != null ? `${fname(cur.f)}\n${size(V[cur.f])} · ${num(T[cur.f].nn)} ficheros\nPulsa para entrar` : cur.tail ? `${num(cur.tail.length)} ficheros pequeños` : `${F[cur.i][n_]}\n${facts(cur.i)}\n${fname(F[cur.i][d_])}`));
    cv.addEventListener("pointermove", (e) => { const was = cur; cur = at(e); tip.hidden = !cur; if (cur === was) { if (!pv.hidden) { tip.hidden = true; e.stopImmediatePropagation(); } return; } unpeek(); if (pvOn && e.pointerType === "mouse" && cur?.i != null && canPeek(cur.i)) { const h = cur, x = e.clientX, y = e.clientY; pvT = setTimeout(() => { if (cur === h && view === "mapa") peekNow(h.i, { left: x, right: x + 8, top: y - 120 }); }, 350); } }, true); cv.addEventListener("pointerleave", () => { cur = null; unpeek(); }); cv.onclick = (e) => { const h = at(e); if (!h) return; if (h.f != null) { mapAt = h.f; draw(true); } else if (h.i != null && canSee(h.i)) look([h.i], 0); };
    cv.addEventListener("contextmenu", (e) => { const h = at(e); e.preventDefault(); e.stopPropagation(); if (h?.i != null) openMenu(e.clientX, e.clientY, h.i); else if (h?.f != null) openMenu(e.clientX, e.clientY, null, h.f); });
    requestAnimationFrame(paint); onresize = () => { if (view === "mapa") paint(); };
    const s = el("section", "card"), ks = kids(mapAt).sort((p, q) => q.v - p.v), mx = ks[0]?.v || 1;
    s.append(el("h3", "", mapAt < 0 ? "Carpetas" : `Dentro de ${fname(mapAt)}`)); if (!ks.length) none(s, "No tiene subcarpetas."); else pager(s, ks, (L) => { const t = el("table"), hd = el("tr"), z = el("div", "scroll"); ["Carpeta", "Ocupa", "Ficheros", "", ""].forEach((x, n) => hd.append(el("th", n === 1 || n === 2 ? "n" : "", x))); t.append(hd);
      for (const k of L) { const r = el("tr"), a1 = el("td"), me = el("div", "meter"), i = el("i"), o = el("td"); i.style.width = Math.max(1, k.v * 100 / mx) + "%"; me.append(i); a1.append(me); o.append(btn("Entrar", () => { mapAt = k.f; draw(true); scrollTo(0, 0); }), " ", btn("Abrir en Windows", () => post("carpeta", k.f))); r.dataset.f = k.f; r.append(el("td", "f name", D.carpetas[k.f].split(sepr).pop()), el("td", "n", size(k.v)), el("td", "n", num(T[k.f].nn)), a1, o); t.append(r); }
      z.append(t); return z; }); m.append(s);
    if (mapAt >= 0) { const own = T[mapAt].files.filter(ok).sort((p, q) => F[q][s_] - F[p][s_]); if (own.length) { const b = el("section", "card"); b.append(el("h3", "", "Los ficheros más grandes de esta carpeta")); pager(b, own, (L) => table(L, false)); m.append(b); } }
  };

  // ---- todos los ficheros ----
  function table(ids, folders = true, note = null) {
    const z = el("div", "scroll"), t = el("table"); for (const i of ids) { const r = el("tr"); r.dataset.i = i; const a = el("td", "f"), q = el("td"), w = el("td"), th = el("td", "t"), tb = thumb(i); if (canSee(i)) { const set = ids.filter(canSee); tb.onclick = () => look(set, set.indexOf(i)); } else tb.disabled = true; th.append(tb); a.append(el("div", "name", F[i][n_])); if (folders) a.append(el("div", "path", fname(F[i][d_]))); if (note?.get(i)) a.append(el("div", "small warn", note.get(i))); q.append(where(i)); w.append(markBox(i)); const tp = el("td", "soft", F[i][k_]), key = el("i", "key s" + (cls(F[i][k_]) + 1)); tp.prepend(key); r.append(th, a, tp, el("td", "n", size(F[i][s_])), el("td", "n soft", day(when(i))), w, q); t.append(r); } z.append(t); return z;
  }
  P.ficheros = (m) => {
    const ok = passer(), L = F.map((_, i) => i).filter((i) => ok(i) && (!marksOnly || M.has(path(i)))), v = { s: (i) => F[i][s_], n: (i) => F[i][n_].toLowerCase(), t: when, k: (i) => F[i][k_] }[sortBy]; L.sort((a, b) => (v(a) < v(b) ? -1 : v(a) > v(b) ? 1 : 0) * (sortUp ? 1 : -1));
    m.append(el("p", "lead", marksOnly ? "Los que has marcado como «Me sobra». Siguen en su sitio hasta que los borres tú." : "Todos los ficheros, del más grande al más pequeño. Usa los filtros de arriba para afinar: por carpeta, tipo, año o tamaño."));
    const bar = el("div", "bar"); for (const [k, n] of [["s", "Por tamaño"], ["t", "Por fecha"], ["n", "Por nombre"], ["k", "Por tipo"]]) { const b = btn(n + (sortBy === k ? (sortUp ? " ↑" : " ↓") : ""), () => { sortUp = sortBy === k ? !sortUp : k === "n" || k === "k"; sortBy = k; draw(true); }); b.setAttribute("aria-pressed", sortBy === k); bar.append(b); }
    bar.append(el("span", "soft", `${plural(L.length, "fichero", "ficheros")} · ${size(L.reduce((s, i) => s + F[i][s_], 0))}`)); if (marksOnly) bar.append(btn("Ver todos", () => { marksOnly = false; draw(); })); m.append(bar);
    const c = el("section", "card"); L.length ? c.append(table(L.slice(0, shown * PER))) : none(c, "No hay ninguno con estos filtros."); m.append(c); more(m, L.length);
  };

  // ---- galería ----
  P.galeria = (m) => {
    const ok = passer(), L = F.map((_, i) => i).filter((i) => (isPic(i) || isVid(i)) && ok(i)), by = { fecha: (a, b) => when(b) - when(a), antiguas: (a, b) => when(a) - when(b), "tamaño": (a, b) => F[b][s_] - F[a][s_], nombre: (a, b) => F[a][n_].localeCompare(F[b][n_]) }[galSort]; L.sort(by);
    const saveMonth = Q.month, saveYear = Q.year; Q.month = ""; Q.year = ""; const ok2 = passer(); Q.month = saveMonth; Q.year = saveYear;
    m.append(timeline(F.map((_, i) => i).filter((i) => (isPic(i) || isVid(i)) && ok2(i)), (x) => { if (span === "año") setFilter("year", Q.year === String(x.k) ? "" : String(x.k)); else Q.month = Q.month === x.k ? "" : x.k; shown = 1; draw(true); }));
    const bar = el("div", "bar"), s = el("select"); s.setAttribute("aria-label", "Orden"); [["fecha", "Más nuevas primero"], ["antiguas", "Más antiguas primero"], ["tamaño", "Las que más ocupan"], ["nombre", "Por nombre"]].forEach(([v, n]) => s.append(new Option(n, v))); s.value = galSort; s.onchange = () => { galSort = s.value; shown = 1; draw(true); };
    const z = el("input"); z.type = "range"; z.min = 90; z.max = 320; z.value = galSize; z.setAttribute("aria-label", "Tamaño de las miniaturas"); bar.append(s, "Tamaño", z, el("span", "soft", plural(L.length, "foto o vídeo", "fotos y vídeos"))); if (Q.month) bar.append(btn("Ver todos los meses", () => { Q.month = ""; draw(true); })); if (L.length) bar.append(btn("Pase de fotos", () => look(L, 0, true))); m.append(bar);
    const g = el("div", "gal"); g.style.setProperty("--gs", galSize + "px"); z.oninput = () => { galSize = +z.value; g.style.setProperty("--gs", galSize + "px"); }; m.append(g); if (!L.length) none(m, "No hay fotos con estos filtros.");
    let at = 0, last = ""; const add = () => { for (const i of L.slice(at, at + 150)) { if (galSort === "fecha" || galSort === "antiguas") { const k = month(i); if (k !== last) { last = k; g.append(el("h3", "", new Date(k + "-15").toLocaleDateString("es-ES", { month: "long", year: "numeric" }))); } } const p = L.indexOf(i, at), b = thumb(i, M.has(path(i)) ? "mark" : ""); b.onclick = () => look(L, p); g.append(b); } at += 150; };
    add(); const end = el("div"); end.style.height = "40px"; m.append(end); seen?.disconnect(); seen = new IntersectionObserver((e) => { if (e[0].isIntersecting && at < L.length) add(); }, { rootMargin: "1200px" }); seen.observe(end);
  };
  let seen = null;

  // ---- la misma foto o vídeo, esté donde esté: idénticas + misma foto + mismo vídeo, unidas ----
  let KIN = null;
  function kin() {
    if (KIN) return KIN; const up = F.map((_, i) => i), top = (i) => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; }, exact = new Int32Array(N).fill(-1);
    D.grupos.forEach((g, n) => { if (!["identicas", "misma", "videos", "audios"].includes(g.c)) return; if (g.c === "identicas") g.f.forEach((i) => { exact[i] = n; }); g.f.slice(1).forEach((i) => { up[top(i)] = top(g.f[0]); }); });
    const set = new Map(); F.forEach((_, i) => { const t = top(i); if (t !== i || up[i] !== i) { if (!set.has(t)) set.set(t, [t]); if (t !== i) set.get(t).push(i); } });
    return (KIN = { mates: (i) => (set.get(top(i)) || []).filter((j) => j !== i && !gone.has(j)), exact: (i, j) => exact[i] >= 0 && exact[i] === exact[j], cls: (i) => exact[i] });
  }
  const under = (top) => T.map((_, i) => inside(i, top));
  const px = (i) => F[i][w_] * F[i][h_];
  // por cada fichero: 0 idéntico allí · 1 misma foto igual o mejor · 2 misma foto pero peor · 3 no está
  const there = (i, ok) => { const K = kin(), m = K.mates(i).filter(ok); if (!m.length) return 3; if (m.some((j) => K.exact(i, j))) return 0; return m.some((j) => px(j) > px(i) || (px(j) === px(i) && F[j][s_] >= F[i][s_] * .9)) ? 1 : 2; };
  const CLOUD = new Set(D.nube), abc = new Intl.Collator("es");
  let cmpA = D.contra?.b >= 0 ? String(D.contra.a) : "", cmpB = D.contra?.b >= 0 ? String(D.contra.b) : "", cmpShow = cmpA ? 3 : null;
  const PICKS = 2500; let base = null;                                   // con decenas de miles de carpetas, en el desplegable van las que más ocupan
  const picks = (v) => { base ||= T.map((_, i) => i).filter((i) => T[i].nn).sort((a, b) => T[b].sum - T[a].sum).slice(0, PICKS).sort((a, b) => abc.compare(D.carpetas[a], D.carpetas[b])); return v !== "" && !base.includes(+v) ? [+v, ...base] : base; };
  function folderPick(label, v, set, other) { const l = el("label", "pick", label), s = el("select"); if (other) s.append(new Option("Cualquier otro sitio", "")); else s.append(new Option("Elige una carpeta", "")); picks(v).forEach((i) => s.append(new Option(`${fname(i)} (${num(T[i].nn)})`, i))); s.value = v; s.onchange = () => { set(s.value); shown = 1; draw(true); }; l.append(s); return l; }
  P.comparar = (m) => {
    m.append(el("p", "lead", "Elige una carpeta que quizá te sobra y mira si todo lo que tiene está también en otra. Cuenta las idénticas y las que son la misma foto o el mismo vídeo, con todas sus subcarpetas."));
    const bar = el("div", "bar"); bar.append(folderPick("¿Puedo quitar…", cmpA, (v) => { cmpA = v; cmpShow = null; }), folderPick("…porque ya está en?", cmpB, (v) => { cmpB = v; cmpShow = null; }, true)); m.append(bar);
    if (cmpA !== "") {
      const A0 = under(+cmpA), B0 = cmpB === "" ? null : under(+cmpB), A = B0 && A0[+cmpB] ? A0.map((x, n) => x && !B0[n]) : A0, inB = cmpB === "" ? (j) => !A[F[j][d_]] : ((B2) => (j) => B2[F[j][d_]] && !A[F[j][d_]])(under(+cmpB)), list = F.map((_, i) => i).filter((i) => A[F[i][d_]] && !gone.has(i)), real = list.filter((i) => F[i][s_]), R = [[], [], [], []]; real.forEach((i) => R[there(i, inB)].push(i)); if (cmpShow === null) cmpShow = [3, 2, 1, 0].find((k) => R[k].length) ?? 3;
      const c = el("section", "card verdict " + (R[3].length ? "no" : R[2].length ? "half" : "yes")), a = fname(+cmpA), b = cmpB === "" ? "otro sitio" : fname(+cmpB), nested = cmpB !== "" && (inside(+cmpB, +cmpA) || inside(+cmpA, +cmpB));
      c.append(el("h3", "", !real.length ? "Esa carpeta no tiene ficheros." : R[3].length ? `No: hay ${plural(R[3].length, "fichero que no está", "ficheros que no están")} en ${b}.` : R[2].length ? `Casi: está todo, pero ${plural(R[2].length, "foto está", "fotos están")} en peor calidad en ${b}.` : `Sí: todo lo de «${a}» está en ${b}.`));
      if (real.length) c.append(el("p", "", R[3].length || R[2].length ? "Mira abajo cuáles son y decide si te importan antes de quitar nada." : `Te dejaría libres ${size(real.reduce((s, i) => s + F[i][s_], 0))}. Quita solo esta: si borras también la otra, te quedas sin nada.`));
      if (D.parcial || incomplete.has(+cmpA)) c.append(el("p", "warn", D.parcial ? "Este análisis es solo de fotos y vídeos: puede haber otros ficheros dentro que aquí no salen." : "Dentro hay carpetas en las que no se ha entrado (node_modules, .git… o sin permiso): míralas antes de quitarla entera."));
      if (nested) c.append(el("p", "soft", "Una carpeta está dentro de la otra: lo que comparten no se cuenta como copia."));
      const pend = list.filter((i) => CLOUD.has(i)).length; if (pend) c.append(el("p", "soft", `${num(pend)} solo están en la nube y no se han podido comparar.`)); m.append(c);
      const names = ["Idénticos allí", "Misma foto, igual o mejor", "Misma foto, pero peor", "No están"], b2 = el("div", "bar"); [3, 2, 1, 0].forEach((k) => { const x = btn(`${names[k]} (${num(R[k].length)})`, () => { cmpShow = k; shown = 1; draw(true); }); x.setAttribute("aria-pressed", cmpShow === k); b2.append(x); }); m.append(b2);
      const L = R[cmpShow].sort((x, y) => F[y][s_] - F[x][s_]), z = el("section", "card"); if (cmpShow === 3 && L.length) z.append(el("p", "soft", "No hay ninguna copia de estos. Los que se parecen mucho sin ser la misma foto también salen aquí.")); L.length ? z.append(table(L.slice(0, shown * PER))) : none(z, "Ninguno."); m.append(z); more(m, L.length);
      if (L.length) m.append(btn("Guardar esta lista", () => down(`comparar-${["identicos", "misma-foto", "peor-calidad", "no-estan"][cmpShow]}.txt`, L.map(path).join("\r\n"))));
    } else {
      const cov = T.map(() => [0, 0, 0]); F.forEach((f, i) => { if (!f[s_] || gone.has(i)) return; const ms = kin().mates(i); let d = f[d_]; while (d >= 0) { const c = cov[d]; c[1]++; if (ms.some((j) => !inside(F[j][d_], d))) { c[0]++; c[2] += f[s_]; } d = D.padre[d]; } });
      const L = cov.map((c, i) => [i, c[1] ? c[0] / c[1] : 0, c]).filter((x) => x[2][0] >= 2 && x[1] >= .3 && D.padre[x[0]] >= 0 || (many && x[2][0] >= 2 && x[1] >= .3)).sort((x, y) => y[1] - x[1] || y[2][2] - x[2][2]), full = new Set(L.filter((x) => x[1] === 1).map((x) => x[0]));
      const V = L.filter((x) => { let p = D.padre[x[0]]; while (p >= 0) { if (full.has(p)) return false; p = D.padre[p]; } return true; }), c = el("section", "card"); c.append(el("h3", "", "Carpetas que ya están, del todo o en parte, en otro sitio"));
      if (!V.length) none(c, "Ninguna carpeta tiene más de un 30 % de copias en otro sitio."); else { pager(c, V, (L) => { const z = el("div", "scroll"), t = el("table"); for (const [i, p, x] of L) { const r = el("tr"), q = el("td"), me = el("div", "meter"), f = el("i"), o = el("td"); f.style.width = p * 100 + "%"; me.append(f); r.dataset.f = i; q.append(el("div", "small", `${Math.floor(p * 100)} %, ${num(x[0])} de ${num(x[1])}`), me); o.append(btn("Comprobar", () => { cmpA = String(i); cmpB = ""; draw(); })); r.append(el("td", "f name", fname(i)), q, el("td", "n", size(T[i].sum)), o); t.append(r); } z.append(t); return z; }); c.append(el("p", "soft small", "Si dos carpetas son copia una de otra, salen las dos: quita solo una.")); } m.append(c);
    }
  };

  // ---- sin copia ----
  let soloMode = many ? "raiz" : "carpeta";
  P.solas = (m) => {
    m.append(el("p", "lead", "Fotos y vídeos que solo tienes una vez: si se pierde ese fichero, se pierde la foto. Para saber si algo está a salvo, analiza juntas la carpeta y su copia de seguridad, arrastrando las dos encima del lanzador."));
    const away = new Set(D.discos.flatMap((d) => d.hay.map((h) => h[0]))); if (away.size) m.append(el("p", "soft", "Cuenta también lo que hay en los discos recordados."));
    const ok = passer(), K = kin(), rootOf = T.map((_, i) => { let d = i; while (D.padre[d] >= 0) d = D.padre[d]; return d; }), safe = (i) => K.mates(i).some((j) => (soloMode === "raiz" ? rootOf[F[j][d_]] !== rootOf[F[i][d_]] : F[j][d_] !== F[i][d_])), all = F.map((_, i) => i).filter((i) => (isPic(i) || isVid(i)) && !(F[i][fl_] & SHOT && !soloShots) && ok(i)), L = all.filter((i) => !safe(i) && !away.has(i)).sort((a, b) => when(b) - when(a)), bar = el("div", "bar");
    if (many) for (const [k, n] of [["raiz", "Copia en otra de las carpetas elegidas"], ["carpeta", "Copia en cualquier carpeta"]]) { const b = btn(n, () => { soloMode = k; shown = 1; draw(true); }); b.setAttribute("aria-pressed", soloMode === k); bar.append(b); }
    const s = btn("Contar también las capturas", () => { soloShots = !soloShots; shown = 1; draw(true); }); s.setAttribute("aria-pressed", soloShots); bar.append(s); if (L.length) bar.append(btn("Guardar la lista", () => down("sin-copia.txt", L.map(path).join("\r\n")))); m.append(bar);
    const c = el("section", "card"), p = all.length ? (all.length - L.length) * 100 / all.length : 0, me = el("div", "meter"), f = el("i"); f.style.width = p + "%"; me.append(f); c.append(el("h3", "", all.length ? `${num(L.length)} de ${num(all.length)} no tienen copia` : "No hay fotos con estos filtros."), me, el("p", "soft small", many ? "Dos copias en el mismo disco no protegen si se rompe ese disco." : "Has analizado una sola carpeta, así que es normal que casi ninguna tenga copia: aquí solo se miran las que hay dentro.")); m.append(c);
    const by = new Map(); L.forEach((i) => by.set(F[i][d_], (by.get(F[i][d_]) || 0) + 1)); if (by.size > 1) { const mx = Math.max(...by.values()), x = el("section", "card"); x.append(el("h3", "", "Dónde están")); pager(x, [...by].sort((a, b) => b[1] - a[1]), (Q2) => { const g = el("div", "hb"); Q2.forEach(([d, n]) => { const b = el("div", "b"), i = el("i"); i.style.width = `calc((100% - 60px) * ${n / mx})`; b.append(i, el("span", "", num(n))); g.append(btn(fname(d), () => { setFilter("folder", String(d)); draw(true); }), b); }); return g; }); m.append(x); }
    grid(m, L);
  };
  let soloShots = false;
  function grid(m, L, extra) { const g = el("div", extra ? "row" : "gal"), per = Math.max(PER, extra ? 15 : 60); L.slice(0, shown * per).forEach((i, n) => { const b = thumb(i, extra ? "pic" : M.has(path(i)) ? "mark" : ""); b.onclick = () => look(L, n); if (!extra) return g.append(b); const c = el("div", "c"), a = el("div", "act"); a.append(where(i), markBox(i)); c.append(b, el("div", "said", extra[n]), el("div", "name", F[i][n_]), el("div", "small soft", day(when(i))), a); g.append(c); }); m.append(g); more(m, L.length, per); }

  // ---- texto de las capturas ----
  let tq = "", tk = "", tr = null, tst = null, tpoll = null;
  P.textos = (m) => {
    m.append(el("p", "lead", "Busca por lo que pone en tus capturas: una factura, un teléfono, el nombre de alguien… Lo lee el propio Windows, sin Internet."));
    const box = el("section", "card"), out = el("div"); m.append(box, out);
    const status = async () => {
      clearTimeout(tpoll); try { tst = await (await fetch("textos")).json(); } catch { return; } if (view !== "textos" || !box.isConnected) return; box.replaceChildren(); const left2 = tst.capturas - tst.capturasLeidas, leftAll = tst.fotos - tst.leidas, bar = el("div", "bar"); bar.style.margin = 0;
      if (tst.corriendo) { const me = el("div", "meter"), f = el("i"); f.style.width = tst.hechas * 100 / Math.max(1, tst.pendientes) + "%"; me.append(f); box.append(el("h3", "", `Leyendo: ${num(tst.hechas)} de ${num(tst.pendientes)}`), me, el("p", "soft small", "Puedes seguir usando el visor. Se puede parar y continuar otro día.")); bar.append(btn("Parar", () => ask("parar").then(status))); tpoll = setTimeout(status, 1200); }
      else { box.append(el("h3", "", tst.leidas ? `${num(tst.leidas)} imágenes leídas` : "Todavía no se ha leído ninguna"), el("p", "soft", "El texto se guarda solo en este PC, en la carpeta del programa. Puede incluir conversaciones, claves o datos del banco: si compartes el ordenador, usa «Olvidar los textos» al acabar.")); if (tst.error) box.append(el("p", "warn", tst.error));
        if (left2) bar.append(btn(`Leer las capturas (${num(left2)})`, () => ask("leer").then(status), "main")); if (leftAll > left2) bar.append(btn(`Leer también las fotos (${num(leftAll)})`, () => ask("leer", { todas: true }).then(status))); if (tst.leidas) bar.append(btn("Olvidar los textos", () => { if (confirm("¿Olvidar todo el texto leído? Tus capturas no se tocan.")) ask("olvidar").then(() => { tr = null; draw(true); }); }, "quiet")); }
      box.append(bar); };
    const f = el("form", "bar"), q = el("input"); q.type = "search"; q.placeholder = "Escribe lo que buscas, por ejemplo: factura luz"; q.setAttribute("aria-label", "Texto que buscas"); q.value = tq; q.style.flex = "1 1 260px"; f.append(q, btn("Buscar", () => f.requestSubmit(), "main"));
    for (const [k, n] of [["importes", "Con importes en euros"], ["telefonos", "Con teléfonos"], ["enlaces", "Con enlaces"], ["nada", "Sin texto"]]) { const b = btn(n, () => { tk = tk === k ? "" : k; tq = q.value; find(); }); b.dataset.k = k; b.setAttribute("aria-pressed", tk === k); f.append(b); } f.onsubmit = (e) => { e.preventDefault(); tq = q.value; find(); };
    const paint = () => { f.querySelectorAll("[data-k]").forEach((b) => b.setAttribute("aria-pressed", tk === b.dataset.k)); out.replaceChildren(f); if (!tr) return; const ok = passer(), R = tr.res.filter((x) => ok(x.i)), sure = R.filter((x) => !x.r), maybe = R.filter((x) => x.r); if (sure.length) out.append(el("p", "soft", `${plural(sure.length, "imagen", "imágenes")}${tr.total > 3000 ? " (se ven las 3.000 primeras)" : ""}`)); if (!R.length) none(out, "No sale nada. Prueba con una sola palabra o con parte de ella.");
      if (sure.length) grid(out, sure.map((x) => x.i), sure.map((x) => x.t)); if (maybe.length) { out.append(el("h3", "", `Puede que también (${num(maybe.length)})`), el("p", "soft small", "El lector confunde a veces la ñ y los acentos; en estas hay una letra distinta.")); grid(out, maybe.slice(0, 60).map((x) => x.i), maybe.map((x) => x.t)); } };
    const find = async () => { if (!tq.trim() && !tk) { tr = null; return paint(); } tr = await ask("buscar", { q: tq, tipo: tk }); shown = 1; if (view === "textos") paint(); };
    paint(); status();
  };

  // ---- revisar por turnos: de 20 en 20, recordando por dónde ibas ----
  const TURN = 20; let turnLook = false;
  P.turnos = (m) => {
    m.append(el("p", "lead", "Grupos repetidos de 20 en 20, primero los que más ocupan. Al terminar una tanda se apunta, y otro día sigues donde lo dejaste."));
    const all = ["identicas", "misma", "videos", "audios", ...(turnLook ? ["parecidas", "capturas"] : [])].flatMap((k) => groupsOf(k)).sort((a, b) => b.b - a.b), L = all.filter((g) => !SEEN.has(gkey(g))), done = all.length - L.length, now = L.slice(0, TURN);
    const c = el("section", "card"), me = el("div", "meter"), f = el("i"), bar = el("div", "bar"); f.style.width = (all.length ? done * 100 / all.length : 0) + "%"; me.append(f); bar.style.margin = "12px 0 0";
    c.append(el("h3", "", !all.length ? "No hay grupos con estos filtros." : L.length ? `${num(done)} de ${num(all.length)} revisados · ${Math.ceil(L.length / TURN) === 1 ? "queda 1 tanda" : `quedan ${num(Math.ceil(L.length / TURN))} tandas`}` : "Todo revisado."), me, bar);
    const p = btn("Incluir también parecidas y capturas", () => { turnLook = !turnLook; draw(); }); p.setAttribute("aria-pressed", turnLook); bar.append(p);
    if (done) bar.append(btn("Empezar de nuevo", () => { if (confirm("¿Volver a empezar la revisión? Las marcas «Me sobra» no se quitan.")) { all.forEach((g) => SEEN.delete(gkey(g))); later(); draw(); } }, "quiet")); m.append(c);
    now.forEach((g) => { const s = el("section", "card"), r = el("div", "row"), l = left(g); s.append(el("h3", "", `${CATS[g.c][0]} · ${l.length} · sobrarían ${size(l.slice(1).reduce((a, i) => a + F[i][s_], 0))}`)); l.slice(0, 40).forEach((i, n) => r.append(card(g, i, n))); s.append(r, setAside(g)); m.append(s); });
    if (now.length) m.append(btn(L.length > TURN ? "Tanda revisada: pasar a la siguiente" : "Tanda revisada: terminar", () => { now.forEach((g) => SEEN.add(gkey(g))); later(); draw(); }, "main"));
  };

  // ---- ZIP ya descomprimidos ----
  P.zips = (m) => {
    m.append(el("p", "lead", "ZIP cuyo contenido ya está suelto en otra carpeta, comprobado por tamaño y suma de control. Si está todo, el ZIP no aporta nada. Los RAR, los 7z y los que tienen contraseña no se pueden mirar por dentro."));
    const ok = passer(), L = D.zips.filter((z) => ok(z.i)); if (!L.length) return none(m, "Ningún ZIP tiene su contenido suelto en estas carpetas.");
    for (const z of L) {
      const c = el("section", "card"); c.append(el("h3", "", z.fuera === z.n ? `Está todo fuera: ${plural(z.n, "fichero", "ficheros")}` : `Están fuera ${num(z.fuera)} de ${num(z.n)}`), table([z.i]), el("p", "", `${z.n > 1 ? "La mayoría está" : "Está"} en ${rel(z.donde)}`));
      if (z.faltan.length) { const d = el("details"); d.append(el("summary", "", `Solo en el ZIP (${num(z.n - z.fuera)})`)); z.faltan.forEach((x) => d.append(el("div", "path", x))); c.append(d); } m.append(c);
    }
  };

  // ---- versiones de un mismo documento ----
  P.versiones = (m) => {
    m.append(el("p", "lead", "Documentos que parecen versiones del mismo, por su nombre («v2», «final», «(1)») o porque casi todo el texto coincide. Las copias idénticas no salen aquí. Compáralos antes de quitar ninguno: el más reciente no siempre es el bueno."));
    const ok = passer(), L = D.versiones.map((v) => ({ c: "versiones", f: v.f.filter((i) => !gone.has(i)), por: v.por, why: "" })).filter((g) => g.f.length > 1 && g.f.some(ok)); if (!L.length) return none(m, "No hay ninguno con estos filtros.");
    for (const g of L.slice(0, shown * PER)) {
      const s = el("section", "card"), r = el("div", "row"), out = el("div"), top = g.f[0]; s.append(el("h3", "", `${g.f.length} versiones, por ${g.por === "nombre" ? "el nombre" : "el texto"}`));
      g.f.slice(0, 40).forEach((i, n) => { const c = card(g, i, n); if (n && F[i][fl_] & DOC && F[top][fl_] & DOC) c.querySelector(".act")?.append(btn("Qué cambia", () => diff(out, i, top))); r.append(c); }); s.append(r, out); m.append(s);
    }
    more(m, L.length);
  };
  async function diff(box, a, b) {
    box.replaceChildren(el("p", "soft", "Comparando…")); let R = null; try { R = await (await fetch(`cambios/${a}/${b}`)).json(); } catch { /* ya no está */ }
    const d = el("div", "diff"), ch = (R || []).some((x) => x[0] !== " "); d.tabIndex = 0; (R || []).forEach(([k, t]) => d.append(el("div", k === "+" ? "add" : k === "-" ? "del" : "", { " ": "  ", "-": "− ", "+": "+ " }[k] + t)));
    box.replaceChildren(el("p", "", !R?.length ? "No se puede leer el texto de alguno de los dos." : ch ? `De «${F[a][n_]}» a «${F[b][n_]}». Con − lo que se quitó y con + lo que se añadió.` : "El texto es el mismo: cambia el diseño o algo que aquí no se lee.")); if (ch) box.append(d); box.scrollIntoView({ block: "nearest" });
  }

  // ---- discos recordados ----
  let dAt = D.contra?.disco || null, dShow = "no";
  P.discos = (m) => {
    m.append(el("p", "lead", "Compara con un disco o un USB sin enchufarlo. Se recuerda el nombre, el tamaño y la huella de cada fichero, no las fotos."));
    if (!D.discos.length) {
      const c = el("section", "card"), p = el("pre", "", `python "${D.programa}" "E:\\Fotos" --recordar "USB azul"`); c.append(el("h3", "", "Todavía no hay ninguno para comparar"), el("p", "", "Con el disco enchufado, escribe esto en PowerShell, con tu carpeta y el nombre que quieras:"), p, btn("Copiar", () => copy(p.textContent)), el("p", "soft small", "La próxima vez que analices otra carpeta, aquí saldrá lo que ya está en ese disco.")); return m.append(c);
    }
    const bar = el("div", "bar"), d = D.discos.find((x) => x.nombre === dAt) || D.discos[0]; D.discos.forEach((x) => { const b = btn(x.nombre, () => { dAt = x.nombre; shown = 1; draw(true); }); b.setAttribute("aria-pressed", x === d); bar.append(b); }); m.append(bar);
    const ok = passer(), H = new Map(d.hay.map((h) => [h[0], h])), list = F.map((_, i) => i).filter((i) => F[i][s_] && ok(i)), yes = list.filter((i) => H.has(i)), no = list.filter((i) => !H.has(i)), c = el("section", "card"), me = el("div", "meter"), f = el("i"); f.style.width = (list.length ? yes.length * 100 / list.length : 0) + "%"; me.append(f);
    c.append(el("h3", "", no.length ? `${num(no.length)} de ${num(list.length)} no están en «${d.nombre}»` : `Todo lo de aquí está en «${d.nombre}»`), me, el("p", "soft small", `Se vio el ${d.fecha}, con ${num(d.n)} ficheros y ${size(d.s)} en ${d.raices.join(", ")}. Si ha cambiado desde entonces, vuelve a recordarlo. Sin el disco delante no se puede comprobar cada byte: antes de quitar algo, confirma que sigue allí.`)); m.append(c);
    const b2 = el("div", "bar"); for (const [k, n] of [["no", `No están (${num(no.length)})`], ["si", `Ya están allí (${num(yes.length)})`]]) { const b = btn(n, () => { dShow = k; shown = 1; draw(true); }); b.setAttribute("aria-pressed", dShow === k); b2.append(b); }
    const L = (dShow === "no" ? no : yes).sort((a, b) => F[b][s_] - F[a][s_]), other = yes.filter((i) => H.get(i)[1]).length; if (L.length) b2.append(btn("Guardar esta lista", () => down(`${dShow === "no" ? "no-estan" : "ya-estan"}.txt`, L.map((i) => path(i) + (H.has(i) ? "\t" + H.get(i)[2] : "")).join("\r\n"))));
    b2.append(btn("Olvidar este disco", () => { if (confirm(`¿Olvidar lo que se recuerda de «${d.nombre}»? El disco no se toca.`)) ask("olvidar-disco", { nombre: d.nombre }).then(() => { D.discos = D.discos.filter((x) => x !== d); dAt = null; draw(true); }); }, "quiet")); m.append(b2);
    const z = el("section", "card"); if (dShow === "si" && other) z.append(el("p", "soft", `${other === 1 ? "1 es la misma foto" : `${num(other)} son la misma foto`} con otro tamaño o calidad; el resto, el mismo fichero.`)); L.length ? z.append(table(L.slice(0, shown * PER))) : none(z, "Ninguno."); m.append(z); more(m, L.length);
  };

  // ---- ficheros estropeados ----
  P.salud = (m) => {
    m.append(el("p", "lead", "Un disco viejo puede estropear ficheros sin avisar. Esto los lee enteros y guarda su huella; la próxima vez, si uno tiene el mismo nombre, tamaño y fecha pero otro contenido, te lo dice."));
    const box = el("section", "card"); m.append(box); let t = null;
    const paint = (s) => {
      if (!box.isConnected) return; box.replaceChildren(); clearTimeout(t); const bar = el("div", "bar"), run = (o) => ask("salud", o).then(paint); bar.style.margin = "12px 0 0";
      if (s.corriendo) {
        const me = el("div", "meter"), f = el("i"); f.style.width = s.leido * 100 / Math.max(1, s.bytes) + "%"; me.append(f); box.append(el("h3", "", `Leyendo: ${num(s.hechos)} de ${num(s.total)} · ${size(s.leido)} de ${size(s.bytes)}`), me, el("p", "soft small", "Puedes seguir usando el visor. Si lo paras, lo ya leído queda apuntado."));
        bar.append(btn("Parar", () => run({ orden: "parar" }))); t = setTimeout(async () => { try { paint(await (await fetch("salud")).json()); } catch { /* cerrado */ } }, 1000);
      } else {
        const first = s.acabado && s.nuevos === s.hechos; box.append(el("h3", "", s.malos.length ? plural(s.malos.length, "fichero ha cambiado por dentro", "ficheros han cambiado por dentro") : first ? `Primera lectura hecha: ${num(s.hechos)} ficheros apuntados` : s.acabado ? "Todo está como la última vez" : s.conocidos ? `Hay huella de ${num(s.conocidos)} de ${num(s.total)} ficheros` : "Todavía no se ha hecho ninguna lectura"),
          el("p", "soft", first ? "Repítelo dentro de unos meses: entonces se podrá comparar." : `Hay que leer ${size(s.bytes)}: puede tardar varios minutos.`)); bar.append(btn(s.conocidos ? "Comprobar ahora" : "Hacer la primera lectura", () => run({ orden: "mirar" }), "main")); if (s.error) box.append(el("p", "warn", s.error));
      }
      box.append(bar); for (const [i, since, good] of s.malos) { const c = el("div", "card"); c.style.margin = "12px 0 0"; c.append(el("p", "warn", `Distinto desde el ${since}, sin que cambiara su fecha.`), table([i]), el("p", "", good ? `Hay una copia sana en ${rel(good)}` : "No hay ninguna copia sana en estas carpetas: búscala en otro disco."), btn("Lo cambié yo: dar por bueno", () => run({ orden: "aceptar", i }), "quiet")); box.append(c); }
    };
    fetch("salud").then((r) => r.json()).then(paint).catch(() => none(box, "El programa no responde."));
  };

  // ---- por días y viajes ----
  let mMode = "viajes", mAt = null, mShots = false;
  P.momentos = (m) => {
    const ok = passer(), L = F.map((_, i) => i).filter((i) => (isPic(i) || isVid(i)) && F[i][t_] && (mShots || !(F[i][fl_] & SHOT)) && ok(i)).sort((a, b) => F[a][t_] - F[b][t_]), dkey = (i) => new Date(F[i][t_] * 1000).toDateString(), G = [];
    L.forEach((i, n) => { const p = L[n - 1]; if (!n || (mMode === "viajes" ? F[i][t_] - F[p][t_] > 36 * 3600 : dkey(i) !== dkey(p))) G.push([]); G.at(-1).push(i); });
    const label = (g) => { const a = day(F[g[0]][t_]), b = day(F[g.at(-1)][t_]); return a === b ? new Date(F[g[0]][t_] * 1000).toLocaleDateString("es-ES", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).replace(/^./, (x) => x.toUpperCase()) : `${a} – ${b}`; }, weigh = (g) => `${plural(g.length, "foto o vídeo", "fotos y vídeos")} · ${size(g.reduce((s, i) => s + F[i][s_], 0))}`;
    const one = mAt !== null && G.find((x) => x.includes(mAt)); if (one) { const bar = el("div", "bar"); bar.append(btn("‹ Todos los momentos", () => { mAt = null; shown = 1; draw(); }), el("b", "", label(one)), el("span", "soft", weigh(one)), btn("Pase de fotos", () => look(one, 0, true))); m.append(bar); return grid(m, one); }
    mAt = null; m.append(el("p", "lead", "Tus fotos juntas por fecha. «Por viajes o épocas» une los días seguidos con fotos; «Por días» los separa. Las que no tienen fecha propia no salen.")); const bar = el("div", "bar"), V = G.filter((g) => g.length >= 3).reverse();
    for (const [k, n] of [["viajes", "Por viajes o épocas"], ["dias", "Por días"]]) { const b = btn(n, () => { mMode = k; shown = 1; draw(true); }); b.setAttribute("aria-pressed", mMode === k); bar.append(b); }
    const s = btn("Contar también las capturas", () => { mShots = !mShots; shown = 1; draw(true); }); s.setAttribute("aria-pressed", mShots); bar.append(s, el("span", "soft", `${plural(V.length, "momento", "momentos")} de 3 fotos o más`)); m.append(bar); if (!V.length) return none(m, "No hay momentos con estos filtros.");
    for (const g of V.slice(0, shown * PER)) {
      const c = el("section", "card"), h = el("div", "todo"), x = el("div"), r = el("div", "peeks"), k = Math.min(8, g.length); x.append(el("b", "", label(g)), el("div", "soft small", weigh(g))); h.append(x, btn("Ver todas", () => { mAt = g[0]; shown = 1; draw(); }));
      for (let n = 0; n < k; n++) { const p = Math.floor(n * g.length / k), b = thumb(g[p], ""); b.onclick = () => look(g, p); r.append(b); } c.append(h, r); m.append(c);
    }
    more(m, V.length);
  };

  // ---- WhatsApp y reenviadas ----
  let rAt = "repes", rHi = null; const PHOTO = [4 / 3, 3 / 2, 16 / 9, 2, 2.11, 19.5 / 9, 20 / 9];
  P.reenviadas = (m) => {
    m.append(el("p", "lead", "Lo que suele llegar por WhatsApp, Telegram y parecidos, junto para revisarlo de golpe. Los grupos son una orientación: mira antes de marcar."));
    const ok = passer(), K = kin(), ext = (i) => F[i][n_].split(".").pop().toLowerCase(), all = F.map((_, i) => i).filter((i) => ok(i) && (/whatsapp|telegram/i.test(D.carpetas[F[i][d_]]) || /[-_]WA\d{4}/i.test(F[i][n_])));
    const sticker = (i) => ["webp", "gif"].includes(ext(i)) || /sticker|animated gifs/i.test(D.carpetas[F[i][d_]]), poster = (i) => { const r = Math.max(F[i][w_], F[i][h_]) / Math.max(1, Math.min(F[i][w_], F[i][h_])); return isPic(i) && !sticker(i) && !(F[i][fl_] & SHOT) && F[i][cam_] < 0 && !PHOTO.some((x) => Math.abs(r / x - 1) < .025); };
    const R = { repes: ["Con otra copia", all.filter((i) => K.mates(i).length), "Están más de una vez: reenviadas o guardadas también en otra carpeta."], memes: ["Memes y carteles, quizá", all.filter(poster), "Imágenes sin datos de cámara y con una forma poco normal en una foto: cuadradas, muy largas o recortadas."], pegas: ["Stickers y GIF", all.filter(sticker), "Pegatinas y animaciones."],
      hola: ["Felicitaciones", (rHi || []).filter(ok), "Por el texto que llevan escrito: «feliz», «buenos días», «reenvía»…"], videos: ["Vídeos", all.filter((i) => F[i][k_] === "vídeo"), "Primero, los que más ocupan."], voz: ["Audios", all.filter((i) => F[i][k_] === "audio"), "Notas de voz y canciones."], todo: ["Todo", all, "Todo lo que ha llegado por mensajería."] };
    const hello = () => { const any = new Set(F.map((_, i) => i).filter((i) => /whatsapp|telegram/i.test(D.carpetas[F[i][d_]]) || /[-_]WA\d{4}/i.test(F[i][n_]))); ask("buscar", { q: "", tipo: "saludos" }).then((r) => { rHi = r.res.map((x) => x.i).filter((i) => any.has(i)); if (view === "reenviadas") draw(true); }).catch(() => {}); };
    const bar = el("div", "bar"); for (const [k, [n, l]] of Object.entries(R)) { const b = btn(k === "hola" && !rHi ? n : `${n} (${num(l.length)})`, () => { rAt = k; shown = 1; if (k === "hola") hello(); draw(true); }); b.setAttribute("aria-pressed", rAt === k); bar.append(b); } m.append(bar);
    const [, ids, why] = R[rAt], L = [...ids].sort((a, b) => F[b][s_] - F[a][s_]); m.append(el("p", "soft", `${why}${L.length ? ` En total, ${size(L.reduce((s, i) => s + F[i][s_], 0))}.` : ""}`)); if (rAt === "hola") m.append(el("p", "soft", "Solo busca entre las imágenes que ya se han leído en «Texto de las capturas», con «Leer también las fotos»."));
    if (!L.length) return none(m, "Nada por aquí."); if (rAt !== "voz") return grid(m, L); const c = el("section", "card"); c.append(table(L.slice(0, shown * PER))); m.append(c); more(m, L.length);
  };

  // ==== limpiar: saber qué sobra, verlo rápido, marcarlo y abrirlo ya seleccionado. Aquí tampoco se borra nada ====
  const bytes = (ids) => ids.reduce((s, i) => s + F[i][s_], 0), isM = (i) => M.has(path(i));
  let last = null;                                                       // lo último marcado de golpe, para deshacerlo
  // marca solo si queda otra copia sin marcar: así, marque lo que marque una regla, nunca se quedan todas fuera
  function markSafe(ids, exact) {
    const K = kin(), done = []; let kept = 0;
    for (const i of ids) { if (gone.has(i) || isM(i)) continue; if (guarded(i)) { kept++; continue; } if (K.mates(i).some((j) => !isM(j) && (!exact || K.exact(i, j)))) { M.add(path(i)); done.push(i); } else kept++; }
    last = done.length ? { ids: done, kept } : { ids: [], kept }; WF = null; store(); return done;
  }
  const lastBar = (m) => { if (!last) return; const b = el("div", "bar done"), x = last; b.append(el("b", "", x.ids.length ? `${plural(x.ids.length, "fichero marcado", "ficheros marcados")} · ${size(bytes(x.ids))}` : "No se ha marcado nada"));
    if (x.kept) b.append(el("span", "soft small", `${num(x.kept)} sin marcar: están protegidos o era la última copia`)); if (x.ids.length) b.append(btn("Deshacer", () => { x.ids.forEach((i) => M.delete(path(i))); last = null; WF = null; store(); draw(true); }), btn("Abrir para borrar", () => go("marcadas"), "main")); m.append(b); };
  const openFolder = (d) => { const b = btn("Ver en Windows", () => post("carpeta", d)); return b; };
  const strip6 = (ids, n = 8) => { const r = el("div", "peeks"), v = ids.filter(canSee), k = Math.min(n, v.length); for (let q = 0; q < k; q++) { const p = Math.floor(q * v.length / k), b = thumb(v[p], ""); b.onclick = () => look(v, p); r.append(b); } return r; };

  // carpetas con todo su contenido, idéntico, también fuera de ellas (las más altas, sin contar sus subcarpetas aparte)
  const incomplete = new Set(); D.incompletas.forEach((n) => { while (n >= 0 && !incomplete.has(n)) { incomplete.add(n); n = D.padre[n]; } });
  function whole() {
    if (WF) return WF; const K = kin(), c = T.map(() => [0, 0, 0, 0]);
    for (let i = 0; i < N; i++) { if (gone.has(i)) continue; const s = F[i][s_], ms = s ? K.mates(i).filter((j) => K.exact(i, j) && !isM(j)).map((j) => F[j][d_]) : [], g = guarded(i); let d = F[i][d_]; while (d >= 0) { const x = c[d]; x[3]++; if (g) x[2]++; if (s) { x[0]++; if (ms.length && ms.some((z) => !inside(z, d))) x[1]++; } d = D.padre[d]; } }
    const full = new Set(); c.forEach((x, n) => { if (!D.parcial && x[0] && x[0] === x[1] && !x[2] && D.padre[n] >= 0 && !incomplete.has(n) && (pMode === "todo" || PROJ[n] === (pMode === "solo" ? 1 : 0))) full.add(n); });
    return (WF = [...full].filter((n) => { let p = D.padre[n]; while (p >= 0) { if (full.has(p)) return false; p = D.padre[p]; } return filesIn(n).some((i) => !isM(i)); }).sort((a, b) => T[b].sum - T[a].sum));
  }
  function filesIn(n) { const out = [], st = [n]; while (st.length) { const d = st.pop(); for (const i of T[d].files) if (!gone.has(i)) out.push(i); st.push(...T[d].kids); } return out; }

  // una decisión por cada conjunto de carpetas que comparten copias idénticas
  function clusters() {
    const ok = passer(), by = new Map();
    for (const g of groupsOf("identicas")) { const l = left(g).filter((i) => ok(i) && !isM(i)); if (l.length < 2) continue; const ds = [...new Set(l.map((i) => F[i][d_]))].sort((a, b) => a - b), k = ds.join(); let c = by.get(k); if (!c) by.set(k, (c = { k, ds, gs: [], b: 0 })); c.gs.push(l); c.b += F[l[0]][s_] * (l.length - 1); }
    return [...by.values()].filter((c) => !skipC.has(c.k)).sort((a, b) => b.b - a.b);
  }
  const skipC = new Set();

  P.limpiar = (m) => {
    m.append(el("p", "lead", "De lo que más libera con menos decisiones a lo más fino. Aquí solo se marca: borras tú en el Explorador, que se abre con los ficheros ya seleccionados.")); lastBar(m);
    if (D.parcial) m.append(el("p", "warn", "Este análisis es solo de fotos y vídeos, así que no se propone quitar carpetas enteras: puede haber otros ficheros dentro."));
    const W = whole(), C = clusters(), inC = C.reduce((s, c) => s + c.b, 0), two = C.slice(0, 10).reduce((s, c) => s + c.b, 0), ok = passer(), z = D.zips.filter((x) => x.fuera === x.n && ok(x.i) && !isM(x.i)), big = groupsOf("identicas").filter((g) => F[g.f[0]][s_] >= 10485760 && left(g).filter((i) => !isM(i)).length > 1), fast = [...groupsOf("misma"), ...groupsOf("videos")].filter((g) => !SEEN.has(gkey(g))), tmp = D.temporales.filter((i) => ok(i) && !isM(i)), mk = marked();
    const s = el("section", "card"), row = (n, t, why, b, v, main) => { const r = el("div", "todo"), x = el("div"); x.append(el("b", "", `${n}. ${t}`), el("div", "soft small", why)); r.append(x, btn(b, () => go(v), main ? "main" : "")); s.append(r); };
    s.append(el("h3", "", "Pasos")); let n = 1;
    if (C.length) row(n++, `Decidir por carpetas: ${size(inC)} en ${plural(C.length, "decisión", "decisiones")}`, `${C.length > 12 ? `Solo con las 10 primeras, ${size(two)}. ` : ""}Eliges qué carpeta se queda y se marcan todas las copias de las otras.`, "Empezar", "decidir", true);
    if (big.length) row(n++, `Ficheros grandes repetidos: ${size(spare(big))}`, `${plural(big.length, "fichero", "ficheros")} de más de 10 MB.`, "Verlos", "pesados");
    if (z.length) row(n++, `ZIP ya descomprimidos: ${size(bytes(z.map((x) => x.i)))}`, `${plural(z.length, "ZIP", "ZIP")} con todo su contenido ya fuera.`, "Verlos", "zips");
    if (fast.length) row(n++, `Fotos y vídeos en otra calidad: ${plural(fast.length, "grupo", "grupos")}`, "En grande y con el teclado: una tecla por grupo.", "Modo rápido", "rapido");
    if (tmp.length) row(n++, `Temporales y restos de descargas: ${size(bytes(tmp))}`, plural(tmp.length, "fichero", "ficheros"), "Verlos", "revisar");
    if (mk.length) row(n++, `Borrar lo marcado: ${size(bytes(mk))}`, `${plural(mk.length, "fichero", "ficheros")}. Se abre cada carpeta con todo seleccionado.`, "Abrir para borrar", "marcadas", true);
    if (n === 1) none(s, "No queda nada evidente por limpiar con estos filtros."); m.append(s);
    trashBox(m);
    if (freed) { const f = el("section", "card"); f.append(el("h3", "", `Ya has quitado ${size(freed)}`), el("p", "soft small", "De lo que marcaste aquí. Si lo mandaste a la Papelera, el espacio se libera al vaciarla."), btn("Ver el diario", () => go("diario"))); m.append(f); }
    if (W.length) { const w = el("section", "card"); w.append(el("h3", "", `Carpetas enteras que ya están en otro sitio (${num(W.length)})`), el("p", "soft", "Todo lo que hay dentro existe, idéntico, fuera de ellas. Al marcar una, las que eran su copia dejan de salir."));
      pager(w, W, (L) => { const g = el("div"); L.forEach((d) => { const r = el("div", "todo"), x = el("div"); r.dataset.f = d; x.append(el("b", "", fname(d)), el("div", "soft small", `${size(T[d].sum)} · ${plural(T[d].nn, "fichero", "ficheros")}`)); r.append(x, btn("Ver dónde está", () => { cmpA = String(d); cmpB = ""; cmpShow = null; go("comparar"); }), btn("Marcar entera", () => { markSafe(filesIn(d).filter((i) => F[i][s_]), true); draw(true); })); g.append(r); }); return g; }); m.append(w); }
  };

  P.decidir = (m) => {
    m.append(el("p", "lead", "Cada tarjeta es un grupo de carpetas que tienen los mismos ficheros, idénticos byte a byte. Di cuál se queda y se marcan las copias de las otras. Las que más espacio liberan, primero.")); lastBar(m);
    const C = clusters(); m.append(el("p", "soft", C.length ? `${plural(C.length, "decisión", "decisiones")} · ${size(C.reduce((s, c) => s + c.b, 0))}` : "No queda ninguna con estos filtros."));
    for (const c of C.slice(0, shown * PER)) {
      const s = el("section", "card"), n = c.gs.length, all = c.gs.map((l) => l[0]); s.append(el("h3", "", `${size(c.b)} de más · ${plural(n, "fichero repetido", "ficheros repetidos")}`)); s.append(strip6(all));
      const vote = new Map(); c.gs.forEach((l) => { const first = l.find(guarded) ?? l[0]; vote.set(F[first][d_], (vote.get(F[first][d_]) || 0) + 1); }); const best = [...vote].sort((a, b) => b[1] - a[1])[0][0];
      if (c.ds.length === 1) { const r = el("div", "todo"), x = el("div"); r.dataset.f = c.ds[0]; x.append(el("b", "", fname(c.ds[0])), el("div", "soft small", "Las copias están dentro de la misma carpeta.")); r.append(x, openFolder(c.ds[0]), btn("Dejar una de cada", () => { markSafe(c.gs.flatMap((l) => l.slice(1)), true); draw(true); }, "main")); s.append(r); }
      else for (const d of c.ds) { const r = el("div", "todo"), x = el("div"), mine = c.gs.filter((l) => l.some((i) => F[i][d_] === d)).length; r.dataset.f = d; x.append(el("b", "", fname(d)), el("div", "soft small", [GOODF[d] ? "tu carpeta buena" : d === best ? "la que te proponemos" : "", mine < n ? `tiene ${num(mine)} de los ${num(n)}` : "", `en total, ${plural(T[d].n, "fichero", "ficheros")}`].filter(Boolean).join(" · "))); r.append(x, openFolder(d), btn("Me quedo con esta", () => { markSafe(c.gs.flatMap((l) => { const keep = l.filter((i) => F[i][d_] === d); return keep.length ? l.filter((i) => i !== keep[0]) : []; }), true); draw(true); }, d === best ? "main" : "")); s.append(r); }
      const b = el("div", "bar more"); b.append(btn("Ver los ficheros", () => look(all.filter(canSee).length ? all.filter(canSee) : all, 0), "quiet"), btn("Ahora no", () => { skipC.add(c.k); draw(true); }, "quiet")); if (!all.some(canSee)) b.firstChild.remove(); s.append(b); m.append(s);
    }
    more(m, C.length);
  };

  // ---- modo rápido: un grupo en pantalla y el teclado ----
  const KINDS_ = [["misma", "Misma foto"], ["videos", "Mismo vídeo"], ["parecidas", "Ráfagas y parecidas"], ["capturas", "Capturas"], ["identicas", "Idénticas"], ["audios", "Audios"]]; let fk = KINDS_.find(([k]) => D.grupos.some((g) => g.c === k))?.[0] || "misma", past = [], fnow = null;
  const fastList = () => groupsOf(fk).filter((g) => !SEEN.has(gkey(g)) && left(g).filter((i) => !isM(i)).length > 1);
  const spared = (i) => guarded(i) || (pMode === "no" && PROJ[F[i][d_]] === 1);      // lo que no se marca aunque se quede otra
  function choose(g, keep) {                                             // keep: los que se quedan; null = todos
    const l = left(g), was = l.filter(isM), done = []; if (keep) { keep.forEach((i) => M.delete(path(i))); l.forEach((i) => { if (!keep.includes(i) && !spared(i) && !isM(i)) { M.add(path(i)); done.push(i); } }); } SEEN.add(gkey(g)); past.push({ g, done, was }); WF = null; store(); draw(true);
  }
  function undoFast() { const x = past.pop(); if (!x) return; left(x.g).forEach((i) => M.delete(path(i))); x.was.forEach((i) => M.add(path(i))); SEEN.delete(gkey(x.g)); WF = null; store(); draw(true); }
  P.rapido = (m) => {
    const bar = el("div", "bar"); for (const [k, n] of KINDS_) { const c = D.grupos.some((g) => g.c === k); if (!c) continue; const b = btn(n, () => { fk = k; past = []; draw(true); }); b.setAttribute("aria-pressed", fk === k); bar.append(b); } m.append(bar);
    const L = fastList(), all = groupsOf(fk).length, g = L[0]; fnow = g || null; const me = el("div", "meter"), f = el("i"); f.style.width = (all ? (all - L.length) * 100 / all : 100) + "%"; me.append(f);
    const got = past.flatMap((x) => x.done); m.append(me, el("p", "soft small", `${num(all - L.length)} de ${num(all)} vistos${got.length ? ` · en este rato has marcado ${num(got.length)}, ${size(bytes(got))}` : ""}`)); if (!g) { const b = el("div", "bar"); b.append(el("b", "", all ? "Has terminado con este tipo." : "No hay grupos de este tipo con estos filtros.")); if (past.length) b.append(btn("Volver al anterior", undoFast)); if (M.size) b.append(btn("Abrir para borrar", () => go("marcadas"), "main")); return m.append(b); }
    const l = left(g), box = el("div", "fast" + (l.length > 4 ? " lots" : l.length > 2 ? " some" : ""));
    l.slice(0, 40).forEach((i, n) => { const c = el("div", "c" + (n ? "" : " keep")), b = thumb(i); c.dataset.i = i; if (isPic(i)) { const im = b.querySelector("img"); if (im) im.src = (l.length > 4 ? "mini/" : "medio/") + i; } b.onclick = () => choose(g, [i]); b.title = "Quedarme con esta"; c.append(b, el("b", "", `${n + 1}${n ? "" : " · propuesta"}`), el("div", "small", facts(i)), n && spared(i) ? el("div", "small warn", guarded(i) ? "Protegida: no se marcará" : "De un proyecto: no se marcará") : n || !g.why ? "" : el("div", "small", g.why[0].toUpperCase() + g.why.slice(1)), el("div", "path", fname(F[i][d_]) + " › " + F[i][n_]), btn("Ver en grande", () => compare(g, i), "quiet")); box.append(c); }); if (l.length > 40) none(m, `Y ${l.length - 40} más, que también se marcarían.`);
    const keys = el("div", "bar keys"); keys.append(btn("Quedarme la propuesta  (Intro)", () => choose(g, [l[0]]), "main"), btn("Todas se quedan  (→)", () => choose(g, null)), btn("Deshacer  (←)", undoFast), el("span", "soft small", `O pulsa una foto, o su número (1 a ${Math.min(9, l.length)}): se queda esa y se marcan las demás.`)); if (!past.length) keys.children[2].disabled = true; m.append(keys, box);
    for (const x of L.slice(1, 4)) left(x).slice(0, 4).forEach((i) => { if (isPic(i)) new Image().src = "medio/" + i; });
  };
  addEventListener("keydown", (e) => { if (view !== "rapido" || !fnow || !$("big").hidden || !menu.hidden || e.ctrlKey || e.altKey || e.metaKey || e.repeat || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName) || (e.key === "Enter" && e.target.tagName === "BUTTON")) return; const l = left(fnow), n = +e.key;
    if (e.key === "Enter") { e.preventDefault(); choose(fnow, [l[0]]); } else if (e.key === "ArrowRight") { e.preventDefault(); choose(fnow, null); } else if (e.key === "ArrowLeft") { e.preventDefault(); undoFast(); } else if (n >= 1 && n <= Math.min(9, l.length)) choose(fnow, [l[n - 1]]); });

  // ---- marcar con reglas ----
  const rule = { kinds: new Set(["identicas"]), keep: "propuesta", from: "" };
  const KEEP = { propuesta: ["La que propone el programa", (l) => l[0]], antigua: ["La más antigua", (l) => l.reduce((a, b) => (F[b][m_] < F[a][m_] ? b : a))], nueva: ["La más reciente", (l) => l.reduce((a, b) => (F[b][m_] > F[a][m_] ? b : a))], calidad: ["La de más calidad", (l) => l.reduce((a, b) => (px(b) > px(a) || (px(b) === px(a) && F[b][s_] > F[a][s_]) ? b : a))], corta: ["La de la ruta más corta", (l) => l.reduce((a, b) => (path(b).length < path(a).length ? b : a))], fuera: ["Las que estén fuera de una carpeta: marcar las de dentro", null] };
  function rulePlan() {
    const ok = passer(), out = [], A = rule.from === "" ? null : under(+rule.from); if (rule.keep === "fuera" && !A) return out;
    for (const k of rule.kinds) for (const g of groupsOf(k)) { const l = left(g).filter((i) => !isM(i)); if (l.length < 2) continue; let rest;
      if (rule.keep === "fuera") { if (!l.some((i) => !A[F[i][d_]])) continue; rest = l.filter((i) => A[F[i][d_]]); } else if (l.some(guarded)) rest = l.filter((i) => !guarded(i)); else { const own = l.filter(ok), k2 = KEEP[rule.keep][1](own.length ? own : l); rest = l.filter((i) => i !== k2); }
      for (const i of rest) if (ok(i) && !guarded(i)) out.push(i); }
    return out;
  }
  P.reglas = (m) => {
    m.append(el("p", "lead", "Marca muchas de golpe. Primero te enseña qué marcaría; nunca marca la última copia, ni las favoritas, ni lo de tu carpeta buena. Usa los filtros de arriba para limitarlo a una carpeta, un tipo o un tamaño.")); lastBar(m);
    const c = el("section", "card"), b1 = el("div", "bar"), b2 = el("div", "bar"); b1.append("En:"); for (const [k, n] of [["identicas", "Idénticas"], ["misma", "Misma foto"], ["videos", "Mismo vídeo"], ["audios", "Mismo audio"]]) { const b = btn(n, () => { rule.kinds.has(k) ? rule.kinds.delete(k) : rule.kinds.add(k); draw(true); }); b.setAttribute("aria-pressed", rule.kinds.has(k)); b1.append(b); }
    const l = el("label", "pick", "Se queda"), s = el("select"); for (const [k, [n]] of Object.entries(KEEP)) s.append(new Option(n, k)); s.value = rule.keep; s.onchange = () => { rule.keep = s.value; draw(true); }; l.append(s); b2.append(l); if (rule.keep === "fuera") b2.append(folderPick("Marcar las que estén en", rule.from, (v) => { rule.from = v; })); c.append(b1, b2); m.append(c);
    const R = rulePlan(), by = new Map(); R.forEach((i) => by.set(F[i][d_], (by.get(F[i][d_]) || 0) + 1)); const z = el("section", "card"); z.append(el("h3", "", R.length ? `Marcaría ${plural(R.length, "fichero", "ficheros")} · ${size(bytes(R))} · en ${plural(by.size, "carpeta", "carpetas")}` : rule.keep === "fuera" && rule.from === "" ? "Elige la carpeta." : "No hay nada que marcar con esta regla y estos filtros."));
    if (R.length) { const b = el("div", "bar"); b.append(btn(`Marcar ${num(R.length)}`, () => { markSafe(R, false); draw(); }, "main")); z.append(b, el("p", "soft small", "Los que más ocupan, para que compruebes que la regla hace lo que quieres:")); pager(z, [...R].sort((a, q) => F[q][s_] - F[a][s_]), (L) => table(L)); } m.append(z);
  };

  // ---- borrar lo marcado: carpeta por carpeta, con todo seleccionado ----
  const CHUNK = 500; let said = "";
  const survivor = (i) => { const K = kin(), ms = K.mates(i).filter((j) => !isM(j)); return ms.find((j) => K.exact(i, j)) ?? ms[0] ?? null; };
  async function openToDelete(ids, box, open) {
    box.replaceChildren(el("span", "soft", "Comprobando que queda una copia buena de cada uno…")); const K = kin(), pairs = [], alone = []; ids.forEach((i) => { const j = survivor(i); j === null ? alone.push(i) : pairs.push([i, j, K.exact(i, j)]); });
    try {
      const bad = []; for (let k = 0; k < pairs.length; k += 2000) bad.push(...await ask("asegurar", { pares: pairs.slice(k, k + 2000) }));
      if (bad.length) { bad.forEach((i) => M.delete(path(i))); WF = null; store(); said = `He quitado la marca a ${plural(bad.length, "fichero: su otra copia ya no está", "ficheros: su otra copia ya no está")} o ha cambiado. Revísalo y vuelve a pulsar.`; return draw(true); }
      const kept2 = alone.filter((i) => inDisk.has(i)), lone = alone.filter((i) => !inDisk.has(i)), when2 = [...new Set(kept2.flatMap((i) => inDisk.get(i).map((x) => x[0])))];
      if (alone.length && !confirm([lone.length ? `${plural(lone.length, "fichero no tiene", "ficheros no tienen")} otra copia en lo analizado ni en los discos recordados. Si lo borras, se pierde.` : "", kept2.length ? `${plural(kept2.length, "fichero solo está", "ficheros solo están")} además en «${when2.join("», «")}», según la última vez que se miró ese disco. Enchúfalo y compruébalo antes.` : "", "¿Abrir igualmente?"].filter(Boolean).join("\n\n"))) return draw(true);
      await open(); box.replaceChildren(el("b", "", "Abierto con todo seleccionado: pulsa Supr allí y vuelve aquí."));
    } catch { box.replaceChildren(el("span", "warn", "No se ha podido abrir. ¿Sigue ahí la carpeta?")); }
  }
  P.marcadas = (m) => {
    m.append(el("p", "lead", "Pulsa en cada carpeta: se abre en el Explorador con los marcados ya seleccionados. Pulsa Supr allí, vuelve aquí y pasarán a «quitados». Antes de abrir se comprueba que queda una copia buena de cada uno."));
    if (said) { m.append(el("p", "warn", said)); said = ""; } const A = marked(); if (!A.length) { none(m, freed ? `No queda nada marcado. Ya has quitado ${size(freed)}.` : "Todavía no has marcado nada."); const b = el("div", "bar"); b.append(btn("Ver por dónde empezar", () => go("limpiar"), "main"), btn("Ver el diario", () => go("diario"))); m.append(b); return trashBox(m); }
    const bar = el("div", "bar"); bar.append(el("b", "", `${plural(A.length, "fichero marcado", "ficheros marcados")} · ${size(bytes(A))}`)); if (freed) bar.append(el("span", "soft", `ya quitados: ${size(freed)}`)); bar.append(btn("Guardar la lista", () => down("ficheros-que-me-sobran.txt", A.map(path).join("\r\n"))), btn("Ver la lista", () => { marksOnly = true; go("ficheros", true); })); m.append(bar);
    const c = T.map(() => [0, 0]); for (let i = 0; i < N; i++) if (!gone.has(i)) { const k = isM(i) ? 1 : 0; let d = F[i][d_]; while (d >= 0) { c[d][0]++; c[d][1] += k; d = D.padre[d]; } }
    const full = new Set(); c.forEach((x, n) => { if (!D.parcial && x[0] && x[0] === x[1] && D.padre[n] >= 0 && !incomplete.has(n)) full.add(n); }); const top = (n) => { let t = -1; while (n >= 0) { if (full.has(n)) t = n; n = D.padre[n]; } return t; };
    const by = new Map(); A.forEach((i) => { const t = top(F[i][d_]), k = t >= 0 ? "F" + t : "d" + F[i][d_]; if (!by.has(k)) by.set(k, []); by.get(k).push(i); }); const G = [...by].map(([k, ids]) => [k[0] === "F", +k.slice(1), ids, bytes(ids)]).sort((a, b) => b[3] - a[3]);
    for (const [all, d, ids, b] of G.slice(0, shown * PER)) { const s = el("section", "card"), act = el("div", "bar more"), msg = el("div"); s.dataset.f = d; s.append(el("h3", "", fname(d)), el("p", "soft small", `${plural(ids.length, "marcado", "marcados")} · ${size(b)}${all ? " · es la carpeta entera, con sus subcarpetas" : ` de ${plural(T[d].n, "fichero", "ficheros")}`}`), strip6(ids));
      if (all) act.append(btn("Abrir con la carpeta seleccionada", () => openToDelete(ids, msg, () => ask(`carpeta-sel/${d}`).catch((e) => { if (!(e instanceof SyntaxError)) throw e; })), "main"), btn("Quitar las marcas", () => { ids.forEach((i) => M.delete(path(i))); WF = null; store(); draw(true); }, "quiet"));
      else { for (let k = 0; k < Math.min(ids.length, CHUNK * 4); k += CHUNK) { const part = ids.slice(k, k + CHUNK); act.append(btn(ids.length > CHUNK ? `Abrir con ${num(k + 1)}–${num(k + part.length)} seleccionados` : ids.length === 1 ? "Abrir con él seleccionado" : `Abrir con los ${num(ids.length)} seleccionados`, () => openToDelete(part, msg, () => ask("seleccionar", { i: part })), k ? "" : "main")); } act.append(btn("Quitar las marcas", () => { ids.forEach((i) => M.delete(path(i))); WF = null; store(); draw(true); }, "quiet")); }
      s.append(act, msg); m.append(s); }
    more(m, G.length);
  };

  // ---- todos los node_modules: cuánto ocupan y si se pueden volver a instalar ----
  let modOnly = "", modOld = 0, modSort = "bytes";
  const MOD = { igual: ["Se instala igual", "Tiene package.json y la lista exacta de versiones."], versiones: ["Se instala, quizá con otras versiones", "Tiene package.json, pero no la lista exacta de versiones: al reinstalar podrían cambiar."], sin: ["Sin package.json al lado", "No hay con qué reinstalarlo. Puede ser de un proyecto a medias o borrado: mira antes qué es."], programa: ["De otro programa", "Forma parte de un programa ya instalado. Si lo quitas, puede dejar de funcionar."] };
  P.modulos = (m) => {
    m.append(el("p", "lead", "Las carpetas node_modules guardan lo que un proyecto de JavaScript se descarga. Si el proyecto tiene su package.json, se pueden quitar y volver a instalar cuando haga falta, con Internet. Aquí salen todas, también las que el análisis se salta."));
    const box = el("section", "card"), out = el("div"); m.append(box, out); let t = null, sig = ""; const mark = (s) => s.lista.map((x) => +x.esta).join(""); modTick = () => fetch("modulos").then((r) => r.json()).then((s) => { if (s.listo && mark(s) !== sig) paint(s); }).catch(() => {}); const run = (o) => ask("modulos", { orden: o }).then(paint).catch(() => none(box, "El programa no responde."));
    function paint(s) {
      if (!box.isConnected) return; sig = mark(s); clearTimeout(t); box.replaceChildren(); const bar = el("div", "bar"); bar.style.margin = "12px 0 8px";
      if (s.corriendo) { box.append(el("h3", "", s.texto), el("p", "soft small", "Puedes seguir usando el visor mientras tanto.")); bar.append(btn("Parar", () => run("parar"))); box.append(bar); t = setTimeout(() => fetch("modulos").then((r) => r.json()).then(paint).catch(() => {}), 800); return; }
      if (!s.listo) { box.append(el("h3", "", "Todavía no se han buscado"), s.error ? el("p", "warn", s.error) : ""); bar.append(btn("Buscar todos los node_modules", () => run("buscar"), "main")); return box.append(bar); }
      const all = s.lista.map((x, n) => ({ ...x, k: n })), now = all.filter((x) => x.esta), away = all.filter((x) => !x.esta), sum = (l) => l.reduce((a, x) => a + x.bytes, 0), good = now.filter((x) => x.estado === "igual" || x.estado === "versiones"), w = words(), limit = Date.now() / 1000 - modOld * 31557600;
      box.append(el("h3", "", now.length ? `${plural(now.length, "carpeta", "carpetas")} · ${size(sum(now))} · ${num(now.reduce((a, x) => a + x.n, 0))} ficheros` : "No hay ninguna."), el("p", "", good.length ? `Se podrían volver a instalar ${num(good.length)}, que ocupan ${size(sum(good))}.` : "")); if (away.length) box.append(el("p", "soft", `Ya has quitado ${num(away.length)}: ${size(sum(away))}.`)); if (s.sinLeer) box.append(el("p", "soft small", `${plural(s.sinLeer, "carpeta no se ha podido leer", "carpetas no se han podido leer")}.`));
      for (const [k, n] of [["", "Todas"], ...Object.entries(MOD).map(([k, [n]]) => [k, n])]) { const c = k ? now.filter((x) => x.estado === k).length : now.length; if (!c && k) continue; const b = btn(`${n} (${num(c)})`, () => { modOnly = k; paint(s); }); b.setAttribute("aria-pressed", modOnly === k); bar.append(b); } const bar2 = el("div", "bar"); for (const [y, n] of [[0, "Cualquier fecha"], [1, "Sin tocar desde hace 1 año"], [2, "2 años"], [5, "5 años"]]) { const b = btn(n, () => { modOld = y; paint(s); }); b.setAttribute("aria-pressed", modOld === y); bar2.append(b); } for (const [k, n] of [["bytes", "Primero las más grandes"], ["uso", "Primero las más antiguas"]]) { const b = btn(n, () => { modSort = k; paint(s); }); b.setAttribute("aria-pressed", modSort === k); bar2.append(b); } bar2.append(btn("Buscar otra vez", () => run("buscar"), "quiet")); box.append(bar, bar2);
      const L = now.filter((x) => (!modOnly || x.estado === modOnly) && (!modOld || (x.uso && x.uso < limit)) && w.every((q) => x.ruta.toLowerCase().includes(q))).sort((a, b) => (modSort === "uso" ? (a.uso || 9e9) - (b.uso || 9e9) : b.bytes - a.bytes)); out.replaceChildren(); if (!L.length) return none(out, "Ninguna con estos filtros.");
      const c = el("section", "card"); c.append(el("h3", "", `${plural(L.length, "carpeta", "carpetas")} · ${size(sum(L))}`)); pager(c, L, (Q2) => { const g = el("div"); for (const x of Q2) { const r = el("div", "todo"), d = el("div"), home = x.ruta.slice(0, -"node_modules".length - 1); d.append(el("b", "", rel(home)), el("div", "soft small", `${size(x.bytes)} · ${num(x.n)} ficheros · ${x.uso ? "proyecto tocado por última vez el " + day(x.uso) : "sin fecha"}`), el("div", "small" + (x.estado === "igual" ? " soft" : " warn"), `${MOD[x.estado][0]}. ${MOD[x.estado][1]}${x.pnpm ? " Usa pnpm, que comparte ficheros: puede liberar menos de lo que pone." : ""}`)); r.append(d, btn("Abrir la ubicación", () => post("modulo", x.k), "main")); if (x.orden) { const b = btn("Copiar cómo reinstalar", () => { copy(`cd "${x.donde}"; ${x.orden}`); b.textContent = "Copiado"; }); hint(b, `${x.orden}\nen ${x.donde}`); r.append(b); } g.append(r); } return g; });
      c.append(btn("Guardar la lista", () => down("node_modules.txt", L.map((x) => `${size(x.bytes)}\t${x.ruta}`).join("\r\n")))); out.append(c, el("p", "soft small", "Al abrir, node_modules sale ya seleccionado. Tienen muchísimos ficheros pequeños, así que borrarlas tarda. No hace falta que esperes: sigue con la siguiente."));
    }
    fetch("modulos").then((r) => r.json()).then(paint).catch(() => none(box, "El programa no responde."));
  };
  let modTick = null; addEventListener("focus", () => { if (view === "modulos") modTick?.(); });      // al volver del Explorador: ¿se ha quitado alguna?

  // ==== las siete de información: árbol, criba, objetivo, copias de proyecto, series, repositorios e instaladores ====
  // una búsqueda en segundo plano del programa, con su botón de empezar y de parar
  function job(box, name, words1, done) {
    let t = null; const run = (o) => ask(name, { orden: o }).then(paint).catch(() => { if (box.isConnected) { box.replaceChildren(); none(box, "El programa no responde."); } });
    function paint(s) {
      if (!box.isConnected) return; clearTimeout(t); box.replaceChildren(); const bar = el("div", "bar"); bar.style.margin = "12px 0 0";
      if (s.corriendo) { box.append(el("h3", "", s.texto), el("p", "soft small", "Puedes seguir usando el visor mientras tanto.")); bar.append(btn("Parar", () => run("parar"))); box.append(bar); t = setTimeout(() => fetch(name).then((r) => r.json()).then(paint).catch(() => {}), 800); return; }
      if (!s.listo) { box.append(el("h3", "", words1[0])); if (s.error) box.append(el("p", "warn", s.error)); bar.append(btn(words1[1], () => run("buscar"), "main")); box.append(bar); return; }
      done(s.lista, box, () => run("buscar"));
    }
    fetch(name).then((r) => r.json()).then(paint).catch(() => none(box, "El programa no responde."));
  }

  // ---- árbol de carpetas con lo que ocupa cada una ----
  const openT = new Set(tops); let treeRest = null;
  P.arbol = (m) => {
    m.append(el("p", "lead", "Lo que ocupa cada carpeta con todo lo que tiene dentro, de mayor a menor. Pulsa la flecha para abrir sus subcarpetas. El tanto por ciento es de la carpeta que la contiene."));
    const V = T.map(() => [0, 0]), extra = new Map(); for (let i = 0; i < N; i++) if (!gone.has(i)) { let d = F[i][d_]; while (d >= 0) { V[d][0] += F[i][s_]; V[d][1]++; d = D.padre[d]; } }
    if (treeRest) for (const x of treeRest) { const cut = Math.max(x.ruta.lastIndexOf("\\"), x.ruta.lastIndexOf("/")), up = treeAt.get(x.ruta.slice(0, cut)); if (up == null) continue; if (!extra.has(up)) extra.set(up, []); extra.get(up).push({ name: x.ruta.slice(cut + 1), v: x.bytes, n: x.n }); let d = up; while (d >= 0) { V[d][0] += x.bytes; V[d][1] += x.n; d = D.padre[d]; } }
    if (D.saltadas[0] && !treeRest) { const b = el("section", "card"); m.append(b); job(b, "resto", [`Faltan ${num(D.saltadas[0])} carpetas en las que no se entra (node_modules, .git…)`, "Medirlas y sumarlas al árbol"], (L) => { treeRest = L; draw(true); }); }
    const bar = el("div", "bar"), depth = (n) => { let k = 0; while (D.padre[n] >= 0) { n = D.padre[n]; k++; } return k; }; for (const k of [1, 2, 3]) bar.append(btn(`Abrir ${k} ${k === 1 ? "nivel" : "niveles"}`, () => { openT.clear(); T.forEach((_, n) => { if (depth(n) < k) openT.add(n); }); draw(true); })); bar.append(btn("Cerrar todo", () => { openT.clear(); tops.forEach((n) => openT.add(n)); draw(true); }, "quiet")); m.append(bar);
    const c = el("section", "card tree"); c.setAttribute("role", "tree"); c.setAttribute("aria-label", "Carpetas por tamaño");
    const line = (k, n, v, files, total, name, kids, isOpen) => { const r = el("div", "tl"), bar2 = el("span", "tb"), f = el("i"), a = btn(kids ? (isOpen ? "▾" : "▸") : "", () => { openT.has(n) ? openT.delete(n) : openT.add(n); draw(true); }, "tw"); r.setAttribute("role", "treeitem"); r.setAttribute("aria-level", k + 1); if (kids) { r.setAttribute("aria-expanded", !!isOpen); a.setAttribute("aria-label", (isOpen ? "Cerrar " : "Abrir ") + name); } else a.hidden = true; r.style.paddingLeft = k * 22 + "px"; if (n >= 0) r.dataset.f = n; const p = total ? v * 100 / total : 0; f.style.width = Math.max(p ? 1 : 0, p) + "%"; bar2.append(f); r.append(a, el("span", "tn", name), bar2, el("span", "ts", size(v)), el("span", "tp soft", `${p.toFixed(p < 10 ? 1 : 0).replace(".", ",")} %`), el("span", "tf soft", plural(files, "fichero", "ficheros"))); return r; };
    const more2 = (k, key, left3) => { const b = btn(`Ver ${num(Math.min(PER, left3))} más (quedan ${num(left3)})`, () => { treeMore.set(key, (treeMore.get(key) || PER) + PER); draw(true); }, "quiet"); b.style.marginLeft = k * 22 + 30 + "px"; return b; };
    const walk2 = (n, k, total) => { const isOpen = openT.has(n), ks = T[n].kids.filter((x) => V[x][1]).map((x) => ({ f: x, v: V[x][0] })), ex = (extra.get(n) || []).map((x) => ({ x, v: x.v })), own = T[n].files.filter((i) => !gone.has(i)), L = [...ks, ...ex]; const os = bytes(own); if (own.length && L.length) L.push({ own, v: os }); L.sort((a, b) => b.v - a.v);
      c.append(line(k, n, V[n][0], V[n][1], total, k ? D.carpetas[n].split(sepr).pop() : rel(D.carpetas[n]) === "(la carpeta principal)" ? D.carpetas[n] : rel(D.carpetas[n]), L.length > 0, isOpen)); if (!isOpen) return; const lim = treeMore.get(n) || PER;
      for (const x of L.slice(0, lim)) { if (x.f != null) walk2(x.f, k + 1, V[n][0]); else c.append(line(k + 1, -1, x.v, x.own ? x.own.length : x.x.n, V[n][0], x.own ? "(ficheros sueltos de esta carpeta)" : x.x.name + " (no analizada)", false)); } if (L.length > lim) c.append(more2(k + 1, n, L.length - lim)); };
    [...tops].sort((a, b) => V[b][0] - V[a][0]).forEach((n) => walk2(n, 0, V[n][0])); m.append(c, el("p", "soft small", "Con el botón derecho sobre una carpeta puedes abrirla, ver sus ficheros o comprobar si está en otro sitio."));
    m.append(btn("Guardar el árbol", () => { const out = [], g = (n, k) => { out.push(`${size(V[n][0]).padStart(10)}  ${"   ".repeat(k)}${k ? D.carpetas[n].split(sepr).pop() : D.carpetas[n]}`); if (k < 4) T[n].kids.filter((x) => V[x][1]).sort((a, b) => V[b][0] - V[a][0]).forEach((x) => g(x, k + 1)); }; tops.forEach((n) => g(n, 0)); down("arbol.txt", out.join("\r\n")); }));
  };
  const treeAt = new Map(D.carpetas.map((p, n) => [p, n])), treeMore = new Map();

  // ---- criba rápida: cualquier foto, repetida o no ----
  const SIEVE = { capturas: ["Capturas", (i) => isPic(i) && F[i][fl_] & SHOT], fotos: ["Fotos", (i) => isPic(i) && !(F[i][fl_] & SHOT)], videos: ["Vídeos", (i) => isVid(i)], borrosas: ["Las menos nítidas", (i) => isPic(i) && !(F[i][fl_] & SHOT) && F[i][w_] >= 600 && F[i][sh_] < 6], whatsapp: ["WhatsApp", (i) => (isPic(i) || isVid(i)) && (/whatsapp|telegram/i.test(D.carpetas[F[i][d_]]) || /[-_]WA\d{4}/i.test(F[i][n_]))] }, SHEET = 60;
  let sv = Object.keys(SIEVE).find((k) => F.some((_, i) => SIEVE[k][1](i))) || "capturas", svMode = "hojas", svPick = new Set(), svPast = [], svNow = null, svLast = null, svSafe = false;
  const sieveList = () => { const ok = passer(); return F.map((_, i) => i).filter((i) => SIEVE[sv][1](i) && ok(i) && (!svSafe || safety(i) === 2)).sort((a, b) => when(a) - when(b)); };
  function sieve(L, out) { const done = []; out.forEach((i) => { if (!guarded(i) && !isM(i)) { M.add(path(i)); done.push(i); } }); L.forEach((i) => DONE.add(path(i))); svPast.push({ L, done }); svPick = new Set(); svLast = null; WF = null; store(); draw(true); }
  function unsieve() { const x = svPast.pop(); if (!x) return; x.L.forEach((i) => DONE.delete(path(i))); x.done.forEach((i) => M.delete(path(i))); WF = null; store(); draw(true); }
  P.criba = (m) => {
    m.append(el("p", "lead", "Para pasar muchas fotos deprisa, estén repetidas o no. Solo las marca: se borran después, si quieres, en «Borrar lo marcado». Recuerda por dónde ibas."));
    const bar = el("div", "bar"), b2 = el("div", "bar"); for (const [k, [n]] of Object.entries(SIEVE)) { const b = btn(n, () => { sv = k; svPast = []; svPick = new Set(); draw(true); }); b.setAttribute("aria-pressed", sv === k); bar.append(b); } if (D.discos.length) { const b = btn("Solo las que están a salvo en otro disco", () => { svSafe = !svSafe; svPick = new Set(); draw(true); }); b.setAttribute("aria-pressed", svSafe); b2.append(b); } for (const [k, n] of [["hojas", "Por hojas de 60"], ["una", "Una a una"]]) { const b = btn(n, () => { svMode = k; svPick = new Set(); draw(true); }); b.setAttribute("aria-pressed", svMode === k); b2.append(b); } m.append(bar, b2);
    const all = sieveList(), L = all.filter((i) => !DONE.has(path(i)) && !isM(i)), got = svPast.flatMap((x) => x.done), me = el("div", "meter"), f = el("i"); f.style.width = (all.length ? (all.length - L.length) * 100 / all.length : 100) + "%"; me.append(f);
    m.append(me, el("p", "soft small", `${num(all.length - L.length)} de ${num(all.length)} vistas · quedan ${size(bytes(L))}${got.length ? ` · en este rato has marcado ${num(got.length)}, ${size(bytes(got))}` : ""}`)); svNow = null;
    if (!L.length) { const b = el("div", "bar"); b.append(el("b", "", all.length ? "Ya las has visto todas." : "No hay ninguna de este tipo con estos filtros.")); if (svPast.length) b.append(btn("Deshacer la última", unsieve)); if (all.length) b.append(btn("Empezar de nuevo", () => { if (confirm("¿Volver a verlas desde el principio? Las marcas no se quitan.")) { all.forEach((i) => DONE.delete(path(i))); svPast = []; store(); draw(); } }, "quiet")); if (M.size) b.append(btn("Abrir para borrar", () => go("marcadas"), "main")); return m.append(b); }
    const keys = el("div", "bar keys"), name = (i) => new Date(when(i) * 1000).toLocaleDateString("es-ES", { month: "long", year: "numeric" }).replace(/^./, (x) => x.toUpperCase());
    if (svMode === "hojas") {
      const mo = month(L[0]), S2 = []; for (const i of L) { if (month(i) !== mo || S2.length >= SHEET) break; S2.push(i); } const inMonth = L.filter((i) => month(i) === mo).length, n = svPick.size, g = el("div", "gal sheet"), label = () => { const k = svPick.size; one.textContent = k ? `Sobran todas menos ${k === 1 ? "la elegida" : `las ${num(k)} elegidas`}` : "Sobran todas"; two.textContent = k ? (k === 1 ? "Sobra solo la elegida" : `Sobran solo las ${num(k)} elegidas`) : "Se quedan todas"; };
      const one = btn("", () => sieve(S2, S2.filter((i) => !svPick.has(i)))), two = btn("", () => sieve(S2, S2.filter((i) => svPick.has(i))), "main"), un = btn("Deshacer la última", unsieve); un.disabled = !svPast.length; label(); keys.append(two, one, un); svNow = { mode: "hojas" };
      m.append(el("h3", "", `${name(L[0])} · ${num(S2.length)}${inMonth > S2.length ? ` de las ${num(inMonth)} que quedan de ese mes` : ""} · ${size(bytes(S2))}`), el("p", "soft small", "Pulsa las que quieras elegir (con Mayúsculas, todas las de en medio) y después di si sobran esas o sobra el resto. «A salvo» es que está también en otro disco; «hay otra», en este mismo."), keys);
      S2.forEach((i, p) => { const b = thumb(i, svPick.has(i) ? "picked" : ""); b.setAttribute("aria-pressed", svPick.has(i)); b.setAttribute("aria-label", "Elegir " + F[i][n_]); { const z = safety(i); if (z) b.append(el("span", "badge safe" + z, z === 2 ? "a salvo" : "hay otra")); } b.onclick = (e) => { const on = !svPick.has(i), from = e.shiftKey && svLast !== null ? svLast : p; for (let q = Math.min(from, p); q <= Math.max(from, p); q++) on ? svPick.add(S2[q]) : svPick.delete(S2[q]); svLast = p; g.childNodes.forEach((x, q) => { x.className = svPick.has(S2[q]) ? "picked" : ""; x.setAttribute("aria-pressed", svPick.has(S2[q])); }); label(); }; g.append(b); }); m.append(g);
    } else {
      const i = L[0], box = el("div", "onebig"); svNow = { mode: "una", i }; const un = btn("Deshacer  (↑)", unsieve); un.disabled = !svPast.length; keys.append(btn("← Sobra", () => sieve([i], [i])), btn("Se queda →", () => sieve([i], []), "main"), un, btn("Ver en grande", () => look([i], 0), "quiet")); if (guarded(i)) keys.append(el("span", "warn small", "Protegida: no se marcará")); box.dataset.i = i; if (isPic(i)) { const im = el("img"); im.alt = F[i][n_]; im.src = "medio/" + i; box.append(im); } else { const v = player(i, { muted: true, loop: true, autoplay: true, controls: true, poster: "mini/" + i }); box.append(v); }
      m.append(keys, box, el("p", "small", `${F[i][n_]} · ${facts(i)} · ${fname(F[i][d_])}`), el("p", "small safe" + safety(i), safeText(i))); for (const j of L.slice(1, 5)) if (isPic(j)) new Image().src = "medio/" + j;
    }
  };
  addEventListener("keydown", (e) => { if (view !== "criba" || svNow?.mode !== "una" || !$("big").hidden || !menu.hidden || e.ctrlKey || e.altKey || e.metaKey || e.repeat || /^(INPUT|SELECT|TEXTAREA|VIDEO)$/.test(e.target.tagName)) return; const i = svNow.i; if (e.key === "ArrowLeft") { e.preventDefault(); sieve([i], [i]); } else if (e.key === "ArrowRight") { e.preventDefault(); sieve([i], []); } else if (e.key === "ArrowUp") { e.preventDefault(); unsieve(); } });

  // ---- series: el mismo nombre con otra fecha o número ----
  const DATA = new Set("json jsonl csv tsv sql xml txt log xls xlsx doc docx pdf zip rar 7z gz tar bak dump db sqlite parquet html md ndjson ifc".split(" ")); let serKeep = 2;
  function series() {
    const ok = passer(true), by = new Map(); F.forEach((f, i) => { if (!f[s_] || !DATA.has(ext(i)) || !ok(i) || !/\d/.test(f[n_])) return; const k = f[d_] + "|" + f[n_].toLowerCase().replace(/\d+(?:[-_.:T ]\d+)*/g, "#"); const v = by.get(k); v ? v.push(i) : by.set(k, [i]); });
    const key = (i) => (F[i][n_].match(/\d+/g) || []).map(Number), dated = (i) => { const x = F[i][n_].match(/(20[0-3]\d)[-_.]?([01]\d)[-_.]?([0-3]\d)/); return x ? +(x[1] + x[2] + x[3]) : 0; };
    return [...by.values()].filter((l) => l.length >= 3 && bytes(l) >= 1048576).map((l) => ({ l: l.sort((a, b) => dated(b) - dated(a) || (dated(a) ? F[b][m_] - F[a][m_] : (() => { const x = key(a), y = key(b); for (let q = 0; q < Math.max(x.length, y.length); q++) if ((x[q] ?? -1) !== (y[q] ?? -1)) return (y[q] ?? -1) - (x[q] ?? -1); return F[b][m_] - F[a][m_]; })())), b: bytes(l) })).sort((a, b) => b.b - a.b);
  }
  P.series = (m) => {
    m.append(el("p", "lead", "Ficheros de datos y documentos de una misma carpeta que solo se diferencian en la fecha o el número, como «productos_1, productos_2…» o un volcado por día. No son copias: cada uno puede tener datos distintos. Si solo te sirven los últimos, aquí ves cuánto ocupan los demás."));
    const L = series(), bar = el("div", "bar"), old2 = L.reduce((s, x) => s + bytes(x.l.slice(serKeep)), 0); bar.append("Contando con quedarme:"); for (const k of [1, 2, 3, 5]) { const b = btn(k === 1 ? "el último" : `los ${k} últimos`, () => { serKeep = k; draw(true); }); b.setAttribute("aria-pressed", serKeep === k); bar.append(b); } bar.append(el("span", "soft", L.length ? `${plural(L.length, "serie", "series")} · los demás ocupan ${size(old2)}` : "")); m.append(bar); if (!L.length) return none(m, "No hay ninguna serie con estos filtros.");
    for (const x of L.slice(0, shown * PER)) { const c = el("section", "card"), rest = x.l.slice(serKeep), d = F[x.l[0]][d_]; c.dataset.f = d; c.append(el("h3", "", `${F[x.l[0]][n_].replace(/\d+(?:[-_.:T ]\d+)*/g, "…")} · ${num(x.l.length)} ficheros · ${size(x.b)}`), el("p", "path", fname(d)), el("p", "", rest.length ? `Sin los ${serKeep === 1 ? "" : serKeep + " "}últimos quedan ${num(rest.length)}, que ocupan ${size(bytes(rest))}.` : "")); pager(c, x.l, (Q2) => table(Q2, false, new Map(x.l.slice(0, serKeep).map((i, n) => [i, n ? "De los últimos" : "El último"]))));
      const b = el("div", "bar more"); if (rest.length) b.append(btn(`Marcar los ${num(rest.length)} anteriores`, () => { const done = []; rest.forEach((i) => { if (!guarded(i) && !isM(i)) { M.add(path(i)); done.push(i); } }); last = { ids: done, kept: rest.length - done.length }; WF = null; store(); draw(true); })); c.append(b); m.append(c); }
    if (last) { const b = el("div"); lastBar(b); m.insertBefore(b, m.children[2]); } more(m, L.length);
  };

  // ---- copias de un mismo proyecto ----
  let TW = null;
  function twins2() {
    if (TW) return TW; const isR = new Uint8Array(T.length); D.arranques.forEach((n) => { isR[n] = 1; }); const ups = T.map((_, n) => { const u = []; let d = n; while (d >= 0) { if (isR[d]) u.push(d); d = D.padre[d]; } return u; }), K = kin(), tot = new Map(), pair = new Map(), seenG = new Map();
    for (let i = 0; i < N; i++) { if (gone.has(i) || !F[i][s_]) continue; const g = K.cls(i), u = ups[F[i][d_]]; if (!u.length) continue; if (g < 0) { for (const r of u) { const t = tot.get(r) || [0, 0]; t[0]++; t[1] += F[i][s_]; tot.set(r, t); } } else { let s = seenG.get(g); if (!s) seenG.set(g, (s = { b: F[i][s_], r: new Set() })); u.forEach((r) => s.r.add(r)); } }
    for (const { b, r } of seenG.values()) { const l = [...r]; for (const x of l) { const t = tot.get(x) || [0, 0]; t[0]++; t[1] += b; tot.set(x, t); } if (l.length < 2 || l.length > 24) continue; l.sort((a, q) => a - q); for (let a = 0; a < l.length; a++) for (let q = a + 1; q < l.length; q++) { const k = l[a] * 1e6 + l[q], p = pair.get(k); p ? (p[0]++, (p[1] += b)) : pair.set(k, [1, b]); } }
    let P2 = [...pair].map(([k, [n, b]]) => ({ a: Math.floor(k / 1e6), b: k % 1e6, n, s: b })).filter((x) => x.n >= 5 && !inside(x.a, x.b) && !inside(x.b, x.a)).map((x) => ({ ...x, p: x.n / Math.min(tot.get(x.a)[0], tot.get(x.b)[0]) })).filter((x) => x.p >= .5); const has2 = new Set(P2.map((x) => x.a * 1e6 + x.b)), key = (a, b) => (a < b ? a * 1e6 + b : b * 1e6 + a);
    P2 = P2.filter((x) => { const ua = ups[x.a], ub = ups[x.b]; return !ua.some((a) => ub.some((b) => (a !== x.a || b !== x.b) && a !== b && has2.has(key(a, b)))); });      // si ya sale la carpeta de fuera, la de dentro sobra
    const up = new Map(), top = (n) => { while (up.has(n) && up.get(n) !== n) n = up.get(n); return n; }; P2.forEach((x) => { const a = top(x.a), b = top(x.b); up.set(a, a); up.set(b, a); up.has(x.a) || up.set(x.a, a); up.has(x.b) || up.set(x.b, a); }); const G = new Map(); [...up.keys()].forEach((n) => { const t = top(n); if (!G.has(t)) G.set(t, []); G.get(t).push(n); });
    return (TW = [...G.values()].filter((l) => l.length > 1).map((l) => { const sets = l.map((n) => filesIn(n).filter((i) => F[i][s_])), inWhich = new Map(); sets.forEach((fs, k) => fs.forEach((i) => { const g = K.cls(i), c = g < 0 ? "u" + i : g; if (!inWhich.has(c)) inWhich.set(c, new Set()); inWhich.get(c).add(k); })); const rows2 = l.map((n, k) => ({ n, fs: sets[k], b: bytes(sets[k]), last: sets[k].reduce((a, i) => Math.max(a, F[i][m_]), 0), only: sets[k].filter((i) => { const g = K.cls(i); return inWhich.get(g < 0 ? "u" + i : g).size === 1; }) })).sort((a, b) => b.last - a.last); return { rows: rows2, b: rows2.reduce((s, r) => s + r.b, 0) - Math.max(...rows2.map((r) => r.b)) }; }).sort((a, b) => b.b - a.b));
  }
  let twOpen = null;
  P.gemelos = (m) => {
    m.append(el("p", "lead", "Carpetas de código que son casi la misma: comparten al menos la mitad de sus ficheros, idénticos. Antes de quitar una, mira qué tiene que no esté en las otras. No cuenta node_modules ni .git: los cambios sin subir se ven en «Repositorios»."));
    const L = twins2(), w = words(), V = L.filter((g) => !w.length || g.rows.some((r) => w.every((q) => D.carpetas[r.n].toLowerCase().includes(q)))); m.append(el("p", "soft", V.length ? `${plural(V.length, "proyecto repetido", "proyectos repetidos")} · las copias ocupan ${size(V.reduce((s, g) => s + g.b, 0))}` : "")); if (!V.length) return none(m, "No hay proyectos que compartan la mitad de sus ficheros.");
    for (const g of V.slice(0, shown * PER)) { const c = el("section", "card"), head = g.rows[0]; c.append(el("h3", "", `${D.carpetas[head.n].split(sepr).pop()} · ${num(g.rows.length)} copias · ${size(g.b)} de más`)); pager(c, g.rows, (Q2) => { const b2 = el("div"); for (const r of Q2) { const x = el("div", "todo"), d = el("div"); x.dataset.f = r.n; d.append(el("b", "", fname(r.n)), el("div", "soft small", `${r === head ? "La que se tocó más tarde · " : ""}último cambio el ${day(r.last)} · ${num(r.fs.length)} ficheros · ${size(r.b)}`), el("div", "small" + (r.only.length ? " warn" : ""), r.only.length ? `${plural(r.only.length, "fichero que no está", "ficheros que no están")} en las otras (${size(bytes(r.only))})` : "Todo lo que tiene está en las otras")); x.append(d); if (r.only.length) x.append(btn(twOpen === r.n ? "Ocultar" : "Ver qué tiene de más", () => { twOpen = twOpen === r.n ? null : r.n; draw(true); })); if (r !== head) x.append(btn("Comparar con la más nueva", () => { pa = String(r.n); pb = String(head.n); pShow = "a"; go("paralelo"); })); x.append(openFolder(r.n)); b2.append(x); if (twOpen === r.n) { const y = el("div"); pager(y, [...r.only].sort((a, q) => F[q][s_] - F[a][s_]), (Q3) => table(Q3)); b2.append(y); } } return b2; }); m.append(c); } more(m, V.length);
  };

  // ---- repositorios ----
  const RP = { solo: ["Solo está aquí", "No tiene dirección en Internet: si lo quitas, se pierde su historia."], pendiente: ["Tiene cosas sin subir", ""], nose: ["No se ha podido comprobar", "Git no lo lee: míralo a mano."], subido: ["Todo subido", "No queda nada pendiente, según la última vez que hablaste con el servidor."] }; let rpOnly = "";
  P.repos = (m) => {
    m.append(el("p", "lead", "Todos los repositorios de Git: cuáles están repetidos y si alguno tiene trabajo que no esté en ningún otro sitio. Solo se consultan, sin Internet y sin cambiar nada en ellos. Los ficheros que Git ignora, como «.env» o datos grandes, no se suben nunca: compruébalos aparte.")); const box = el("section", "card"), out = el("div"); m.append(box, out);
    job(box, "repos", ["Todavía no se han mirado", "Mirar los repositorios"], (R, b1, again) => {
      const all = R.map((x, k) => ({ ...x, k })), same = new Map(); all.forEach((x) => { const k = x.remoto || (x.raiz && "r" + x.raiz); if (k) { if (!same.has(k)) same.set(k, []); same.get(k).push(x); } }); const multi = [...same.values()].filter((l) => l.length > 1), now = all.filter((x) => x.esta), w = words();
      b1.append(el("h3", "", now.length ? `${plural(now.length, "repositorio", "repositorios")}${multi.length ? ` · ${plural(multi.length, "está", "están")} más de una vez` : ""}` : "No hay ninguno.")); const bar = el("div", "bar"); bar.style.margin = "12px 0 0"; const kinds = [["", "Todos", now.length], ["rep", "Repetidos", multi.flat().filter((x) => x.esta).length], ...Object.entries(RP).map(([k, [n]]) => [k, n, now.filter((x) => x.estado === k).length])]; for (const [k, n, c] of kinds) { if (!c && k) continue; const b = btn(`${n} (${num(c)})`, () => { rpOnly = k; draw(true); }); b.setAttribute("aria-pressed", rpOnly === k); bar.append(b); } bar.append(btn("Mirar otra vez", again, "quiet")); b1.append(bar); if (!now.length) return;
      const rank = new Map(); multi.forEach((l, n) => l.forEach((x) => rank.set(x.k, n))); const L = now.filter((x) => (!rpOnly || (rpOnly === "rep" ? rank.has(x.k) : x.estado === rpOnly)) && w.every((q) => (x.ruta + " " + x.remoto).toLowerCase().includes(q))).sort((a, b) => (rank.get(a.k) ?? 1e9) - (rank.get(b.k) ?? 1e9) || b.fecha - a.fecha), zip = /^(.+?)-(?:main|master|develop)(?: ?\(\d+\))?(?:\.zip)?$/i, short = new Map(); all.forEach((x) => { const n = (x.remoto.split("/").pop() || x.ruta.split(sepr).pop()).toLowerCase(); if (!short.has(n)) short.set(n, x); });
      const c = el("section", "card"); if (!L.length) none(c, "Ninguno con estos filtros."); else pager(c, L, (Q2) => { const g = el("div"); for (const x of Q2) { const r = el("div", "todo"), d = el("div"), why = [x.cambios ? plural(x.cambios, "fichero cambiado sin guardar", "ficheros cambiados sin guardar") : "", x.sinSubir && x.remoto ? plural(x.sinSubir, "cambio guardado sin subir", "cambios guardados sin subir") : "", x.guardados ? "cambios apartados (stash)" : ""].filter(Boolean).join(" · "), n = treeAt.get(x.ruta); if (n != null) r.dataset.f = n;
        d.append(el("b", "", rel(x.ruta)), el("div", "soft small", [x.remoto || "sin dirección", x.rama && "rama " + x.rama, x.fecha && "último cambio guardado el " + day(x.fecha), `su historia ocupa ${size(x.bytes)}`].filter(Boolean).join(" · ")), el("div", "small" + (x.estado === "subido" ? "" : " warn"), `${RP[x.estado][0]}. ${x.estado === "pendiente" ? why[0].toUpperCase() + why.slice(1) + "." : RP[x.estado][1]}${x.estado !== "pendiente" && why ? ` ${why}.` : ""}${x.env ? " Ojo: tiene un .env, que no se sube." : ""}`)); if (rank.has(x.k)) d.append(el("div", "small", `Repetido: hay ${num(multi[rank.get(x.k)].filter((y) => y.esta).length)} de este mismo repositorio.`)); r.append(d, btn("Abrir la ubicación", () => post("repo", x.k))); g.append(r); } return g; }); out.replaceChildren(c);
      const loose = []; D.carpetas.forEach((p, n) => { const b = p.split(sepr).pop(), z = b.match(zip); if (z && !all.some((x) => x.ruta === p)) loose.push([short.get(z[1].toLowerCase()), n, null]); }); F.forEach((f, i) => { const z = /\.zip$/i.test(f[n_]) && !gone.has(i) && f[n_].match(zip); if (z) loose.push([short.get(z[1].toLowerCase()), null, i]); }); const hit = loose.filter((x) => x[0]); if (hit.length && !rpOnly) { const z = el("section", "card"); z.append(el("h3", "", "Bajados también en ZIP"), el("p", "soft", "Se llaman como uno de tus repositorios. Compáralos antes: podrían ser de otra versión.")); pager(z, hit, (Q2) => { const g = el("div"); for (const [x, n, i] of Q2) { const r = el("div", "todo"), d = el("div"); if (n !== null) r.dataset.f = n; else r.dataset.i = i; d.append(el("b", "", n !== null ? fname(n) : path(i).slice(join(D.raices[0], "").length)), el("div", "soft small", `${n !== null ? "Carpeta, " + size(T[n].sum) : size(F[i][s_])} · repositorio: ${rel(x.ruta)}`)); r.append(d, n !== null ? openFolder(n) : where(i)); g.append(r); } return g; }); out.append(z); }
    });
  };

  // ---- instaladores y descargas ----
  P.instaladores = (m) => {
    m.append(el("p", "lead", "Programas de instalar, imágenes de disco y aplicaciones de móvil, juntos por programa. Casi siempre se pueden volver a bajar, pero guarda los que ya no estén en Internet o lleven licencia. La versión se saca del nombre."));
    const ok = passer(), INST = new Set("exe msi msix msixbundle appx iso img dmg pkg deb rpm appimage apk xapk aab".split(" ")), by = new Map(); F.forEach((f, i) => { const e = ext(i); if (!INST.has(e) || !ok(i) || !f[s_]) return; if (e === "exe" && f[s_] < 5242880 && !/setup|install/i.test(f[n_])) return; const n = f[n_].slice(0, -e.length - 1).replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().replace(/\(\d+\)| - copia/g, " ").replace(/\b(?:x64|x86|x32|amd64|arm64|arm|win(?:dows)?(?:32|64)?|64-?bit|32-?bit|setup|installer|install|portable|latest|release|user|system|stable|full|es|en)\b|_/g, " ").replace(/\b(?:x64|x86|win\d*|setup|installer|user|amd64)\b/g, " ").replace(/v?\d+(?:[._-]\d+)*[a-z]?\b/g, " ").replace(/[^a-záéíóúñ+#]+/g, " ").trim() || f[n_].toLowerCase(); const v = by.get(n); v ? v.push(i) : by.set(n, [i]); });
    const ver = (i) => (F[i][n_].replace(/x64|x86|win32|win64|arm64|amd64|64-?bit|32-?bit|\(\d+\)/gi, "").match(/\d+(?:[._]\d+)*/)?.[0] || "").split(/[._]/).filter(Boolean).map(Number), cmp = (a, b) => { const x = ver(a), y = ver(b); for (let q = 0; q < Math.max(x.length, y.length); q++) if ((x[q] ?? 0) !== (y[q] ?? 0)) return (y[q] ?? 0) - (x[q] ?? 0); return /\(\d+\)|copia/i.test(F[a][n_]) - /\(\d+\)|copia/i.test(F[b][n_]) || F[b][m_] - F[a][m_]; }, L = [...by].map(([n, l]) => ({ n, l: l.sort(cmp), b: bytes(l) })).sort((a, b) => b.b - a.b), old3 = L.reduce((s, x) => s + bytes(x.l.slice(1)), 0);
    m.append(el("p", "soft", L.length ? `${plural(L.length, "programa", "programas")} · ${size(L.reduce((s, x) => s + x.b, 0))}${old3 ? ` · las versiones anteriores y copias ocupan ${size(old3)}` : ""}` : "")); if (!L.length) return none(m, "No hay ninguno con estos filtros.");
    for (const x of L.slice(0, shown * PER)) { const c = el("section", "card"); c.append(el("h3", "", `${x.n[0].toUpperCase() + x.n.slice(1)} · ${size(x.b)}`)); pager(c, x.l, (Q2) => table(Q2, true, x.l.length > 1 ? new Map(x.l.map((i, n) => [i, n ? (String(ver(i)) === String(ver(x.l[0])) ? "Misma versión que la primera" : "Hay una más nueva") : "La más nueva"])) : null)); m.append(c); } more(m, L.length);
  };

  // ---- objetivo: la lista más corta para liberar lo que quieres ----
  let goal = S.objetivo || 20;
  P.objetivo = (m) => {
    m.append(el("p", "lead", "Dime cuánto quieres liberar y te digo por dónde, con las menos decisiones posibles. Primero, solo lo seguro: copias idénticas y cosas que ya están en otro sitio."));
    const bar = el("div", "bar"), inp = el("input"), l = el("label", "many", "Quiero liberar"); inp.type = "number"; inp.min = 1; inp.max = 2000; inp.value = goal; inp.onchange = () => { goal = Math.min(2000, Math.max(1, Math.round(+inp.value) || 1)); keep({ objetivo: goal }); draw(true); }; l.append(inp, "GB"); bar.append(l); for (const g of [5, 10, 20, 50]) { const b = btn(`${g} GB`, () => { goal = g; keep({ objetivo: goal }); draw(true); }); b.setAttribute("aria-pressed", goal === g); bar.append(b); } if (D.libre[1]) bar.append(el("span", "soft", `Al analizar quedaban ${size(D.libre[0])} libres de ${size(D.libre[1])}`)); m.append(bar);
    const ok = passer(), want = goal * 2 ** 30, A = []; for (const c of clusters()) A.push({ b: c.b, t: c.ds.length === 1 ? `Copias dentro de ${fname(c.ds[0])}` : `Las mismas ${num(c.gs.length)} cosas en ${fname(c.ds[0])}${c.ds.length > 2 ? ` y ${c.ds.length - 1} carpetas más` : ` y ${fname(c.ds[1])}`}`, w: "Idénticas byte a byte: se queda una.", go: "decidir" }); for (const z of D.zips) if (z.fuera === z.n && ok(z.i) && !isM(z.i) && kin().cls(z.i) < 0) A.push({ b: F[z.i][s_], t: `ZIP ${F[z.i][n_]}`, w: "Todo su contenido ya está fuera.", go: "zips" });
    const tmp = D.temporales.filter((i) => ok(i) && !isM(i) && kin().cls(i) < 0); if (tmp.length) A.push({ b: bytes(tmp), t: plural(tmp.length, "temporal", "temporales"), w: "Restos de descargas y copias automáticas.", go: "revisar" }); A.sort((a, b) => b.b - a.b); let sum = 0; const take = []; for (const x of A) { if (sum >= want) break; take.push(x); sum += x.b; }
    const all = A.reduce((s, x) => s + x.b, 0), c = el("section", "card"), me = el("div", "meter"), f = el("i"); f.style.width = Math.min(100, sum * 100 / want) + "%"; me.append(f); c.append(el("h3", "", !A.length ? "Ya no queda nada seguro por quitar con estos filtros." : sum >= want ? `Con ${plural(take.length, "decisión", "decisiones")} liberas ${size(sum)}` : `Con todo lo seguro llegas a ${size(all)}: faltan ${size(want - all)}`), me); if (take.length) { const x = el("div"); x.style.marginTop = "12px"; c.append(x); let acc = 0; const rows3 = take.map((y) => ({ ...y, acc: (acc += y.b) })); pager(x, rows3, (Q2) => { const g = el("div"); Q2.forEach((y) => { const r = el("div", "todo"), d = el("div"); d.append(el("b", "", `${size(y.b)} · ${y.t}`), el("div", "soft small", `${y.w} Acumulado: ${size(y.acc)}.`)); r.append(d, btn("Ir", () => go(y.go))); g.append(r); }); return g; }); } m.append(c);
    const s2 = series(), sb = s2.reduce((s, x) => s + bytes(x.l.slice(serKeep)), 0), shots = F.map((_, i) => i).filter((i) => isPic(i) && F[i][fl_] & SHOT && ok(i) && !isM(i)), tw = twins2(), d = el("section", "card"); d.append(el("h3", "", sum >= want ? "Si quieres más, esto lo tienes que mirar tú" : "Para lo que falta, tienes que mirar tú")); const row = (b, t, w, v) => { if (b < 1048576) return; const r = el("div", "todo"), x = el("div"); x.append(el("b", "", `Hasta ${size(b)} · ${t}`), el("div", "soft small", w)); r.append(x, btn("Ir", () => go(v))); d.append(r); };
    for (const [b, t, w, v] of [[bytes(shots), `${num(shots.length)} capturas`, "Con la criba rápida, por hojas de 60.", "criba"], [sb, "Series de datos antiguas", `Todos menos los ${serKeep} últimos de cada una.`, "series"], [tw.reduce((s, g) => s + g.b, 0), "Copias de un mismo proyecto", "Parte ya puede estar contada arriba, en las copias idénticas.", "gemelos"]].sort((a, b) => b[0] - a[0])) row(b, t, w, v); const r = el("div", "todo"), x = el("div"); x.append(el("b", "", "Carpetas node_modules"), el("div", "soft small", "No entran en estas cuentas. Se pueden volver a instalar.")); r.append(x, btn("Ir", () => go("modulos"))); d.append(r); m.append(d);
  };

  // ==== dónde hay otra copia de cada cosa, capturas caducadas, diario y Papelera ====
  const inDisk = new Map(); D.discos.forEach((d) => d.hay.forEach(([i, how]) => { if (!inDisk.has(i)) inDisk.set(i, []); inDisk.get(i).push([d.nombre, how]); }));
  const driveOf = (i) => path(i).slice(0, 2).toLowerCase();
  // 2: en un disco recordado o en otra unidad · 1: otra copia en este mismo disco · 0: no consta ninguna más
  const safety = (i) => { const ms = kin().mates(i).filter((j) => !isM(j)); return inDisk.has(i) || ms.some((j) => driveOf(j) !== driveOf(i)) ? 2 : ms.length ? 1 : 0; };
  const safeText = (i) => { const d = inDisk.get(i), ms = kin().mates(i).filter((j) => !isM(j)), o = ms.find((j) => driveOf(j) !== driveOf(i)); return d ? `A salvo en «${d.map((x) => x[0]).join("», «")}»${d.every((x) => x[1]) ? " (la misma foto, con otro tamaño)" : ""}` : o != null ? `También en otra unidad: ${fname(F[o][d_])}` : ms.length ? `Hay otra en este disco: ${fname(F[ms[0]][d_])}` : "No consta ninguna otra copia"; };

  // ---- Papelera: solo lo que ocupa ----
  async function trashBox(m) { const b = el("div"); m.append(b); try { const [v, n] = await (await fetch("papelera")).json(); if (!b.isConnected || !n) return; const c = el("section", "card todo"), x = el("div"); x.append(el("b", "", `La Papelera ocupa ${size(v)}`), el("div", "soft small", `${plural(n, "elemento", "elementos")} de este disco. Ese espacio no se libera hasta que la vacíes. Antes, comprueba que no echas nada en falta.`)); c.append(x, btn("Abrir la Papelera", () => post("abrir-papelera", 0))); b.append(c); } catch { /* sin Papelera */ } }

  // ---- diario de lo quitado ----
  let diQ = "", diOnly = "";
  P.diario = (m) => {
    m.append(el("p", "lead", "Lo que ya no está donde estaba, desde cuándo, y dónde queda una igual. Se apunta al volver al visor y en cada análisis, también si lo moviste o lo renombraste. No guarda los ficheros: si no queda otra copia, mira en la Papelera. Los de menos de 10 KB no se apuntan.")); const box = el("div"); m.append(box); trashBox(m);
    fetch("diario").then((r) => r.json()).then((R) => {
      if (!box.isConnected) return; if (!R.length) return none(box, "Todavía no hay nada apuntado."); R.forEach((x, n) => { x.n = n; });
      const f = el("form", "bar"), q = el("input"), out = el("div"); q.type = "search"; q.placeholder = "Buscar por nombre o carpeta"; q.setAttribute("aria-label", q.placeholder); q.value = diQ; q.style.flex = "1 1 260px"; f.append(q); f.onsubmit = (e) => e.preventDefault(); let t; q.oninput = () => { clearTimeout(t); t = setTimeout(() => { diQ = q.value; paint(); }, 250); };
      for (const [k, n] of [["", "Todo"], ["con", "Queda otra"], ["sin", "Sin otra copia"]]) { const b = btn(n, () => { diOnly = k; paint(); }); b.dataset.k = k; f.append(b); } box.append(f, out);
      const paint = () => { f.querySelectorAll("[data-k]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.k === diOnly)); const w = diQ.toLowerCase().split(/\s+/).filter(Boolean), L = R.filter((x) => !x.v && (!diOnly || (diOnly === "con") === !!(x.c || x.u)) && w.every((y) => x.r.toLowerCase().includes(y))); out.replaceChildren(); const c = el("section", "card"); c.append(el("h3", "", L.length ? `${plural(L.length, "fichero", "ficheros")} · ${size(L.reduce((s, x) => s + x.b, 0))}` : "Nada con estos filtros.")); out.append(c);
        pager(c, L, (Q2) => { const g = el("div"), rows2 = []; for (const x of Q2) { const r = el("div", "todo"), d = el("div"), cut = Math.max(x.r.lastIndexOf("\\"), x.r.lastIndexOf("/")), usb = x.u?.length ? `Está además en «${x.u.join("», «")}», según la última vez que se miró.` : "", note = el("div", "small" + (x.c || usb ? "" : " warn"), [x.c ? `${x.i ? "Queda una igual" : "Queda la misma con otra calidad"} en ${rel(x.c)}.` : "", usb].filter(Boolean).join(" ") || "No consta otra copia."); d.append(el("b", "", x.r.slice(cut + 1)), el("div", "path", "Estaba en " + rel(x.r.slice(0, cut))), el("div", "soft small", `${size(x.b)} · desde el ${day(new Date(x.d.replace(" ", "T")).getTime() / 1000)}`), note); r.append(d); if (x.c) r.append(btn("Abrir la que queda", () => post("diario", x.n))); g.append(r); rows2.push([x, note, r]); }
          ask("existen", { n: rows2.map((y) => y[0].n) }).then((E) => E.forEach(([here, there], k) => { const [x, note, r] = rows2[k]; if (here) { note.className = "small"; note.textContent = "Vuelve a estar en su sitio."; } else if (x.c && !there) { note.className = "small warn"; note.textContent = "La que quedaba tampoco está ya: " + rel(x.c) + (x.u ? `. Está además en «${x.u.join("», «")}».` : ""); r.querySelector("button")?.remove(); } })).catch(() => {}); return g; });
        if (L.length) { const b = el("div", "bar more"); b.append(btn("Guardar el diario", () => down("diario.txt", L.map((x) => `${x.d}\t${size(x.b)}\t${x.r}\t${x.c ? "queda: " + x.c : "sin otra copia"}`).join("\r\n")))); c.append(b); } }; paint();
    }).catch(() => none(box, "El programa no responde."));
  };

  // ---- capturas caducadas ----
  const OLD = { codigos: ["Códigos", "Códigos de verificación y claves de un solo uso: dejan de valer a los pocos minutos."], envios: ["Pedidos y envíos", "Seguimientos y avisos de entrega."], entradas: ["Entradas y billetes", "Entradas, reservas y tarjetas de embarque. Mira la fecha: puede haber alguna futura."], citas: ["Citas", "Citas y recordatorios. Mira la fecha antes."] }; let oq = "codigos", om = 3, oRes = {};
  P.caducas = (m) => {
    m.append(el("p", "lead", "Capturas que seguramente ya no sirven, por lo que pone en ellas. Es una orientación: mira antes de marcar.")); const box = el("div"); m.append(box);
    fetch("textos").then((r) => r.json()).then(async (st) => {
      if (!box.isConnected) return; if (!st.leidas) { const c = el("section", "card"); c.append(el("h3", "", "Primero hay que leer las capturas"), el("p", "", "Lo hace el propio Windows, sin Internet, y solo si tú lo pides: el texto puede incluir conversaciones o datos del banco y se guarda en la carpeta del programa."), btn("Ir a leerlas", () => go("textos"), "main")); return box.append(c); }
      for (const k in OLD) if (!oRes[k] || oRes[k].n !== st.leidas) oRes[k] = { n: st.leidas, res: (await ask("buscar", { q: "", tipo: k })).res }; if (!box.isConnected) return;
      const ok = passer(), b1 = el("div", "bar"), b2 = el("div", "bar"), lim = Date.now() / 1000 - om * 2629800, of = (k) => oRes[k].res.filter((x) => F[x.i][fl_] & SHOT && ok(x.i) && !isM(x.i) && when(x.i) < lim); for (const k in OLD) { const b = btn(`${OLD[k][0]} (${num(of(k).length)})`, () => { oq = k; shown = 1; draw(true); }); b.setAttribute("aria-pressed", oq === k); b1.append(b); } b2.append("Hechas hace más de:"); for (const n of [1, 3, 6, 12]) { const b = btn(n === 12 ? "1 año" : n === 1 ? "1 mes" : `${n} meses`, () => { om = n; shown = 1; draw(true); }); b.setAttribute("aria-pressed", om === n); b2.append(b); } box.append(b1, b2); lastBar(box); if (st.capturasLeidas < st.capturas) box.append(el("p", "soft small", `Se han leído ${num(st.capturasLeidas)} de ${num(st.capturas)} capturas.`));
      const L = of(oq), ids = L.map((x) => x.i); box.append(el("p", "soft", `${OLD[oq][1]}${ids.length ? ` ${plural(ids.length, "captura", "capturas")}, ${size(bytes(ids))}.` : ""}`)); if (!ids.length) return none(box, "Ninguna con estos filtros."); const v = ids.slice(0, shown * Math.max(PER, 15)), b3 = el("div", "bar"); b3.append(btn(`Marcar las ${num(v.length)} que se ven`, () => { const done = []; v.forEach((i) => { if (!guarded(i)) { M.add(path(i)); done.push(i); } }); last = { ids: done, kept: v.length - done.length }; WF = null; store(); draw(true); })); box.append(b3); grid(box, ids, L.map((x) => x.t));
    }).catch(() => none(box, "El programa no responde."));
  };

  // ---- dañados de cualquier tipo ----
  P.danados = (m) => {
    m.append(el("p", "lead", "Fotos, vídeos, documentos y ZIP que no se abren o que parecen a medias. Se mira el principio, el final y el índice de cada uno, así que es una sospecha: ábrelo antes de tirarlo."));
    const why = new Map([...D.rotas.map(([i]) => [i, "la imagen no se puede abrir entera"]), ...D.danados]), ok = passer(), L = [...why.keys()].filter(ok), hurt = new Set(why.keys()), names = new Map(); for (const i of L) names.set(F[i][n_].toLowerCase(), null); for (let i = 0; i < N; i++) { const k = F[i][n_].toLowerCase(); if (names.has(k) && !hurt.has(i) && !gone.has(i) && F[i][s_] && names.get(k) === null) names.set(k, i); }
    const note = new Map(L.map((i) => { const j = names.get(F[i][n_].toLowerCase()); return [i, why.get(i)[0].toUpperCase() + why.get(i).slice(1) + (j !== null ? `. Hay uno con el mismo nombre que sí se abre: ${fname(F[j][d_])} (${size(F[j][s_])})` : "")]; })), saved = L.filter((i) => names.get(F[i][n_].toLowerCase()) !== null), rest = L.filter((i) => names.get(F[i][n_].toLowerCase()) === null);
    if (!L.length) return none(m, "No hay ninguno con estos filtros."); for (const [t, ids] of [["Puede que tengas otro bueno", saved], ["Sin otro con el mismo nombre", rest]]) if (ids.length) { const c = el("section", "card"); c.append(el("h3", "", `${t} (${num(ids.length)})`)); pager(c, ids.sort((a, b) => F[b][s_] - F[a][s_]), (Q2) => table(Q2, true, note)); m.append(c); }
  };

  // ---- por antigüedad ----
  let old = 5;
  P.antiguas = (m) => {
    m.append(el("p", "lead", "Lo que no se ha modificado desde hace años. Cuenta la fecha de modificación del fichero, que suele mantenerse al copiarlo."));
    const ok = passer(), all = F.map((_, i) => i).filter(ok), yr = (i) => new Date(F[i][m_] * 1000).getFullYear(), by = new Map(); all.forEach((i) => { const y = yr(i), v = by.get(y) || [0, 0]; v[0]++; v[1] += F[i][s_]; by.set(y, v); }); const ys = [...by.keys()].filter((y) => y > 1990).sort((a, b) => a - b), c = el("section", "card"), max = Math.max(0, ...ys.map((y) => by.get(y)[1])), [u, k] = max >= 2 ** 31 ? ["GB", 2 ** 30] : ["MB", 2 ** 20];
    if (ys.length) c.append(el("h3", "", `Lo que ocupa según el año en que se tocó por última vez, en ${u}`), columns(ys.map((y) => ({ k: y, l: String(y), v: Math.round(by.get(y)[1] / k * 10) / 10, s: by.get(y)[1], n: by.get(y)[0] })), { onpick: (x) => { old = -x.k; shown = 1; draw(true); }, picked: old < 0 ? -old : null, unit: u, label: (x) => `${x.l}\n${size(x.s)} · ${num(x.n)} ficheros` })); m.append(c);
    const bar = el("div", "bar"), now = Date.now() / 1000; for (const n of [1, 2, 3, 5, 10]) { const b = btn(n === 1 ? "Más de 1 año" : `Más de ${n} años`, () => { old = n; shown = 1; draw(true); }); b.setAttribute("aria-pressed", old === n); bar.append(b); } const L = all.filter((i) => (old < 0 ? yr(i) === -old : now - F[i][m_] > old * 31557600)).sort((a, b) => F[b][s_] - F[a][s_]); bar.append(el("span", "soft", `${old < 0 ? `De ${-old}: ` : ""}${plural(L.length, "fichero", "ficheros")} · ${size(bytes(L))}`)); m.append(bar);
    const d = el("section", "card"); L.length ? d.append(table(L.slice(0, shown * PER))) : none(d, "Ninguno."); m.append(d); more(m, L.length);
  };

  // ---- por extensión ----
  P.extensiones = (m) => {
    m.append(el("p", "lead", "Cuánto ocupa cada tipo de fichero. Pulsa uno para ver solo los suyos, en este y en los demás apartados.")); const keep1 = Q.ext; Q.ext = ""; const ok = passer(); Q.ext = keep1; const by = new Map(); let tot = 0; F.forEach((f, i) => { if (!ok(i)) return; const e = ext(i), v = by.get(e) || [0, 0]; v[0]++; v[1] += f[s_]; tot += f[s_]; by.set(e, v); }); const V = [...by].sort((a, b) => b[1][1] - a[1][1]), mx = V[0]?.[1][1] || 1, c = el("section", "card"); if (!V.length) return none(m, "No hay ficheros con estos filtros.");
    pager(c, V, (L) => { const z = el("div", "scroll"), t = el("table"), h = el("tr"); ["Extensión", "Ficheros", "Ocupan", "", ""].forEach((x, n) => h.append(el("th", n === 1 || n === 2 ? "n" : "", x))); t.append(h); for (const [e, [n, s]] of L) { const r = el("tr"), q = el("td"), me = el("div", "meter"), i = el("i"), o = el("td"); i.style.width = Math.max(1, s * 100 / mx) + "%"; me.append(i); q.append(me); o.append(btn(Q.ext === e ? "Quitar" : "Ver solo estos", () => { Q.ext = Q.ext === e ? "" : e; Q.ext ? go("ficheros") : draw(true); })); r.append(el("td", "f name", e ? "." + e : "(sin extensión)"), el("td", "n", num(n)), el("td", "n", `${size(s)} · ${(s * 100 / (tot || 1)).toFixed(1).replace(".", ",")} %`), q, o); t.append(r); } z.append(t); return z; }); m.append(c);
  };

  // ---- dos carpetas en paralelo ----
  let pa = "", pb = "", pShow = "a";
  P.paralelo = (m) => {
    m.append(el("p", "lead", "Compara dos carpetas fichero a fichero, por su nombre y su sitio dentro de cada una: qué falta en cada lado y qué ha cambiado.")); const bar = el("div", "bar"); bar.append(folderPick("Izquierda", pa, (v) => { pa = v; }), folderPick("Derecha", pb, (v) => { pb = v; })); m.append(bar); if (pa === "" || pb === "") return; if (pa === pb || inside(+pa, +pb) || inside(+pb, +pa)) return none(m, "Elige dos carpetas distintas, que no estén una dentro de otra.");
    const K = kin(), list = (n) => new Map(filesIn(+n).map((i) => [path(i).slice(join(D.carpetas[+n], "").length).toLowerCase(), i])), A = list(pa), B2 = list(pb), R = { a: [], b: [], dif: [], mov: [], igual: [] }, usedB = new Set();
    const inB = under(+pb), inA = under(+pa); for (const [r, i] of A) { const j = B2.get(r); if (j != null) { usedB.add(j); (K.exact(i, j) || (!F[i][s_] && !F[j][s_]) ? R.igual : R.dif).push([i, j]); } } for (const [r, i] of A) if (!B2.has(r)) { const j = K.mates(i).find((x) => inB[F[x][d_]] && K.exact(i, x)); j != null ? R.mov.push([i, j]) : R.a.push([i, null]); } for (const [r, j] of B2) if (!A.has(r) && !K.mates(j).some((x) => inA[F[x][d_]] && K.exact(j, x))) R.b.push([null, j]);
    const names = { a: "Solo a la izquierda", b: "Solo a la derecha", dif: "Distintos", mov: "Iguales en otro sitio", igual: "Iguales" }, b2 = el("div", "bar"); for (const k in names) { const b = btn(`${names[k]} (${num(R[k].length)})`, () => { pShow = k; shown = 1; draw(true); }); b.setAttribute("aria-pressed", pShow === k); b2.append(b); } m.append(b2);
    const L = R[pShow].sort((x, y) => F[y[0] ?? y[1]][s_] - F[x[0] ?? x[1]][s_]), c = el("section", "card"); if (!L.length) none(c, "Ninguno."); else { const z = el("div", "scroll"), t = el("table"), h = el("tr"); ["Fichero", fname(+pa), fname(+pb), ""].forEach((x) => h.append(el("th", "", x))); t.append(h); const side = (i, root) => { const d = el("td", "f small"); if (i === null) d.append(el("span", "soft", "no está")); else { d.dataset.i = i; d.append(el("div", "", `${size(F[i][s_])} · ${day(F[i][m_])}`), el("div", "path", path(i).slice(join(D.carpetas[+root], "").length))); } return d; };
      for (const [i, j] of L.slice(0, shown * PER)) { const r = el("tr"), o = el("td"), k = i ?? j; r.dataset.i = k; if (i !== null && j !== null && canSee(i) && canSee(j)) o.append(btn("Comparar", () => compare({ c: "versiones", f: [i, j], why: "" }, j))); else if (canSee(k)) o.append(btn("Ver", () => look([k], 0))); r.append(el("td", "f name", F[k][n_]), side(i, pa), side(j, pb), o); t.append(r); } z.append(t); c.append(z); } m.append(c); more(m, L.length); if (L.length) m.append(btn("Guardar esta lista", () => down("comparacion.txt", L.map(([i, j]) => path(i ?? j)).join("\r\n"))));
  };

  // ---- mismo nombre, distinto contenido ----
  P.nombres = (m) => {
    m.append(el("p", "lead", "Ficheros que se llaman igual pero no son iguales por dentro: versiones viejas, uno a medias o dos cosas distintas con el mismo nombre. No son copias.")); const ok = passer(), K = kin(), by = new Map(); F.forEach((f, i) => { if (f[s_] < 1024 || !ok(i)) return; const k = f[n_].toLowerCase(), v = by.get(k); v ? v.push(i) : by.set(k, [i]); });
    const L = []; for (const l of by.values()) { if (l.length < 2 || l.length > 60) continue; const seen2 = new Set(), one = l.filter((i) => { const c = K.cls(i); if (c < 0) return true; if (seen2.has(c)) return false; seen2.add(c); return true; }); if (one.length > 1) L.push({ c: "versiones", why: "", f: one.sort((a, b) => F[b][m_] - F[a][m_]) }); } L.sort((a, b) => bytes(b.f) - bytes(a.f)); m.append(el("p", "soft", plural(L.length, "nombre", "nombres"))); if (!L.length) return none(m, "Ninguno con estos filtros.");
    for (const g of L.slice(0, shown * PER)) { const s = el("section", "card"), r = el("div", "row"); s.append(el("h3", "", `${F[g.f[0]][n_]} · ${g.f.length} distintos`)); g.f.slice(0, 40).forEach((i, n) => r.append(card(g, i, n))); s.append(r); m.append(s); } more(m, L.length);
  };

  // ---- favoritas ----
  P.favoritas = (m) => {
    m.append(el("p", "lead", "Las fotos y vídeos que has elegido con la estrella: en grande, tecla F, o con el botón derecho. Están protegidas: ninguna regla las marca.")); const ok = passer(), L = F.map((_, i) => i).filter((i) => STAR.has(path(i)) && ok(i)).sort((a, b) => when(b) - when(a)); if (!L.length) return none(m, "Todavía no hay ninguna."); const bar = el("div", "bar"); bar.append(el("b", "", `${plural(L.length, "favorita", "favoritas")} · ${size(bytes(L))}`), btn("Pase de fotos", () => look(L, 0, true)), btn("Guardar la lista", () => down("favoritas.txt", L.map(path).join("\r\n")))); m.append(bar); grid(m, L);
  };

  // ---- para revisar ----
  const odd = () => { const all = F.map((_, i) => i).filter((i) => !gone.has(i)), ph = all.filter((i) => isPic(i) && !(F[i][fl_] & SHOT) && F[i][w_] >= 600);
    return [["Con datos delicados, por su nombre", "Certificados, claves, copias de chats, documentos de identidad… Solo se ha mirado el nombre, no lo que hay dentro. Conviene tenerlos en un sitio protegido y quitarlos antes de compartir la carpeta.", D.delicados.map((x) => x[0]), new Map(D.delicados), ":"],
      ["Accesos directos que no llevan a nada", "Lo que abrían ya no está en este PC.", D.enlaces.map((x) => x[0]), new Map(D.enlaces), " llevaba a"],
      ["Nombres raros", "Con espacios o puntos al final, letras ilegibles, o que parecen una cosa y son un programa, como «foto.jpg.exe». Estos últimos, no los abras.", all.filter((i) => /^\s|[\s.]$|\uFFFD|[\x00-\x1f]|\.(jpe?g|png|pdf|docx?|xlsx?|mp4|txt|zip)\s*\.(exe|scr|bat|cmd|com|vbs|js|pif)$/i.test(F[i][n_]))],
      ["Imágenes que no se pueden abrir", "Pueden estar dañadas o a medio copiar.", D.rotas.map((x) => x[0])], ["El nombre engaña sobre el tipo", "Por dentro son de otro tipo del que dice su extensión. Si uno que no esperas resulta ser un programa (.exe), no lo abras.", D.extension.map((x) => x[0]), new Map(D.extension)],
      ["Ficheros vacíos", "Ocupan 0 bytes: no tienen nada dentro.", all.filter((i) => F[i][s_] === 0)], ["Temporales y restos de descargas", "Descargas a medias, miniaturas del sistema y copias automáticas.", D.temporales],
      ["Las menos nítidas", "Las 200 fotos con menos detalle. Pueden estar borrosas o ser así a propósito, como una pared o el cielo.", ph.filter((i) => F[i][li_] >= 14).sort((a, b) => F[a][sh_] - F[b][sh_]).slice(0, 200)], ["Casi negras o casi blancas", "Fotos hechas sin querer o muy quemadas.", ph.filter((i) => F[i][li_] >= 0 && (F[i][li_] < 14 || F[i][li_] > 246))],
      ["Llevan el lugar donde se hicieron", "Guardan la ubicación dentro del fichero. Tenlo en cuenta antes de compartirlas. Aquí no se enseña dónde.", all.filter((i) => F[i][fl_] & GPS)], ["Fotos sin fecha propia", "Ni la foto ni su nombre dicen cuándo se hizo: se usa la fecha del fichero.", all.filter((i) => isPic(i) && !F[i][t_])],
      ["Rutas demasiado largas", "Más de 240 letras: Windows puede dar problemas al copiarlas.", all.filter((i) => path(i).length > 240)], ["HEIC y RAW", "De estas solo se buscan copias idénticas, no parecidas.", D.raras], ["Solo en la nube", "No se han leído, para no descargarlas.", D.nube]].map((x) => [x[0], x[1], x[2].filter((i) => !gone.has(i)), x[3], x[4]]); };
  P.revisar = (m) => {
    m.append(el("p", "lead", "Cosas raras que conviene mirar. Nada de esto es grave por sí solo.")); const ok = passer(); let any = false;
    for (const [t, why, ids, ex, verb] of odd()) { const L = ids.filter(ok); if (!L.length) continue; any = true; const d = el("details", "card"), s = el("summary", "", t + " "); s.append(el("span", "", `${num(L.length)} · ${size(L.reduce((a, i) => a + F[i][s_], 0))}`)); d.append(s); d.ontoggle = () => { if (!d.open || d.dataset.ok) return; d.dataset.ok = 1; d.append(el("p", "soft", why)); if (ex) pager(d, L, (Q2) => { const u = el("ul"); Q2.forEach((i) => u.append(el("li", "small", `${F[i][n_]}${verb || " es en realidad"} ${ex.get(i)}`))); return u; });
        const pics = L.filter((i) => isPic(i)); if (pics.length === L.length) pager(d, L, (Q2) => { const g = el("div", "gal"); Q2.forEach((i, n) => { const b = thumb(i, M.has(path(i)) ? "mark" : ""); b.onclick = () => look(L, n); g.append(b); }); return g; }); else pager(d, L, (Q2) => table(Q2)); }; m.append(d); }
    if (D.vacias.length) { any = true; const d = el("details", "card"), s = el("summary", "", "Carpetas vacías "); s.append(el("span", "", num(D.vacias.length))); d.append(s, el("p", "soft", "No tienen ficheros ni subcarpetas.")); pager(d, D.vacias, (L) => { const g = el("div"); L.forEach((i) => { const x = el("div", "path", fname(i)); x.dataset.f = i; g.append(x); }); return g; }); m.append(d); }
    if (D.saltadas[0]) { any = true; const d = el("details", "card"), s = el("summary", "", "Carpetas en las que no se ha entrado "); s.append(el("span", "", num(D.saltadas[0]))); d.append(s, el("p", "soft", "Son de programas (node_modules, .git…) o las que has pedido saltar. Lo que hay dentro no cuenta en ningún sitio.")); pager(d, D.saltadas[1], (L) => { const g = el("div"); L.forEach((x) => g.append(el("div", "path", x))); return g; }); m.append(d); }
    if (D.errores.length) { any = true; const d = el("details", "card"), s = el("summary", "", "No se han podido leer "); s.append(el("span", "", num(D.errores.length))); d.append(s); pager(d, D.errores, (L) => { const g = el("div"); L.forEach((x) => g.append(el("div", "path", x))); return g; }); m.append(d); } if (!any) none(m, "Todo en orden.");
  };

  // ---- ver en grande y comparar ----
  let B = null, mode = "lado", timer = null;
  const Z = { z: 1, x: 0, y: 0 }, stage = $("stage"); const zoom = () => { stage.style.setProperty("--z", Z.z); stage.style.setProperty("--x", Z.x + "px"); stage.style.setProperty("--y", Z.y + "px"); $("zoom").value = Z.z; }, still = () => { Z.z = 1; Z.x = Z.y = 0; zoom(); };
  const media = (i, c) => { if (isPic(i)) { const m = el("img", c || ""); m.src = "grande/" + i; m.alt = F[i][n_]; return m; } if (F[i][fl_] & (DOC | PDF)) return paper(i); if (F[i][fl_] & SND) { const a = el("audio"); a.controls = true; a.src = "audio/" + i; return a; } return player(i, { controls: true, preload: "metadata", poster: "mini/" + i }); };
  const frame = (i) => { const f = el("figure", isPic(i) ? "" : "vid"), m = media(i); f.dataset.i = i; f.append(m); if (isVid(i)) { const s = film(i, (t) => m.jump(t)); if (s) f.append(s); } return f; };
  function sheet(i, vs) { const x = el("div"), b = (t, good) => el("div", good ? "better" : "", t), f = F[i], o = vs != null ? F[vs] : null, a = el("div", "act"); x.dataset.i = i; x.append(el("div", "name", f[n_]), el("div", "path", fname(f[d_])));
    if (f[w_]) x.append(b(`${f[w_]}×${f[h_]} (${(f[w_] * f[h_] / 1e6).toFixed(1).replace(".", ",")} millones de puntos)`, o && f[w_] * f[h_] > o[w_] * o[h_])); x.append(b(size(f[s_]), o && f[s_] > o[s_])); x.append(b(f[t_] ? `Hecha el ${day(f[t_])}` : `Sin fecha propia; fichero del ${day(f[m_])}`, o && f[t_] && !o[t_]));
    if (isPic(i)) x.append(b(`Nitidez ${num(f[sh_])}`, o && f[sh_] > o[sh_] * 1.05)); if (isPic(i) || isVid(i)) x.append(el("div", "safe" + safety(i), safeText(i))); if (f[cam_] >= 0) x.append(el("div", "", "Hecha con " + D.camaras[f[cam_]])); if (f[sec_]) x.append(el("div", "", "Dura " + secs(f[sec_]))); if (isPic(i)) fetch("texto/" + i).then((r) => r.text()).then((t) => { if (t) { const d = el("details"); d.append(el("summary", "", "Texto que pone"), el("pre", "", t)); x.append(d); } }).catch(() => {}); a.append(where(i), markBox(i, B?.g), btn(STAR.has(path(i)) ? "★ Favorita" : "☆ Favorita", () => star(i))); x.append(a); return x; }
  function show() {
    const two = B.b != null && B.b !== B.a; stopVideo(stage); unpeek(); stage.className = two && mode !== "lado" ? (mode === "dif" ? "one dif" : "one") : two ? "" : "one"; stage.replaceChildren(); const pics = two && isPic(B.a) && isPic(B.b); $("modes").replaceChildren();
    if (pics) for (const [k, n] of [["lado", "Lado a lado"], ["cortina", "Cortina"], ["dif", "Diferencias"]]) { const b = btn(n, () => { mode = k; show(); }); b.setAttribute("aria-pressed", mode === k); $("modes").append(b); }
    if (two && (!pics || mode === "lado")) for (const i of [B.a, B.b]) stage.append(frame(i));
    else if (two) { const f = el("figure"); f.append(media(B.a), media(B.b, mode === "dif" ? "diff" : "cut")); if (mode === "cortina") { const r = el("input", "curt"); r.type = "range"; r.min = 0; r.max = 100; r.step = .5; r.value = 50; r.setAttribute("aria-label", "Mover la cortina"); r.oninput = () => f.style.setProperty("--cut", r.value + "%"); f.style.setProperty("--cut", "50%"); f.append(el("div", "line"), r); } stage.append(f); }
    else stage.append(frame(B.a));
    if (two && isVid(B.a) && isVid(B.b)) { const [a, b] = stage.querySelectorAll("video"), t = btn("Reproducir los dos a la vez", () => { if (a.paused) { b.muted = true; b.currentTime = a.currentTime; a.play(); b.play(); } else { a.pause(); b.pause(); } }); a.addEventListener("play", () => { t.textContent = "Parar los dos"; }); a.addEventListener("pause", () => { t.textContent = "Reproducir los dos a la vez"; b.pause(); }); a.addEventListener("seeked", () => { if (Math.abs(b.currentTime - a.currentTime) > .3) b.currentTime = a.currentTime; }); $("modes").append(t); }
    $("info").replaceChildren(...(two ? [sheet(B.a, B.b), sheet(B.b, B.a)] : [sheet(B.a)])); $("bt").textContent = B.text(); $("prev").hidden = $("next").hidden = B.n < 2; $("zl").hidden = !isPic(B.a); $("big").hidden = false; document.body.style.overflow = "hidden"; zoom();
  }
  function compare(g, i) { const l = left(g), k = l[0]; B = { g, a: k, b: i === k ? l[1] ?? null : i, n: l.length - 1, text: () => (mode === "dif" ? "Lo negro es igual; lo que brilla, cambia. " : "") + (l.length > 2 ? `Comparando la propuesta con la ${l.indexOf(B.b)} de ${l.length - 1}` : mode === "lado" ? "Izquierda: la que te proponemos" : mode === "cortina" ? "Mueve la cortina de abajo" : ""), step: (d) => { const p = l.indexOf(B.b) - 1; B.b = l[1 + (p + d + l.length - 1) % (l.length - 1)]; } }; still(); show(); $("close").focus(); }
  function look(L, at, play) { B = { a: L[at], b: null, n: L.length, text: () => `${num(at + 1)} de ${num(L.length)}`, step: (d) => { at = (at + d + L.length) % L.length; B.a = L[at]; } }; still(); show(); $("close").focus(); if (play) timer = setInterval(() => step(1), 3500); }
  const step = (d) => { B.step(d); still(); show(); }, shut = () => { clearInterval(timer); $("big").hidden = true; stopVideo(stage); stage.replaceChildren(); document.body.style.overflow = ""; };
  $("prev").onclick = () => { clearInterval(timer); step(-1); }; $("next").onclick = () => { clearInterval(timer); step(1); }; $("close").onclick = () => { shut(); draw(true); }; $("zoom").oninput = (e) => { Z.z = +e.target.value; if (Z.z === 1) Z.x = Z.y = 0; zoom(); };
  stage.addEventListener("wheel", (e) => { e.preventDefault(); Z.z = Math.min(8, Math.max(1, Z.z * (e.deltaY < 0 ? 1.18 : 1 / 1.18))); if (Z.z < 1.02) still(); zoom(); }, { passive: false }); let drag = null;
  stage.addEventListener("pointerdown", (e) => { if (e.target.tagName === "IMG" && Z.z > 1) { drag = [e.clientX - Z.x, e.clientY - Z.y]; stage.setPointerCapture(e.pointerId); } }); stage.addEventListener("pointermove", (e) => { if (drag) { Z.x = e.clientX - drag[0]; Z.y = e.clientY - drag[1]; zoom(); } }); stage.addEventListener("pointerup", () => { drag = null; });
  addEventListener("keydown", (e) => { if ($("big").hidden || !menu.hidden || e.target.type === "range") return; if (e.key === "Escape") { shut(); draw(true); } if (e.key === "ArrowRight" && B.n > 1) step(1); if (e.key.toLowerCase() === "f" && !e.ctrlKey && !e.altKey && !e.metaKey) star(B.b ?? B.a); if (e.key === "ArrowLeft" && B.n > 1) step(-1); if (e.key === "Tab") { const f = [...$("big").querySelectorAll("button,input,video,audio,.paper,iframe")].filter((x) => x.offsetParent), a = f[0], z = f.at(-1); if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); } } });

  // ---- guardar listas ----
  const down = (name, text) => { const u = URL.createObjectURL(new Blob(["\ufeff" + text], { type: "text/plain;charset=utf-8" })), a = el("a"); a.href = u; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(u), 3000); };
  const cell = (v) => { v = String(v); if (/^[=+\-@\t]/.test(v)) v = "'" + v; return `"${v.replaceAll('"', '""')}"`; };            // que Excel no lo tome por una fórmula
  const csv = (L, k) => down(`fotos-${k}.csv`, ["grupo;propuesta;nombre;carpeta;bytes;ancho;alto;fecha", ...L.flatMap((g, n) => left(g).map((i, p) => [n + 1, p ? "sobra" : "quedar", F[i][n_], D.carpetas[F[i][d_]], F[i][s_], F[i][w_], F[i][h_], day(when(i))].map(cell).join(";")))].join("\r\n"));
  $("del").onclick = () => go("marcadas"); $("save").onclick = () => down("ficheros-que-me-sobran.txt", marked().map(path).join("\r\n")); $("showm").onclick = () => { marksOnly = true; go("ficheros", true); }; $("clear").onclick = () => { if (confirm("¿Quitar todas las marcas? No se borra ningún fichero.")) { M.clear(); store(); draw(true); } };

  // ---- dibujar ----
  // menú sencillo: lo que más se usa; si estás en otro apartado, también sale
  const EASY = ["resumen", "limpiar", "decidir", "rapido", "criba", "modulos", "marcadas", "arbol"]; let menuMode = S.menu === "todo" ? "todo" : "facil";
  $("menuall").onclick = () => { menuMode = menuMode === "todo" ? "facil" : "todo"; keep({ menu: menuMode }); nav(); };
  function nav() { const easy = menuMode === "facil", list = easy ? [...EASY, ...(EASY.includes(view) ? [] : [view])].map((k) => { const v = VIEWS.find((x) => x[0] === k); return [v[0], v[1]]; }) : VIEWS; $("menuall").textContent = easy ? `Ver todo (${VIEWS.length})` : "Menú sencillo"; $("menuall").setAttribute("aria-expanded", !easy);
    $("nav").replaceChildren(...list.flatMap(([k, n, sub, head]) => { const b = btn(n, () => go(k), sub ? "sub" : ""), c = CATS[k] ? groupsOf(k).length : k === "pesados" ? groupsOf("identicas").filter((g) => F[g.f[0]][s_] >= minHeavy * 1048576).length : { iguales: D.iguales, zips: D.zips, versiones: D.versiones, discos: D.discos, danados: [...D.rotas, ...D.danados] }[k]?.length ?? (k === "marcadas" ? marked().length : k === "favoritas" ? STAR.size : null); if (c !== null) b.append(el("span", "", num(c))); if (k === view) b.setAttribute("aria-current", "page"); return head ? [el("h2", "", head), b] : [b]; })); }
  function extras2() { const x = $("extb"), h = $("hid"); x.hidden = !Q.ext; x.textContent = `Solo .${Q.ext}  ✕`; const n = pMode === "no" ? F.reduce((s, f) => s + PROJ[f[d_]], 0) : 0; h.hidden = !n || ["arbol", "gemelos", "repos", "modulos", "series", "marcadas", "favoritas", "diario"].includes(view); h.textContent = n ? `No se enseñan ${num(n)} ficheros de proyectos de programación: ahí las copias suelen hacer falta. Cámbialo en los filtros.` : ""; }
  function draw(stay) { const y = scrollY; tip.hidden = true; unpeek(); unmenu(); seen?.disconnect(); nav(); extras2(); const m = $("main"); m.replaceChildren(el("h2", "", VIEWS.find((v) => v[0] === view)[1])); P[view](m); foot(); scrollTo(0, stay ? y : 0); }
  const check = async () => { try { const see = new Set([...document.querySelectorAll("[data-i]")].map((x) => +x.dataset.i)); D.grupos.forEach((g) => { if (see.has(g.f[0]) || g.f.some((i) => see.has(i))) g.f.forEach((i) => see.add(i)); });
    marked().forEach((i) => see.add(i)); dead.forEach((i) => see.add(i)); const ids = [...see], n = new Set(), was = gone.size; for (let k = 0; k < ids.length; k += 5000) (await ask("faltan", { i: ids.slice(k, k + 5000) })).forEach((i) => n.add(i)); let back = false; const fresh = ids.filter((i) => n.has(i) && !gone.has(i));
    ids.forEach((i) => { if (n.has(i)) { gone.add(i); if (M.delete(path(i))) { dead.add(i); freed += F[i][s_]; } } else if (gone.delete(i)) { back = true; if (dead.delete(i)) freed = Math.max(0, freed - F[i][s_]); } }); if (gone.size !== was || back) { WF = TW = null; later(); } if (fresh.length) ask("diario", { filas: fresh.map((i) => { const ms = kin().mates(i), j = ms.find((x) => kin().exact(i, x)) ?? ms[0] ?? -1; return [i, j, j >= 0 && kin().exact(i, j)]; }) }).catch(() => {}); if ((gone.size !== was || back) && $("big").hidden) draw(true); } catch { /* la ventana del programa se ha cerrado */ } }; addEventListener("focus", check);
  $("sum").textContent = `${D.raices.join("  ·  ")} · mirado el ${D.fecha}`; arrange(); filters(); if (VIEWS.some((v) => v[0] === location.hash.slice(1))) view = location.hash.slice(1); if (D.contra) view = D.contra.b >= 0 ? "comparar" : "discos"; draw();
})().catch((e) => { document.getElementById("sum").textContent = "No se ha podido cargar el visor: " + e.message; });
