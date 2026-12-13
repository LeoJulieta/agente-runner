// browser_tricks.js — Biblioteca de resiliencia para widgets hostiles (Fiverr/ChatGPT)
// v1.2.0 2026-12-13. Cargar UNA vez por sesion/pagina via evaluate(contenido).
// v1.2.0: pickVisible (Fiverr Revisions): opciones en portal ASIDE fuera de la
// celda; filtrar por rect>0 y exigir UNICO visible antes de elegir.
// v1.1.0: pickScoped (Fiverr delivery): elegir opcion SOLO dentro del contenedor
// abierto; nunca cand[0] global (listas abiertas quedan en el DOM y se pisan).
// OJO: reload ignoreCache en Fiverr disparo PXCR10002539 -> preferir navigate normal.
// Lecciones codificadas tras ~15 fallos reales (dic-2026): listas virtualizadas,
// inputs[type=file] fuera del arbol a11y, composer Lexical, botones Envia clonados.
// Todas las funciones devuelven objeto de diagnostico (serializar con JSON.stringify).

window.__tricks = window.__tricks || {};
window.__tricks.version = "1.2.0";

function __seq(el) {
  const r = el.getBoundingClientRect();
  const o = { bubbles: true, cancelable: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0 };
  for (const t of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) {
    const E = t.startsWith("pointer") ? PointerEvent : MouseEvent;
    el.dispatchEvent(new E(t, o));
  }
}
window.__tricks._seq = __seq;

// 1) Abrir select custom: scroll + secuencia sobre el contenedor y su span interno.
//    OJO: Fiverr PX ignora eventos sinteticos en selects grandes (categoria);
//    si no abre, informar al usuario (clic humano) en vez de insistir en bucle.
window.__tricks.openSelect = function (containerEl) {
  if (!containerEl) return { ok: false, why: "sin elemento" };
  containerEl.scrollIntoView({ block: "center" });
  __seq(containerEl);
  const inner = containerEl.querySelector("span, div");
  if (inner) __seq(inner);
  const opened = [...document.querySelectorAll("[role=listbox], [role=menu]")].some(e => e.offsetParent !== null);
  return { ok: opened, metodo: "seq contenedor+inner" };
};

// 2) Seleccionar opcion por texto exacto dentro de lista abierta:
//    busca el elemento MAS PROFUNDO con ese texto, scrollea y dispara secuencia.
window.__tricks.selectByText = function (text) {
  const cand = [...document.querySelectorAll("li, div, span, button")]
    .filter(e => (e.textContent || "").trim() === text && e.offsetParent !== null);
  if (!cand.length) return { ok: false, why: "no encontrado: " + text };
  cand.sort((a, b) => a.childElementCount - b.childElementCount);
  const el = cand[0];
  el.scrollIntoView({ block: "center" });
  __seq(el);
  return { ok: true, tag: el.tagName, texto: text };
};

// 3) Exponer input[type=file] oculto para que tome ref en snapshots.
//    GUARDA el lugar original para restaurar (no dejar el DOM roto: §restore).
window.__tricks.exposeFileInput = function (selector) {
  const inp = document.querySelector(selector);
  if (!inp) return { ok: false, why: "input no encontrado: " + selector };
  window.__tricks._savedInput = {
    inp: inp, parent: inp.parentElement, next: inp.nextSibling,
    style: inp.getAttribute("style") || "", aria: inp.getAttribute("aria-label") || "",
  };
  document.body.appendChild(inp);
  inp.setAttribute("aria-label", "Profile photo file");
  inp.style.cssText = "display:block;width:200px;height:28px;opacity:1;position:fixed;top:200px;left:200px;z-index:99999;";
  return { ok: true, id: inp.id, name: inp.name };
};

// 3b) Restaurar el input a su lugar original (obligatorio tras diagnosticar).
window.__tricks.restoreFileInput = function () {
  const s = window.__tricks._savedInput;
  if (!s) return { ok: false, why: "sin estado guardado" };
  if (s.next && s.next.parentElement === s.parent) s.parent.insertBefore(s.inp, s.next);
  else s.parent.appendChild(s.inp);
  if (s.style) s.inp.setAttribute("style", s.style); else s.inp.removeAttribute("style");
  if (s.aria) s.inp.setAttribute("aria-label", s.aria);
  return { ok: true, restaurado: s.inp.parentElement === s.parent };
};

// 4) Estado del composer de ChatGPT: contexto lleno, botones Enviar, longitud.
//    Patron ganador: si hay banner "Ventana de contexto llena" -> click "Chat nuevo"
//    (mantiene continuidad) ANTES de intentar enviar. Si no, insertText + click
//    en el boton VISIBLE habilitado (siempre hay un clon oculto aria-disabled).
window.__tricks.chatgptState = function () {
  const btns = [...document.querySelectorAll("button")]
    .filter(b => (b.getAttribute("aria-label") || "") === "Enviar")
    .map(b => ({ dis: b.disabled, ariaDis: b.getAttribute("aria-disabled"), vis: b.offsetParent !== null }));
  const el = document.querySelector('div[aria-label="Preguntar a ChatGPT"][contenteditable="true"]');
  const banner = [...document.querySelectorAll("h1,h2,h3,[role=heading]")]
    .some(h => /contexto llena|context window full/i.test(h.textContent || ""));
  return { contextFull: banner, btns: btns, composerLen: el ? el.innerText.length : -1 };
};

// 5) Click en boton visible y habilitado por aria-label (evita el clon oculto).
window.__tricks.clickVisible = function (ariaLabel) {
  const b = [...document.querySelectorAll("button")].find(x =>
    (x.getAttribute("aria-label") || "") === ariaLabel &&
    x.offsetParent !== null && x.getAttribute("aria-disabled") !== "true" && !x.disabled);
  if (!b) return { ok: false, why: "sin boton visible habilitado: " + ariaLabel };
  b.scrollIntoView({ block: "center" });
  b.click();
  return { ok: true, ariaLabel: ariaLabel };
};

// 7) Fiverr Pricing: elegir opcion SOLO dentro de un contenedor abierto.
//    container = elemento .pkg-duration-input (o el que contenga la lista).
//    text = texto exacto del boton, ej "2 days Delivery" / "1 Revision".
//    Si hay >1 contenedor con esa opcion abierta, aborta (evita pisar paquetes).
window.__tricks.pickScoped = function (containerEl, text) {
  if (!containerEl) return { ok: false, why: "sin contenedor" };
  const btns = [...containerEl.querySelectorAll("button, li, [role=option]")]
    .filter(e => (e.textContent || "").trim().replace(/\s+/g, " ") === text);
  if (!btns.length) return { ok: false, why: "opcion no esta dentro de este contenedor", text: text };
  const openContainers = [...document.querySelectorAll(".pkg-duration-input")]
    .filter(c => [...c.querySelectorAll("button")].some(b => (b.textContent || "").trim().replace(/\s+/g, " ") === text)).length;
  if (openContainers > 1) return { ok: false, why: "multiples listas abiertas (" + openContainers + ") - recargar y abrir una sola", text: text };
  btns.sort((a, b) => a.childElementCount - b.childElementCount);
  const el = btns[0];
  el.scrollIntoView({ block: "center" });
  __seq(el);
  return { ok: true, texto: text, scoped: true };
};

// 7b) Elegir opcion SOLO entre botones VISIBLES (rect>0) y exigir UNICO visible.
//     Caso Fiverr Revisions: el menu es un ASIDE portal fuera de la celda, con
//     botones .table-select-option 0-9/UNLIMITED; hay copias ocultas en el DOM.
window.__tricks.pickVisible = function (selector, text) {
  const btns = [...document.querySelectorAll(selector)]
    .filter(b => (b.textContent || "").trim().replace(/\s+/g, " ") === text && b.getBoundingClientRect().width > 0);
  if (btns.length !== 1) return { ok: false, why: "visibles=" + btns.length + " (se exige 1)", text: text };
  const el = btns[0];
  el.scrollIntoView({ block: "center" });
  __seq(el);
  return { ok: true, texto: text, unicoVisible: true };
};

// 8) Primer contenedor Pricing aun vacio ("Delivery Time" exacto, sin lista abierta).
window.__tricks.firstUnsetDelivery = function () {
  const unset = [...document.querySelectorAll(".pkg-duration-input")]
    .filter(e => (e.textContent || "").trim() === "Delivery Time");
  return unset.length ? returnEl(unset[0]) : null;
  function returnEl(el) { el.scrollIntoView({ block: "center" }); return el; }
};

// 6) Diagnostico de selects custom en pagina (para inventariar antes de actuar).
window.__tricks.probeSelects = function () {
  const combos = [...document.querySelectorAll("[role=combobox]")].map((c, i) =>
    ({ i: i, expanded: c.getAttribute("aria-expanded"), vis: c.offsetParent !== null }));
  const ros = [...document.querySelectorAll("input")].filter(i => i.readOnly && i.offsetParent !== null)
    .map(i => (i.value || "").slice(0, 40));
  return { combos: combos.slice(0, 6), readonlyVals: ros };
};
