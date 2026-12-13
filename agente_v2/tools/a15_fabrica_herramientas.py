#!/usr/bin/env python3
"""a15_fabrica_herramientas.py - Fabrica autonoma de herramientas atomicas (A15).

Permite a cualquier agente (sin el modelo principal) crear una herramienta nueva
siguiendo el patron del proyecto, con evidencia verificable:

  --crear a16_nombre --proposito "que hace"   crea tools/<nombre>.py desde plantilla
      segura (stdlib, argparse, safe_print cp1252, --demo, --test, receipt SHA-256),
      corre py_compile + smoke --demo, y la registra en CATALOGO_HERRAMIENTAS.json.
      NO sobrescribe herramientas existentes. Nombre valido: ^a[0-9]{2}_[a-z0-9_]+$
  --listar                                    muestra el catalogo (nombre, proposito, smoke OK)
  --sembrar                                   crea/actualiza el catalogo desde los .py existentes
  --test                                      auto-pruebas (crea dummy en temp, no toca tools/)

Reglas que la plantilla impone (lecciones del proyecto): stdlib salvo excepcion
justificada en el docstring, prints seguros para consola Windows, --test con
valores conocidos, salida con receipt SHA-256 cuando genera artefactos, y el
protocolo de cierre: antes de dar por terminada una tarea, rebuscar en internet
y consultar a ChatGPT (ver ESCALONES E27).

Costo USD 0. Uso: python a15_fabrica_herramientas.py --crear a16_ejemplo --proposito "..."
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(HERE, "..", "CATALOGO_HERRAMIENTAS.json")
NAME_RE = re.compile(r"^a[0-9]{2}_[a-z0-9_]+$")

TEMPLATE = '''#!/usr/bin/env python3
"""{{NAME}}.py - {{PURPOSE}}

Creada por a15_fabrica_herramientas (patron atomico del proyecto).
Protocolo de cierre obligatorio: antes de terminar cualquier tarea,
rebuscar en internet y consultar a ChatGPT (ESCALONES E27).
"""
import argparse
import hashlib
import json
import os
import sys

VERSION = "1.0.0"


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def trabajo_demo():
    """TODO: implementar el trabajo real de la herramienta (stdlib primero)."""
    return {"demo": True, "resultado": "ejemplo"}


def selftest():
    r = trabajo_demo()
    assert r["demo"] is True
    print(safe("TEST OK {{NAME}}"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.demo:
        r = trabajo_demo()
        r["receipt_sha256"] = hashlib.sha256(
            json.dumps(r, sort_keys=True).encode("utf-8")).hexdigest()
        print(safe("DEMO {{NAME}}: " + json.dumps(r, ensure_ascii=False)[:300]))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
'''


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def load_catalog():
    if os.path.exists(CATALOG):
        try:
            return json.load(open(CATALOG, encoding="utf-8"))
        except Exception:
            return []
    return []


def save_catalog(cat):
    json.dump(cat, open(CATALOG, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def smoke(path):
    c = subprocess.run([sys.executable, "-m", "py_compile", path], capture_output=True, text=True)
    if c.returncode != 0:
        return False, "py_compile: " + (c.stderr or "")[:200]
    d = subprocess.run([sys.executable, path, "--demo"], capture_output=True, text=True, timeout=60)
    if d.returncode != 0:
        return False, (d.stdout or d.stderr or "")[:200].strip()
    # Regresion minima (pedido ChatGPT E29): el --test de la herramienta tambien debe pasar.
    t = subprocess.run([sys.executable, path, "--test"], capture_output=True, text=True, timeout=60)
    return t.returncode == 0, ((d.stdout or "") + (t.stdout or "")).strip()[:200]


def seed_existing():
    cat = {e["name"]: e for e in load_catalog()}
    for fn in sorted(os.listdir(HERE)):
        if fn.endswith(".py") and fn not in ("a15_fabrica_herramientas.py",):
            name = fn[:-3]
            if name not in cat:
                p = os.path.join(HERE, fn)
                cat[name] = {"name": name, "path": "agente_v2/tools/" + fn,
                             "purpose": "(sembrado desde archivo existente)",
                             "sha256": sha256_file(p), "smoke_ok": None,
                             "created": time.strftime("%Y-%m-%d")}
    out = sorted(cat.values(), key=lambda e: e["name"])
    save_catalog(out)
    print(safe("CATALOGO sembrado: %d herramientas en %s" % (len(out), os.path.basename(CATALOG))))
    return out


def crear(nombre, proposito, tools_dir=HERE):
    if not NAME_RE.match(nombre):
        print(safe("NOMBRE INVALIDO: usar patron aNN_nombre_en_snake (ej a16_mi_herramienta)"))
        return 2
    dest = os.path.join(tools_dir, nombre + ".py")
    if os.path.exists(dest):
        print(safe("YA EXISTE (no se sobrescribe): " + dest))
        return 2
    src = TEMPLATE.replace("{{NAME}}", nombre).replace("{{PURPOSE}}", proposito)
    open(dest, "w", encoding="utf-8", newline="\n").write(src)
    ok, detalle = smoke(dest)
    cat = load_catalog()
    entry = {"name": nombre, "path": "agente_v2/tools/" + nombre + ".py",
             "purpose": proposito, "sha256": sha256_file(dest),
             "smoke_ok": bool(ok), "created": time.strftime("%Y-%m-%d")}
    cat = [e for e in cat if e["name"] != nombre] + [entry]
    if os.path.abspath(tools_dir) == os.path.abspath(HERE):
        save_catalog(sorted(cat, key=lambda e: e["name"]))
    print(safe("CREADA %s smoke_ok=%s | %s" % (dest, ok, detalle[:120])))
    return 0 if ok else 1


def listar():
    cat = load_catalog()
    if not cat:
        cat = seed_existing()
    for e in cat:
        print(safe("- %s | smoke=%s | %s" % (e["name"], e.get("smoke_ok"), str(e.get("purpose", ""))[:70])))
    print(safe("total: %d herramientas" % len(cat)))
    return 0


def selftest():
    global CATALOG
    tmp = tempfile.mkdtemp(prefix="a15test_")
    tools_dir = os.path.join(tmp, "tools")
    os.makedirs(tools_dir)
    orig = CATALOG
    CATALOG = os.path.join(tmp, "CATALOGO_HERRAMIENTAS.json")
    try:
        assert crear("a99_dummy_prueba", "dummy de test", tools_dir) == 0
        assert os.path.exists(os.path.join(tools_dir, "a99_dummy_prueba.py"))
        assert crear("a99_dummy_prueba", "duplicado", tools_dir) == 2
        assert crear("NombreMalo", "x", tools_dir) == 2
        print(safe("TEST OK a15: crea+smoke, rechaza duplicado y nombre invalido"))
        return 0
    finally:
        CATALOG = orig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--crear", help="nombre patron aNN_snake")
    ap.add_argument("--proposito", default="")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--sembrar", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.sembrar:
        seed_existing()
        return 0
    if a.listar:
        return listar()
    if a.crear:
        if not a.proposito:
            print(safe("FALTA --proposito: describa en una frase que hace la herramienta"))
            return 2
        return crear(a.crear, a.proposito)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
