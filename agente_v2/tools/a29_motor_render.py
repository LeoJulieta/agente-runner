#!/usr/bin/env python3
"""a29_motor_render.py - Motor de render COMPARTIDO (editor + agentes YouTube).

Una sola fuente de verdad para renderizar, para que el editor interactivo
(a28), el agente de Shorts y el de videos largos produzcan con la MISMA
calidad (motor original Remotion/WebGL 1080p, no slides):

  render_main()  Remotion fractal 1080p45s (o preview 720p15s)
  render_hook()  Hook vertical A10 (texto gancho, movimiento cinematografico)
  generar_voz()  Locucion neural Edge TTS (voz propia consistente, ES/EN)
  generar_srt()  Subtitulos SRT desde el guion (timestamps proporcionales)
  mux_voz()      Mezcla voz sobre musica/video (loop si la voz es mas larga)
  quemar_subs()  Subtitulos quemados con ffmpeg/libass
  sin_audio()    Version sin musica (solo voz o muda)

Fail-soft: si no hay Remotion instalado (p.ej. GitHub Actions), devuelve
None y el llamador usa su pipeline clasico. Sin shell=True.
  python a29_motor_render.py --test
Creada en E47. Costo USD 0.
"""
import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))

VOCES = {
    "es_f": "es-ES-ElviraNeural",
    "es_m": "es-ES-AlvaroNeural",
    "en_f": "en-US-AriaNeural",
    "en_m": "en-US-GuyNeural",
}
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
NPX = shutil.which("npx") or "npx.cmd"


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def _run(cmd, cwd=None, timeout=600):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       timeout=timeout, errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _ok(p, minimo=10000):
    return os.path.isfile(p) and os.path.getsize(p) > minimo


def root_fractal(preferida=None):
    """Raiz del proyecto fractal-film (donde vive Remotion)."""
    if preferida and os.path.isdir(os.path.join(preferida, "src")):
        return preferida
    env = os.environ.get("FRACTAL_FILM_ROOT", "")
    cands = [env,
             os.path.dirname(os.path.dirname(HERE)),          # tools->agente_v2->fractal
             os.path.join(os.path.dirname(HERE), "fractal-film"),
             r"C:\Users\Usuario\Documents\Proyecto predeterminado\fractal-film"]
    for c in cands:
        if c and os.path.isdir(os.path.join(c, "src")) \
                and os.path.isdir(os.path.join(c, "node_modules", "@remotion")):
            return c
    return None


def render_main(disponible_root, out_mp4, preview=False):
    """Render Remotion Main. preview=True: 720p 15s (frames 0-449).
    Devuelve True/False. root=None -> False (fail-soft)."""
    root = root_fractal(disponible_root)
    if not root:
        return False
    cmd = [NPX, "remotion", "render", "src/index.ts", "Main", out_mp4, "--log=error"]
    if preview:
        cmd += ["--scale=0.5", "--frames=0-449"]
    rc, log = _run(cmd, cwd=root, timeout=1800 if preview else 3600)
    if rc != 0 or not _ok(out_mp4):
        raise RuntimeError("remotion render exit=%s: %s" % (rc, log[-300:]))
    return True


def render_hook(texto, preset_visual, segundos, out_mp4, imagen=""):
    a10 = os.path.join(HERE, "a10_hook_builder.py")
    if not os.path.isfile(a10):  # copia en repo del agente de YouTube
        a10 = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "a10_hook_builder.py")
    cmd = [sys.executable, a10, "--texto", texto or "TU NEGOCIO AQUI",
           "--preset", preset_visual, "--segundos", str(segundos),
           "--out", out_mp4]
    if imagen:
        cmd += ["--imagen", imagen]
    rc, log = _run(cmd, timeout=600)
    if rc != 0 or not _ok(out_mp4):
        raise RuntimeError("hook A10 exit=%s: %s" % (rc, log[-300:]))
    return True


def generar_voz(texto, out_mp3, voz_key="es_f"):
    voz = VOCES.get(voz_key, VOCES["es_f"])
    async def _g():
        import edge_tts
        await edge_tts.Communicate(texto, voz).save(out_mp3)
    asyncio.new_event_loop().run_until_complete(_g())
    if not _ok(out_mp3, 1000):
        raise RuntimeError("TTS no genero audio valido")
    return out_mp3


def duracion(path):
    try:
        rc, out = _run([FFPROBE, "-v", "error", "-show_entries",
                        "format=duration", "-of", "json", path], timeout=60)
        return float(json.loads(out)["format"]["duration"])
    except Exception:
        return 0.0


def generar_srt(texto, out_srt, dur_total):
    """Chunks de ~8 palabras con timestamps proporcionales a caracteres."""
    palabras = str(texto or "").split()
    chunks, cur = [], []
    for w in palabras:
        cur.append(w)
        if len(cur) >= 8:
            chunks.append(" ".join(cur)); cur = []
    if cur:
        chunks.append(" ".join(cur))
    if not chunks:
        chunks = [str(texto or "")]
    total_chars = sum(len(c) for c in chunks) or 1
    def ts(s):
        s = max(0.0, s)
        h, rem = divmod(s, 3600); m, sec = divmod(rem, 60)
        return "%02d:%02d:%06.3f" % (h, m, sec)
    t, lines = 0.0, []
    for i, c in enumerate(chunks, 1):
        seg = dur_total * len(c) / total_chars
        lines.append("%d\n%s --> %s\n%s\n" % (i, ts(t), ts(t + seg), c))
        t += seg
    with open(out_srt, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return out_srt


def _tiene_audio(path):
    try:
        rc, out = _run([FFPROBE, "-v", "error", "-select_streams", "a",
                        "-show_entries", "stream=codec_type",
                        "-of", "csv=p=0", path], timeout=60)
        return rc == 0 and "audio" in out
    except Exception:
        return False


def mux_voz(video_in, voz_mp3, out_mp4, musica_baja=True, loop_video=True):
    """Voz sobre el video. musica_baja=True mezcla la musica del video a
    volumen 0.22 bajo la voz; False deja solo la voz. Si la voz dura mas
    que el video, el video se repite en loop."""
    dv = duracion(video_in)
    da = duracion(voz_mp3)
    if musica_baja and not _tiene_audio(video_in):
        musica_baja = False  # video sin musica (p.ej. hook A10): solo voz
    cmd = [FFMPEG, "-y"]
    if loop_video and da > dv > 0:
        cmd += ["-stream_loop", "-1"]
    cmd += ["-i", video_in, "-i", voz_mp3,
            "-map", "0:v:0", "-c:v", "copy"]
    if musica_baja:
        cmd += ["-filter_complex",
                "[0:a]volume=0.22[bg];[1:a]volume=1.0[vo];"
                "[bg][vo]amix=inputs=2:duration=first:normalize=0[a]",
                "-map", "[a]", "-c:a", "aac", "-b:a", "128k", "-shortest"]
    else:
        cmd += ["-map", "1:a:0", "-c:a", "aac", "-b:a", "128k", "-shortest"]
    if loop_video and da > dv > 0:
        cmd += ["-t", "%.2f" % da]
    cmd += [out_mp4]
    rc, log = _run(cmd, timeout=900)
    if rc != 0 or not _ok(out_mp4):
        raise RuntimeError("mux voz exit=%s: %s" % (rc, log[-300:]))
    return out_mp4


def quemar_subs(video_in, srt_path, out_mp4):
    """Quema subtitulos SRT (libass). Usa cwd=dir del srt y nombre simple."""
    base = os.path.basename(srt_path)
    cmd = [FFMPEG, "-y", "-i", os.path.abspath(video_in),
           "-vf", "subtitles='%s'" % base.replace("'", ""),
           "-c:a", "copy", os.path.abspath(out_mp4)]
    rc, log = _run(cmd, cwd=os.path.dirname(os.path.abspath(srt_path)),
                   timeout=900)
    if rc != 0 or not _ok(out_mp4):
        raise RuntimeError("quema subs exit=%s: %s" % (rc, log[-300:]))
    return out_mp4


def sin_audio(video_in, out_mp4):
    rc, log = _run([FFMPEG, "-y", "-i", video_in, "-an", "-c:v", "copy",
                    out_mp4], timeout=600)
    if rc != 0 or not _ok(out_mp4):
        raise RuntimeError("sin_audio exit=%s: %s" % (rc, log[-200:]))
    return out_mp4


def selftest(base=None):
    import tempfile
    root = root_fractal(base)
    assert root, "fractal-film/Remotion no encontrado"
    d = tempfile.mkdtemp(prefix="a29_")
    voz = os.path.join(d, "voz.mp3")
    generar_voz("Prueba del motor compartido. Voz neural propia, gratis.",
                voz, "es_f")
    srt = generar_srt("Prueba del motor compartido. Voz neural propia, gratis.",
                      os.path.join(d, "subs.srt"), duracion(voz))
    assert os.path.getsize(srt) > 20
    vid = os.path.join(d, "base.mp4")
    render_main(root, vid, preview=True)
    out = os.path.join(d, "final.mp4")
    mux_voz(vid, voz, out, musica_baja=True)
    out2 = os.path.join(d, "final_subs.mp4")
    quemar_subs(out, srt, out2)
    assert _ok(out2)
    print(safe("TEST OK a29: voz+srt+remotion preview+mux+subs quemados (%d bytes)"
               % os.path.getsize(out2)))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    return selftest() if a.test else 0


if __name__ == "__main__":
    sys.exit(main())
