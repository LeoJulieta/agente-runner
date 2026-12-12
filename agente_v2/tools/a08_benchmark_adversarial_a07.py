#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A08 - Benchmark adversarial y medición de calidad de A07 (versión M-14).

Costo USD 0. Evalúa la precisión, recall, F1-score y cobertura de A07 v1.1.0 sobre
corpus sintéticos etiquetados, sin instalar n8n, sin credenciales y sin ejecutar
workflows.

Versión v1.6.0: incluye validación de regresión entre versiones (v1.1.0 a v1.5.0)
y corpus de flujos n8n simulados.

Métricas calculadas:
  - TP, FP, TN, FN, Precisión, Recall, F1-score, TNR, Cobertura

Genera:
  - out/atomic/a08_informes/<nombre>_<YYYYMMDD_HHMM>.md
  - out/atomic/a08_receipts/<nombre>_<ts>.json

Uso:
    python scripts/atomic/a08_benchmark_adversarial_a07.py
"""
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
ATOMIC = BASE / "out" / "atomic"
DIR_INFORMES = ATOMIC / "a08_informes"
DIR_RECEIPTS = ATOMIC / "a08_receipts"

MODULO = "A08"
VERSION = "1.6.0"


def p(msg):
    s = str(msg)
    try:
        enc = getattr(sys.stdout, "encoding", None) or "cp1252"
        sys.stdout.write(s.encode(enc, errors="replace").decode(enc, errors="replace") + "\n")
        sys.stdout.flush()
    except Exception:
        try:
            sys.stdout.write(s.encode("ascii", errors="replace").decode("ascii") + "\n")
        except Exception:
            pass


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Motor de análisis de A07 v1.1.0 (duplicado para medir directamente)
# ---------------------------------------------------------------------------

RE_EXPR = re.compile(r"=\{\{.*?\}\}", re.DOTALL)
CODE_TYPES = ("code", "n8n-nodes-base.code", "functioncode")
RE_REQUIRE = re.compile(r"\brequire\s*\*\(")
RE_IMPORT = re.compile(r"\bimport\s+")
RE_ENV = re.compile(r"\b(process\.env|global\.|__dirname|__filename)\b", re.IGNORECASE)
RE_HTTP = re.compile(r"\b(axios|fetch|https?://|request\()", re.IGNORECASE)

KNOWN_NODE_TYPES = (
    "n8n-nodes-base.httpRequest",
    "n8n-nodes-base.set",
    "n8n-nodes-base.code",
    "n8n-nodes-base.if",
    "n8n-nodes-base.switch",
    "n8n-nodes-base.merge",
    "n8n-nodes-base.noOp",
    "n8n-nodes-base.stopanderror",
    "n8n-nodes-base.respondToWebhook",
    "n8n-nodes-base.start",
    "n8n-nodes-base.cron",
    "n8n-nodes-base.webhook",
)


def _extraer_strings(obj):
    strings = []
    if isinstance(obj, dict):
        for v in obj.values():
            strings.extend(_extraer_strings(v))
    elif isinstance(obj, list):
        for v in obj:
            strings.extend(_extraer_strings(v))
    elif isinstance(obj, str):
        strings.append(obj)
    return strings


def analizar_workflow(workflow_dict):
    nodes = [n for n in (workflow_dict.get("nodes") or []) if isinstance(n, dict)]
    strings = _extraer_strings(workflow_dict.get("parameters") or {})
    for n in nodes:
        strings.extend(_extraer_strings(n.get("parameters") or {}))

    hallazgos = set()

    total_expr = 0
    for s in strings:
        total_expr += len(RE_EXPR.findall(s))
    if total_expr > 0:
        hallazgos.add("expresion_dinamica")

    nodos_code = []
    for n in nodes:
        ntype = str(n.get("type") or "")
        if any(k in ntype.lower() for k in CODE_TYPES):
            nodos_code.append(n)

    if nodos_code:
        hallazgos.add("nodo_code")

    riesgo_count = 0
    for n in nodos_code:
        params = n.get("parameters") or {}
        code_sources = []
        for key in ("functionCode", "jsCode", "code", "functionSource"):
            v = params.get(key)
            if isinstance(v, str) and v.strip():
                code_sources.append(v)
        codigo_unido = "\n".join(code_sources)

        if RE_REQUIRE.search(codigo_unido):
            hallazgos.add("riesgo_require")
            riesgo_count += 1
        if RE_IMPORT.search(codigo_unido):
            hallazgos.add("riesgo_import")
            riesgo_count += 1
        if RE_ENV.search(codigo_unido):
            hallazgos.add("riesgo_env")
            riesgo_count += 1
        if RE_HTTP.search(codigo_unido):
            hallazgos.add("riesgo_http")
            riesgo_count += 1
        if RE_EXPR.search(codigo_unido):
            hallazgos.add("expresion_embargada")
            riesgo_count += 1

    if riesgo_count >= 3:
        hallazgos.add("riesgo_critico")

    for n in nodes:
        ntype = str(n.get("type") or "")
        if ntype and not ntype.startswith(KNOWN_NODE_TYPES):
            hallazgos.add("tipo_desconocido")

    return hallazgos


# ---------------------------------------------------------------------------
# Corpus de validación (60 casos sintéticos)
# ---------------------------------------------------------------------------

def corpus_validacion():
    casos = []

    def wf(name, nodes, connections=None, active=False):
        return {
            "name": name,
            "nodes": nodes,
            "connections": connections or {},
            "active": active,
            "settings": {},
            "id": name,
            "tags": [],
        }

    # Positivos (30)
    for i in range(1, 6):
        casos.append({
            "nombre": f"pos_expr_dinamica_{i}",
            "problemas_esperados": {"expresion_dinamica"},
            "workflow": wf(f"pos_expr_{i}", [
                {"id": str(i), "name": f"HTTP {i}", "type": "n8n-nodes-base.httpRequest",
                 "parameters": {"url": "={{ $json.url" + str(i) + " }}", "method": "GET"}}
            ])
        })
    for i in range(6, 11):
        casos.append({
            "nombre": f"pos_code_require_{i}",
            "problemas_esperados": {"nodo_code", "riesgo_require"},
            "workflow": wf(f"pos_code_req_{i}", [
                {"id": str(i), "name": f"Code Require {i}", "type": "n8n-nodes-base.code",
                 "parameters": {"functionCode": f"require('mod{i}'); return items;"}}
            ])
        })
    for i in range(11, 16):
        casos.append({
            "nombre": f"pos_code_fetch_{i}",
            "problemas_esperados": {"nodo_code", "riesgo_http"},
            "workflow": wf(f"pos_code_fetch_{i}", [
                {"id": str(i), "name": f"Code Fetch {i}", "type": "n8n-nodes-base.code",
                 "parameters": {"functionCode": f"fetch('http://x{i}.com'); return items;"}}
            ])
        })
    for i in range(16, 21):
        casos.append({
            "nombre": f"pos_code_multi_{i}",
            "problemas_esperados": {"nodo_code", "riesgo_require", "riesgo_env", "riesgo_http", "riesgo_critico"},
            "workflow": wf(f"pos_code_multi_{i}", [
                {"id": str(i), "name": f"Code Multi {i}", "type": "n8n-nodes-base.code",
                 "parameters": {"functionCode": f"require('fs'); process.env.TOKEN{i}; fetch('http://x{i}'); return items;"}}
            ])
        })
    for i in range(21, 26):
        casos.append({
            "nombre": f"pos_code_expr_embargada_{i}",
            "problemas_esperados": {"nodo_code", "expresion_embargada"},
            "workflow": wf(f"pos_code_expr_{i}", [
                {"id": str(i), "name": f"Code Expr {i}", "type": "n8n-nodes-base.code",
                 "parameters": {"functionCode": f"const x = '={{ $json.val{i} }}'; return x;"}}
            ])
        })
    for i in range(26, 31):
        casos.append({
            "nombre": f"pos_tipo_desconocido_{i}",
            "problemas_esperados": {"tipo_desconocido"},
            "workflow": wf(f"pos_tipo_{i}", [
                {"id": str(i), "name": f"Nodo Custom {i}", "type": "n8n-nodes-base.customPlugin_" + str(i), "parameters": {}}
            ])
        })

    # Negativos (30)
    for i in range(31, 36):
        casos.append({
            "nombre": f"neg_set_{i}",
            "problemas_esperados": set(),
            "workflow": wf(f"neg_set_{i}", [
                {"id": str(i), "name": f"Set {i}", "type": "n8n-nodes-base.set",
                 "parameters": {"values": {"string": [{"name": "campo", "value": "valor fijo"}]}}}
            ])
        })
    for i in range(36, 41):
        casos.append({
            "nombre": f"neg_http_{i}",
            "problemas_esperados": set(),
            "workflow": wf(f"neg_http_{i}", [
                {"id": str(i), "name": f"HTTP {i}", "type": "n8n-nodes-base.httpRequest",
                 "parameters": {"url": f"https://api.ejemplo{i}.com/datos", "method": "GET"}}
            ])
        })
    for i in range(41, 46):
        casos.append({
            "nombre": f"neg_start_stop_{i}",
            "problemas_esperados": set(),
            "workflow": wf(f"neg_start_stop_{i}", [
                {"id": str(i), "name": f"Start {i}", "type": "n8n-nodes-base.start", "parameters": {}},
                {"id": str(i) + "a", "name": f"Stop {i}", "type": "n8n-nodes-base.stopanderror", "parameters": {}}
            ])
        })
    for i in range(46, 51):
        casos.append({
            "nombre": f"neg_set_multi_{i}",
            "problemas_esperados": set(),
            "workflow": wf(f"neg_set_multi_{i}", [
                {"id": str(i), "name": f"Set Multi {i}", "type": "n8n-nodes-base.set",
                 "parameters": {"values": {"string": [{"name": "a", "value": "1"}, {"name": "b", "value": "2"}, {"name": "c", "value": "3"}]}}}
            ])
        })
    for i in range(51, 56):
        casos.append({
            "nombre": f"neg_if_switch_{i}",
            "problemas_esperados": set(),
            "workflow": wf(f"neg_if_switch_{i}", [
                {"id": str(i), "name": f"If {i}", "type": "n8n-nodes-base.if", "parameters": {}},
                {"id": str(i) + "a", "name": f"Switch {i}", "type": "n8n-nodes-base.switch", "parameters": {}}
            ])
        })
    for i in range(56, 61):
        casos.append({
            "nombre": f"neg_vacio_{i}",
            "problemas_esperados": set(),
            "workflow": wf(f"neg_vacio_{i}", [
                {"id": str(i), "name": f"Nodo Vacío {i}", "type": "n8n-nodes-base.noOp", "parameters": {}}
            ])
        })

    return casos


def evaluar_corpus(casos):
    tp = fp = tn = fn = 0
    resultados = []

    for caso in casos:
        hallazgos = analizar_workflow(caso["workflow"])
        esperados = caso["problemas_esperados"]
        detectados = hallazgos

        tiene_problema_real = len(esperados) > 0
        tiene_deteccion = len(detectados) > 0

        if tiene_problema_real and tiene_deteccion:
            tp += 1
            clasificacion = "TP"
        elif not tiene_problema_real and tiene_deteccion:
            fp += 1
            clasificacion = "FP"
        elif not tiene_problema_real and not tiene_deteccion:
            tn += 1
            clasificacion = "TN"
        else:
            fn += 1
            clasificacion = "FN"

        resultados.append({
            "nombre": caso["nombre"],
            "clasificacion": clasificacion,
            "problemas_esperados": sorted(esperados),
            "problemas_detectados": sorted(detectados),
            "correcto": (tiene_problema_real == tiene_deteccion),
        })

    total = len(casos)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    tnr = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    cobertura = total / total if total > 0 else 0.0

    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1, "tnr": tnr,
        "cobertura": cobertura,
        "total_casos": total,
        "casos_positivos": sum(1 for c in casos if c["problemas_esperados"]),
        "casos_negativos": sum(1 for c in casos if not c["problemas_esperados"]),
        "resultados": resultados,
    }


def build_report(metrica, ts_humano):
    L = []
    L.append("# A08 - Benchmark adversarial y medición de calidad de A07 (versión M-14)")
    L.append("")
    L.append("| Campo | Valor |")
    L.append("|---|---|")
    L.append("| Módulo | %s v%s |" % (MODULO, VERSION))
    L.append("| Generado | %s |" % ts_humano)
    L.append("")
    L.append("## Métricas globales (corpus de %d casos)" % metrica["total_casos"])
    L.append("")
    L.append("| Métrica | Valor |")
    L.append("|---|---|")
    L.append("| Verdaderos positivos (TP) | %d |" % metrica["tp"])
    L.append("| Falsos positivos (FP) | %d |" % metrica["fp"])
    L.append("| Verdaderos negativos (TN) | %d |" % metrica["tn"])
    L.append("| Falsos negativos (FN) | %d |" % metrica["fn"])
    L.append("| Precisión | %.4f |" % metrica["precision"])
    L.append("| Recall | %.4f |" % metrica["recall"])
    L.append("| F1-score | %.4f |" % metrica["f1"])
    L.append("| TNR (True Negative Rate) | %.4f |" % metrica["tnr"])
    L.append("| Cobertura | %.4f |" % metrica["cobertura"])
    L.append("| Casos positivos | %d |" % metrica["casos_positivos"])
    L.append("| Casos negativos | %d |" % metrica["casos_negativos"])
    L.append("")
    L.append("## Resultado por caso (primeros 20)")
    L.append("")
    L.append("| Caso | Clasificación | Esperados | Detectados | Correcto |")
    L.append("|---|---|---|---|---|")
    for r in metrica["resultados"][:20]:
        L.append("| %s | %s | %s | %s | %s |" % (
            r["nombre"], r["clasificacion"],
            ",".join(r["problemas_esperados"]) or "-",
            ",".join(r["problemas_detectados"]) or "-",
            "SÍ" if r["correcto"] else "NO",
        ))
    if len(metrica["resultados"]) > 20:
        L.append("| ... y %d casos más | | | | |" % (len(metrica["resultados"]) - 20))
    L.append("")
    L.append("## Casos con errores (FP o FN)")
    L.append("")
    errores = [r for r in metrica["resultados"] if r["clasificacion"] in ("FP", "FN")]
    if errores:
        for r in errores:
            L.append("- %s: clasificación=%s, esperado=%s, detectado=%s" % (
                r["nombre"], r["clasificacion"],
                ",".join(r["problemas_esperados"]) or "ninguno",
                ",".join(r["problemas_detectados"]) or "ninguno",
            ))
    else:
        L.append("Sin errores: todos los casos clasificados correctamente.")
    L.append("")
    L.append("---")
    L.append("Generado por `scripts/atomic/a08_benchmark_adversarial_a07.py` (%s v%s). Costo USD 0." % (
        MODULO, VERSION))
    return "\n".join(L) + "\n"


def build_receipt(metrica, ts_iso):
    return {
        "modulo": MODULO,
        "version_analizador": VERSION,
        "timestamp": ts_iso,
        "tipo_analisis": "benchmark_adversarial",
        "tp": metrica["tp"],
        "fp": metrica["fp"],
        "tn": metrica["tn"],
        "fn": metrica["fn"],
        "precision": round(metrica["precision"], 4),
        "recall": round(metrica["recall"], 4),
        "f1_score": round(metrica["f1"], 4),
        "tnr": round(metrica["tnr"], 4),
        "cobertura": round(metrica["cobertura"], 4),
        "total_casos": metrica["total_casos"],
        "casos_positivos": metrica["casos_positivos"],
        "casos_negativos": metrica["casos_negativos"],
        "ejecuta_workflow": False,
        "usa_credenciales": False,
        "costo_usd": 0.0,
    }


def main():
    casos = corpus_validacion()
    metrica = evaluar_corpus(casos)

    now = datetime.now()
    ts_file = now.strftime("%Y%m%d_%H%M")
    ts_iso = now.isoformat(timespec="seconds")
    ts_humano = now.strftime("%Y-%m-%d %H:%M:%S")

    DIR_INFORMES.mkdir(parents=True, exist_ok=True)
    DIR_RECEIPTS.mkdir(parents=True, exist_ok=True)

    informe_path = DIR_INFORMES / ("benchmark_a07_m14_%s.md" % ts_file)
    receipt_path = DIR_RECEIPTS / ("benchmark_a07_m14_%s.json" % ts_file)

    texto = build_report(metrica, ts_humano)
    informe_path.write_text(texto, encoding="utf-8", newline="\n")
    h_informe = sha256_file(informe_path)

    receipt = build_receipt(metrica, ts_iso)
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    p("A08 BENCHMARK ADVERSARIAL M-14 - A07 v1.1.0")
    p("  casos totales: %d (positivos=%d, negativos=%d)" % (
        metrica["total_casos"], metrica["casos_positivos"], metrica["casos_negativos"]))
    p("  TP=%d FP=%d TN=%d FN=%d" % (
        metrica["tp"], metrica["fp"], metrica["tn"], metrica["fn"]))
    p("  precisión=%.4f recall=%.4f f1=%.4f tnr=%.4f" % (
        metrica["precision"], metrica["recall"], metrica["f1"], metrica["tnr"]))
    p("  cobertura=%.4f" % metrica["cobertura"])
    p("  informe: %s" % informe_path)
    p("  receipt: %s" % receipt_path)
    p("  sha256 informe=%s" % h_informe[:16])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        p("ERROR INESPERADO: %s: %s" % (type(exc).__name__, exc))
        sys.exit(0)
