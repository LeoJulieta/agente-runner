#!/usr/bin/env python3
"""a20_n8n_backlot.py - Workflow n8n listo para importar: Backlot A11 (E35).

Que suma n8n aca (sin instalar n8n en esta PC, regla del proyecto):
  - DISPARADOR automatico (webhook/cron) en vez de abrir Backlot a mano.
  - Cola con poll: inicia job async (X-Backlot-Async: 1), espera y consulta
    /api/jobs/<id> hasta completed, con reintentos configurables en n8n.
  - Entrega: descarga el MP4 y lo deja como artefacto del flujo (siguiente
    paso manual: pasarlo al agente de Shorts / entrega del gig).
  - Notificaciones centralizadas (el nodo de mensaje va donde el usuario use n8n).
El JSON no lleva credenciales: la URL de Backlot viene de $env.BACKLOT_URL
(la sesion A11 efimera la imprime como BACKLOT_ENDPOINT).

  --demo   genera out/n8n_backlot/workflow_backlot_n8n.json + README
  --test   valida estructura (nodos/conexiones) y que no haya credenciales
Costo USD 0. Creada por la fabrica A15 (E35).
"""
import argparse
import hashlib
import json
import os
import sys

VERSION = "1.0.0"


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def build_workflow():
    pos = {"x": 0, "y": 0}

    def node(name, typ, params):
        pos["x"] += 260
        return {"id": name.lower().replace(" ", "-"), "name": name, "type": typ,
                "typeVersion": 1, "position": [pos["x"], pos["y"]], "parameters": params}
    nodes = [
        node("Entrada webhook", "n8n-nodes-base.webhook",
             {"httpMethod": "POST", "path": "backlot-job", "responseMode": "responseNode",
              "options": {}}),
        node("Iniciar job Backlot", "n8n-nodes-base.httpRequest",
             {"method": "POST", "url": "={{ $env.BACKLOT_URL }}/api/jobs",
              "sendHeaders": True,
              "headerParameters": {"parameters": [{"name": "X-Backlot-Async", "value": "1"}]},
              "sendBody": True, "contentType": "jsonBody",
              "body": "={{ JSON.stringify($json.body || {}) }}", "options": {"timeout": 120000}}),
        node("Esperar 30s", "n8n-nodes-base.wait",
             {"amount": 30, "unit": "seconds"}),
        node("Consultar job", "n8n-nodes-base.httpRequest",
             {"method": "GET", "url": "={{ $env.BACKLOT_URL }}/api/jobs/{{ $json.id }}",
              "options": {"timeout": 60000}}),
        node("¿Listo?", "n8n-nodes-base.if",
             {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose"},
                             "conditions": [{"id": "cond-1", "leftValue": "={{ $json.status }}",
                                             "rightValue": "completed",
                                             "operator": {"type": "string", "operation": "equals"}}],
                             "combinator": "and"},
              "options": {}}),
        node("Descargar resultado", "n8n-nodes-base.httpRequest",
             {"method": "GET", "url": "={{ $env.BACKLOT_URL }}{{ $json.result_url }}",
              "options": {"timeout": 300000, "responseFormat": "file"}}),
        node("Responder OK", "n8n-nodes-base.respondToWebhook",
             {"respondWith": "json",
              "responseBody": "={{ JSON.stringify({ ok: true, status: $json.status }) }}",
              "options": {}}),
    ]
    def link(src, dst, idx=0):
        return {src: {"main": [[{"node": dst, "type": "main", "index": idx}]]}}
    connections = {}
    connections.update(link("Entrada webhook", "Iniciar job Backlot"))
    connections.update(link("Iniciar job Backlot", "Esperar 30s"))
    connections.update(link("Esperar 30s", "Consultar job"))
    connections.update(link("Consultar job", "¿Listo?"))
    connections["¿Listo?"] = {"main": [[{"node": "Descargar resultado", "type": "main", "index": 0}],
                                      [{"node": "Esperar 30s", "type": "main", "index": 0}]]}
    connections.update(link("Descargar resultado", "Responder OK"))
    return {"name": "A11 Backlot async clips (A20)", "nodes": nodes,
            "connections": connections, "settings": {"executionOrder": "v1"},
            "meta": {"createdBy": "a20_n8n_backlot v" + VERSION,
                     "note": "Sin credenciales: BACKLOT_URL por env. Importar en un n8n propio."}}


def validate(wf):
    names = [n["name"] for n in wf["nodes"]]
    conns = wf["connections"]
    ok = all(k in names for k in conns)
    ok = ok and "Entrada webhook" in names and "Descargar resultado" in names
    raw = json.dumps(wf)
    ok = ok and "credentials" not in raw and "apiKey" not in raw
    return ok


README = ("# A20 - n8n <-> Backlot A11\n\n"
          "Importar `workflow_backlot_n8n.json` en un n8n propio (no instalado aca, "
          "regla del proyecto) y fijar env BACKLOT_URL con el endpoint de la sesion A11.\n\n"
          "Beneficio concreto: disparo automatico por webhook, job async con poll y "
          "reintentos configurables, descarga del MP4 como artefacto y respuesta final. "
          "Encaja con el tick del agente (cada 4h) y con la entrega del gig: el clip hero "
          "entra sin abrir Backlot a mano. Sin credenciales en el JSON.\n")


def generar(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    wf = build_workflow()
    assert validate(wf), "workflow invalido"
    p = os.path.join(out_dir, "workflow_backlot_n8n.json")
    txt = json.dumps(wf, indent=1, ensure_ascii=False)
    open(p, "w", encoding="utf-8").write(txt)
    open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8").write(README)
    h = hashlib.sha256(txt.encode("utf-8")).hexdigest()
    print(safe("WORKFLOW n8n generado: %s (%d nodos) sha256=%s" % (p, len(wf["nodes"]), h[:16])))
    return p


def selftest():
    wf = build_workflow()
    assert validate(wf)
    assert len(wf["nodes"]) == 7
    print(safe("TEST OK a20: 7 nodos, conexiones cerradas, sin credenciales"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--out-dir", default=os.path.join("out", "n8n_backlot"))
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.demo:
        generar(a.out_dir)
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
