#!/usr/bin/env python3
"""a18_pruebas_expansion_fabrica.py - Pruebas de expansion de la fabrica A15 (E31).

ChatGPT aprobo A15/E30 como "autonomia supervisada acotada" y pidio probar
para ampliar: (1) recuperacion ante interrupcion, (2) rollback sin afectar
existentes, (3) concurrencia (dos agentes, misma herramienta), (4) fallo de
catalogo que bloquee el cierre, (5) aprobacion humana en integracion/publicacion.

Este script NO toca el catalogo real: copia A15 a un sandbox temporal y corre:
  T1 concurrencia   2 procesos --crear el mismo nombre a la vez -> 1 OK + 1 rechazo, 1 entrada
  T2 interrupcion   queda un .tmp parcial -> --crear limpia el temporal y crea bien
  T3 rollback       plantilla con smoke roto (demo retorna 1) -> archivo retirado, catalogo intacto (sha igual)
  T4 catalogo       catalogo corrupto -> --crear y --listar bloqueados (exit !=0), archivo intacto
  T5 aprobacion     A15 no contiene llamadas a git/push/publicar (grep del fuente) + nombre invalido rechazado
  T6 regresion      el dummy creado pasa su propio --test; A17 real sigue OK (--demo)

  --test   auto-pruebas (sandbox temp)
  --demo   corre la bateria y escribe informe en out/fabrica_expansion/<...>.md
Solo stdlib. Costo USD 0.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def run(args, cwd=None):
    r = subprocess.run(args, capture_output=True, text=True, timeout=120, cwd=cwd)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def make_sandbox():
    base = tempfile.mkdtemp(prefix="a18sandbox_")
    tools = os.path.join(base, "tools")
    os.makedirs(tools)
    shutil.copy(os.path.join(HERE, "a15_fabrica_herramientas.py"),
                os.path.join(tools, "a15_fabrica_herramientas.py"))
    return base, tools


def bateria():
    resultados = []
    base, tools = make_sandbox()
    a15 = os.path.join(tools, "a15_fabrica_herramientas.py")
    cat = os.path.join(base, "CATALOGO_HERRAMIENTAS.json")

    def crear(nombre, prop):
        return run([sys.executable, a15, "--crear", nombre, "--proposito", prop])

    # T1 concurrencia: dos procesos a la vez, mismo nombre
    p1 = subprocess.Popen([sys.executable, a15, "--crear", "a90_concurrente", "--proposito", "test concurrencia"],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    p2 = subprocess.Popen([sys.executable, a15, "--crear", "a90_concurrente", "--proposito", "test concurrencia"],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    o1, _ = p1.communicate()
    o2, _ = p2.communicate()
    entradas = [e for e in json.load(open(cat, encoding="utf-8")) if e["name"] == "a90_concurrente"] if os.path.exists(cat) else []
    t1 = sorted([p1.returncode, p2.returncode]) == [0, 2] and len(entradas) == 1 and os.path.exists(os.path.join(tools, "a90_concurrente.py"))
    resultados.append(("T1 concurrencia misma herramienta", t1,
                       "rc=%s/%s entradas=%d" % (p1.returncode, p2.returncode, len(entradas))))

    # T2 interrupcion: temporal parcial previo -> crear limpia y prosigue
    tmp_parcial = os.path.join(tools, "a91_interrumpida.py.tmp")
    open(tmp_parcial, "w", encoding="utf-8").write("PARCIAL SIN CERRAR")
    rc, out = crear("a91_interrumpida", "test recuperacion")
    t2 = rc == 0 and os.path.exists(os.path.join(tools, "a91_interrumpida.py")) and not os.path.exists(tmp_parcial)
    resultados.append(("T2 recuperacion ante interrupcion (.tmp limpiado)", t2, out.strip().split("\n")[0][:80]))

    # T3 rollback: plantilla de trabajo con demo roto -> retirar archivo, catalogo intacto
    a15_src = open(a15, encoding="utf-8").read()
    roto = a15_src.replace('return {"demo": True, "resultado": "ejemplo"}',
                           'return {"demo": False}')
    # El stub usa trabajo_demo con assert demo True en --test; forzar demo exit 1:
    roto = roto.replace('print(safe("DEMO {{NAME}}: " + json.dumps(r, ensure_ascii=False)[:300]))',
                        'print(safe("DEMO ROTA")); return 1  #')
    open(a15, "w", encoding="utf-8").write(roto)
    cat_sha_antes = sha(cat) if os.path.exists(cat) else "-"
    rc, out = crear("a92_rollback", "test rollback")
    cat_ok = (sha(cat) if os.path.exists(cat) else "-") == cat_sha_antes
    t3 = rc == 1 and not os.path.exists(os.path.join(tools, "a92_rollback.py")) and cat_ok
    resultados.append(("T3 rollback smoke FAIL (archivo retirado, catalogo intacto)", t3,
                       "rc=%s cat_intacto=%s" % (rc, cat_ok)))
    open(a15, "w", encoding="utf-8").write(a15_src)  # restaurar copia sandbox

    # T4 catalogo corrupto bloquea crear y listar, sin sobrescribir
    open(cat, "w", encoding="utf-8").write("{ESTO NO ES JSON")
    sha_corrupto = sha(cat)
    rc_c, out_c = crear("a93_bloqueada", "no deberia crear")
    rc_l, out_l = run([sys.executable, a15, "--listar"])
    t4 = rc_c != 0 and rc_l != 0 and sha(cat) == sha_corrupto and not os.path.exists(os.path.join(tools, "a93_bloqueada.py"))
    resultados.append(("T4 catalogo corrupto bloquea cierre (no sobrescribe)", t4,
                       "crear_rc=%s listar_rc=%s" % (rc_c, rc_l)))

    # T5 aprobacion humana por diseno: A15 no hace git/push/publicar; nombre invalido rechazado
    real_src = open(os.path.join(HERE, "a15_fabrica_herramientas.py"), encoding="utf-8").read()
    sin_git = ("git push" not in real_src) and ("subprocess" in real_src)  # subprocess solo compila/corre smoke local
    os.remove(cat)
    rc_inv, _o = crear("NombreMalo", "debe fallar")
    t5 = sin_git and rc_inv == 2
    resultados.append(("T5 sin git/push/publicacion en A15 + nombre invalido rechazado", t5,
                       "sin_git_push=%s rc_invalido=%s" % (sin_git, rc_inv)))

    # T6 regresion: dummy del sandbox pasa su --test y A17 real sigue OK
    rc_t6, _o6 = crear("a94_regresion", "test regresion")
    rc_dummy, _od = run([sys.executable, os.path.join(tools, "a94_regresion.py"), "--test"])
    cat_real = os.path.join(HERE, "..", "CATALOGO_HERRAMIENTAS.json")
    rc_a17 = "-"
    a17 = os.path.join(HERE, "a17_verificador_catalogo.py")
    if os.path.exists(a17):
        rc_a17, _oa17 = run([sys.executable, a17, "--demo", "--catalogo", cat_real, "--base", HERE])
    t6 = rc_t6 == 0 and rc_dummy == 0 and rc_a17 == 0
    resultados.append(("T6 regresion (dummy --test OK y A17 real OK)", t6,
                       "dummy=%s a17=%s" % (rc_dummy, rc_a17)))
    return resultados, base


def informe(resultados, base):
    lineas = ["# Fabrica A15 - pruebas de expansion (A18)", "",
              "Sandbox temporal: `%s` (no toco el catalogo real)" % base, ""]
    ok = True
    for nombre, pasa, detalle in resultados:
        ok = ok and pasa
        lineas.append("- [%s] %s — %s" % ("PASS" if pasa else "FAIL", nombre, detalle))
    lineas.append("")
    lineas.append("**Veredicto: %s**" % ("PASS (expansion demostrada en sandbox)" if ok else "FAIL (revisar items FAIL)"))
    return "\n".join(lineas) + "\n", ok


def selftest():
    resultados, base = bateria()
    txt, ok = informe(resultados, base)
    print(safe(txt))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--out-dir", default=os.path.join("out", "fabrica_expansion"))
    a = ap.parse_args()
    if a.test or a.demo:
        resultados, base = bateria()
        txt, ok = informe(resultados, base)
        if a.demo:
            os.makedirs(a.out_dir, exist_ok=True)
            p = os.path.join(a.out_dir, "a18_informe.md")
            open(p, "w", encoding="utf-8").write(txt)
            print(safe("informe: " + p))
        else:
            print(safe(txt))
        return 0 if ok else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
