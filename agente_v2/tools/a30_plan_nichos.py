#!/usr/bin/env python3
"""a30_plan_nichos.py - Plan de nichos recientes (scout A13 -> accion).

Lee los inventarios recientes del scout (out/nicho_scout/*.json con la
clave reciente, orden por fecha) y convierte los videos que YA estallaron
en poco tiempo en propuestas de contenido ORIGINAL (nunca copiar el
video: se toma la senal del tema y se crea un angulo propio, verificado
con fuentes). Cada propuesta mapea a un formato del motor a29:
Short con voz (hook A10) o video largo con voz (Remotion + guion).

  python a30_plan_nichos.py [--test]
Salida: agente_v2/PLAN_NICHOS_RECIENTES.md. Costo USD 0.
"""
import argparse
import glob
import json
import os

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
AGENTE = os.path.dirname(HERE)
ROOT = os.path.dirname(AGENTE)
SCOUT = os.path.join(ROOT, "out", "nicho_scout")

ANGULOS = [
    ("paso_a_paso", "Tutorial paso a paso con un error comun y su solucion en vivo"),
    ("mito_realidad", "Mito vs realidad: que dice la gente vs lo que pasa de verdad"),
    ("lista5", "Lista de 5 puntos con ejemplo visual propio por punto"),
    ("antes_despues", "Antes/despues: mostrar el problema y el resultado final"),
    ("comparativa", "Comparativa honesta de 2 opciones con criterio medible"),
]


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def cargar_inventarios(base=SCOUT):
    invs = []
    for p in sorted(glob.glob(os.path.join(base, "*_date_inventario.json"))):
        try:
            j = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        cands = []
        for c in j.get("candidates", []):
            views = c.get("views_api") or c.get("views") or 0
            dias = c.get("days_ago")
            try:
                views = float(views)
            except Exception:
                views = 0.0
            if views <= 0:
                continue
            vel = views / max(float(dias or 1), 0.5)  # vistas por dia
            subs = c.get("subscribers_api") or 0
            ratio = (views / float(subs)) if subs else 0.0
            cands.append({"title": str(c.get("title", ""))[:120],
                          "channel": str(c.get("channel", "")),
                          "views": views, "dias": dias,
                          "vel": vel, "ratio": ratio})
        cands.sort(key=lambda x: x["vel"], reverse=True)
        if cands:
            invs.append({"niche": str(j.get("niche", os.path.basename(p))),
                         "candidates": cands})
    return invs


def formato_sugerido(c):
    if (c["dias"] is not None and float(c["dias"]) <= 3) or c["vel"] >= 5000:
        return "short_voz (hook A10 + voz + subs quemados)"
    return "largo_voz (Remotion 1080p + guion con voz)"


def build_md(invs):
    L = ["# Plan de nichos recientes (scout A13 -> contenido original)",
         "",
         "Senal detectada: videos que explotaron RAPIDO (vistas/dia).",
         "Regla: NUNCA copiar el video ajeno. Se toma el TEMA y se crea un",
         "angulo propio con fuentes verificadas (verificacion de hechos).",
         "Uso interno de investigacion (cumplimiento E29b). Costo USD 0.",
         ""]
    if not invs:
        L.append("Sin inventarios recientes con vistas todavia.")
    for inv in invs:
        L.append("## Nicho: %s" % inv["niche"])
        L.append("")
        for i, c in enumerate(inv["candidates"][:8]):
            ang = ANGULOS[i % len(ANGULOS)]
            dias_txt = ("%.1f d" % float(c["dias"])) if c["dias"] is not None else "?"
            L.append("### %d. %s" % (i + 1, c["title"]))
            L.append("- Canal de la senal: %s | vistas: %.0f en %s (%.0f/dia)"
                     % (c["channel"], c["views"], dias_txt, c["vel"]))
            L.append("- Angulo ORIGINAL propuesto [%s]: %s"
                     % (ang[0], ang[1]))
            L.append("- Formato editor: %s" % formato_sugerido(c))
            L.append("- Guion: escribir 3 hechos verificables con fuente; "
                     "NO reutilizar titulos ni clips del video original.")
            L.append("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    invs = cargar_inventarios()
    md = build_md(invs)
    out = os.path.join(AGENTE, "PLAN_NICHOS_RECIENTES.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(md)
    print(safe("PLAN nichos: %d nichos -> %s (%d bytes)"
               % (len(invs), out, len(md.encode("utf-8")))))
    if a.test:
        assert os.path.isfile(out)
        assert "Angulo ORIGINAL" in md
        print(safe("TEST OK a30: plan generado y verificado"))
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
