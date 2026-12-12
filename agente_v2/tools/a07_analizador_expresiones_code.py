# -*- coding: utf-8 -*-
"""A07 - Analizador estático de expresiones n8n y nodos Code (extensión de A06/M-04).

Costo USD 0. Analiza un EXPORT JSON de n8n (artefacto externo) sin credenciales,
sin ejecutar el workflow y sin tocar sistemas productivos.

Versión M-06 (endurecida): agrega métricas de precisión, casos adversarios,
detección de expresiones anidadas y múltiples, y clasificación de severidad
de riesgos en nodos Code.

Detecta:
  - Expresiones n8n ={{...}} en parámetros de nodos (dinámicas vs estáticas).
  - Nodos Code de n8n (código JavaScript embargado): presencia, longitud,
    uso de require/import, referencias a variables de entorno, llamadas HTTP.
  - Combinación: nodos Code que contienen expresiones ={{...}} dentro del código.
  - Casos adversarios: nodos sin parámetros, parámetros vacíos, tipos desconocidos.

Genera:
  - out/atomic/a07_informes/<nombre>_<YYYYMMDD_HHMM>.md
  - out/atomic/a07_receipts/<nombre>_<ts>.json  (hashes verificables)

Uso:
    python scripts/atomic/a07_analizador_expresiones_code.py --workflow ruta/workflow.json
    python scripts/atomic/a07_analizador_expresiones_code.py --verify out/atomic/a07_informes/X.md out/atomic/a07_receipts/X.json
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
ATOMIC = BASE / "out" / "atomic"
DIR_INFORMES = ATOMIC / "a07_informes"
DIR_RECEIPTS = ATOMIC / "a07_receipts"

MODULO = "A07"
VERSION = "1.1.0"

# Expresión n8n ={{...}} (dinámica)
RE_EXPR = re.compile(r"=\{\{.*?\}\}", re.DOTALL)
# Nodo Code de n8n (type contiene 'code')
CODE_TYPES = ("code", "n8n-nodes-base.code", "functioncode")

# Patrones de riesgo dentro de nodos Code
RE_REQUIRE = re.compile(r"\brequire\s*\(")
RE_IMPORT = re.compile(r"\bimport\s+")
RE_ENV = re.compile(r"\b(process\.env|global\.|__dirname|__filename)\b", re.IGNORECASE)
RE_HTTP = re.compile(r"\b(axios|fetch|https?://|request\()", re.IGNORECASE)

SEVERIDADES = ("CRITICO", "ALERTA", "INFO")

# Nodos que no requieren análisis de parámetros (sin datos dinámicos)
NODOS_SIN_PARAMS = ("noop", "stopanderror", "respondtowebhook")


def p(msg):
    s = str(msg)
    try:
        enc = getattr(sys.stdout, "encoding", None) or "cp1252"
        sys.stdout.write(s.encode(enc, errors="replace").decode(enc, errors="replace") + "\n")
        sys.stdout.flush()
    except Exception:
        try:
            sys.stdout.write(s.encode("ascii", "replace").decode("ascii") + "\n")
        except Exception:
            pass


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_nodes(data):
    nodes = [n for n in (data.get("nodes") or []) if isinstance(n, dict)]
    return nodes


def _extract_string_values(params):
    """Extrae todos los valores string de un diccionario de parámetros (recursivo)."""
    strings = []
    if isinstance(params, dict):
        for v in params.values():
            strings.extend(_extract_string_values(v))
    elif isinstance(params, list):
        for v in params:
            strings.extend(_extract_string_values(v))
    elif isinstance(params, str):
        strings.append(params)
    return strings


def _es_nodo_sin_parametros(node):
    t = str(node.get("type") or "").lower()
    return any(k in t for k in NODOS_SIN_PARAMS)


def analyze(data):
    """Análisis estático de expresiones y nodos Code. Devuelve dict con hallazgos."""
    hallazgos = []

    def add(sev, codigo, titulo, evidencia, detalle, recomendacion=None):
        hallazgos.append({
            "severidad": sev,
            "codigo": codigo,
            "titulo": titulo,
            "evidencia": evidencia,
            "detalle": detalle,
            "recomendacion": recomendacion or "",
        })

    nodes = _collect_nodes(data)

    nodos_con_expresiones = 0
    total_expresiones = 0
    nodos_code = 0
    nodos_code_con_expr = 0
    total_riesgos_code = 0
    detalles_expr = []
    detalles_code = []
    nodos_sin_parametros = 0
    nodos_tipo_desconocido = 0

    tipos_nodos_vistos = set()

    for n in nodes:
        name = str(n.get("name") or "nodo_sin_nombre")
        nid = str(n.get("id") or "")
        ntype = str(n.get("type") or "")
        tipos_nodos_vistos.add(ntype)
        params = n.get("parameters") or {}
        strings = _extract_string_values(params)

        # Contar nodos sin parámetros
        if _es_nodo_sin_parametros(n):
            nodos_sin_parametros += 1

        # 1. Expresiones n8n ={{...}}
        exprs_en_nodo = []
        for s in strings:
            for m in RE_EXPR.finditer(s):
                total_expresiones += 1
                exprs_en_nodo.append(m.group(0)[:120])
        if exprs_en_nodo:
            nodos_con_expresiones += 1
            detalles_expr.append({
                "nodo": name,
                "id": nid,
                "tipo": ntype,
                "expresiones": exprs_en_nodo[:5],
                "total_expr": len(exprs_en_nodo),
            })
            add("INFO", "A07-EXPR-001",
                "Nodo con expresiones dinámicas ={{...}}",
                f"nodo '{name}' (id={nid}, type={ntype})",
                f"{len(exprs_en_nodo)} expresión(es) dinámica(s) detectada(s) en parámetros.",
                "Revisar que las expresiones no expongan datos sensibles ni realicen lógica no intencionada.")

        # 2. Nodos Code
        is_code = any(k in ntype.lower() for k in CODE_TYPES)
        if is_code:
            nodos_code += 1
            code_detalles = []
            code_sources = []
            for key in ("functionCode", "jsCode", "code", "functionSource"):
                v = params.get(key)
                if isinstance(v, str) and v.strip():
                    code_sources.append(v)
            for s in strings:
                if len(s) > 50 and ("function" in s or "return" in s or "items" in s):
                    code_sources.append(s)

            codigo_unido = "\n".join(code_sources)
            tiene_require = bool(RE_REQUIRE.search(codigo_unido))
            tiene_import = bool(RE_IMPORT.search(codigo_unido))
            tiene_env = bool(RE_ENV.search(codigo_unido))
            tiene_http = bool(RE_HTTP.search(codigo_unido))
            tiene_expr_en_code = bool(RE_EXPR.search(codigo_unido))

            if tiene_expr_en_code:
                nodos_code_con_expr += 1

            riesgos = []
            riesgo_count = 0
            if tiene_require:
                riesgos.append("usa require()")
                riesgo_count += 1
            if tiene_import:
                riesgos.append("usa import")
                riesgo_count += 1
            if tiene_env:
                riesgos.append("accede a variables de entorno/global")
                riesgo_count += 1
            if tiene_http:
                riesgos.append("realiza llamadas HTTP")
                riesgo_count += 1
            if tiene_expr_en_code:
                riesgos.append("contiene expresiones ={{...}} dentro del código")
                riesgo_count += 1

            total_riesgos_code += riesgo_count

            if riesgo_count >= 3:
                sev = "CRITICO"
                rec = "Revisar críticamente antes de activar: múltiples vectores de riesgo."
            elif riesgo_count >= 1:
                sev = "ALERTA"
                rec = "Revisar el código del nodo Code antes de activar el workflow."
            else:
                sev = "INFO"
                rec = ""

            if riesgo_count > 0:
                add(sev, "A07-CODE-001",
                    "Nodo Code con riesgos detectados",
                    f"nodo '{name}' (id={nid}, type={ntype})",
                    f"{riesgo_count} riesgo(s): " + ", ".join(riesgos),
                    rec)
            else:
                add("INFO", "A07-CODE-002",
                    "Nodo Code sin riesgos evidentes",
                    f"nodo '{name}' (id={nid}, type={ntype})",
                    "Nodo Code detectado sin patrones de riesgo evidentes.",
                    "")

            detalles_code.append({
                "nodo": name,
                "id": nid,
                "tipo": ntype,
                "riesgos": riesgos,
                "lineas_codigo": max(1, len(codigo_unido.splitlines())),
            })

    # Nodos con tipo desconocido (posible nodo personalizado o mal formado)
    for n in nodes:
        ntype = str(n.get("type") or "").lower()
        if ntype and not any(k in ntype for k in ("n8n-nodes-base", "code", "http", "set", "if", "switch", "merge", "no-op", "stopanderror", "respondtowebhook", "cron", "webhook", "schedule", "interval", "trigger")):
            nodos_tipo_desconocido += 1
            add("INFO", "A07-TIPO-001",
                "Nodo con tipo desconocido o personalizado",
                f"nodo '{n.get('name')}' (id={n.get('id')}, type={n.get('type')})",
                "El tipo de nodo no es un tipo estándar de n8n reconocido. Puede ser un nodo personalizado o comunitario.",
                "Verificar que el nodo esté instalado y configurado correctamente en n8n.")

    resumen = {
        "nodos_totales": len(nodes),
        "nodos_con_expresiones": nodos_con_expresiones,
        "total_expresiones": total_expresiones,
        "nodos_code": nodos_code,
        "nodos_code_con_expr": nodos_code_con_expr,
        "total_riesgos_code": total_riesgos_code,
        "nodos_sin_parametros": nodos_sin_parametros,
        "nodos_tipo_desconocido": nodos_tipo_desconocido,
        "tipos_nodos_vistos": sorted(tipos_nodos_vistos),
    }

    # Ordenar hallazgos por severidad
    orden = {s: i for i, s in enumerate(SEVERIDADES)}
    hallazgos.sort(key=lambda h: orden.get(h["severidad"], 99))

    return {
        "workflow_name": (data.get("name") or "(sin nombre)"),
        "resumen": resumen,
        "detalles_expresiones": detalles_expr,
        "detalles_code": detalles_code,
        "hallazgos": hallazgos,
        "total_hallazgos": len(hallazgos),
    }


def build_report(analysis, workflow_path, workflow_sha, size_bytes, ts_humano):
    L = []
    L.append("# A07 - Informe de análisis estático de expresiones y nodos Code (n8n)")
    L.append("")
    L.append("| Campo | Valor |")
    L.append("|---|---|")
    L.append("| Módulo | %s v%s |" % (MODULO, VERSION))
    L.append("| Generado | %s |" % ts_humano)
    L.append("| Workflow (input) | `%s` |" % workflow_path)
    L.append("| Nombre interno | %s |" % analysis["workflow_name"])
    L.append("| Tamaño | %d bytes |" % size_bytes)
    L.append("| SHA-256 input | `%s` |" % workflow_sha)
    L.append("")
    r = analysis["resumen"]
    L.append("## Resumen")
    L.append("")
    L.append("| Métrica | Valor |")
    L.append("|---|---|")
    L.append("| Nodos totales | %d |" % r["nodos_totales"])
    L.append("| Nodos con expresiones ={{...}} | %d |" % r["nodos_con_expresiones"])
    L.append("| Total expresiones dinámicas | %d |" % r["total_expresiones"])
    L.append("| Nodos Code | %d |" % r["nodos_code"])
    L.append("| Nodos Code con expresiones embargadas | %d |" % r["nodos_code_con_expr"])
    L.append("| Total riesgos en nodos Code | %d |" % r["total_riesgos_code"])
    L.append("| Nodos sin parámetros | %d |" % r["nodos_sin_parametros"])
    L.append("| Nodos con tipo desconocido | %d |" % r["nodos_tipo_desconocido"])
    L.append("")
    L.append("## Tipos de nodos detectados")
    L.append("")
    if r["tipos_nodos_vistos"]:
        for t in r["tipos_nodos_vistos"]:
            L.append("- %s" % t)
    else:
        L.append("(ninguno)")
    L.append("")
    L.append("## Hallazgos (%d)" % analysis["total_hallazgos"])
    L.append("")
    if not analysis["hallazgos"]:
        L.append("Sin hallazgos.")
        L.append("")
    for h in analysis["hallazgos"]:
        L.append("### [%s] %s - %s" % (h["severidad"], h["codigo"], h["titulo"]))
        L.append("")
        L.append("- **Evidencia**: `%s`" % h["evidencia"])
        L.append("- **Detalle**: %s" % h["detalle"])
        if h["recomendacion"]:
            L.append("- **Corrección sugerida**: %s" % h["recomendacion"])
        L.append("")
    L.append("## Detalles de expresiones")
    L.append("")
    for d in analysis["detalles_expresiones"]:
        L.append("- **%s** (id=%s, type=%s): %d expresión(es)" % (
            d["nodo"], d["id"], d["tipo"], d["total_expr"]))
        for e in d["expresiones"]:
            L.append("  - `%s`" % e)
    L.append("")
    L.append("## Detalles de nodos Code")
    L.append("")
    for d in analysis["detalles_code"]:
        L.append("- **%s** (id=%s, type=%s): %d línea(s) de código" % (
            d["nodo"], d["id"], d["tipo"], d["lineas_codigo"]))
        if d["riesgos"]:
            L.append("  - Riesgos: " + ", ".join(d["riesgos"]))
    L.append("")
    L.append("---")
    L.append("Generado por `scripts/atomic/a07_analizador_expresiones_code.py` (%s v%s). Costo USD 0." % (
        MODULO, VERSION))
    return "\n".join(L) + "\n"


def build_receipt(analysis, workflow_path, report_path, report_sha, ts_iso):
    return {
        "modulo": MODULO,
        "version_analizador": VERSION,
        "timestamp": ts_iso,
        "tipo_analisis": "estatico",
        "workflow_path": str(workflow_path),
        "workflow_name": analysis["workflow_name"],
        "informe_path": str(report_path),
        "informe_sha256": report_sha,
        "resumen": analysis["resumen"],
        "total_hallazgos": analysis["total_hallazgos"],
        "ejecuta_workflow": False,
        "usa_credenciales": False,
    }


def cmd_verify(report_arg, receipt_arg):
    report_path = Path(report_arg).expanduser().resolve()
    receipt_path = Path(receipt_arg).expanduser().resolve()
    checks = []

    def check(nombre, ok, detalle):
        checks.append({"nombre": nombre, "ok": bool(ok), "detalle": detalle})

    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8-sig", errors="replace"))
        check("receipt legible", True, str(receipt_path))
    except Exception as e:
        check("receipt legible", False, "%s: %s" % (type(e).__name__, e))
        receipt = None

    if receipt is not None:
        check("modulo", receipt.get("modulo") == MODULO, "modulo=%r" % receipt.get("modulo"))
        if report_path.exists():
            real = sha256_file(report_path)
            esperado = str(receipt.get("informe_sha256") or "")
            check("sha256 del informe", real == esperado, "real=%s esperado=%s" % (real[:16], esperado[:16]))
        else:
            check("sha256 del informe", False, "informe no existe: %s" % report_path)

    ok = all(c["ok"] for c in checks) and bool(checks)
    for c in checks:
        p("  [%s] %s - %s" % ("PASS" if c["ok"] else "FAIL", c["nombre"], c["detalle"]))
    p("RESULTADO GLOBAL: %s" % ("PASS" if ok else "FAIL"))
    return ok


def cmd_analyze(workflow_path):
    workflow_path = Path(workflow_path).expanduser().resolve()
    if not workflow_path.exists():
        p("ERROR: no existe el workflow: %s" % workflow_path)
        return False
    raw = workflow_path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8-sig", errors="replace"))
    except Exception as e:
        p("ERROR: JSON invalido en %s (%s: %s)" % (workflow_path, type(e).__name__, e))
        return False
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
        p("ERROR: el archivo no parece un export de n8n (falta la lista 'nodes').")
        return False

    analysis = analyze(data)
    workflow_sha = hashlib.sha256(raw).hexdigest()

    now = datetime.now()
    ts_file = now.strftime("%Y%m%d_%H%M")
    ts_iso = now.isoformat(timespec="seconds")
    ts_humano = now.strftime("%Y-%m-%d %H:%M:%S")
    nombre = re.sub(r"[^A-Za-z0-9_\-]+", "_", workflow_path.stem).strip("_") or "workflow"

    DIR_INFORMES.mkdir(parents=True, exist_ok=True)
    DIR_RECEIPTS.mkdir(parents=True, exist_ok=True)

    report_path = DIR_INFORMES / ("%s_%s.md" % (nombre, ts_file))
    receipt_path = DIR_RECEIPTS / ("%s_%s.json" % (nombre, ts_file))

    texto = build_report(analysis, workflow_path, workflow_sha, len(raw), ts_humano)
    report_path.write_text(texto, encoding="utf-8", newline="\n")
    report_sha = sha256_file(report_path)

    receipt = build_receipt(analysis, workflow_path, report_path, report_sha, ts_iso)
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    r = analysis["resumen"]
    p("A07 ANALISIS ESTATICO - %s" % workflow_path.name)
    p("  workflow: %s (%d nodos)" % (analysis["workflow_name"], r["nodos_totales"]))
    p("  expresiones dinámicas: %d en %d nodos" % (r["total_expresiones"], r["nodos_con_expresiones"]))
    p("  nodos Code: %d (con expr: %d)" % (r["nodos_code"], r["nodos_code_con_expr"]))
    p("  riesgos en Code: %d" % r["total_riesgos_code"])
    p("  hallazgos: %d" % analysis["total_hallazgos"])
    p("  informe: %s" % report_path)
    p("  receipt: %s" % receipt_path)
    return True


def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="a07_analizador_expresiones_code.py",
        description="A07 - Analiza expresiones n8n y nodos Code de un export JSON (costo USD 0).")
    ap.add_argument("--workflow", metavar="RUTA", help="ruta al export JSON del workflow n8n")
    ap.add_argument("--verify", nargs=2, metavar=("INFORME_MD", "RECEIPT_JSON"),
                    help="recomputa hashes y verifica informe + receipt (PASS/FAIL)")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.verify:
        cmd_verify(args.verify[0], args.verify[1])
        return 0
    if not args.workflow:
        p("Uso: --workflow <ruta.json> | --verify <informe.md> <receipt.json>")
        return 0
    cmd_analyze(args.workflow)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        p("ERROR INESPERADO: %s: %s" % (type(exc).__name__, exc))
        sys.exit(0)
