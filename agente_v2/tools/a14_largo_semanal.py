#!/usr/bin/env python3
"""a14_largo_semanal.py - Paquete de video LARGO semanal (escalon A14).

Genera el paquete completo a partir de un Short ganador (o tema):
  guion.md     estructura hook 0-90s / promesa / secciones desde facts / CTA
  facts.json   cada afirmacion con fuente obligatoria (gate anti-invencion)
  post.md      titulo/descripcion/tags/comentario fijado (borrador)
  checklist.md gates humanos: hechos verificados, ver el video entero,
               subida PRIVADA, publicacion humana (este script NUNCA publica)

  --crear --tema "..." --short-ganador "..." [--facts facts.json] --out-dir out/largo/<slug>
  --verify <carpeta>   exit 0 solo si TODOS los hechos tienen fuente y verified=true
  --demo               fixture SINTETICA (verificacion debe FALLAR: hechos sin verificar)
  --test               auto-pruebas

Costo USD 0. La publicacion en YouTube es siempre decision humana del usuario.
"""
import argparse
import hashlib
import json
import os
import re
import sys

VERSION = "1.0.0"


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def slugify(s):
    out = "".join(c if c.isalnum() else "-" for c in str(s).lower())
    return "-".join(x for x in out.split("-") if x)[:60] or "largo"


def crear(tema, short_ganador, facts, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    claims = facts or [
        {"claim": "AFIRMACION 1 del tema (reemplazar)", "source_url": "", "verified": False},
        {"claim": "AFIRMACION 2 del tema (reemplazar)", "source_url": "", "verified": False},
    ]
    data = {"topic": tema, "based_on_short": short_ganador or "",
            "claims": claims, "gate": "ningun claim sin source_url puede pasar a guion final"}
    fj = os.path.join(out_dir, "facts.json")
    json.dump(data, open(fj, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    secciones = "\n".join("- Seccion %d: derivada de '%s' [fuente: %s]"
                          % (i + 1, c.get("claim", "?")[:60], c.get("source_url") or "SIN FUENTE")
                          for i, c in enumerate(claims))
    guion = ("# Guion largo - %s\n\nBasado en el Short: %s\n\n## Hook (0-90s)\n"
             "Primera frase = la afirmacion mas fuerte y verificable en facts.json.\n"
             "Mostrar el resultado antes de explicar (prueba en pantalla).\n\n"
             "## Promesa (90s-3min)\nQue va a aprender/se llevar el espectador y por que\n"
             "este video y no otro (evidencia: el Short ganador ya lo valido).\n\n"
             "## Secciones (una idea por seccion, cada cifra con fuente)\n%s\n\n"
             "## Cierre + CTA\nResumen de 3 bullets + accion concreta unica "
             "(suscribirse / servicio / siguiente video).\n" % (tema, short_ganador or "n/a", secciones))
    open(os.path.join(out_dir, "guion.md"), "w", encoding="utf-8").write(guion)
    post = ("# Post (borrador - publicar manualmente)\n\nTitulo: %s\n\nDescripcion: ver guion.md\n"
            "Capitulos: timestamps desde el guion.\nTags: (completar con A13)\n"
            "Comentario fijado: pregunta concreta para comentarios.\n" % tema)
    open(os.path.join(out_dir, "post.md"), "w", encoding="utf-8").write(post)
    chk = ("# Checklist de gates (todos obligatorios)\n"
           "- [ ] facts.json: cada claim con source_url real y verified=true\n"
           "- [ ] Guion: ninguna cifra sin fuente en facts.json\n"
           "- [ ] Render revisado COMPLETO por humano (no solo miniaturas)\n"
           "- [ ] Subida a YouTube en PRIVADO primero\n"
           "- [ ] Publicacion: clic humano del usuario (este paquete no publica)\n"
           "- [ ] Registrar resultado a T+7d (vistas/retencion) en la bitacora del canal\n")
    open(os.path.join(out_dir, "checklist.md"), "w", encoding="utf-8").write(chk)
    print(safe("PAQUETE LARGO creado: " + out_dir))
    print(safe("facts.json con %d claims (gate: verificar con --verify)" % len(claims)))
    return out_dir


def verificar(out_dir):
    fj = os.path.join(out_dir, "facts.json")
    if not os.path.exists(fj):
        print(safe("VERIFY FAIL: falta facts.json en " + out_dir))
        return 1
    data = json.load(open(fj, encoding="utf-8"))
    claims = data.get("claims", [])
    bad = [c for c in claims if not c.get("verified") or not re.match(r"https?://", c.get("source_url", ""))]
    files_ok = all(os.path.exists(os.path.join(out_dir, f)) for f in ("guion.md", "post.md", "checklist.md"))
    print(safe("VERIFY claims=%d sin_verificar_o_sin_fuente=%d archivos=%s" % (len(claims), len(bad), files_ok)))
    if bad or not files_ok or not claims:
        print(safe("VERIFY RESULTADO: FAIL (gate de hechos - completar fuentes y verified=true)"))
        return 1
    h = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    print(safe("VERIFY RESULTADO: PASS sha256=" + h[:16]))
    return 0


def selftest():
    import tempfile
    d = tempfile.mkdtemp(prefix="a14test_")
    crear("tema de prueba", "short demo", None, d)
    assert verificar(d) == 1, "fixture sin verificar debe FAIL"
    json.dump({"topic": "t", "claims": [{"claim": "x", "source_url": "https://example.com/fuente", "verified": True}]},
              open(os.path.join(d, "facts.json"), "w", encoding="utf-8"))
    assert verificar(d) == 0, "con fuente verificada debe PASS"
    print(safe("TEST OK a14: gate FAIL sin fuentes / PASS con fuentes verificadas"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tema")
    ap.add_argument("--short-ganador", default="")
    ap.add_argument("--facts")
    ap.add_argument("--out-dir")
    ap.add_argument("--verify")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.verify:
        return verificar(a.verify)
    if a.demo:
        out = a.out_dir or os.path.join("out", "largo", "demo-sintetico")
        crear("tema demo sintetica", "short demo (sintetico)", None, out)
        print(safe("demo creada; --verify debe dar FAIL (correcto: gate activo)"))
        return 0
    if a.tema:
        facts = None
        if a.facts:
            facts = json.load(open(a.facts, encoding="utf-8"))
            if isinstance(facts, dict):
                facts = facts.get("claims", [])
        out = a.out_dir or os.path.join("out", "largo", slugify(a.tema))
        crear(a.tema, a.short_ganador, facts, out)
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
