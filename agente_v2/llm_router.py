#!/usr/bin/env python3
"""llm_router.py - Router multi-proveedor con failover para agente_v2.

Cadena de failover (solo proveedores gratuitos verificados 2026-12):
  1. Groq        (gsk_...)        - rapido, TPM 8000 free -> prompts cortos
  2. OpenRouter  (sk-or-v1-...)   - modelos :free, tool-calling
  3. Cohere      (cohere_...)     - command-a / command-a-plus, trial 1000/mes
  4. Gemini      (AQ...)          - AI Studio free tier
  5. Ollama local                 - fallback sin internet (localhost:11434)

Uso como modulo:
  from llm_router import chat
  resp = chat([{"role":"user","content":"hola"}], max_tokens=500)

Uso como CLI:
  python llm_router.py --salud          # verifica que backends responden
  python llm_router.py "texto"          # chat rapido con el primer backend vivo

Costo USD 0. Sin claves -> backend se salta (no rompe).
"""
import json
import os
import sys
import urllib.request
import urllib.error

TIMEOUT = 60

BACKENDS = [
    {
        "name": "groq",
        "env": "GROQ_API_KEY",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "model_env": "GROQ_MODEL",
        "default_model": "llama-3.3-70b-versatile",
        "needs_key": True,
    },
    {
        "name": "openrouter",
        "env": "OPENROUTER_API_KEY",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "model_env": "OPENROUTER_MODEL",
        "default_model": "openrouter/free",
        "needs_key": True,
    },
    {
        "name": "cohere",
        "env": "COHERE_API_KEY",
        "url": "https://api.cohere.ai/compatibility/v1/chat/completions",
        "model_env": "COHERE_MODEL",
        "default_model": "command-a-03-2025",
        "needs_key": True,
    },
    {
        "name": "gemini",
        "env": "GEMINI_API_KEY",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "model_env": "GEMINI_MODEL",
        "default_model": "gemini-2.5-flash",
        "needs_key": True,
    },
    {
        "name": "ollama",
        "env": None,
        "url": "http://127.0.0.1:11434/v1/chat/completions",
        "model_env": "OLLAMA_MODEL",
        "default_model": "coder-rapido",
        "needs_key": False,
    },
]

# Errores que deben disparar failover (no abortar la llamada)
RETRYABLE = (
    "too large", "token limit", "tokens per minute", "ITPM", "TPM",
    "input tokens", "output tokens", "maximum context", "context length",
    "rate limit", "rate_limit", "quota", "429", "503", "timeout",
    "timed out", "connection", "unavailable", "overloaded",
)


def _post(url, payload, headers=None, timeout=TIMEOUT):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _try_backend(backend, messages, max_tokens):
    """Intenta un backend. Devuelve (ok, texto_o_error, nombre)."""
    key = None
    if backend["needs_key"]:
        key = os.environ.get(backend["env"], "").strip()
        if not key:
            return False, f"sin clave ({backend['env']})", backend["name"]
    model = os.environ.get(backend["model_env"], backend["default_model"])
    payload = {"model": model, "messages": messages, "max_tokens": max_tokens}
    headers = {}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        resp = _post(backend["url"], payload, headers)
        content = resp["choices"][0]["message"]["content"]
        return True, content, backend["name"]
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            body = ""
        return False, f"HTTP {e.code} {body}", backend["name"]
    except Exception as e:  # DNS, timeout, etc.
        return False, f"{type(e).__name__}: {e}", backend["name"]


def chat(messages, max_tokens=800, backends=None):
    """Chat con failover automatico. Devuelve dict con content y backend usado.

    Si un backend falla con error reintentable (cuota, TPM, 5xx), sigue al
    siguiente. Si todos fallan, devuelve ok=False con el detalle por backend.
    """
    orden = backends or [b["name"] for b in BACKENDS]
    by_name = {b["name"]: b for b in BACKENDS}
    errores = []
    for name in orden:
        backend = by_name.get(name)
        if backend is None:
            continue
        ok, result, used = _try_backend(backend, messages, max_tokens)
        if ok:
            return {"ok": True, "content": result, "backend": used, "model_errors": errores}
        errores.append({"backend": used, "error": result})
        # Errores no reintentables de autenticacion tambien siguen al siguiente:
        # mejor probar otro backend que abortar (filosofia failover total).
        continue
    return {"ok": False, "content": "", "backend": None, "model_errors": errores}


def salud():
    """Ping liviano a cada backend. Devuelve lista de estados."""
    estados = []
    for b in BACKENDS:
        ok, result, name = _try_backend(
            b, [{"role": "user", "content": "Reply with exactly: PING"}], 10
        )
        estados.append({"backend": name, "ok": ok, "detalle": result[:120]})
    return estados


def main():
    if "--salud" in sys.argv:
        for e in salud():
            mark = "OK " if e["ok"] else "FAIL"
            print(f"[{mark}] {e['backend']}: {e['detalle']}")
        return
    texto = " ".join(a for a in sys.argv[1:] if not a.startswith("--")) or "Di HOLA"
    r = chat([{"role": "user", "content": texto}])
    if r["ok"]:
        print(f"Backend: {r['backend']}")
        print(r["content"])
    else:
        print("TODOS los backends fallaron:")
        for e in r["model_errors"]:
            print(f"  - {e['backend']}: {e['error']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
