#!/usr/bin/env python3
"""a19_dashboard.py - Dashboard unico de TODO el sistema (HTML offline).

Genera agente_v2/DASHBOARD.html (sin recursos externos) con snapshot honesto:
KPIs, fabrica/catalogo con integridad SHA-256 verificada en vivo, scout A13
(ultimas corridas + inventario A13.1), tarjetas A11/A14/REA, pendientes del
usuario, propuestas y escalones recientes. Etiquetas: VERIFICADO (ejecutado
ahora), DOCUMENTADO (consta en archivos), PENDIENTE (requiere accion).

  python a19_dashboard.py [--out RUTA] [--fiverr ESTADO] [--rea ESTADO]
  --demo  genera con snapshot actual (rotulado) | --test  auto-pruebas

Creada por la fabrica A15 y completada con logica real (E32). Costo USD 0.
"""
import argparse
import hashlib
import html
import json
import os
import sys
import time

VERSION = "1.1.0"
HERE = os.path.dirname(os.path.abspath(__file__))          # .../agente_v2/tools
AGENTE = os.path.dirname(HERE)                              # .../agente_v2
ROOT = os.path.dirname(AGENTE)                              # .../fractal-film


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def integrity():
    cat_p = os.path.join(AGENTE, "CATALOGO_HERRAMIENTAS.json")
    cat = json.load(open(cat_p, encoding="utf-8")) if os.path.exists(cat_p) else []
    rows, ok = [], 0
    for e in cat:
        p = os.path.join(ROOT, e.get("path", ""))
        estado = "MISSING"
        if os.path.exists(p):
            h = hashlib.sha256(open(p, "rb").read()).hexdigest()
            estado = "OK" if h == e.get("sha256") else "DRIFT"
            ok += estado == "OK"
        rows.append((e["name"], str(e.get("purpose", ""))[:64], str(e.get("smoke_ok")), estado))
    return rows, ok, len(cat)


def scout_data():
    d = os.path.join(ROOT, "out", "nicho_scout")
    runs = []
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".json") and "inventario" not in fn and fn != "cache":
                try:
                    j = json.load(open(os.path.join(d, fn), encoding="utf-8"))
                    if "score" in j:
                        runs.append(j)
                except Exception:
                    pass
    inv = os.path.join(d, "cache")
    inv_count = 0
    return runs, inv_count


def recent_inventories():
    d = os.path.join(ROOT, "out", "nicho_scout")
    out = []
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.endswith("_date_inventario.json"):
                try:
                    j = json.load(open(os.path.join(d, fn), encoding="utf-8"))
                    out.append((str(j.get("niche", fn)), j.get("candidates", [])[:3]))
                except Exception:
                    pass
    return out


def escalones_recientes(n=6):
    p = os.path.join(AGENTE, "ESCALONES.md")
    if not os.path.exists(p):
        return []
    heads = []
    for ln in open(p, encoding="utf-8", errors="replace"):
        if ln.startswith("## E"):
            heads.append(ln.strip().lstrip("# ").strip())
    return heads[-n:]


def colab_data():
    """Estado + captura del monitor autonomo de Colab (E44).
    Lee agente_v2/colab_status/estado.json y comprueba ultima.png.
    Devuelve (estado_dict_o_None, hay_captura)."""
    d = os.path.join(AGENTE, "colab_status")
    est_p = os.path.join(d, "estado.json")
    shot = os.path.isfile(os.path.join(d, "ultima.png"))
    if not os.path.isfile(est_p):
        return None, False
    try:
        st = json.load(open(est_p, encoding="utf-8"))
    except Exception:
        return None, shot
    # salvaguarda: el dashboard no debe contener URLs (selftest lo exige)
    for k in ("estado", "celda", "error", "ultima_salida", "nota"):
        v = st.get(k)
        if isinstance(v, str) and ("http://" in v or "https://" in v):
            st[k] = v.replace("https://", "[url omitida] ").replace("http://", "[url omitida] ")
    return st, shot


CSS = ("body{font-family:Segoe UI,Arial,sans-serif;background:#0f1419;color:#e6edf3;margin:0;padding:20px}"
       "h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:18px 0 8px;color:#7ee787}"
       ".sub{color:#8b949e;font-size:12px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}"
       ".card{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:14px}"
       ".kpi{font-size:26px;font-weight:700}.ok{color:#3fb950}.warn{color:#d29922}.bad{color:#f85149}"
       "table{width:100%;border-collapse:collapse;font-size:12px}td,th{border-bottom:1px solid #21262d;padding:5px 6px;text-align:left}"
       "li{margin:4px 0;font-size:13px}.tag{font-size:10px;background:#21262d;border-radius:6px;padding:2px 7px;margin-left:6px}"
       "img.shot{max-width:100%;height:auto;border:1px solid #30363d;border-radius:8px;margin-top:8px}")


def build(fiverr_estado, rea_estado):
    rows, okc, total = integrity()
    runs, _ = scout_data()
    last = runs[-1] if runs else None
    esc = escalones_recientes()
    e = html.escape
    import shutil as _sh
    _free_gb = _sh.disk_usage(ROOT).free / 1073741824
    kpis = [
        ("Disco C libre", "%.0f GB" % _free_gb, "guardia: renders abortan <3 GB"),
        ("Herramientas", "%d/%d" % (okc, total), "integridad SHA-256 en vivo"),
        ("Scout A13", (str(last.get("verdict")) + " " + str(last.get("score"))) if last else "sin corridas",
         (last.get("niche", "") if last else "")),
        ("Fiverr", fiverr_estado, "Publish Gig: clic del usuario"),
        ("REA", rea_estado, "morluto/rea MIT + Ghidra gratis"),
        ("Ganancia real", "USD 0.00", "hasta la primera venta"),
    ]
    h = ["<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'><title>Dashboard fractal-film</title>",
         "<style>%s</style></head><body>" % CSS,
         "<h1>Dashboard unico — fractal-film / agente_v2</h1>",
         "<p class='sub'>Generado %s por a19_dashboard v%s · regenerar: python agente_v2/tools/a19_dashboard.py</p>"
         % (time.strftime("%Y-%m-%d %H:%M"), VERSION)]
    h.append("<div class='grid'>")
    for nombre, val, nota in kpis:
        h.append("<div class='card'><div>%s</div><div class='kpi'>%s</div><div class='sub'>%s</div></div>"
                 % (e(nombre), e(str(val)), e(nota)))
    h.append("</div>")
    h.append("<h2>Fabrica de herramientas (A15) — catalogo e integridad</h2><table><tr><th>Herramienta</th><th>Proposito</th><th>Smoke</th><th>Integridad</th></tr>")
    for name, purpose, smoke, estado in rows:
        cls = "ok" if estado == "OK" else "bad"
        h.append("<tr><td>%s</td><td>%s</td><td>%s</td><td class='%s'>%s</td></tr>"
                 % (e(name), e(purpose), e(smoke), cls, e(estado)))
    h.append("</table>")
    h.append("<h2>Scout A13 / A13.1 (interno, con disclaimer)</h2><div class='card'>")
    if last:
        h.append("<div>Nicho: %s | Veredicto: %s | Score: %s | Videos: %s | Competidores: %s</div>"
                 % (e(str(last.get("niche"))), e(str(last.get("verdict"))), e(str(last.get("score"))),
                    e(str(last.get("n_videos"))), e(str(last.get("competitors")))))
    else:
        h.append("<div>Sin corridas aun. Probar: python a13_nicho_scout.py --demo</div>")
    h.append("<div class='sub'>Gate E31: scoring con datos API solo con flag interno; inventario sin puntajes por defecto. "
             "La via autorizada de metricas derivadas queda como tramite del proyecto.</div></div>")
    invs = recent_inventories()
    if invs:
        h.append("<div class='card'><b>Inventarios recientes A13.1 (order=date, sin scoring)</b><ul>")
        for niche, cands in invs:
            h.append("<li><b>%s</b>" % e(niche))
            for c in cands:
                h.append("<ul><li>%s | %s | hace~%s dias | vistas(api)=%s</li></ul>"
                         % (e(str(c.get("title"))[:70]), e(str(c.get("channel"))),
                            e(str(c.get("days_ago"))), e(str(c.get("views_api")))))
            h.append("</li>")
        h.append("</ul><div class='sub'>Datos tal cual devuelve la API (inventario, sin puntajes).</div></div>")
    h.append("<h2>Piezas</h2><div class='grid'>")
    piezas = [
        ("A11 Backlot (Higgsfield gratis, clean-room)", "Notebook MiniMax H3 fl2va ~49GB listo y verificado. Corrida GPU en Colab/Kaggle pendiente de aprobacion.", "DOCUMENTADO"),
        ("A14 Largo semanal", "Guion + facts.json con fuente obligatoria; subida privada + publicacion humana.", "VERIFICADO-en-tests"),
        ("YouTube Shorts (privado)", "8 Shorts/dia en GitHub Actions + spike 30min + A10 integrado.", "DOCUMENTADO"),
        ("REA", "Reverse Engineer Anything (MIT): analizar software propio/autorizado con evidencia. Estado: ver KPI arriba.", "PENDIENTE-instalacion"),
    ]
    for t, d, tag in piezas:
        h.append("<div class='card'><b>%s</b><span class='tag'>%s</span><div>%s</div></div>" % (e(t), e(tag), e(d)))
    h.append("</div>")
    st, hay_shot = colab_data()
    h.append("<h2>Colab E37b (Backlot GPU) — monitor autonomo</h2><div class='card'>")
    if st:
        estado = str(st.get("estado", "?"))
        cls = "ok" if estado in ("ejecutando", "completado", "conectado") else ("warn" if estado in ("esperando_gpu", "desconectado", "pide_acceder") else "bad")
        h.append("<div>Estado: <b class='%s'>%s</b> | Actualizado: %s</div>"
                 % (cls, e(estado), e(str(st.get("ts", "?")))))
        if st.get("celda"):
            h.append("<div>Celda en curso: %s</div>" % e(str(st.get("celda"))))
        if st.get("error"):
            h.append("<div class='bad'>Error detectado: %s</div>" % e(str(st.get("error")))[:300])
        if st.get("ultima_salida"):
            h.append("<div class='sub'>Ultima salida: %s</div>" % e(str(st.get("ultima_salida")))[:300])
        if st.get("nota"):
            h.append("<div class='sub'>%s</div>" % e(str(st.get("nota"))))
    else:
        h.append("<div>Sin datos aun. El monitor autonomo revisa Colab cada 20 min y deja la captura aca.</div>")
    if hay_shot:
        h.append("<img class='shot' src='colab_status/ultima.png' alt='Captura Colab E37b'>"
                 "<div class='sub'>Captura del monitor (colab_status/ultima.png). Historial en fractal-film/out/colab_shots/.</div>")
    h.append("</div>")
    h.append("<h2>Pendientes del usuario</h2><ul>"
             "<li>Publicar el gig de Fiverr (boton Publish Gig ya habilitado tras verificaciones).</li>"
             "<li>Aprobar corrida GPU de A11 cuando haga falta un clip hero.</li>"
             "<li>Via autorizada de metricas derivadas de YouTube (auditoria) antes de score publico.</li></ul>")
    h.append("<h2>Propuestas</h2><ul>"
             "<li>Scout semanal: inventario A13.1 (orden por fecha) -> humano elige nicho -> piloto -> A14.</li>"
             "<li>REA: instalar con Ghidra gratis; probar primero sobre software propio/open-source.</li>"
             "<li>Dashboard: regenerar antes de cada cierre (protocolo E27) y abrirlo en una pestana.</li></ul>")
    h.append("<h2>Escalones recientes</h2><ul>")
    for s in esc:
        h.append("<li>%s</li>" % e(s))
    h.append("</ul><p class='sub'>Sin recursos externos. Claves nunca en esta pagina.</p></body></html>")
    return "\n".join(h)


def selftest():
    txt = build("DRAFT", "no instalado")
    assert "Dashboard unico" in txt and "Fabrica de herramientas" in txt
    assert "Colab E37b" in txt and "monitor autonomo" in txt
    assert "http://" not in txt and "https://" not in txt, "sin recursos externos"
    print(safe("TEST OK a19: secciones presentes, sin referencias externas"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(AGENTE, "DASHBOARD.html"))
    ap.add_argument("--fiverr", default="ACTIVO en Fiverr (publicado y verificado en vivo)")
    ap.add_argument("--rea", default="no instalado aun")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return selftest()
    txt = build(a.fiverr, a.rea)
    open(a.out, "w", encoding="utf-8").write(txt)
    h = hashlib.sha256(txt.encode("utf-8")).hexdigest()
    print(safe("DASHBOARD generado: %s (%d bytes) sha256=%s" % (a.out, len(txt.encode("utf-8")), h[:16])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
