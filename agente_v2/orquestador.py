#!/usr/bin/env python3
"""orquestador.py - Agente superior v2 (entry point unico).

Une las tres capacidades que ya existian pero nunca estuvieron conectadas:
  1. labs/            -> motor de hipotesis P/L/D/E (lab_engine, baseline
                         INVIOLABLE, gates constitucionales, contrato PR-D)
  2. Enjambre A06/A07 -> auditoria estatica de workflows n8n (explotando las
                         oportunidades de Upwork detectadas en Scout)
  3. llm_router       -> failover multi-proveedor solo-gratis (Groq ->
                         OpenRouter -> Cohere -> Gemini -> Ollama)

Cada ciclo (tick) ejecuta, en orden seguro:
  a. Salud de backends LLM (sin gastar cuota si todo esta caido)
  b. Auditoria n8n de workflows pendientes en inbox/ (si hay)
  c. 1 tick de hipotesis del lab (delega en lab_engine via labs_bridge)
  d. Resumen LLM corto (opcional, 1 llamada) sobre el estado del ciclo
  e. Escritura de receipt JSON con hashes (patron verificado M-02..M-19)

Modos:
  python orquestador.py --salud            # solo salud LLM + catalogo lab
  python orquestador.py --tick             # 1 ciclo completo
  python orquestador.py --auditar wf.json  # auditoria n8n puntual (A06+A07)
  python orquestador.py --labs H041        # tick de una hipotesis puntual

Costo USD 0. Nunca hace push, nunca publica, nunca inserta en lab_results
directamente (eso es exclusivo de lab_engine y sus gates).
"""
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from llm_router import chat, salud  # noqa: E402
from labs_bridge import LabBridge   # noqa: E402

BASE = os.path.dirname(os.path.abspath(__file__))
INBOX = os.path.join(BASE, "inbox_workflows")
OUTDIR = os.path.join(BASE, "out")
RECEIPTS = os.path.join(OUTDIR, "receipts")


def _safe(s):
    return str(s).encode("ascii", "replace").decode("ascii")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def auditar_n8n(ruta_json):
    """Auditoria A06+A07 sobre un workflow n8n exportado. Devuelve informe.

    API real de los baselines congelados: analyze(data) en ambos modulos
    (verificado 2026-12-12; versiones previas buscaban 'analizar' y no
    encontraban la funcion).
    """
    sys.path.insert(0, os.path.join(BASE, "tools"))
    informe = {"archivo": ruta_json, "sha256": None, "a06": None, "a07": None,
               "error": None}
    try:
        informe["sha256"] = _sha256(ruta_json)
        with open(ruta_json, encoding="utf-8") as f:
            wf = json.load(f)
        for clave, modname in (("a06", "a06_analizador_n8n"),
                               ("a07", "a07_analizador_expresiones_code")):
            try:
                mod = __import__(modname)
                fn = getattr(mod, "analyze", None) or getattr(mod, "analizar", None)
                informe[clave] = fn(wf) if fn else {"sin_api": modname}
            except Exception as e:
                informe[clave] = {"error": f"{type(e).__name__}: {e}"}
    except Exception as e:
        informe["error"] = f"{type(e).__name__}: {e}"
    return informe


def tick(repo_root=".", hip_id=None, usar_llm=True):
    """1 ciclo completo. Devuelve el receipt (tambien lo persiste)."""
    t0 = time.time()
    os.makedirs(RECEIPTS, exist_ok=True)
    receipt = {
        "tipo": "agente_v2_tick",
        "ts": datetime.now(timezone.utc).isoformat(),
        "repo_root": repo_root,
        "pasos": {},
    }

    # (a) Salud LLM
    try:
        receipt["pasos"]["salud_llm"] = salud()
    except Exception as e:
        receipt["pasos"]["salud_llm"] = [{"error": str(e)}]

    # (b) Auditoria n8n de inbox
    pendientes = []
    if os.path.isdir(INBOX):
        pendientes = sorted(
            os.path.join(INBOX, f) for f in os.listdir(INBOX)
            if f.endswith(".json")
        )
    receipt["pasos"]["n8n_pendientes"] = len(pendientes)
    receipt["pasos"]["n8n_auditorias"] = [auditar_n8n(p) for p in pendientes[:5]]

    # (c) Lab: catalogo + tick de hipotesis
    lab = LabBridge(repo_root)
    receipt["pasos"]["lab_catalogo"] = lab.resumen_catalogo()
    if hip_id:
        receipt["pasos"]["lab_tick"] = lab.tick_hipotesis(hip_id)
    else:
        ids = lab.listar_hipotesis()
        receipt["pasos"]["lab_siguiente_sugerido"] = ids[0] if ids else None

    # (d) Resumen LLM (1 llamada, failover incluido)
    if usar_llm:
        resumen_prompt = (
            "Eres el resumen de un ciclo autonomo. Backends LLM y catalogo lab "
            "estan en el contexto. Responde en 3 lineas: estado, siguiente "
            f"accion, riesgo. Datos: {json.dumps(receipt['pasos'], default=str)[:3000]}"
        )
        r = chat([{"role": "user", "content": resumen_prompt}], max_tokens=300)
        receipt["pasos"]["resumen_llm"] = {
            "ok": r["ok"], "backend": r["backend"],
            "texto": _safe(r["content"])[:1000],
        }
    else:
        receipt["pasos"]["resumen_llm"] = {"ok": False, "motivo": "desactivado"}

    receipt["duracion_s"] = round(time.time() - t0, 2)

    # (e) Receipt persistido con hash en el nombre
    blob = json.dumps(receipt, sort_keys=True, ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(blob).hexdigest()[:12]
    nombre = f"tick_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{digest}.json"
    with open(os.path.join(RECEIPTS, nombre), "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2, ensure_ascii=False)
    receipt["receipt_archivo"] = nombre
    return receipt


def main():
    args = sys.argv[1:]
    root = "."
    if "--root" in args:
        root = args[args.index("--root") + 1]
    if "--salud" in args:
        print("=== Salud LLM ===")
        for e in salud():
            print(f"[{'OK ' if e['ok'] else 'FAIL'}] {e['backend']}: {e['detalle']}")
        print("\n=== Catalogo lab ===")
        print(json.dumps(LabBridge(root).resumen_catalogo(), indent=2, ensure_ascii=False))
        return
    if "--auditar" in args:
        ruta = args[args.index("--auditar") + 1]
        print(json.dumps(auditar_n8n(ruta), indent=2, ensure_ascii=False, default=str))
        return
    if "--labs" in args:
        hid = args[args.index("--labs") + 1]
        r = LabBridge(root).tick_hipotesis(hid)
        print(json.dumps(r, indent=2, ensure_ascii=False))
        return
    # Default: tick completo
    hip = None
    if "--tick" in args and len(args) > args.index("--tick") + 1:
        hip = args[args.index("--tick") + 1]
    rec = tick(root, hip_id=hip, usar_llm="--sin-llm" not in args)
    print(_safe(json.dumps(rec, indent=2, ensure_ascii=False, default=str))[:4000])
    print(f"\nReceipt: {rec.get('receipt_archivo')}")


if __name__ == "__main__":
    main()
