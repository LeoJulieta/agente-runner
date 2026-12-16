#!/usr/bin/env python3
"""a28_editor_interactivo.py - Editor interactivo local (opcion A, clean-room).

Web local http://127.0.0.1:8765: elegis preset -> se renderiza -> ves el video.
Motores (todos gratis, ya verificados):
  - main1080   : Remotion 1080p completo (motor ORIGINAL fractal-film, 45s)
  - main720prev: Remotion 720p preview 15s (rapido para iterar)
  - hook_a10   : hook cinematografico A10 (texto gancho, 1080x1920, segundos)
Cola secuencial (1 render a la vez), trabajos en out/editor_jobs/<id>/.
Solo escucha en 127.0.0.1. Sin shell=True. Guardia de disco >3 GB.
  python a28_editor_interactivo.py [--puerto 8765] [--test]
Creada en E45 (opcion A del usuario). Costo USD 0.
"""
import argparse
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

VERSION = "2.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
AGENTE = os.path.dirname(HERE)
ROOT = os.path.dirname(AGENTE)
JOBS = os.path.join(ROOT, "out", "editor_jobs")
NPX = shutil.which("npx") or "npx.cmd"

# Motor compartido a29 (mismo que usan el agente de Shorts y el de largos)
import importlib.util as _ilu
_sp = _ilu.spec_from_file_location("a29_motor_render",
                                   os.path.join(HERE, "a29_motor_render.py"))
MOTOR = _ilu.module_from_spec(_sp)
_sp.loader.exec_module(MOTOR)


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def san_name(s):
    s = re.sub(r"[^A-Za-z0-9 _-]", "", str(s or "")).strip()
    return (s[:40] or "trabajo")


def job_path(jid):
    return os.path.join(JOBS, jid)


def save_job(job):
    d = job_path(job["id"])
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "job.json"), "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=True, indent=1)


def load_jobs():
    out = []
    if os.path.isdir(JOBS):
        for jid in sorted(os.listdir(JOBS)):
            p = os.path.join(JOBS, jid, "job.json")
            if os.path.isfile(p):
                try:
                    out.append(json.load(open(p, encoding="utf-8")))
                except Exception:
                    pass
    return sorted(out, key=lambda j: j.get("created", ""))


def preset_cmd(preset, texto, out_mp4):
    if preset == "main1080":
        return [NPX, "remotion", "render", "src/index.ts", "Main", out_mp4, "--log=error"], 3600
    if preset == "main720prev":
        return [NPX, "remotion", "render", "src/index.ts", "Main", out_mp4,
                "--log=error", "--scale=0.5", "--frames=0-449"], 1800
    if preset == "hook_a10":
        return [sys.executable, os.path.join(AGENTE, "tools", "a10_hook_builder.py"),
                "--texto", texto or "TU NEGOCIO AQUI", "--preset", "sports",
                "--segundos", "4", "--out", out_mp4], 600
    return None, 0


Q = queue.Queue()
WORKER_ON = threading.Event()


def worker():
    while WORKER_ON.is_set():
        try:
            job = Q.get(timeout=1)
        except queue.Empty:
            continue
        run_job(job)


def run_job(job):
    d = job_path(job["id"])
    os.makedirs(d, exist_ok=True)
    out_mp4 = os.path.join(d, "video.mp4")
    job["status"] = "rendering"
    job["started"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save_job(job)
    free_gb = shutil.disk_usage(ROOT).free / 1073741824
    if free_gb < 3:
        job.update(status="error", ended=time.strftime("%H:%M:%S"),
                   error="disco libre <3 GB (%.1f GB): abortado por guardia" % free_gb)
        save_job(job)
        return
    try:
        # 1) Brief del usuario: que material quiere (queda guardado y descargable)
        brief = (job.get("brief") or "").strip()
        with open(os.path.join(d, "brief.txt"), "w", encoding="utf-8") as f:
            f.write("Nombre: %s\nPreset: %s\n\nDESCRIPCION DEL MATERIAL:\n%s\n\n"
                    "TEXTO EN PANTALLA:\n%s\n\nGUION DE VOZ:\n%s\n"
                    % (job.get("name", ""), job.get("preset", ""), brief,
                       job.get("texto", ""), job.get("guion", "")))
        preset = job["preset"]
        texto = job.get("texto", "")
        guion = (job.get("guion") or brief or texto or "").strip()
        voz_mp3 = None
        if job.get("voz", "ninguna") != "ninguna" and guion:
            voz_mp3 = os.path.join(d, "voz.mp3")
            MOTOR.generar_voz(guion, voz_mp3, job.get("voz", "es_f"))
        # 2) Video base segun preset (mismo motor que el agente de YouTube)
        base = os.path.join(d, "base.mp4")
        if preset == "main720prev":
            MOTOR.render_main(ROOT, base, preview=True)
        elif preset == "main1080":
            MOTOR.render_main(ROOT, base, preview=False)
        elif preset == "hook_a10":
            MOTOR.render_hook(texto, job.get("hook_preset", "sports"),
                              job.get("hook_seg", 4), base)
        elif preset == "short_voz":
            seg = MOTOR.duracion(voz_mp3) if voz_mp3 else float(job.get("hook_seg", 4))
            seg = max(4.0, min(30.0, seg))
            MOTOR.render_hook(texto or brief[:60], job.get("hook_preset", "sports"),
                              seg, base)
        elif preset == "largo_voz":
            MOTOR.render_main(ROOT, base, preview=False)
        else:
            raise RuntimeError("preset desconocido: %s" % preset)
        cur = base
        # 3) Voz sobre video (musica baja) o sin musica
        if voz_mp3:
            paso = os.path.join(d, "paso1.mp4")
            MOTOR.mux_voz(cur, voz_mp3, paso,
                          musica_baja=(job.get("musica") != "sin_musica"))
            cur = paso
        elif job.get("musica") == "sin_musica" and preset.startswith("main"):
            paso = os.path.join(d, "paso1.mp4")
            MOTOR.sin_audio(cur, paso)
            cur = paso
        # 4) Subtitulos: archivo SRT y/o quemados
        if job.get("subs") in ("quemados", "archivo"):
            srt_src = os.path.join(d, "subs_gen.srt")
            txt_sub = guion or texto
            if txt_sub:
                dur = MOTOR.duracion(voz_mp3) if voz_mp3 else MOTOR.duracion(cur)
                MOTOR.generar_srt(txt_sub, srt_src, dur)
                shutil.copy(srt_src, os.path.join(d, "subtitulos.srt"))
                job["srt"] = "subtitulos.srt"
                if job.get("subs") == "quemados":
                    paso = os.path.join(d, "paso2.mp4")
                    MOTOR.quemar_subs(cur, os.path.join(d, "subtitulos.srt"), paso)
                    cur = paso
        if os.path.abspath(cur) != os.path.abspath(out_mp4):
            shutil.copy(cur, out_mp4)
        ok = os.path.isfile(out_mp4) and os.path.getsize(out_mp4) > 10000
        job["status"] = "done" if ok else "error"
        if not ok:
            job["error"] = "el render no produjo un mp4 valido"
    except Exception as ex:
        job.update(status="error", error=safe(ex)[:300])
    job["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save_job(job)


def new_job(name, preset, texto, brief="", guion="", voz="ninguna",
            musica="original", subs="ninguno", hook_seg=4, hook_preset="sports"):
    jid = time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    job = {"id": jid, "name": san_name(name), "preset": preset,
           "texto": str(texto or "")[:120], "status": "queued",
           "brief": str(brief or "")[:2000], "guion": str(guion or "")[:4000],
           "voz": voz, "musica": musica, "subs": subs,
           "hook_seg": hook_seg, "hook_preset": hook_preset, "srt": "",
           "created": time.strftime("%Y-%m-%d %H:%M:%S"), "started": "", "ended": "",
           "error": "", "video": "video.mp4"}
    save_job(job)
    Q.put(job)
    return job


UI = """<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>
<title>Editor fractal-film (gratis)</title>
<style>body{font-family:Segoe UI,Arial,sans-serif;background:#0f1419;color:#e6edf3;margin:0;padding:20px}
h1{font-size:20px}h2{font-size:15px;color:#7ee787}.card{background:#161b22;border-radius:10px;padding:14px;margin:12px 0}
input,select,textarea{background:#0d1117;color:#e6edf3;border:1px solid #30363d;border-radius:6px;padding:8px;margin:4px;vertical-align:top}
button{background:#238636;color:#fff;border:0;border-radius:6px;padding:9px 16px;cursor:pointer;font-weight:700}
button:hover{background:#2ea043}.ok{color:#3fb950}.bad{color:#f85149}.warn{color:#d29922}.sub{color:#8b949e;font-size:12px}
video{max-width:100%;border-radius:8px;background:#000}table{width:100%;border-collapse:collapse;font-size:13px}
td,th{border-bottom:1px solid #21262d;padding:6px;text-align:left}</style></head><body>
<h1>Editor de video fractal-film</h1>
<p class='sub'>Render gratis con el motor ORIGINAL (Remotion 1080p) o hook A10. Un render a la vez.
Al terminar, el video aparece abajo para ver/descargar.</p>
<div class='card'><h2>Nuevo render</h2>
<label>Nombre <input id='nombre' value='mi-video' size='24'></label>
<label>Preset <select id='preset'>
<option value='main720prev'>Preview 720p 15s (rapido)</option>
<option value='main1080'>Completo 1080p 45s (calidad final)</option>
<option value='hook_a10'>Hook A10 vertical (texto gancho)</option>
<option value='short_voz'>Short vertical CON VOZ + subtitulos</option>
<option value='largo_voz'>Video largo 1080p CON VOZ (guion)</option></select></label><br>
<label>Texto gancho en pantalla <input id='texto' value='TU NEGOCIO NECESITA VIDEO' size='36'></label><br>
<label>Describi el material que queres (tema, estilo, para quien es)<br>
<textarea id='brief' rows='3' cols='70' placeholder='Ej: video corto para anunciar mi peluqueria, tono alegre, mostrar el local y la oferta del sabado...'></textarea></label><br>
<label>Guion de voz (si no lo escribis, se usa la descripcion)<br>
<textarea id='guion' rows='3' cols='70' placeholder='Ej: Bienvenidos. Hoy te muestro como renovar tu look con 20 por ciento de descuento...'></textarea></label><br>
<label>Voz <select id='voz'>
<option value='ninguna'>Sin voz</option>
<option value='es_f'>Espanol femenina (neural)</option>
<option value='es_m'>Espanol masculina (neural)</option>
<option value='en_f'>English female</option>
<option value='en_m'>English male</option></select></label>
<label>Musica <select id='musica'>
<option value='original'>Original (voz sobre musica baja)</option>
<option value='sin_musica'>Sin musica (solo voz)</option></select></label>
<label>Subtitulos <select id='subs'>
<option value='ninguno'>Ninguno</option>
<option value='quemados'>Quemados en el video</option>
<option value='archivo'>Archivo SRT descargable</option></select></label><br>
<label>Estilo hook <select id='hook_preset'>
<option value='sports'>Deportes / energia</option>
<option value='facts'>Datos curiosos</option>
<option value='tech'>Tecnologia</option></select></label>
<label>Segundos hook <select id='hook_seg'>
<option value='4'>4s</option><option value='6'>6s</option><option value='10'>10s</option></select></label><br>
<button id='go'>Renderizar</button> <span id='msg' class='sub'></span></div>
<div class='card'><h2>Trabajos</h2><div id='lista'>cargando...</div></div>
<script>
async function refresh(){
  const r = await fetch('/api/jobs'); const jobs = await r.json();
  let h = '<table><tr><th>Nombre</th><th>Preset</th><th>Estado</th><th>Video</th></tr>';
  for (const j of jobs.slice().reverse()){
    const cls = j.status==='done'?'ok':(j.status==='error'?'bad':'warn');
    const links = j.status==='done' ? "<div class=sub><a href='/files/"+j.id+"/video.mp4' download>descargar video</a> | <a href='/files/"+j.id+"/brief.txt' download>brief</a>"+(j.srt?" | <a href='/files/"+j.id+"/subtitulos.srt' download>subtitulos.srt</a>":'')+"</div>" : '';
    const vid = j.status==='done' ? "<video controls preload='metadata' src='/files/"+j.id+"/video.mp4'></video>"+links : '';
    h += '<tr><td>'+j.name+'<div class=sub>'+j.id+'</div></td><td>'+j.preset+'</td><td class='+cls+'>'+j.status+(j.error?'<div class=sub>'+j.error+'</div>':'')+'</td><td>'+vid+'</td></tr>';
  }
  document.getElementById('lista').innerHTML = h + '</table>';
}
document.getElementById('go').onclick = async () => {
  const body = {name: document.getElementById('nombre').value,
                preset: document.getElementById('preset').value,
                texto: document.getElementById('texto').value,
                brief: document.getElementById('brief').value,
                guion: document.getElementById('guion').value,
                voz: document.getElementById('voz').value,
                musica: document.getElementById('musica').value,
                subs: document.getElementById('subs').value,
                hook_preset: document.getElementById('hook_preset').value,
                hook_seg: parseInt(document.getElementById('hook_seg').value)};
  const r = await fetch('/api/jobs', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  document.getElementById('msg').textContent = r.ok ? 'en cola...' : 'error al crear';
  refresh();
};
setInterval(refresh, 3000); refresh();
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=True).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path).path
        if u == "/":
            b = UI.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        elif u == "/api/jobs":
            self._json(load_jobs())
        elif u.startswith("/files/"):
            partes = u.split("/")
            jid = partes[2] if len(partes) > 2 else ""
            fname = partes[3] if len(partes) > 3 else ""
            if not re.fullmatch(r"[A-Za-z0-9_]+", jid) or \
                    fname not in ("video.mp4", "brief.txt", "subtitulos.srt"):
                return self._json({"error": "id/archivo invalido"}, 400)
            p = os.path.join(job_path(jid), fname)
            if not os.path.isfile(p):
                return self._json({"error": "no existe"}, 404)
            self._serve_file(p)
        else:
            self._json({"error": "404"}, 404)

    def do_POST(self):
        u = urlparse(self.path).path
        if u != "/api/jobs":
            return self._json({"error": "404"}, 404)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._json({"error": "json invalido"}, 400)
        preset = body.get("preset", "main720prev")
        if preset not in ("main1080", "main720prev", "hook_a10", "short_voz", "largo_voz"):
            return self._json({"error": "preset invalido"}, 400)
        voz = body.get("voz", "ninguna")
        if voz != "ninguna" and voz not in MOTOR.VOCES:
            return self._json({"error": "voz invalida"}, 400)
        musica = body.get("musica", "original")
        if musica not in ("original", "sin_musica"):
            return self._json({"error": "musica invalida"}, 400)
        subs = body.get("subs", "ninguno")
        if subs not in ("ninguno", "quemados", "archivo"):
            return self._json({"error": "subs invalido"}, 400)
        hook_preset = body.get("hook_preset", "sports")
        if hook_preset not in ("sports", "facts", "tech"):
            return self._json({"error": "hook_preset invalido"}, 400)
        try:
            hook_seg = max(2, min(30, int(body.get("hook_seg", 4))))
        except Exception:
            hook_seg = 4
        job = new_job(body.get("name", "trabajo"), preset, body.get("texto", ""),
                      brief=body.get("brief", ""), guion=body.get("guion", ""),
                      voz=voz, musica=musica, subs=subs,
                      hook_seg=hook_seg, hook_preset=hook_preset)
        self._json(job, 201)

    def _serve_file(self, p):
        size = os.path.getsize(p)
        if not p.endswith(".mp4"):
            ctype = "text/plain; charset=utf-8" if p.endswith(".txt") else "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            self.end_headers()
            with open(p, "rb") as f:
                self.wfile.write(f.read())
            return
        rng = self.headers.get("Range", "")
        m = re.match(r"bytes=(\d+)-(\d*)", rng or "")
        start, end = (int(m.group(1)), int(m.group(2)) if m.group(2) else size - 1) if m else (0, size - 1)
        end = min(end, size - 1)
        self.send_response(206 if m else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(p, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(65536, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)


def serve(port):
    WORKER_ON.set()
    t = threading.Thread(target=worker, daemon=True)
    t.start()
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(safe("EDITOR en http://127.0.0.1:%d (Ctrl+C para parar)" % port))
    try:
        srv.serve_forever()
    finally:
        WORKER_ON.clear()
    return 0


def selftest():
    import urllib.request
    WORKER_ON.set()
    threading.Thread(target=worker, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        ui = urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=10).read().decode("utf-8")
        assert "Editor de video" in ui
        # trabajo real por HTTP: short con voz + subs quemados + brief (v2)
        req = urllib.request.Request("http://127.0.0.1:%d/api/jobs" % port,
                                     data=json.dumps({"name": "test-v2", "preset": "short_voz",
                                                      "texto": "EDITOR V2 TEST",
                                                      "brief": "prueba short con voz",
                                                      "guion": "Prueba de voz en el editor nuevo.",
                                                      "voz": "es_f", "musica": "original",
                                                      "subs": "quemados",
                                                      "hook_preset": "tech",
                                                      "hook_seg": 4}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        job = json.loads(urllib.request.urlopen(req, timeout=10).read())
        for _ in range(60):
            time.sleep(2)
            jobs = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/api/jobs" % port, timeout=10).read())
            cur = [j for j in jobs if j["id"] == job["id"]][0]
            if cur["status"] in ("done", "error"):
                break
        assert cur["status"] == "done", cur
        mp4 = os.path.join(job_path(job["id"]), "video.mp4")
        assert os.path.getsize(mp4) > 10000
        assert os.path.isfile(os.path.join(job_path(job["id"]), "brief.txt"))
        assert os.path.isfile(os.path.join(job_path(job["id"]), "subtitulos.srt"))
        print(safe("TEST OK a28 v2: UI + POST + short_voz (voz+subs) done (%d bytes)"
                   % os.path.getsize(mp4)))
        return 0
    finally:
        srv.shutdown()
        WORKER_ON.clear()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    return selftest() if a.test else serve(a.puerto)


if __name__ == "__main__":
    sys.exit(main())
