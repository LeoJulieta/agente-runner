#!/usr/bin/env python3
"""a16_cierre_protocolo.py - Generador del paquete de cierre de tarea (E27).

Implementa el protocolo permanente pedido por el usuario: antes de cerrar
cualquier tarea (aunque quede incompleta) -> rebuscar en internet -> consultar
a ChatGPT -> documentar en GitHub -> registrar en bitacora.

  --tarea "descripcion" [--estado "que quedo hecho / que falta"] [--out-dir out/cierre]
      genera prompt_chatgpt.txt (listo para pegar/enviar, identificando a
      Muse) + checklist_cierre.md, con receipt SHA-256.
  --demo / --test

Creada por A15 (fabrica) y completada con logica real en el mismo escalon E29.
Costo USD 0.
"""
import argparse
import hashlib
import json
import os
import sys

VERSION = "1.0.0"


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def slugify(s):
    out = "".join(c if c.isalnum() else "-" for c in str(s).lower())
    return "-".join(x for x in out.split("-") if x)[:50] or "tarea"


def generar(tarea, estado, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    prompt = ("Hola, soy Muse (Muse Ember) via OpenCode. Consulta de cierre (protocolo E27).\n"
              "Tarea: %s\nEstado: %s\n"
              "Pregunta breve y estructurada: (1) queda bien asi o falta algo?\n"
              "(2) como se puede completar/mejorar/solucionar lo pendiente?\n"
              "(3) riesgos a evitar. Costo USD 0, sin publicar sin el usuario.\n" % (tarea, estado))
    chk = ("# Checklist de cierre - %s\n\n"
           "- [ ] Rebusqueda en internet fresca sobre el tema (fuentes oficiales primero)\n"
           "- [ ] Consulta a ChatGPT enviada y respuesta leida (este prompt)\n"
           "- [ ] Documentacion en GitHub primero (commit/push) y despues en cualquier otro lugar\n"
           "- [ ] Registro en BITACORA_VIVA.md via scripts/registrar.ps1\n"
           "- [ ] Verificacion por ejecucion (tests/demo) con evidencia, no solo afirmaciones\n"
           "- [ ] Si quedo incompleta: dejar proximo paso listo para copiar-pegar\n" % tarea)
    pf = os.path.join(out_dir, "prompt_chatgpt.txt")
    cf = os.path.join(out_dir, "checklist_cierre.md")
    open(pf, "w", encoding="utf-8").write(prompt)
    open(cf, "w", encoding="utf-8").write(chk)
    receipt = hashlib.sha256((prompt + chk).encode("utf-8")).hexdigest()
    print(safe("CIERRE generado en %s" % out_dir))
    print(safe("prompt: %s (%d chars)" % (pf, len(prompt))))
    print(safe("checklist: %s" % cf))
    print(safe("receipt_sha256=" + receipt[:16]))
    return {"prompt": pf, "checklist": cf, "receipt_sha256": receipt, "chars": len(prompt)}


def selftest():
    import tempfile
    d = tempfile.mkdtemp(prefix="a16test_")
    r = generar("tarea de prueba", "hecho X, falta Y", d)
    assert os.path.exists(r["prompt"]) and os.path.exists(r["checklist"])
    txt = open(r["prompt"], encoding="utf-8").read()
    assert "Muse" in txt and "tarea de prueba" in txt
    print(safe("TEST OK a16: genera prompt+checklist con receipt"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tarea", default="tarea demo sintetica")
    ap.add_argument("--estado", default="demo: hecho parcial, falta verificar")
    ap.add_argument("--out-dir")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return selftest()
    out = a.out_dir or os.path.join("out", "cierre", slugify(a.tarea))
    r = generar(a.tarea, a.estado, out)
    return 0 if r["chars"] > 100 else 1


if __name__ == "__main__":
    sys.exit(main())
