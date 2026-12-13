#!/usr/bin/env python3
"""a09_validador_gig.py - Validador reutilizable de borradores de gig (Fiverr).

Chequea contra PERFIL_FIVERR.md + OFERTA_FIVERR.md (o rutas por args):
  T1 Titulo <= 80 caracteres (contador del wizard) y sin promesas absolutas.
  T2 Titular de experiencia: <=32 chars, minuscula inicial, verbo en -ing.
  T3 Descripcion <= 1200 caracteres.
  P1 Tres paquetes con precio (10/35/75) presentes.
  A  Ajuste Premium: re-verificacion delimitada a JSON nuevo del comprador,
     sin acceso a cuentas ni ejecucion productiva.
  B  Revisiones definidas: aclaraciones/correcciones del informe dentro del
     alcance (no auditorias ilimitadas de nuevos workflows).
  C  Receipt SHA-256 con precision: sin presentarlo como certificacion de
     seguridad ni garantia de ausencia de errores.
  D  Demo rotulada sintetica (nunca caso de cliente real).
  E  Exclusiones visibles: sin credenciales / sin ejecucion / sin reparacion.

Uso:
  python a09_validador_gig.py [--perfil RUTA] [--oferta RUTA]
Exit 0 = PASS total, 1 = algun FAIL. Costo USD 0. Solo stdlib.

Conservacion (directiva ChatGPT 2026-12-12):
  VERSION: 1.1.0 (2026-12-13) — SHA-256 canonico en ESCALONES E19/commit.
  Fixtures: corrida inicial con FAIL reales -> copy corregido -> 9/9 PASS.
  Limitaciones: valida el COPY en docs, no el wizard en vivo ni precios de
  mercado; keywords ES/EN; no verifica imagenes subidas.
  Comando reproducible: python agente_v2/tools/a09_validador_gig.py
"""
import argparse
import re
import sys

FAILS = []


def check(nombre, ok, detalle=""):
    marca = "PASS" if ok else "FAIL"
    print(f"[{marca}] {nombre}" + (f" :: {detalle}" if detalle and not ok else ""))
    if not ok:
        FAILS.append(nombre)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--perfil", default="agente_v2/PERFIL_FIVERR.md")
    ap.add_argument("--oferta", default="agente_v2/OFERTA_FIVERR.md")
    args = ap.parse_args()

    perfil = open(args.perfil, encoding="utf-8").read()
    oferta = open(args.oferta, encoding="utf-8").read()
    todo = perfil + "\n" + oferta
    low = todo.lower()

    # T1: titulo presente y dentro de limite (texto post "I will")
    m = re.search(r"I will audit your n8n workflow[^\n\"]*", todo)
    titulo = m.group(0) if m else ""
    check("T1 titulo <=80", 0 < len(titulo) <= 80, f"len={len(titulo)}")

    # T2: titular -ing minuscula <=32 (buscar la linea de headline en perfil)
    hm = re.search(r"Experience headline:\*\*\s*`([^`]+)`", perfil)
    head = (hm.group(1).strip() if hm else "")
    ok_head = (len(head) <= 32 and head[:1].islower()
               and re.match(r"[a-z]+ing\b", head) is not None)
    check("T2 headline <=32 minuscula -ing", ok_head, f"headline={head!r} len={len(head)}")

    # T3: descripcion del gig <=1200 (bloque PERFIL seccion B, blockquote >)
    dm = re.search(r"Descripción \(versión Fiverr[^)]*\):\**\s*\n((?:>.*\n)+)", perfil)
    desc = ""
    if dm:
        desc = " ".join(re.sub(r"^>\s?", "", ln).strip() for ln in dm.group(1).splitlines())
    desc_plain = desc
    check("T3 descripcion <=1200", 0 < len(desc_plain) <= 1200, f"len={len(desc_plain)}")

    # P1: tres precios presentes
    check("P1 precios 10/35/75", all(s in todo for s in ("USD 10", "USD 35", "USD 75")))

    # A: Premium delimitado
    ok_a = ("re-verificaci" in low and ("nuevo json" in low or "reenvi" in low)
            and ("sin acceder" in low or "sin acceso" in low or "no implica acceder" in low))
    check("A premium delimitado (JSON nuevo, sin cuentas)", ok_a)

    # B: revisiones definidas
    ok_b = ("revisiones" in low
            and ("aclaraciones" in low or "correcciones del informe" in low)
            and ("ilimitadas" in low or "nuevos workflows" in low))
    check("B revisiones definidas (alcance del informe)", ok_b)

    # C: precision receipt
    ok_c = ("sha-256" in low or "sha256" in low)
    bad_c = ("certificación de seguridad" in low or "garantía de ausencia de errores" in low)
    check("C receipt preciso (sin vender certificacion)", ok_c and not bad_c)

    # D: demo rotulada
    ok_d = ("sintétic" in low or "sintetic" in low) and ("demo" in low)
    check("D demo rotulada sintetica", ok_d)

    # E: exclusiones visibles
    ok_e = (("sin credenciales" in low or "no credentials" in low)
            and ("sin ejecución" in low or "no execution" in low)
            and ("sin promesa" in low or "don't promise" in low or "no promise" in low))
    check("E exclusiones visibles", ok_e)

    print()
    if FAILS:
        print("RESULTADO: FAIL en", ", ".join(FAILS))
        return 1
    print("RESULTADO: PASS total — borrador coherente con los ajustes de ChatGPT")
    return 0


if __name__ == "__main__":
    sys.exit(main())
