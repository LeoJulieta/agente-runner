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

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
AGENTE = os.path.dirname(HERE)
ROOT = os.path.dirname(AGENTE)
JOBS = os.path.join(ROOT, "out", "editor_jobs")
NPX = shutil.which("npx") or "npx.cmd"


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
    cmd, timeout = preset_cmd(job["preset"], job.get("texto", ""), out_mp4)
    if not cmd:
        job.update(status="error", error="preset desconocido")
        save_job(job)
        return
    log_p = os.path.join(d, "render.log")
    try:
        with open(log_p, "w", encoding="utf-8", errors="replace") as lf:
            r = subprocess.run(cmd, cwd=ROOT, stdout=lf, stderr=lf, timeout=timeout)
        ok = r.returncode == 0 and os.path.isfile(out_mp4) and os.path.getsize(out_mp4) > 10000
        job["status"] = "done" if ok else "error"
        if not ok:
            job["error"] = "exit=%s (ver render.log)" % r.returncode
    except subprocess.TimeoutExpired:
        job.update(status="error", error="timeout %ss" % timeout)
    except Exception as ex:
        job.update(status="error", error=safe(ex)[:200])
    job["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save_job(job)


def new_job(name, preset, texto):
    jid = time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    job = {"id": jid, "name": san_name(name), "preset": preset,
           "texto": str(texto or "")[:120], "status": "queued",
           "created": time.strftime("%Y-%m-%d %H:%M:%S"), "started": "", "ended": "",
           "error": "", "video": "video.mp4"}
    save_job(job)
    Q.put(job)
    return job


UI = """<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>
<title>Editor fractal-film (gratis)</title>
<style>body{font-family:Segoe UI,Arial,sans-serif;background:#0f1419;color:#e6edf3;margin:0;padding:20px}
h1{font-size:20px}h2{font-size:15px;color:#7ee787}.card{background:#161b22;border-radius:10px;padding:14px;margin:12px 0}
input,select{background:#0d1117;color:#e6edf3;border:1px solid #30363d;border-radius:6px;padding:8px;margin:4px}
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
<option value='hook_a10'>Hook A10 vertical (texto gancho)</option></select></label><br>
<label>Texto gancho (solo hook A10) <input id='texto' value='TU NEGOCIO NECESITA VIDEO' size='36'></label>
<button id='go'>Renderizar</button> <span id='msg' class='sub'></span></div>
<div class='card'><h2>Trabajos</h2><div id='lista'>cargando...</div></div>
<script>
async function refresh(){
  const r = await fetch('/api/jobs'); const jobs = await r.json();
  let h = '<table><tr><th>Nombre</th><th>Preset</th><th>Estado</th><th>Video</th></tr>';
  for (const j of jobs.slice().reverse()){
    const cls = j.status==='done'?'ok':(j.status==='error'?'bad':'warn');
    const vid = j.status==='done' ? "<video controls preload='metadata' src='/files/"+j.id+"/video.mp4'></video>" : '';
    h += '<tr><td>'+j.name+'<div class=sub>'+j.id+'</div></td><td>'+j.preset+'</td><td class='+cls+'>'+j.status+(j.error?'<div class=sub>'+j.error+'</div>':'')+'</td><td>'+vid+'</td></tr>';
  }
  document.getElementById('lista').innerHTML = h + '</table>';
}
document.getElementById('go').onclick = async () => {
  const body = {name: document.getElementById('nombre').value,
                preset: document.getElementById('preset').value,
                texto: document.getElementById('texto').value};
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
        elif u.startswith("/files/") and u.endswith("/video.mp4"):
            jid = u.split("/")[2]
            if not re.fullmatch(r"[A-Za-z0-9_]+", jid):
                return self._json({"error": "id invalido"}, 400)
            p = os.path.join(job_path(jid), "video.mp4")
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
        if preset not in ("main1080", "main720prev", "hook_a10"):
            return self._json({"error": "preset invalido"}, 400)
        job = new_job(body.get("name", "trabajo"), preset, body.get("texto", ""))
        self._json(job, 201)

    def _serve_file(self, p):
        size = os.path.getsize(p)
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
        # trabajo real por HTTP con el preset rapido (hook_a10, segundos)
        req = urllib.request.Request("http://127.0.0.1:%d/api/jobs" % port,
                                     data=json.dumps({"name": "test-a10", "preset": "hook_a10",
                                                      "texto": "EDITOR TEST"}).encode(),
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
        print(safe("TEST OK a28: UI + POST + worker hook_a10 done (%d bytes)" % os.path.getsize(mp4)))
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
