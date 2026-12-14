#!/usr/bin/env python3
"""a24_render_piloto.py - Render del piloto E36 (8-12 min) reusando A23+A22.

Entrada: guion/facts de A23 (out/preproduccion_e36). Render local A22
(zoompan/fundidos/voz por seccion/pad/loudnorm, guardia de disco).
Verificacion contra criterios_calidad.md: duracion en rango, streams,
facts A14 PASS, tamano/disco. NO sube ni publica: revision humana pendiente.
La ruta A11 GPU (clips hero) sigue condicionada a sesion gratuita confirmada.

  --demo  render completo en out/piloto_e36/ + informe_piloto.md
  --test  render minimo 1 seccion sin voz en temp
Creada por la fabrica A15 (E36). Costo USD 0.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def secciones_a22():
    import a23_preproduccion_largo as a23
    return [(tit, nar, []) for tit, _vis, nar, _f in a23.SECCIONES]


def ffprobe_info(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,size:stream=codec_type,codec_name,width,height",
                        "-of", "json", path], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {}


def render_piloto(out_dir):
    import a22_largo_mejorado as a22
    import a21_generador_largo as a21
    destino, info = a22.render(secciones_a22(), out_dir, con_voz=True)
    final = os.path.join(out_dir, "piloto_e36.mp4")
    if os.path.abspath(destino) != os.path.abspath(final):
        shutil.copy(destino, final)
    info = ffprobe_info(final)
    streams = info.get("streams", [])
    has_v = any(s.get("codec_type") == "video" for s in streams)
    has_a = any(s.get("codec_type") == "audio" for s in streams)
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    size = int(float(info.get("format", {}).get("size", 0) or 0))
    # Verificacion de hechos del paquete A23
    import a14_largo_semanal as a14
    pre = os.path.join(os.path.dirname(HERE), "..", "out", "preproduccion_e36")
    pre = os.path.normpath(pre)
    rc_facts = a14.verificar(pre) if os.path.exists(os.path.join(pre, "facts.json")) else -1
    h = hashlib.sha256(open(final, "rb").read()).hexdigest()
    en_rango = 8 * 59 <= dur <= 12 * 61
    txt = ("# Piloto E36 — informe de render\n\n"
           "- Archivo: piloto_e36.mp4 | %.1f s (%.1f min) | 1280x720 H264/AAC: %s/%s\n"
           "- Tamano: %.1f MB | SHA-256: `%s`\n"
           "- Facts A14 (preproduccion): %s\n"
           "- Duracion en rango 8-12 min: %s\n"
           "- Pendiente humano: ver el video COMPLETO (sync/cortes) antes de decidir publicar.\n\n"
           "## Honestidad vs Higgsfield\n"
           "Este piloto es montaje propio (zoompan sobre placas disenadas + clips A11 pendientes): "
           "NO es cine generativo. Superior en: hechos fuenteados, costo USD 0, idioma ES, "
           "reproducibilidad. Inferior en: movimiento/actuacion/lip-sync (eso es A11 GPU).\n"
           % (dur, dur / 60.0, has_v, has_a, size / 1048576.0, h, "PASS" if rc_facts == 0 else "FAIL", en_rango))
    p = os.path.join(out_dir, "informe_piloto.md")
    open(p, "w", encoding="utf-8").write(txt)
    print(safe("PILOTO: %s %.1fs facts_rc=%s informe=%s" % (final, dur, rc_facts, p)))
    return final, has_v and has_a and rc_facts == 0


def selftest():
    import a22_largo_mejorado as a22
    d = tempfile.mkdtemp(prefix="a24test_")
    destino, info = a22.render(secciones_a22()[:2], d, con_voz=False)
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    assert os.path.exists(destino) and dur > 1
    print(safe("TEST OK a24: render minimo %.1fs" % dur))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--out-dir", default=os.path.join("out", "piloto_e36"))
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.demo:
        _f, ok = render_piloto(a.out_dir)
        return 0 if ok else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
