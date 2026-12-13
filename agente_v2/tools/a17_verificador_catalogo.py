#!/usr/bin/env python3
"""a17_verificador_catalogo.py - Verifica integridad del catalogo: compara sha256 registrado vs archivo real y reporta drift.

Lee CATALOGO_HERRAMIENTAS.json, recalcula el SHA-256 de cada archivo
registrado y reporta OK, DRIFT (el contenido cambio) o MISSING (falta
el archivo). Exit 0 si todo coincide, 1 si hay drift, faltante o error
de lectura del catalogo. Solo stdlib, prints seguros para consola
Windows (cp1252), nunca modifica el catalogo ni los archivos.

  (sin args) / --demo      verifica el catalogo real (o --catalogo dado)
  --test                   crea un caso temporal: limpio exit 0, drift
                           intencional exit 1, faltante exit 1
  --catalogo RUTA          catalogo alternativo (para pruebas aisladas)
  --base RUTA              base para resolver rutas relativas del catalogo

Creada por A15 (fabrica) y completada con logica real en el mismo ciclo.
Costo USD 0.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CATALOG = os.path.normpath(os.path.join(HERE, "..", "CATALOGO_HERRAMIENTAS.json"))
PROJECT_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_path(entry_path, base_dir):
    if os.path.isabs(entry_path):
        return entry_path
    candidates = []
    if base_dir:
        candidates.append(os.path.join(base_dir, entry_path))
    candidates.append(os.path.join(PROJECT_ROOT, entry_path))
    candidates.append(os.path.join(HERE, os.path.basename(entry_path)))
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]


def verificar(catalog_path, base_dir=None):
    """Compara sha256 registrado vs real. Devuelve dict con veredicto."""
    result = {"catalogo": catalog_path, "total": 0, "ok": 0,
              "drift": [], "missing": [], "detalle": []}
    try:
        with open(catalog_path, encoding="utf-8") as f:
            catalog = json.load(f)
    except Exception as e:
        result["error"] = "no se pudo leer el catalogo: %s" % e
        result["veredicto"] = "ERROR"
        return result
    if not isinstance(catalog, list):
        result["error"] = "el catalogo no es una lista JSON"
        result["veredicto"] = "ERROR"
        return result
    for entry in catalog:
        name = str(entry.get("name", "?"))
        rel = str(entry.get("path", ""))
        expected = str(entry.get("sha256", "")).lower()
        full = resolve_path(rel, base_dir)
        result["total"] += 1
        if not os.path.exists(full):
            result["missing"].append(name)
            result["detalle"].append((name, "MISSING", expected, ""))
            continue
        try:
            actual = sha256_file(full)
        except Exception as e:
            result["drift"].append(name)
            result["detalle"].append((name, "DRIFT", expected, "error: %s" % e))
            continue
        if actual.lower() == expected:
            result["ok"] += 1
            result["detalle"].append((name, "OK", expected, actual))
        else:
            result["drift"].append(name)
            result["detalle"].append((name, "DRIFT", expected, actual))
    result["veredicto"] = "OK" if not result["drift"] and not result["missing"] else "DRIFT"
    return result


def imprimir(result, etiqueta="VERIFICACION"):
    print(safe("%s catalogo=%s total=%d ok=%d drift=%d missing=%d veredicto=%s" % (
        etiqueta, os.path.basename(str(result.get("catalogo", ""))),
        result.get("total", 0), result.get("ok", 0),
        len(result.get("drift", [])), len(result.get("missing", [])),
        result.get("veredicto", "?"))))
    if result.get("error"):
        print(safe("ERROR: " + str(result["error"])[:300]))
    for name, estado, expected, actual in result.get("detalle", []):
        if estado == "OK":
            print(safe("- %s | OK | %s" % (name, expected[:12])))
        elif estado == "MISSING":
            print(safe("- %s | MISSING esperado=%s" % (name, expected[:12])))
        else:
            print(safe("- %s | DRIFT esperado=%s actual=%s" % (name, expected[:12], str(actual)[:12])))


def correr_verificacion(catalog_path, base_dir):
    """Invoca a este mismo script en modo verificacion (para --test)."""
    cmd = [sys.executable, os.path.abspath(__file__),
           "--catalogo", catalog_path]
    if base_dir:
        cmd += ["--base", base_dir]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


def selftest():
    tmp = tempfile.mkdtemp(prefix="a17test_")
    try:
        tool = os.path.join(tmp, "herramienta_demo.py")
        content_clean = b"# demo a17\nprint('hola')\n"
        with open(tool, "wb") as f:
            f.write(content_clean)
        sha = hashlib.sha256(content_clean).hexdigest()
        catalog = [{"name": "herramienta_demo", "path": "herramienta_demo.py",
                    "purpose": "demo temporal a17", "sha256": sha,
                    "smoke_ok": True, "created": "2026-12-13"}]
        cat_path = os.path.join(tmp, "CATALOGO_demo.json")
        with open(cat_path, "w", encoding="utf-8") as f:
            json.dump(catalog, f)

        r_clean = correr_verificacion(cat_path, tmp)
        assert r_clean.returncode == 0, "caso limpio: esperado exit 0, hubo %s: %s" % (
            r_clean.returncode, (r_clean.stdout or r_clean.stderr)[:200])

        with open(tool, "ab") as f:
            f.write(b"# drift intencional\n")
        r_drift = correr_verificacion(cat_path, tmp)
        assert r_drift.returncode == 1, "caso drift: esperado exit 1, hubo %s" % r_drift.returncode
        assert "DRIFT" in (r_drift.stdout or ""), "caso drift: la salida debe decir DRIFT"

        os.remove(tool)
        r_missing = correr_verificacion(cat_path, tmp)
        assert r_missing.returncode == 1, "caso faltante: esperado exit 1, hubo %s" % r_missing.returncode
        assert "MISSING" in (r_missing.stdout or ""), "caso faltante: la salida debe decir MISSING"

        with open(tool, "wb") as f:
            f.write(content_clean)
        r_ok2 = correr_verificacion(cat_path, tmp)
        assert r_ok2.returncode == 0, "regresion limpio: esperado exit 0, hubo %s" % r_ok2.returncode

        print(safe("TEST OK a17_verificador_catalogo: limpio=0 drift=1 missing=1 regresion=0"))
        return 0
    except Exception as e:
        print(safe("TEST FAIL a17_verificador_catalogo: %s" % str(e)[:300]))
        return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true",
                    help="verifica el catalogo real y reporta OK/DRIFT")
    ap.add_argument("--test", action="store_true",
                    help="pruebas aisladas en temp (limpio/drift/faltante)")
    ap.add_argument("--catalogo", default=None,
                    help="ruta al catalogo (default: CATALOGO_HERRAMIENTAS.json)")
    ap.add_argument("--base", default=None,
                    help="base para rutas relativas (default: raiz del proyecto)")
    a = ap.parse_args()
    if a.test:
        return selftest()
    catalog = a.catalogo or DEFAULT_CATALOG
    base = a.base or PROJECT_ROOT
    result = verificar(catalog, base)
    imprimir(result, "DEMO" if a.demo else "VERIFICACION")
    return 0 if result.get("veredicto") == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
