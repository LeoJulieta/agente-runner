#!/usr/bin/env python3
"""a10_hook_builder.py - Hooks cinematograficos para Shorts (estilo Higgsfield, $0).

Genera un clip vertical (1080x1920) con movimiento de camara simulado
(zoompan Ken Burns), fundidos y vineta, desde una imagen base propia
(gradiente + texto gancho) o una imagen provista. Sin APIs pagas:
Pillow (imagen base) + ffmpeg (movimiento). Reutilizable por canal/nicho.

Presets de movimiento:
  push_in   zoom lento hacia adentro (deporte/accion)
  pan_up    desplazamiento vertical suave (facts/historia)
  reveal    zoom-out que revela (tech/misterio)

Uso:
  python a10_hook_builder.py --texto "5 Crazy World Cup Facts" --preset sports --out clip.mp4
  python a10_hook_builder.py --texto "..." --preset facts --imagen foto.jpg --segundos 6

Salida: mp4 + manifiesto JSON con el filtergraph aplicado (evidencia).
"""
import argparse
import json
import os
import subprocess
import sys

W, H = 1080, 1920

PRESETS = {
    "sports": {  # push-in agresivo
        "zoom": "zoompan=z='1+0.0012*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps=30",
        "c1": (10, 40, 90), "c2": (20, 110, 190), "accent": (255, 190, 60),
    },
    "facts": {  # pan vertical suave
        "zoom": "zoompan=z='1.25':x='iw/2-(iw/zoom/2)':y='(ih-(ih/zoom))*(on/FRAMES)':d=1:s={W}x{H}:fps=30",
        "c1": (16, 16, 28), "c2": (52, 44, 96), "accent": (120, 220, 255),
    },
    "tech": {  # reveal zoom-out
        "zoom": "zoompan=z='if(eq(on,1),1.35,max(1,zoom-0.002))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps=30",
        "c1": (8, 24, 30), "c2": (12, 84, 96), "accent": (80, 255, 190),
    },
}


def wrap(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def base_image(texto, preset, imagen):
    from PIL import Image, ImageDraw, ImageFont
    if imagen:
        im = Image.open(imagen).convert("RGB")
        # crop centrado a 9:16 y resize
        w, h = im.size
        tw = int(h * 9 / 16)
        if tw <= w:
            im = im.crop(((w - tw) // 2, 0, (w + tw) // 2, h))
        else:
            th = int(w * 16 / 9)
            im = im.crop((0, (h - th) // 2, w, (h + th) // 2))
        im = im.resize((W, H))
    else:
        c1, c2 = preset["c1"], preset["c2"]
        im = Image.new("RGB", (W, H), c1)
        d = ImageDraw.Draw(im)
        for y in range(H):
            t = y / H
            d.line([(0, y), (W, y)],
                   fill=tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)))
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.load_default(size=92)
    except TypeError:
        font = ImageFont.load_default()
    accent = preset["accent"]
    lines = wrap(d, texto.upper(), font, W - 120)
    y = H // 2 - (len(lines) * 115) // 2
    for ln in lines:
        tw = d.textlength(ln, font=font)
        d.rectangle([58, y - 8, 66, y + 78], fill=accent)
        d.text(((W - tw) // 2 + 20, y), ln, fill="white", font=font)
        y += 115
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--texto", required=True, help="Texto gancho del hook")
    ap.add_argument("--preset", default="sports", choices=sorted(PRESETS))
    ap.add_argument("--imagen", default="", help="Imagen base opcional (foto/stock)")
    ap.add_argument("--segundos", type=float, default=4.0)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    preset = PRESETS[args.preset]
    tmp_png = args.out + ".base.png"
    im = base_image(args.texto, preset, args.imagen or None)
    im.save(tmp_png)

    frames = int(args.segundos * 30)
    zf = preset["zoom"].format(W=W, H=H).replace("FRAMES", str(frames))
    fout = max(0.0, args.segundos - 0.4)
    vf = (f"{zf},fade=t=in:st=0:d=0.4,fade=t=out:st={fout:.2f}:d=0.4,"
          "vignette=angle=PI/5,format=yuv420p")
    cmd = ["ffmpeg", "-y", "-loop", "1", "-i", tmp_png,
           "-vf", vf, "-t", str(args.segundos), "-r", "30",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", args.out]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print("FFMPEG FAIL:", p.stderr[-1500:])
        return 1
    ok = os.path.isfile(args.out) and os.path.getsize(args.out) > 10000
    man = {"tool": "a10_hook_builder", "preset": args.preset, "texto": args.texto,
           "segundos": args.segundos, "filtergraph": vf, "out": args.out,
           "bytes": os.path.getsize(args.out) if ok else 0}
    mpath = args.out + ".json"
    json.dump(man, open(mpath, "w"), indent=1, ensure_ascii=False)
    print(("OK " if ok else "FAIL ") + args.out + f" ({man['bytes']} bytes) manifiesto={mpath}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
