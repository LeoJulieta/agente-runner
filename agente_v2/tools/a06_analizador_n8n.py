# -*- coding: utf-8 -*-
"""A06 - Analizador estatico de workflows n8n (modulo reutilizable).

Costo USD 0. Analiza un EXPORT JSON de n8n (artefacto externo) sin credenciales,
sin ejecutar el workflow y sin tocar sistemas productivos.

Detecta:
  - conexiones rotas (origen o destino inexistente)
  - nodos huerfanos y ramas sin salida
  - credenciales placeholder o ausentes en nodos que las requieren
  - riesgos de reintento / duplicacion de ejecuciones
  - nodos LLM (Claude / OpenAI / HTTP crudo) y su configuracion

Genera:
  - out/atomic/a06_informes/<nombre>_<YYYYMMDD_HHMM>.md
  - out/atomic/a06_receipts/<nombre>_<ts>.json  (hashes verificables)

Uso:
    python scripts/atomic/a06_analizador_n8n.py --workflow ruta/workflow.json
    python scripts/atomic/a06_analizador_n8n.py --ejemplo defectuoso
    python scripts/atomic/a06_analizador_n8n.py --verify out/atomic/a06_informes/X.md out/atomic/a06_receipts/X.json
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

# Rutas absolutas derivadas del propio script (nunca rutas relativas ni import.meta.url)
BASE = Path(__file__).resolve().parent.parent.parent
ATOMIC = BASE / "out" / "atomic"
DIR_INFORMES = ATOMIC / "a06_informes"
DIR_RECEIPTS = ATOMIC / "a06_receipts"
DIR_EJEMPLOS = ATOMIC / "ejemplos"

MODULO = "A06"
VERSION = "1.0.0"

SEVERIDADES = ("CRITICO", "ALERTA", "INFO")

# Nodos que legitimamente no tienen salida
TERMINALES = ("respondtowebhook", "noop", "stopanderror")
# Nodos que requieren credencial para operar
REQUIEREN_CRED = (
    "googledrive", "googlesheets", "gmail", "slack", "postgres", "mysql",
    "anthropic", "openai", "telegram", "hubspot", "notion",
)
# Marcadores de credencial no configurada
PLACEHOLDERS = (
    "reemplazar", "reemplaza", "replace", "your_", "your-", "placeholder",
    "changing", "changeme", "todo", "xxx", "tu_", "tu-", "aqui", "aquí",
    "<", ">", "demo", "example", "sample",
)
LLM_TIPOS = ("anthropic", "openai", "claude", "gemini", "lmchat", "ollama")
LLM_URLS = ("api.anthropic.com", "api.openai.com", "generativelanguage.googleapis.com")
RE_API_KEY = re.compile(r"sk-(?:ant-)?[A-Za-z0-9_\-]{12,}")

RECOMENDACIONES = {
    "A06-CNX-001": "Eliminar la clave de origen huerfana en 'connections' o renombrar la conexion al nodo real.",
    "A06-CNX-002": "Reconectar la rama a un nodo existente o crear el nodo destino antes de activar el workflow.",
    "A06-NODO-001": "Conectar el nodo huerfano al flujo o borrarlo; un nodo sin entrada nunca se ejecuta.",
    "A06-NODO-002": "Anadir el nodo de salida que falta o marcar la rama como terminal de forma intencional.",
    "A06-CRED-001": "Asignar la credencial real (no placeholder) en el editor de n8n antes de activar.",
    "A06-CRED-002": "Configurar la credencial del nodo; sin ella el nodo falla en ejecucion real.",
    "A06-CRED-003": "Quitar la clave del JSON y usar una credencial de n8n; rotar la clave expuesta.",
    "A06-RETRY-001": "Reducir maxTries a 1-2 y limitar el reintento a operaciones idempotentes.",
    "A06-RETRY-002": "Usar responseMode 'lastNode' o una clave de idempotencia para evitar duplicados.",
    "A06-LLM-001": "Fijar modelo y maxTokens explicitos para controlar costo y latencia.",
}


def p(msg):
    """Print seguro en consola Windows cp1252 (nunca lanza UnicodeEncodeError)."""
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
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _norm(value):
    return str(value).strip().lower()


def _collect_nodes(data):
    """Devuelve (nodes, by_name, by_id) con indice tolerante a nombres/ids duplicados."""
    nodes = [n for n in (data.get("nodes") or []) if isinstance(n, dict)]
    by_name, by_id = {}, {}
    for n in nodes:
        name = str(n.get("name") or "").strip()
        nid = str(n.get("id") or "").strip()
        if name:
            by_name[_norm(name)] = n
        if nid:
            by_id[_norm(nid)] = n
    return nodes, by_name, by_id


def _resolve(ref, by_name, by_id):
    if ref is None:
        return None
    key = _norm(ref)
    return by_name.get(key) or by_id.get(key)


def _node_key(node):
    return str(node.get("name") or node.get("id") or "")


def _iter_links(connections):
    """Itera (src, out_type, branch_idx, target_dict) tolerando formato antiguo y nuevo."""
    for src, spec in connections.items():
        if isinstance(spec, list):
            groups = {"main": spec}
        elif isinstance(spec, dict):
            groups = spec
        else:
            continue
        for out_type, branches in groups.items():
            if not isinstance(branches, list):
                continue
            for bidx, branch in enumerate(branches):
                if branch is None:
                    continue
                if isinstance(branch, dict):
                    branch = [branch]
                if not isinstance(branch, list):
                    continue
                for tgt in branch:
                    if isinstance(tgt, dict):
                        yield src, out_type, bidx, tgt


def _is_trigger(node):
    t = _norm(node.get("type"))
    if "respondtowebhook" in t:
        return False
    return any(k in t for k in ("webhook", "trigger", "schedule", "cron", "interval"))


def _is_terminal(node):
    t = _norm(node.get("type"))
    return any(k in t for k in TERMINALES)


def _cred_is_placeholder(value):
    if value is None:
        return True
    s = _norm(value)
    if not s:
        return True
    return any(marker in s for marker in PLACEHOLDERS)


def _llm_like(node):
    t = _norm(node.get("type"))
    return any(k in t for k in LLM_TIPOS)


def _llm_url(node):
    params = node.get("parameters") or {}
    try:
        blob = json.dumps(params, ensure_ascii=True)
    except Exception:
        return None
    low = blob.lower()
    for u in LLM_URLS:
        if u in low:
            return u
    return None


def analyze(data):
    """Analisis estatico del export. Devuelve dict con hallazgos y estadisticas."""
    hallazgos = []

    def add(sev, codigo, titulo, evidencia, detalle, recomendacion=None):
        hallazgos.append({
            "severidad": sev,
            "codigo": codigo,
            "titulo": titulo,
            "evidencia": evidencia,
            "detalle": detalle,
            "recomendacion": recomendacion or RECOMENDACIONES.get(codigo, ""),
        })

    nodes, by_name, by_id = _collect_nodes(data)
    connections = data.get("connections") or {}
    if not isinstance(connections, dict):
        connections = {}

    inbound, outbound = {}, {}
    valid_links = 0
    broken_links = 0
    total_links = 0
    seen_broken = set()

    for src, out_type, bidx, tgt in _iter_links(connections):
        total_links += 1
        src_node = _resolve(src, by_name, by_id)
        tgt_ref = tgt.get("node")
        for alt in ("nodeId", "name", "id"):
            if tgt_ref is None and tgt.get(alt) is not None:
                tgt_ref = tgt.get(alt)
        tgt_node = _resolve(tgt_ref, by_name, by_id)

        if src_node is None:
            broken_links += 1
            key = ("src", _norm(src))
            if key not in seen_broken:
                seen_broken.add(key)
                add("CRITICO", "A06-CNX-001",
                    "Conexion con origen inexistente",
                    "connections['%s']" % src,
                    "La clave de origen no coincide con ningun nodo del workflow (nodos: %d)." % len(nodes))
        if tgt_node is None:
            broken_links += 1
            key = ("tgt", _norm(src), _norm(tgt_ref))
            if key not in seen_broken:
                seen_broken.add(key)
                add("CRITICO", "A06-CNX-002",
                    "Conexion rota: destino inexistente",
                    "connections['%s']['%s'][%d] -> '%s'" % (src, out_type, bidx, tgt_ref),
                    "El destino no existe entre los %d nodos del workflow; la rama se pierde en ejecucion." % len(nodes))
        elif src_node is not None:
            # Solo cuenta como arista valida si origen y destino existen
            valid_links += 1
            tgt_key = _node_key(tgt_node)
            outbound.setdefault(_node_key(src_node), []).append(
                {"tipo": out_type, "rama": bidx, "destino": tgt_ref})
            inbound.setdefault(tgt_key, []).append(
                {"origen": _node_key(src_node), "tipo": out_type, "rama": bidx})

    # Nodos huerfanos y ramas sin salida
    for n in nodes:
        key = _node_key(n)
        n_in = inbound.get(key, [])
        n_out = outbound.get(key, [])
        if _is_trigger(n):
            continue
        if not n_in and not n_out:
            add("ALERTA", "A06-NODO-001",
                "Nodo huerfano (sin entrada ni salida)",
                "nodo '%s' (id=%s, type=%s)" % (n.get("name"), n.get("id"), n.get("type")),
                "Ninguna conexion valida apunta a este nodo ni sale de el: nunca se ejecuta.")
        elif n_in and not n_out and not _is_terminal(n):
            add("ALERTA", "A06-NODO-002",
                "Rama sin salida",
                "nodo '%s' (id=%s, type=%s) <- %s" % (
                    n.get("name"), n.get("id"), n.get("type"),
                    ", ".join(i["origen"] for i in n_in[:3])),
                "Recibe datos pero no tiene conexion de salida: el flujo termina ahi de forma no declarada.")

    # Credenciales
    for n in nodes:
        creds = n.get("credentials")
        t = _norm(n.get("type"))
        params = n.get("parameters") or {}
        if isinstance(creds, dict):
            for cred_type, cred_val in creds.items():
                cid = cred_val.get("id") if isinstance(cred_val, dict) else cred_val
                cname = cred_val.get("name") if isinstance(cred_val, dict) else None
                if _cred_is_placeholder(cid) or (cname and _cred_is_placeholder(cname)):
                    add("ALERTA", "A06-CRED-001",
                        "Credencial placeholder",
                        "nodo '%s' credentials.%s.id=%r name=%r" % (
                            n.get("name"), cred_type, cid, cname),
                        "La credencial esta sin configurar (marcador de plantilla): el nodo falla en produccion.")
        else:
            needs = any(k in t for k in REQUIEREN_CRED)
            if "httprequest" in t:
                auth = _norm(params.get("authentication") or "none")
                needs = auth not in ("", "none")
            if needs:
                add("ALERTA", "A06-CRED-002",
                    "Nodo sin credencial configurada",
                    "nodo '%s' (id=%s, type=%s)" % (n.get("name"), n.get("id"), n.get("type")),
                    "El tipo de nodo requiere autenticacion y no declara bloque 'credentials'.")

        # Claves en texto plano dentro de parametros
        try:
            blob = json.dumps(params, ensure_ascii=True)
        except Exception:
            blob = ""
        if RE_API_KEY.search(blob):
            add("ALERTA", "A06-CRED-003",
                "Posible API key en texto plano",
                "nodo '%s' parameters" % n.get("name"),
                "El JSON contiene un valor con forma de API key (sk-...); quedaria expuesto al compartir el export.")

    # Riesgos de reintento / duplicacion
    for n in nodes:
        raw = n
        params = n.get("parameters") or {}
        max_tries = raw.get("maxTries")
        retry = bool(raw.get("retryOnFail"))
        wait = raw.get("waitBetweenTries")
        try:
            max_tries_n = int(max_tries) if max_tries is not None else 1
        except Exception:
            max_tries_n = 1
        if retry and max_tries_n > 1:
            add("ALERTA", "A06-RETRY-001",
                "Reintento con riesgo de duplicacion",
                "nodo '%s' (id=%s, type=%s) retryOnFail=true maxTries=%s waitBetweenTries=%s" % (
                    n.get("name"), n.get("id"), n.get("type"), max_tries, wait),
                "Un fallo parcial puede repetir efectos ya aplicados (envio, cobro, escritura); "
                "backoff sin clave de idempotencia agrava el riesgo.")
        if "webhook" in _norm(n.get("type")) and not _is_terminal(n):
            mode = params.get("responseMode")
            if retry and max_tries_n > 1 and mode in ("onReceived", "lastNode", "responseNode"):
                add("ALERTA", "A06-RETRY-002",
                    "Webhook con respuesta y reintento",
                    "nodo '%s' responseMode=%s retryOnFail=true maxTries=%s" % (
                        n.get("name"), mode, max_tries),
                    "Si el cliente reintenta el POST, se crean ejecuciones duplicadas del mismo evento.")
            elif mode == "onReceived":
                add("INFO", "A06-RETRY-003",
                    "Webhook responde antes de procesar",
                    "nodo '%s' responseMode=onReceived" % n.get("name"),
                    "El cliente recibe 200 antes de terminar el flujo; un fallo posterior pasa desapercibido.")

    # Nodos LLM
    for n in nodes:
        if _llm_like(n):
            params = n.get("parameters") or {}
            opts = params.get("options") if isinstance(params.get("options"), dict) else {}
            model = params.get("model") or opts.get("model")
            maxtok = params.get("maxTokens") or opts.get("maxTokens")
            temp = params.get("temperature") or opts.get("temperature")
            if not model:
                add("ALERTA", "A06-LLM-001",
                    "Nodo LLM sin modelo explicito",
                    "nodo '%s' (id=%s, type=%s)" % (n.get("name"), n.get("id"), n.get("type")),
                    "No declara 'model': el nodo depende del valor por defecto del nodo/credencial.")
            else:
                add("INFO", "A06-LLM-002",
                    "Nodo LLM detectado",
                    "nodo '%s' (id=%s, type=%s) model=%s maxTokens=%s temperature=%s" % (
                        n.get("name"), n.get("id"), n.get("type"), model, maxtok, temp),
                    "Configuracion declarada; el costo por token y la latencia dependen de estos valores.")
        else:
            url = _llm_url(n)
            if url:
                add("INFO", "A06-LLM-003",
                    "Llamada LLM via HTTP crudo",
                    "nodo '%s' (id=%s) url~%s" % (n.get("name"), n.get("id"), url),
                    "Se invoca la API sin nodo dedicado: sin validacion de esquema ni manejo de limites.")

    resumen = {s: sum(1 for h in hallazgos if h["severidad"] == s) for s in SEVERIDADES}
    orden = {s: i for i, s in enumerate(SEVERIDADES)}
    hallazgos.sort(key=lambda h: orden.get(h["severidad"], 99))

    return {
        "workflow_name": data.get("name") or "(sin nombre)",
        "nodos": len(nodes),
        "conexiones_totales": total_links,
        "conexiones_validas": valid_links,
        "conexiones_rotas": broken_links,
        "hallazgos": hallazgos,
        "por_severidad": resumen,
        "total": len(hallazgos),
        "via_cliente": bool(data.get("active")),
    }


def _ficha_evidencia(h):
    return h["evidencia"]


def build_report(analysis, workflow_path, workflow_sha, size_bytes, ts_humano):
    L = []
    L.append("# A06 - Informe de analisis estatico de workflow n8n")
    L.append("")
    L.append("| Campo | Valor |")
    L.append("|---|---|")
    L.append("| Modulo | %s v%s |" % (MODULO, VERSION))
    L.append("| Generado | %s |" % ts_humano)
    L.append("| Workflow (input) | `%s` |" % workflow_path)
    L.append("| Nombre interno | %s |" % analysis["workflow_name"])
    L.append("| Tamano | %d bytes |" % size_bytes)
    L.append("| SHA-256 input | `%s` |" % workflow_sha)
    L.append("| Nodos | %d |" % analysis["nodos"])
    L.append("| Conexiones | %d totales / %d validas / %d rotas |" % (
        analysis["conexiones_totales"], analysis["conexiones_validas"], analysis["conexiones_rotas"]))
    L.append("")
    L.append("## Resumen de hallazgos")
    L.append("")
    sev = analysis["por_severidad"]
    L.append("Hallazgos: %d (CRITICO %d / ALERTA %d / INFO %d)" % (
        analysis["total"], sev["CRITICO"], sev["ALERTA"], sev["INFO"]))
    L.append("")
    L.append("| Severidad | Cantidad |")
    L.append("|---|---|")
    for s in SEVERIDADES:
        L.append("| %s | %d |" % (s, sev[s]))
    L.append("")
    if not analysis["hallazgos"]:
        L.append("Sin hallazgos: el export no presenta defectos segun las reglas de este analizador.")
        L.append("")
    for s in SEVERIDADES:
        grupo = [h for h in analysis["hallazgos"] if h["severidad"] == s]
        if not grupo:
            continue
        L.append("## %s (%d)" % (s, len(grupo)))
        L.append("")
        for i, h in enumerate(grupo, 1):
            L.append("### %s. %s - %s" % (s, i, h["titulo"]))
            L.append("")
            L.append("- **Codigo**: %s" % h["codigo"])
            L.append("- **Evidencia**: `%s`" % _ficha_evidencia(h))
            L.append("- **Detalle**: %s" % h["detalle"])
            L.append("- **Correccion sugerida**: %s" % h["recomendacion"])
            L.append("")
    L.append("## Limitaciones del analisis")
    L.append("")
    L.append("- Es un analisis **estatico** del JSON: no se ejecuta el workflow, no se contacta n8n")
    L.append("  ni sus APIs, no se usan credenciales y no se modifico el archivo original.")
    L.append("- La validez de las credenciales, la existencia real de los recursos externos")
    L.append("  (Drive, modelo LLM, endpoint HTTP) y el comportamiento en ejecucion NO se verifican.")
    L.append("- Las expresiones (`={{...}}`), el codigo de los nodos Code y los esquemas de datos")
    L.append("  no se interpretan: solo se evalua la topologia y la configuracion declarada.")
    L.append("- Las reglas son heuristicas y deliberadamente conservadoras; un hallazgo INFO")
    L.append("  no implica un error, solo un aspecto que conviene revisar.")
    L.append("")
    L.append("## Recomendaciones priorizadas")
    L.append("")
    prioridad = []
    for s in SEVERIDADES:
        for h in analysis["hallazgos"]:
            if h["severidad"] == s and h["recomendacion"] and h["recomendacion"] not in prioridad:
                prioridad.append(h["recomendacion"])
    if not prioridad:
        L.append("1. Ninguna accion requerida por este analisis.")
    for i, rec in enumerate(prioridad, 1):
        L.append("%d. %s" % (i, rec))
    L.append("")
    L.append("---")
    L.append("Generado por `scripts/atomic/a06_analizador_n8n.py` (%s v%s). Costo USD 0." % (
        MODULO, VERSION))
    return "\n".join(L) + "\n"


def build_receipt(analysis, workflow_path, workflow_sha, report_path, report_sha, ts_iso):
    return {
        "modulo": MODULO,
        "version_analizador": VERSION,
        "timestamp": ts_iso,
        "tipo_analisis": "estatico",
        "workflow_path": str(workflow_path),
        "workflow_sha256": workflow_sha,
        "informe_path": str(report_path),
        "informe_sha256": report_sha,
        "hallazgos_total": analysis["total"],
        "por_severidad": dict(analysis["por_severidad"]),
        "nodos": analysis["nodos"],
        "conexiones_totales": analysis["conexiones_totales"],
        "conexiones_rotas": analysis["conexiones_rotas"],
        "resultado": "CON DEFECTOS" if analysis["total"] else "SIN HALLAZGOS",
        "ejecuta_workflow": False,
        "usa_credenciales": False,
    }


def cmd_verify(report_arg, receipt_arg):
    """Recomputa hashes y confirma correspondencia informe <-> receipt. PASS/FAIL por check."""
    report_path = Path(report_arg).expanduser().resolve()
    receipt_path = Path(receipt_arg).expanduser().resolve()
    checks = []

    def check(nombre, ok, detalle):
        checks.append({"nombre": nombre, "ok": bool(ok), "detalle": detalle})

    receipt = None
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8-sig", errors="replace"))
        check("receipt legible", True, str(receipt_path))
    except Exception as e:
        check("receipt legible", False, "%s: %s" % (type(e).__name__, e))

    if receipt is not None:
        check("receipt corresponde a %s v%s" % (MODULO, VERSION),
              receipt.get("modulo") == MODULO,
              "modulo=%r version=%r" % (receipt.get("modulo"), receipt.get("version_analizador")))

        if report_path.exists():
            real = sha256_file(report_path)
            esperado = str(receipt.get("informe_sha256") or "")
            check("sha256 del informe", real == esperado, "%s vs receipt %s" % (real[:16] + "...", esperado[:16] + "..."))
            texto = report_path.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"Hallazgos: (\d+) \(CRITICO (\d+) / ALERTA (\d+) / INFO (\d+)\)", texto)
            if m:
                conteo = {"total": int(m.group(1)), "CRITICO": int(m.group(2)),
                          "ALERTA": int(m.group(3)), "INFO": int(m.group(4))}
                sev = receipt.get("por_severidad") or {}
                coincide = (conteo["total"] == receipt.get("hallazgos_total")
                            and conteo["CRITICO"] == sev.get("CRITICO")
                            and conteo["ALERTA"] == sev.get("ALERTA")
                            and conteo["INFO"] == sev.get("INFO"))
                check("conteos informe == receipt", coincide,
                      "informe=%s receipt=%s" % (conteo["total"], receipt.get("hallazgos_total")))
            else:
                check("conteos informe == receipt", False, "linea 'Hallazgos:' no encontrada en el informe")
            check("sha256 del workflow citado en el informe",
                  str(receipt.get("workflow_sha256") or "") in texto,
                  str(receipt.get("workflow_sha256") or "")[:16] + "...")
        else:
            check("sha256 del informe", False, "informe no existe: %s" % report_path)

        wf = receipt.get("workflow_path")
        if wf and Path(wf).exists():
            real_wf = sha256_file(Path(wf))
            esperado_wf = str(receipt.get("workflow_sha256") or "")
            check("sha256 del workflow de entrada", real_wf == esperado_wf,
                  "%s vs receipt %s" % (real_wf[:16] + "...", esperado_wf[:16] + "..."))
        else:
            check("sha256 del workflow de entrada", False, "archivo original no disponible: %r" % wf)

    p("VERIFICACION A06 - informe: %s" % report_path.name)
    p("VERIFICACION A06 - receipt:  %s" % receipt_path.name)
    for c in checks:
        p("  [%s] %s - %s" % ("PASS" if c["ok"] else "FAIL", c["nombre"], c["detalle"]))
    ok = all(c["ok"] for c in checks) and bool(checks)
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

    receipt = build_receipt(analysis, workflow_path, workflow_sha, report_path, report_sha, ts_iso)
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sev = analysis["por_severidad"]
    p("A06 ANALISIS ESTATICO - %s" % workflow_path.name)
    p("  workflow: %s (%d nodos, %d conexiones)" % (
        analysis["workflow_name"], analysis["nodos"], analysis["conexiones_totales"]))
    p("  hallazgos: %d (CRITICO %d / ALERTA %d / INFO %d)" % (
        analysis["total"], sev["CRITICO"], sev["ALERTA"], sev["INFO"]))
    for h in analysis["hallazgos"]:
        p("  [%s] %s %s | %s" % (h["severidad"], h["codigo"], h["titulo"], h["evidencia"]))
    p("  informe: %s" % report_path)
    p("  receipt: %s" % receipt_path)
    p("  sha256 input=%s informe=%s" % (workflow_sha[:16] + "...", report_sha[:16] + "..."))
    return True


def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="a06_analizador_n8n.py",
        description="A06 - Analisis estatico de un export JSON de workflow n8n (costo USD 0).")
    ap.add_argument("--workflow", metavar="RUTA", help="ruta al export JSON del workflow n8n")
    ap.add_argument("--ejemplo", choices=["defectuoso", "limpio"],
                    help="analiza un workflow de ejemplo incluido en out/atomic/ejemplos/")
    ap.add_argument("--verify", nargs=2, metavar=("INFORME_MD", "RECEIPT_JSON"),
                    help="recomputa hashes y verifica informe + receipt (PASS/FAIL)")
    ap.add_argument("--version", action="version",
                    version="a06_analizador_n8n.py %s (modulo %s)" % (VERSION, MODULO))
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.verify:
        cmd_verify(args.verify[0], args.verify[1])
        return 0
    target = args.workflow
    if args.ejemplo:
        target = DIR_EJEMPLOS / ("workflow_n8n_%s.json" % args.ejemplo)
    if not target:
        p("Uso: --workflow <ruta.json> | --ejemplo {defectuoso,limpio} | --verify <informe.md> <receipt.json>")
        return 0
    cmd_analyze(target)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # red de seguridad: nunca propagar traceback al usuario
        p("ERROR INESPERADO: %s: %s" % (type(exc).__name__, exc))
        sys.exit(0)
