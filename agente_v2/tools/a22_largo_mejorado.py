#!/usr/bin/env python3
"""a22_largo_mejorado.py - Largo demo v2 con montaje serio (E36-prep, sin GPU).

Mejoras sobre A21 (que era slides estaticas basicas):
  - zoompan cinematografico por seccion (escala 2560 -> crop animado 1280x720)
  - fundidos de entrada/salida por segmento
  - voz neuronal ES por seccion (Edge TTS, cortes con pausa natural)
  - musica pad propia generada (sin derechos de terceros), baja bajo la voz
  - loudnorm (-16 LUFS aprox) para volumen consistente
  - guardia de disco: aborta si quedan <3 GB libres (leccion E35)
Salida: out/largo_demo/video_largo_demo_v2.mp4 + informe_calidad_v2.md con
comparacion honesta v1 vs v2 vs estilo Higgsfield (sigue inferior en cine
generativo; superior en evidencia/costo/idioma). Nunca publica nada.

  --demo  render completo | --test  render minimo sin voz en temp
Creada por la fabrica A15 (E36). Costo USD 0.
"""
import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import a21_generador_largo as a21  # SECCIONES, FACTS, slide_png, probe_duration


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def disk_guard(min_gb=3.0):
    free_gb = shutil.disk_usage(HERE).free / 1073741824
    if free_gb < min_gb:
        raise RuntimeError("DISCO LLENO: %.2f GB libres (< %.1f GB) - aborta" % (free_gb, min_gb))
    return free_gb


def pad_music(path, seconds=70):
    """Pad ambiental propio (sine chords) sin derechos de terceros."""
    rate = 22050
    fr = wave.open(path, "wb")
    fr.setnchannels(1)
    fr.setsampwidth(2)
    fr.setframerate(rate)
    freqs = [196.0, 246.94, 293.66, 392.0]
    frames = bytearray()
    for n in range(rate * seconds):
        t = n / rate
        env = min(1.0, n / (rate * 2)) * min(1.0, max(0.0, (rate * seconds - n) / (rate * 3)))
        v = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs) * env * 0.30
        frames += struct.pack("<h", int(max(-1, min(1, v)) * 32767))
    fr.writeframes(bytes(frames))
    fr.close()
    return path


def render(secciones, out_dir, con_voz=True):
    free = disk_guard()
    os.makedirs(out_dir, exist_ok=True)
    work = tempfile.mkdtemp(prefix="a22_")
    segs, audios, durs = [], [], []
    for i, (tit, nar, bullets) in enumerate(secciones, 1):
        png = a21.slide_png(os.path.join(work, "s%02d.png" % i), tit, bullets, i, len(secciones))
        if con_voz:
            mp3 = os.path.join(work, "voz%02d.mp3" % i)
            a21.tts(nar, mp3)
            dur = a21.probe_duration(mp3)
            audios.append(mp3)
        else:
            dur = 2.5
        if dur <= 0:
            dur = 2.5
        durs.append(dur)
        frames = max(1, int(dur * 30))
        seg = os.path.join(work, "seg%02d.mp4" % i)
        vf = ("scale=2560:1440:force_original_aspect_ratio=increase,crop=2560:1440,"
              "zoompan=z='min(zoom+0.0012,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              ":d=%d:s=1280x720:fps=30,fade=t=in:st=0:d=0.35,fade=t=out:st=%.2f:d=0.35"
              % (frames, max(dur - 0.35, 0.1)))
        rc, out = run(["ffmpeg", "-y", "-framerate", "30", "-loop", "1", "-i", png,
                       "-vf", vf, "-t", "%.2f" % dur,
                       "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                       "-pix_fmt", "yuv420p", seg])
        if rc != 0:
            raise RuntimeError("segmento %d fallo: %s" % (i, out[-400:]))
        segs.append(seg)
    lst = os.path.join(work, "segs.txt")
    open(lst, "w", encoding="utf-8").write("".join("file '%s'\n" % s.replace("\\", "/") for s in segs))
    sin_audio = os.path.join(work, "sin_audio.mp4")
    rc, out = run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                   "-c", "copy", sin_audio])
    if rc != 0:
        raise RuntimeError("concat fallo: " + out[-400:])
    total = sum(durs)
    if con_voz:
        alist = os.path.join(work, "audios.txt")
        open(alist, "w", encoding="utf-8").write("".join("file '%s'\n" % a.replace("\\", "/") for a in audios))
        voz = os.path.join(work, "voz_todo.mp3")
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", alist, "-c", "copy", voz])
    else:
        voz = os.path.join(work, "silencio.wav")
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "%.2f" % total, voz])
    mus = pad_music(os.path.join(work, "pad.wav"), int(total) + 5)
    destino = os.path.join(out_dir, "video_largo_demo_v2.mp4")
    fc = ("[1:a]loudnorm=I=-16:TP=-1.5:LRA=11[voz];[2:a]volume=0.10[mus];"
          "[voz][mus]amix=inputs=2:duration=first:weights=1 1[aout]")
    rc, out = run(["ffmpeg", "-y", "-i", sin_audio, "-i", voz, "-i", mus,
                   "-filter_complex", fc, "-map", "0:v", "-map", "[aout]",
                   "-t", "%.2f" % (total + 1), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                   destino])
    if rc != 0:
        raise RuntimeError("mux final fallo: " + out[-400:])
    _rc, pj = run(["ffprobe", "-v", "error", "-show_entries",
                   "format=duration,size:stream=codec_type,codec_name,width,height",
                   "-of", "json", destino])
    info = json.loads(pj) if pj.strip().startswith("{") else {}
    print(safe("RENDER v2 OK disco_libre=%.1fGB" % free))
    return destino, info


def informe(out_dir, info):
    streams = info.get("streams", [])
    has_v = any(s.get("codec_type") == "video" for s in streams)
    has_a = any(s.get("codec_type") == "audio" for s in streams)
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    size = int(float(info.get("format", {}).get("size", 0) or 0))
    txt = ("# Informe v2 - largo mejorado (A22)\n\n"
           "- Duracion: %.1f s | 1280x720 H264/AAC | %.1f MB | Voz+musica pad propia: %s/%s\n"
           "- Mejoras vs v1 (A21): zoompan por seccion, fundidos, voz por seccion con pausas, "
           "musica pad sin derechos, loudnorm, guardia de disco.\n\n"
           "## Honestidad\n"
           "Sigue SIN ser cine generativo tipo Higgsfield: el movimiento es zoompan sobre "
           "placas disenadas, no footage generado. Superior: evidencia fuenteada, costo USD 0, "
           "idioma ES y reproducibilidad. El salto a movimiento real es A11 Backlot en GPU "
           "(E36, solo con cuota gratuita confirmada).\n"
           % (dur, size / 1048576.0, has_v, has_a))
    p = os.path.join(out_dir, "informe_calidad_v2.md")
    open(p, "w", encoding="utf-8").write(txt)
    print(safe("INFORME v2: " + p))
    return p, (has_v and has_a and dur > 1)


def selftest():
    d = tempfile.mkdtemp(prefix="a22test_")
    destino, info = render([a21.SECCIONES[0], a21.SECCIONES[1]], d, con_voz=False)
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    assert os.path.exists(destino) and dur > 1, info
    print(safe("TEST OK a22: render v2 minimo %.1fs" % dur))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--out-dir", default=os.path.join("out", "largo_demo"))
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.demo:
        destino, info = render(a21.SECCIONES, a.out_dir, con_voz=True)
        _p, ok = informe(a.out_dir, info)
        import hashlib
        h = hashlib.sha256(open(destino, "rb").read()).hexdigest()
        print(safe("VIDEO v2: %s sha=%s" % (destino, h[:16])))
        return 0 if ok else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
