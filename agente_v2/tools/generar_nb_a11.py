#!/usr/bin/env python3
"""generar_nb_a11.py - Genera el notebook Colab/Kaggle de A11 (Backlot).

Notebook (json.dump, verificado): clona ComfyUI + Backlot (el clon open-source
de Higgsfield, MIT, GPU 16GB = T4), instala nodos, descarga el set minimo de
modelos MiniMax H3 fl2va (~49 GB, lista exacta docs/models.md 2026-12-13),
levanta ComfyUI + proxy + tunnel con password, e imprime el
marcador BACKLOT_ENDPOINT compatible con el patron llm-endpoint.json.
Sellos best-effort por celda: ninguna celda muere por asserts (leccion OCI).

Uso: python generar_nb_a11.py [--out RUTA.ipynb]
"""
import argparse
import json

MD0 = """# A11 - Backlot en nube gratuita (clon open-source de Higgsfield)

Corre **Backlot** (https://github.com/Arfolomew/backlot, MIT): estudio de video/
imagen sobre ComfyUI con modelos open-weights, disenado para GPU de 16 GB
(aca: T4 de Colab/Kaggle). Ruta minima ACTUAL (verificado en docs/models.md
2026-12-13): **MiniMax H3 fl2va** (text/image-to-video + audio, DiT INT8 HiFi
16G). El set completo requerido ronda 98 GB; el minimo fl2va (sin ref2va)
suma ~49 GB: revisar `df -h` en la celda 0 antes de descargar. A10 (ffmpeg)
sigue siendo el camino de volumen; A11 aporta clips hero cuando el agente
de Shorts los necesita.

Flujo: clonar e instalar -> descargar modelos minimos -> ComfyUI -> proxy+studio
-> tunnel cloudflared con password -> marcador `BACKLOT_ENDPOINT=` (url+token)
compatible con el patron de endpoint del proyecto. Al cerrar la sesion, todo se
pierde (efimero): cada arranque reinstala/descarga (cachear en Drive si se repite).
"""

C1 = """# --- 0. Entorno y GPU ---
import subprocess, sys, os, json, time, secrets, urllib.request

def sh(cmd, **kw):
    print(">", cmd)
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)

r = sh("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader")
print(r.stdout.strip() or "SIN GPU VISIBLE (revisar runtime: T4 GPU)")
print("cwd:", os.getcwd())
"""

C2 = """# --- 1. Clonar ComfyUI + Backlot e instalar dependencias ---
sh("git clone https://github.com/comfyanonymous/ComfyUI /content/ComfyUI || git clone https://github.com/comfyanonymous/ComfyUI ComfyUI")
sh("git clone https://github.com/Arfolomew/backlot /content/backlot || git clone https://github.com/Arfolomew/backlot backlot")
r = sh("pip install -q -r /content/backlot/requirements.txt || pip install -q -r backlot/requirements.txt")
sh("pip install -q -r /content/ComfyUI/requirements.txt || pip install -q -r ComfyUI/requirements.txt")  # E37: sin esto falta comfy_aimdo y ComfyUI muere al arrancar
print("backlot deps rc:", r.returncode)
r = sh("pip install -q torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121 || true")
print("torch rc:", r.returncode)
r = sh("pip install -q huggingface_hub")
print("hf rc:", r.returncode)
"""

C3 = """# --- 2. Nodos + modelos minimos MiniMax H3 fl2va (~49 GB; NO el set completo ~98GB) ---
# Lista exacta verificada en docs/models.md de backlot (2026-12-13). Se omite
# minimax_h3_ref2va_dit_16g (otros 28.4 GB) hasta que un workflow lo requiera.
# Cada descarga es best-effort: un fallo se imprime y la celda NO muere.
sh("df -h /content 2>/dev/null | head -3; df -h . | head -3")
sh("bash /content/backlot/setup/install-nodes.sh /content/ComfyUI 2>&1 | tail -5 || bash backlot/setup/install-nodes.sh ComfyUI 2>&1 | tail -5")
from huggingface_hub import hf_hub_download
COMFY = "/content/ComfyUI" if os.path.isdir("/content/ComfyUI") else "ComfyUI"
MODELS = [
    # (repo, archivo en repo, carpeta ComfyUI/models/, GB aprox)
    ("ml-resources/MiniMax-H3-16G-HiFi", "diffusion_models/minimax_h3_fl2va_dit_16g.safetensors", "diffusion_models", 28.4),
    ("Abiray/MiniMax-H3-GGUF", "text_encoders/qwen3vl_32b_minimax_h3-Q4_K_M.gguf", "text_encoders", 14.6),
    ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_video_vae_fp16.safetensors", "vae", 5.2),
    ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_audio_vae_fp32.safetensors", "vae", 0.6),
    ("Abiray/MiniMax-H3-Turbo-Lora-Pruned-ComfyUI", "minimax_h3_turbo_4step_ckpt600_ema_V4.safetensors", "loras", 0.6),
    ("Jojocodex/minimax-h3-Camera-Motion-lora", "camera_motion_h3_lora_v1_3000_pruned.safetensors", "loras", 0.16),
]
for repo, fn, folder, gb in MODELS:
    dest = os.path.join(COMFY, "models", folder)
    os.makedirs(dest, exist_ok=True)
    try:
        p = hf_hub_download(repo_id=repo, filename=fn, local_dir=dest, local_dir_use_symlinks=False)
        print("OK", fn, round(gb, 1), "GB ->", p)
    except Exception as e:
        print("FALLO descarga (sigue):", fn, "->", repr(e)[:200])
print("Modelos minimos H3 fl2va listos (revisar OK/FALLO arriba antes de seguir).")
# E37 fix: hf_hub_download con local_dir anida subcarpetas (vae/vae/...): subir al nivel correcto
import shutil as _sh
for _folder in ["diffusion_models", "text_encoders", "vae", "loras"]:
    _sub = os.path.join(COMFY, "models", _folder, _folder)
    if os.path.isdir(_sub):
        for _fn in os.listdir(_sub):
            _src = os.path.join(_sub, _fn)
            if os.path.isfile(_src):
                _sh.move(_src, os.path.join(COMFY, "models", _folder, _fn))
                print("MOVED_UP", _folder, _fn)
"""

C4 = """# --- 3. Levantar ComfyUI (flags del README para caber en 16GB) ---
import subprocess
comfy = "/content/ComfyUI" if os.path.isdir("/content/ComfyUI") else "ComfyUI"
proc = subprocess.Popen(
    [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188",
     "--disable-pinned-memory", "--fast-disk", "--reserve-vram", "0.4",
     "--use-ck-attention"],
    cwd=comfy, stdout=open("/tmp/comfy.log", "w"), stderr=subprocess.STDOUT, text=True)
print("ComfyUI PID:", proc.pid)
for _i in range(24):
    time.sleep(5)
    try:
        print("STATS", urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=10).status)
        break
    except Exception:
        print("WAIT_COMFY", _i)
"""

C5 = """# --- 4. Backlot (proxy :8199 + studio :8801) con password + tunnel ---
TOKEN = secrets.token_urlsafe(24)
backlot = "/content/backlot" if os.path.isdir("/content/backlot") else "backlot"
# E37 fix: el venv de Colab nace sin pip -> instalar paquetes en el site-packages del venv + symlinks bin
import shutil as _sh2
import glob as _glob
_sp = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target",
                      backlot + "/.venv/lib/python3.13/site-packages",
                      "comfy-sdk>=0.5.0", "comfy-api-proxy>=0.1.6", "pillow>=10.0"],
                     capture_output=True, text=True)
print("PIP_TARGET_RC", _sp.returncode, _sp.stderr[-300:])
os.makedirs(backlot + "/.venv/bin", exist_ok=True)
for _src, _dst in [(sys.executable, "python"), (_sh2.which("comfy-api-proxy"), "comfy-api-proxy")]:
    if _src:
        _d = backlot + "/.venv/bin/" + _dst
        try:
            os.remove(_d)
        except Exception:
            pass
        os.symlink(_src, _d)
        print("LINK", _dst, "->", _src)
env = dict(os.environ, BACKLOT_PASSWORD=TOKEN, PYTHONUNBUFFERED="1")
proc2 = subprocess.Popen(["bash", "start.sh"], cwd=backlot, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(25)
sh("apt-get install -y -qq cloudflared >/dev/null 2>&1 || curl -sL https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb -o /tmp/cf.deb && dpkg -i /tmp/cf.deb >/dev/null 2>&1; which cloudflared || echo SIN_CLOUDFLARED")
print("Studio local: http://127.0.0.1:8801")
"""

C6 = """# --- 5. Tunnel + marcador de endpoint (patron del proyecto) ---
import subprocess as sp
import re
tproc = sp.Popen(["cloudflared", "tunnel", "--url", "http://127.0.0.1:8801"],
                 stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
url = ""
for _ in range(60):
    line = tproc.stdout.readline()
    if not line:
        break
    print(line.rstrip())
    m = re.search(r"https://[a-z0-9-]+\\.trycloudflare\\.com", line)
    if m:
        url = m.group(0)
        break
if url:
    print("BACKLOT_ENDPOINT=https://" + url)
    print("BACKLOT_TOKEN=" + TOKEN)
    json.dump({"url": "https://" + url, "token": TOKEN, "tool": "a11-backlot"},
              open("backlot_endpoint.json", "w"), indent=1)
    print("BACKLOT_OK")
else:
    print("SIN_TUNNEL: abrir el studio en la salida local de la celda anterior")
"""

MD1 = """## Uso desde el agente de Shorts (siguiente escalon)

1. Leer `backlot_endpoint.json` (url+token) como cualquier endpoint del proyecto.
2. Generar clips via API de Backlot (jobs asincronicos: header `X-Backlot-Async: 1`,
   poll `/api/jobs/<id>`), descargar el MP4 y usarlo como fuente premium en
   `video_generator.py` (cadena: Pexels real > A11 generado > imagen+zoompan > A10).
3. Cerrar sesion de Colab/Kaggle al terminar: la GPU vuelve al pool gratuito.

Nota legal/metodologica: Backlot es MIT y reimplementa *funcionalidades* de
Higgsfield con modelos open-weights (clean-room sobre la UX publica, teardown en
su `research/higgsfield/`). No se copia codigo propietario ni assets de Higgsfield.
"""


def cell_code(src):
    return {"cell_type": "code", "execution_count": None, "metadata": {},
            "outputs": [], "source": src.splitlines(True)}


def cell_md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(True)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="agente_v2/tools/backlot_colab.ipynb")
    args = ap.parse_args()
    nb = {
        "nbformat": 4, "nbformat_minor": 0,
        "metadata": {
            "kernelspec": {"name": "python3", "display_name": "Python 3"},
            "language_info": {"name": "python"},
            "accelerator": "GPU",
        },
        "cells": [cell_md(MD0), cell_code(C1), cell_code(C2), cell_code(C3),
                  cell_code(C4), cell_code(C5), cell_code(C6), cell_md(MD1)],
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(nb, f, indent=1, ensure_ascii=False)
    # verificacion: JSON valido + celdas de codigo compilan
    nb2 = json.load(open(args.out, encoding="utf-8"))
    ncode = 0
    for c in nb2["cells"]:
        if c["cell_type"] == "code":
            compile("".join(c["source"]), "<cell>", "exec")
            ncode += 1
    print(f"OK {args.out}: {len(nb2['cells'])} celdas ({ncode} codigo compilan)")


if __name__ == "__main__":
    main()
