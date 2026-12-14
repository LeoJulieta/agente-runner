#!/usr/bin/env python3
"""a21_generador_largo.py - Video LARGO demo end-to-end con chequeo de calidad (E35).

Primer video largo real del sistema: paquete A14 (guion/facts/post/checklist) +
render propio (slides Pillow 1280x720 + voz ES + ffmpeg libx264/AAC con
fade+vineta estilo A10) + ffprobe + informe de calidad HONESTO comparando
contra el estilo Higgsfield (cine generativo): superior en evidencia/costo/
idioma; inferior en realismo de movimiento. No se afirma superioridad general.

  --demo   render completo en out/largo_demo/ (video + paquete + informe)
  --test   render minimo 2 slides sin voz en temp (rapido)
Costo USD 0. Nunca sube ni publica nada.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SECCIONES = [
    ("Tu workflow de n8n puede estar roto y no lo sabias",
     "Tu workflow de n8n puede fallar en silencio: una conexion rota, un nodo huerfano "
     "o una credencial de ejemplo pueden detener tu automatizacion justo en produccion.",
     ["Caso demo: 9 nodos, 2 conexiones rotas", "19 hallazgos al auditarlo (2 criticos)"]),
    ("Lo auditamos sin tocar tu cuenta",
     "El analisis es estatico, solo sobre el JSON exportado y anonimizado. No ejecutamos "
     "tu workflow, no pedimos credenciales y no accedemos a tu cuenta.",
     ["A06: estructura y conexiones", "A07: expresiones y nodos Code riesgosos"]),
    ("Recibis el mapa exacto del arreglo",
     "Cada hallazgo lleva severidad, evidencia precisa y recomendacion de reparacion, "
     "mas un recibo con huella SHA-256 del archivo analizado.",
     ["Informe CRITICO / ALERTA / INFO", "Receipt SHA-256 por entrega"]),
    ("Planes claros, sin sorpresas",
     "Basic diez dolares en dos dias para un foco concreto. Standard treinta y cinco en tres "
     "dias con el triaje completo. Premium setenta y cinco con re-verificacion de tu JSON corregido.",
     ["Basic USD 10 - 2 dias", "Standard USD 35 - 3 dias", "Premium USD 75 - 5 dias"]),
]

FACTS = [
    {"claim": "El workflow demo sintetico (9 nodos) tiene 2 conexiones rotas y 19 hallazgos al auditarlo",
     "source_url": "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md", "verified": True},
    {"claim": "A06 analiza estructura/conexiones y A07 expresiones/nodos Code de forma estatica, sin acceso a cuentas",
     "source_url": "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md", "verified": True},
    {"claim": "Cada entrega incluye receipt SHA-256 del archivo analizado",
     "source_url": "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md", "verified": True},
    {"claim": "Paquetes Basic USD10/2d, Standard USD35/3d, Premium USD75/5d con re-verificacion sobre JSON nuevo del comprador",
     "source_url": "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md", "verified": True},
]


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def slide_png(path, titulo, bullets, idx, total):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (13, 27, 42))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=(46, 196, 182))
    try:
        ft = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 46)
        fb = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 30)
        fs = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 22)
    except Exception:
        ft = fb = fs = ImageFont.load_default()
    y = 90
    for ln in textwrap.wrap(titulo, 34):
        d.text((70, y), ln, font=ft, fill=(255, 255, 255))
        y += 58
    y += 26
    for b in bullets:
        for ln in textwrap.wrap(b, 52):
            d.text((90, y), "- " + ln, font=fb, fill=(190, 220, 255))
            y += 42
    d.text((70, H - 56), "%d/%d  ·  n8n Workflow Audit (demo)" % (idx, total), font=fs, fill=(120, 140, 160))
    img.save(path)
    return path


def tts(texto, out_audio):
    """Edge TTS (voz neuronal ES) si esta; si no, System.Speech de Windows."""
    try:
        import asyncio
        import edge_tts
        async def go():
            await edge_tts.Communicate(texto, "es-ES-AlvaroNeural").save(out_audio)
        asyncio.run(go())
        if os.path.exists(out_audio) and os.path.getsize(out_audio) > 1000:
            return "edge-tts es-ES-AlvaroNeural"
    except Exception:
        pass
    ps1 = os.path.join(os.path.dirname(out_audio), "_tts.ps1")
    esc = texto.replace("'", "''")
    script = ("Add-Type -AssemblyName System.Speech\n"
              "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
              "try { $v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'es*' } | Select-Object -First 1\n"
              "if ($v) { $s.SelectVoice($v.VoiceInfo.Name) } } catch {}\n"
              "$s.SetOutputToWaveFile('%s')\n$s.Speak('%s')\n$s.Dispose()\n" % (out_audio.replace("'", "''"), esc))
    open(ps1, "w", encoding="utf-8").write(script)
    run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1])
    return "system.speech (fallback)"


def probe_duration(path):
    _rc, out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1", path])
    try:
        return float(out.strip())
    except Exception:
        return 0.0


def render(secciones, out_dir, con_voz=True):
    os.makedirs(out_dir, exist_ok=True)
    work = tempfile.mkdtemp(prefix="a21_")
    pngs = []
    for i, (tit, _nar, bullets) in enumerate(secciones, 1):
        pngs.append(slide_png(os.path.join(work, "s%02d.png" % i), tit, bullets, i, len(secciones)))
    peso = [max(len(nar), 60) for _t, nar, _b in secciones]
    if con_voz:
        narracion = " ".join(n for _t, n, _b in secciones)
        audio = os.path.join(work, "voz.mp3")
        voz = tts(narracion, audio)
        dur_total = probe_duration(audio)
    else:
        audio = os.path.join(work, "silencio.wav")
        voz = "sin voz (test)"
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
             "-t", "4", audio])
        dur_total = 4.0
    if dur_total <= 0:
        raise RuntimeError("no se pudo medir audio")
    durs = [dur_total * p / sum(peso) for p in peso]
    lst = os.path.join(work, "lista.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p, d in zip(pngs, durs):
            f.write("file '%s'\nduration %.3f\n" % (p.replace("\\", "/"), d))
        f.write("file '%s'\n" % pngs[-1].replace("\\", "/"))
    destino = os.path.join(out_dir, "video_largo_demo.mp4")
    fade_out = max(dur_total - 0.8, 0.5)
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio,
           "-vf", "scale=1280:720,fps=30,fade=t=in:st=0:d=0.6,fade=t=out:st=%.2f:d=0.8,vignette=PI/6" % fade_out,
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-t", "%.2f" % (dur_total + 1), destino]
    rc, out = run(cmd)
    if rc != 0 or not os.path.exists(destino):
        raise RuntimeError("ffmpeg fallo: " + out[-500:])
    _rc, pj = run(["ffprobe", "-v", "error", "-show_entries",
                   "format=duration,size:stream=codec_type,codec_name,width,height",
                   "-of", "json", destino])
    info = json.loads(pj) if pj.strip().startswith("{") else {}
    destino_final = os.path.join(out_dir, "video_largo_demo.mp4")
    if os.path.abspath(destino) != os.path.abspath(destino_final):
        shutil.copy(destino, destino_final)
        destino = destino_final
    return destino, voz, info


def informe_calidad(out_dir, voz, info):
    streams = info.get("streams", [])
    has_v = any(s.get("codec_type") == "video" for s in streams)
    has_a = any(s.get("codec_type") == "audio" for s in streams)
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    size = int(float(info.get("format", {}).get("size", 0) or 0))
    txt = ("# Informe de calidad - video largo demo (A21)\n\n"
           "- Voz: %s\n- Duracion: %.1f s | Video: %s | Audio: %s | Tamano: %.1f MB\n"
           "- Hechos: 4 claims verificados con fuente (facts.json del paquete A14)\n\n"
           "## Comparacion honesta vs estilo Higgsfield (cine generativo con IA)\n"
           "| Dimension | Nuestro demo (A21) | Higgsfield-tipico |\n"
           "|---|---|---|\n"
           "| Movimiento/realismo | Slides con fade+vineta (inferior) | Video generado cinematografico (superior) |\n"
           "| Voces | Neuronal ES (Edge) o sistema (inferior a clonacion) | Clonacion de voz consistente |\n"
           "| Evidencia | Cada hecho con fuente + receipt SHA (superior) | No siempre trazable |\n"
           "| Costo | USD 0 | Creditos pagos |\n"
           "| Idioma/brand | ES propio, determinista y reproducible | Depende del prompt/modelo |\n\n"
           "**Conclusion honesta: NO es superior en cine generativo; es superior en "
           "evidencia, costo e idioma para este caso educativo. El salto de movimiento "
           "es A11 Backlot (GPU cuando haya caso concreto).**\n"
           % (voz, dur, has_v, has_a, size / 1048576.0))
    p = os.path.join(out_dir, "informe_calidad.md")
    open(p, "w", encoding="utf-8").write(txt)
    print(safe("INFORME: " + p))
    return p, (has_v and has_a and dur > 1)


def selftest():
    import tempfile
    d = tempfile.mkdtemp(prefix="a21test_")
    mini = [SECCIONES[0], SECCIONES[1]]
    destino, _voz, info = render(mini, d, con_voz=False)
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    assert os.path.exists(destino) and dur > 0.5, info
    print(safe("TEST OK a21: render minimo %.1fs en temp" % dur))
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
        import a14_largo_semanal as a14
        a14.crear("Auditoria de workflows n8n: lo que tu workflow esconde", "demo sintetico A06/A07", FACTS, a.out_dir)
        destino, voz, info = render(SECCIONES, a.out_dir, con_voz=True)
        _p, ok = informe_calidad(a.out_dir, voz, info)
        h = hashlib.sha256(open(destino, "rb").read()).hexdigest()
        print(safe("VIDEO LARGO: %s voz=%s sha=%s" % (destino, voz, h[:16])))
        return 0 if ok else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
