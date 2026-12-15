#!/usr/bin/env python3
"""a25_minero_fiverr.py - Mineria de dolores/oportunidades Fiverr: puntua nichos
por demanda/competencia/encaje con nuestras capacidades y exporta ranking con fuentes.

Creada por A15 (fabrica) y completada con logica real en el mismo ciclo.
Solo stdlib, prints ASCII seguros para consola Windows (cp1252).

Modos:
  --demo                ranking desde datos embebidos verificados (dic-2026),
                        rotulados con fuente+fecha. Escribe out/oportunidades_fiverr.json + .md
  --data archivo.json   puntua dataset propio (lista o {"nichos": [...]}) con la
                        misma validacion estricta. Si el input es invalido/corrupto
                        NO genera ranking ni escribe archivos (exit 2).
  --test                valores conocidos: ranking determinista, salida ordenada,
                        casos negativos (vacio, sin fuente, valores fuera de rango).
  --out-dir RUTA        destino de salida (default: <raiz>/out)

Score determinista 0..100 (formula fija en puntuar):
  demanda 0..40 segun crecimiento de busquedas verificado (None/desconocido = 0, rotulado)
  competencia 0..20 invertido ((5-competicion)*5; competicion 1..5 juicio del analista)
  encaje 0..30 (encaje*6; encaje 1..5 con nuestras capacidades reales A06/A07/A10/A13/A22)
  precio 0..10 segun precio mediano de inicio verificado (None/desconocido = 0, rotulado)
Veredicto: priorizar >=65 / monitor_diferenciar 45..64 / descartar_diferir <45.
Orden: score desc, demanda desc (None ultimo), id asc. Determinista.

LIMITACIONES HONESTAS: el crecimiento de Fiverr es de BUSQUEDAS, no de ventas ni
contrataciones (no es garantia de ingreso). Los precios son "starting price" de
paquete barato en una muestra, no precio final negociado. Competencia y encaje son
juicios del analista (1..5) con justificacion escrita en cada nicho; demanda y precio
solo aceptan valores con fuente (URL+fecha) o None = desconocido (nunca se inventa).

Costo USD 0, sin cuentas, sin red, sin push.
"""
import argparse
import hashlib
import json
import os
import re
import sys

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DEFAULT_OUT = os.path.join(PROJECT_ROOT, "out")
FECHA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[a-z0-9_]+$")

FUENTE_FIVERR = {
    "titulo": "Fiverr 2026 Business Trends Index (GlobeNewswire, inversores Fiverr)",
    "url": "https://investors.fiverr.com/node/10161/pdf",
    "fecha": "2026-06-09",
    "nota": "Page oficial espejo: https://www.fiverr.com/resources/guides/reports/business-trends-index-june-2026 "
            "| Periodo: busquedas nov-2025..abr-2026 vs may-oct-2025 (millones de busquedas; son busquedas, no ventas).",
}
FUENTE_PRECIOS = {
    "titulo": "Elysian TechBridge - What Zapier, Make and n8n Automation Setup Costs (muestreo ~50 gigs por busqueda)",
    "url": "https://elysiantechbridge.com/guides/automation-setup-cost",
    "fecha": "2026-11-11",
    "nota": "Actualizado 2026-11-30. Precios de inicio convertidos (PKR 290.35/USD): n8n mediana USD 200 "
            "(min 35, max 2500), Make mediana USD 75 (min 30, max 600), Zapier mediana USD 150. Son starting prices.",
}
FUENTE_RESUMEN = {
    "titulo": "Indie Hackers - AI Side Hustles 2026: What Upwork and Fiverr's Own Data Says",
    "url": "https://www.indiehackers.com/post/ai-side-hustles-2026-what-upwork-and-fiverrs-own-data-says-about-ai-freelancing-4Je4b0lytdmiuB1BOAZB",
    "fecha": "2026-11-21",
    "nota": "Resume y contrasta Fiverr (busquedas) vs Upwork (contratos/ingresos): el trabajo generico de un prompt "
            "pierde valor; el complejo con juicio (orquestacion/auditoria) gana. Busqueda != contratacion.",
}

# Datos embebidos VERIFICADOS en dic-2026 (web fresca). demanda/precio con fuente;
# competicion/encaje = juicio del analista rotulado. None = desconocido (no inventar).
DATA_VERIFICADA = [
    {"id": "claude_code_agentes_confiables",
     "nicho": "Claude Code / agentes IA confiables (build + hardening/auditoria)",
     "dolor": "Cualquiera levanta un prototipo IA en una tarde; el comprador paga por la version que no se rompe en produccion (confiabilidad, tests, hardening).",
     "demand_growth_pct": 938, "demand_metrica": "busquedas de especialistas Claude Code, 6 meses",
     "precio_usd_mediana": None, "precio_nota": "sin precio mediano verificado en las fuentes consultadas",
     "competicion_1_5": 4, "competicion_justificacion": "hype alto con +938% de busquedas: muchos freelancers entrando; diferenciador = confiabilidad/auditoria, no 'se usar IA'",
     "encaje_1_5": 5, "encaje_justificacion": "capacidades reales: auditor de workflows A06/A07, fabrica A15, verificador A17, gig n8n activo; agentes Claude Code probados M-02/M-03",
     "fuentes": [FUENTE_FIVERR, FUENTE_RESUMEN]},
    {"id": "n8n_automation_auditoria",
     "nicho": "Automatizacion n8n: build y auditoria/debug de workflows",
     "dolor": "Workflows rotos/silenciosos, migraciones Zapier/Make -> n8n autohospedado por costo, y agentes que hay que probar antes de confiar.",
     "demand_growth_pct": 125, "demand_metrica": "busquedas 'n8n AI automation'",
     "precio_usd_mediana": 200, "precio_nota": "mediana de starting price n8n (muestra ~50 gigs, 2026-11-11); nuestro gig activo USD 10/35/75 esta por debajo de la mediana",
     "competicion_1_5": 4, "competicion_justificacion": "build generico saturado (miles de servicios 'n8n'), pero auditoria/debug estatico es subnicho mas especifico y comprable",
     "encaje_1_5": 5, "encaje_justificacion": "producto A06+A07 portable verificado (M-18/M-19), benchmarks A08, gig ACTIVO en Fiverr USD 10/35/75",
     "fuentes": [FUENTE_FIVERR, FUENTE_PRECIOS]},
    {"id": "ai_ugc_video_ads",
     "nicho": "AI UGC video ads / anuncios de video con IA",
     "dolor": "Marcas necesitan volumen de creativos de video para ads; la IA acelera produccion pero el comprador sigue necesitando pulido/hook que convierta.",
     "demand_growth_pct": 265, "demand_metrica": "busquedas AI UGC video ads (Video & Animation IA +278%)",
     "precio_usd_mediana": None, "precio_nota": "sin precio mediano verificado en las fuentes consultadas",
     "competicion_1_5": 4, "competicion_justificacion": "barrera de entrada baja (herramientas de video IA) -> mucho volumen de oferta",
     "encaje_1_5": 3, "encaje_justificacion": "hooks A10 y render A22/A24 locales existen; video IA premium (tipo Higgsfield) NO superior hoy (A11 OOM en Colab T4): encaje medio, no vender humo",
     "fuentes": [FUENTE_FIVERR, FUENTE_RESUMEN]},
    {"id": "youtube_automation_faceless",
     "nicho": "YouTube automation / canales faceless (guion, voz, miniatura, packaging)",
     "dolor": "Operadores quieren canal sin camara en volumen; el valor se mueve a packaging/distribucion (titulos, miniaturas, ritmo) y a no violar politicas de contenido inautentico.",
     "demand_growth_pct": 230, "demand_metrica": "busquedas YouTube automation faceless en Video & Animation (+239% en Digital Marketing)",
     "precio_usd_mediana": None, "precio_nota": "sin precio mediano verificado en las fuentes consultadas",
     "competicion_1_5": 5, "competicion_justificacion": "nicho muy saturado de plantillas 'canal faceless en 7 dias'; diferenciador dificil y riesgoso por politicas",
     "encaje_1_5": 4, "encaje_justificacion": "pipeline propio verificado: agente de Shorts (repo privado, 8/dia), scout A13, largo A14/A22/A24; pero monetizacion del canal aun lejana",
     "fuentes": [FUENTE_FIVERR, FUENTE_RESUMEN]},
    {"id": "vibe_coding",
     "nicho": "Vibe coding asistido (prototipos a producto mantenido)",
     "dolor": "Compradores con prototipos generados por IA que no saben mantener/depurar/levantar a produccion.",
     "demand_growth_pct": 61, "demand_metrica": "busquedas vibe coding",
     "precio_usd_mediana": None, "precio_nota": "sin precio mediano verificado en las fuentes consultadas",
     "competicion_1_5": 4, "competicion_justificacion": "mucho ruido de 'crea apps sin codigo'; el trabajo pago esta en estabilizar, no en el prompt inicial",
     "encaje_1_5": 4, "encaje_justificacion": "experiencia real creando/verificando herramientas con agentes (M-02/M-03) y fabrica A15; falta portafolio publico de productos vibe",
     "fuentes": [FUENTE_FIVERR]},
    {"id": "make_automation",
     "nicho": "Automatizacion Make.com (escenarios, operaciones, errores)",
     "dolor": "Escenarios Make que consumen operaciones o fallan en silencio; compradores que ya pagan Make y quieren orden/costo previsible.",
     "demand_growth_pct": None, "demand_metrica": "DESCONOCIDO: la cifra-semilla +1083% NO se verifico en las fuentes frescas consultadas (dic-2026); no se inventa",
     "precio_usd_mediana": 75, "precio_nota": "mediana de starting price Make (muestra ~50 gigs, 2026-11-11; min 30, max 600)",
     "competicion_1_5": 3, "competicion_justificacion": "mercado mas chico que n8n/Zapier en la muestra; sin conteo de oferta verificado",
     "encaje_1_5": 3, "encaje_justificacion": "logica transferible desde A06 (grafos/conexiones) pero NO hay herramienta Make propia ni gig Make activo",
     "fuentes": [FUENTE_PRECIOS]},
    {"id": "ai_voice_agents",
     "nicho": "AI voice agents (agentes de voz para soporte/ventas)",
     "dolor": "Negocios que quieren atender llamadas/chats por voz sin contratar equipo 24/7, con escalamiento a humano.",
     "demand_growth_pct": 49, "demand_metrica": "busquedas AI voice agents",
     "precio_usd_mediana": None, "precio_nota": "sin precio mediano verificado en las fuentes consultadas",
     "competicion_1_5": 3, "competicion_justificacion": "nicho en crecimiento pero menos buscado que Claude Code/n8n; oferta especializada",
     "encaje_1_5": 2, "encaje_justificacion": "sin producto de voz en vivo demostrado (solo TTS para video A22/A24); encaje bajo hoy",
     "fuentes": [FUENTE_FIVERR]},
]


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def _es_numero(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def validar_dataset(data):
    """Validacion estricta: sin esto NO hay ranking (evita ranking falso)."""
    if isinstance(data, dict):
        data = data.get("nichos")
    if not isinstance(data, list) or not data:
        raise ValueError("dataset vacio o no es una lista de nichos")
    vistos = set()
    for i, it in enumerate(data):
        if not isinstance(it, dict):
            raise ValueError("nicho[%d] no es un objeto" % i)
        for campo in ("id", "nicho", "dolor", "demand_growth_pct", "precio_usd_mediana",
                      "competicion_1_5", "encaje_1_5", "fuentes"):
            if campo not in it:
                raise ValueError("nicho[%d] falta campo obligatorio: %s" % (i, campo))
        nid = it["id"]
        if not isinstance(nid, str) or not ID_RE.match(nid):
            raise ValueError("nicho[%d] id invalido (snake_case): %r" % (i, nid))
        if nid in vistos:
            raise ValueError("id duplicado: %s" % nid)
        vistos.add(nid)
        if not str(it["nicho"]).strip() or not str(it["dolor"]).strip():
            raise ValueError("%s: nicho/dolor vacios no puntuan" % nid)
        g = it["demand_growth_pct"]
        if g is not None and (not _es_numero(g) or g < 0):
            raise ValueError("%s: demand_growth_pct debe ser numero >=0 o None (desconocido)" % nid)
        p = it["precio_usd_mediana"]
        if p is not None and (not _es_numero(p) or p <= 0):
            raise ValueError("%s: precio_usd_mediana debe ser numero >0 o None (desconocido)" % nid)
        for campo in ("competicion_1_5", "encaje_1_5"):
            v = it[campo]
            if not isinstance(v, int) or isinstance(v, bool) or not (1 <= v <= 5):
                raise ValueError("%s: %s debe ser entero 1..5, es %r" % (nid, campo, v))
        fuentes = it["fuentes"]
        if not isinstance(fuentes, list) or not fuentes:
            raise ValueError("%s: sin fuentes no hay ranking (fuentes vacias)" % nid)
        for f in fuentes:
            if not isinstance(f, dict) or not str(f.get("url", "")).startswith("http"):
                raise ValueError("%s: fuente sin url http valida: %r" % (nid, f))
            if not FECHA_RE.match(str(f.get("fecha", ""))):
                raise ValueError("%s: fuente sin fecha YYYY-MM-DD: %r" % (nid, f))
            if not str(f.get("titulo", "")).strip():
                raise ValueError("%s: fuente sin titulo: %r" % (nid, f))
    return data


def _demanda_pts(g):
    if g is None:
        return 0
    if g >= 500:
        return 40
    if g >= 250:
        return 32
    if g >= 200:
        return 28
    if g >= 100:
        return 22
    if g >= 50:
        return 14
    if g >= 25:
        return 8
    return 4


def _precio_pts(p):
    if p is None:
        return 0
    if p >= 200:
        return 10
    if p >= 100:
        return 8
    if p >= 75:
        return 6
    if p >= 35:
        return 4
    return 2


def puntuar(it):
    d = _demanda_pts(it["demand_growth_pct"])
    c = (5 - it["competicion_1_5"]) * 5
    e = it["encaje_1_5"] * 6
    p = _precio_pts(it["precio_usd_mediana"])
    total = d + c + e + p
    veredicto = "priorizar" if total >= 65 else ("monitor_diferenciar" if total >= 45 else "descartar_diferir")
    return {"id": it["id"], "nicho": it["nicho"], "dolor": it["dolor"],
            "demand_growth_pct": it["demand_growth_pct"],
            "demand_metrica": it.get("demand_metrica", ""),
            "precio_usd_mediana": it["precio_usd_mediana"],
            "precio_nota": it.get("precio_nota", ""),
            "competicion_1_5": it["competicion_1_5"],
            "competicion_justificacion": it.get("competicion_justificacion", ""),
            "encaje_1_5": it["encaje_1_5"],
            "encaje_justificacion": it.get("encaje_justificacion", ""),
            "score": total, "veredicto": veredicto,
            "score_breakdown": {"demanda": d, "competencia": c, "encaje": e, "precio": p},
            "fuentes": it["fuentes"]}


def ranquear(data):
    items = validar_dataset(data)
    ranked = [puntuar(it) for it in items]
    ranked.sort(key=lambda r: (-r["score"],
                               -(r["demand_growth_pct"] if r["demand_growth_pct"] is not None else -1),
                               r["id"]))
    for i, r in enumerate(ranked, 1):
        r["ranking"] = i
    return ranked


def construir_payload(data, origen):
    ranked = ranquear(data)
    core = {"herramienta": "a25_minero_fiverr", "version": VERSION, "origen": origen,
            "total_nichos": len(ranked), "ranking": ranked,
            "formula": "score=demanda(0-40)+competencia(0-20 invertido)+encaje(0-30)+precio(0-10); "
                       "orden score desc, demanda desc (None ultimo), id asc",
            "limitaciones": "Crecimiento = busquedas Fiverr (no ventas). Precio = mediana starting price de muestra. "
                            "Competicion/encaje = juicio del analista 1..5 justificado. None = desconocido, nunca inventado."}
    core["receipt_sha256"] = hashlib.sha256(
        json.dumps(core, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return core


def escribir(payload, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    jf = os.path.join(out_dir, "oportunidades_fiverr.json")
    mf = os.path.join(out_dir, "oportunidades_fiverr.md")
    json.dump(payload, open(jf, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    lines = ["# Oportunidades Fiverr - ranking A25 (a25_minero_fiverr)", "",
             "- Origen: %s | Nichos: %s | Receipt SHA-256: `%s`" % (payload["origen"], payload["total_nichos"], payload["receipt_sha256"]),
             "- Formula: %s" % payload["formula"],
             "- Limitaciones: %s" % payload["limitaciones"], ""]
    for r in payload["ranking"]:
        lines.append("## #%d %s - score %s/100 (%s)" % (r["ranking"], r["nicho"], r["score"], r["veredicto"]))
        lines.append("- Dolor: %s" % r["dolor"])
        lines.append("- Demanda: %s %% (%s)" % (r["demand_growth_pct"], r["demand_metrica"]))
        lines.append("- Precio mediano USD: %s (%s)" % (r["precio_usd_mediana"], r["precio_nota"]))
        lines.append("- Competencia %s/5: %s" % (r["competicion_1_5"], r["competicion_justificacion"]))
        lines.append("- Encaje %s/5: %s" % (r["encaje_1_5"], r["encaje_justificacion"]))
        lines.append("- Breakdown: %s" % r["score_breakdown"])
        for f in r["fuentes"]:
            lines.append("- Fuente: %s | %s | %s" % (f["titulo"], f["url"], f["fecha"]))
        lines.append("")
    open(mf, "w", encoding="utf-8").write("\n".join(lines))
    return jf, mf


def _construir(payload, out_dir):
    jf, mf = escribir(payload, out_dir)
    top = payload["ranking"][0] if payload["ranking"] else {}
    print(safe("RANKING OK n=%d top=%s score=%s veredicto=%s" % (
        payload["total_nichos"], top.get("id", "?"), top.get("score", "?"), top.get("veredicto", "?"))))
    print(safe("json: " + jf))
    print(safe("md:   " + mf))
    print(safe("receipt_sha256=" + payload["receipt_sha256"][:16]))
    return 0


def _item_test(nid, g, comp, enc, precio):
    return {"id": nid, "nicho": "nicho " + nid, "dolor": "dolor de prueba " + nid,
            "demand_growth_pct": g, "demand_metrica": "test",
            "precio_usd_mediana": precio, "precio_nota": "test",
            "competicion_1_5": comp, "competicion_justificacion": "test",
            "encaje_1_5": enc, "encaje_justificacion": "test",
            "fuentes": [{"titulo": "fuente test", "url": "https://example.com/fuente", "fecha": "2026-12-14"}]}


def selftest():
    import tempfile
    # Valores conocidos: alto 40+20+30+10=100, medio 22+10+18+6=56, bajo 8+0+6+0=14
    datos = [_item_test("z_bajo", 49, 5, 1, None),
             _item_test("a_alto", 938, 1, 5, 200),
             _item_test("m_medio", 125, 3, 3, 75)]
    r = ranquear(datos)
    assert [x["id"] for x in r] == ["a_alto", "m_medio", "z_bajo"], [x["id"] for x in r]
    assert [x["score"] for x in r] == [100, 56, 14], [x["score"] for x in r]
    assert r[0]["veredicto"] == "priorizar" and r[2]["veredicto"] == "descartar_diferir"
    # Determinismo
    assert ranquear(datos) == r
    # Empate: mismo score -> demanda desc, luego id asc
    emp = [_item_test("b_empate", 100, 3, 3, None), _item_test("a_empate", 100, 3, 3, None)]
    assert [x["id"] for x in ranquear(emp)] == ["a_empate", "b_empate"]
    # Negativos: vacio, sin fuentes, fuera de rango, duplicado, fecha invalida
    for malo in ([], [_item_test("x_sin_fuente", 10, 3, 3, None)],
                 [_item_test("x_fuera_rango", 10, 9, 3, None)],
                 [_item_test("dup", 10, 3, 3, None), _item_test("dup", 20, 3, 3, None)]):
        if malo and malo[0]["id"] == "x_sin_fuente":
            malo[0] = dict(malo[0], fuentes=[])
        if malo and malo[0]["id"] == "x_fuera_rango":
            pass
        try:
            ranquear(malo)
            raise AssertionError("debio rechazar: %r" % (malo,))
        except ValueError:
            pass
    malo_fecha = _item_test("x_fecha", 10, 3, 3, None)
    malo_fecha["fuentes"] = [{"titulo": "t", "url": "https://example.com", "fecha": "14/12/2026"}]
    try:
        ranquear([malo_fecha])
        raise AssertionError("debio rechazar fecha invalida")
    except ValueError:
        pass
    # Escritura real en temp + receipt verificable + negativo no escribe
    tmp = tempfile.mkdtemp(prefix="a25test_")
    payload = construir_payload(datos, "test")
    jf, mf = escribir(payload, tmp)
    assert os.path.exists(jf) and os.path.exists(mf)
    guardado = json.load(open(jf, encoding="utf-8"))
    assert guardado["receipt_sha256"] == payload["receipt_sha256"]
    assert "## #1" in open(mf, encoding="utf-8").read()
    out_neg = os.path.join(tmp, "negativo")
    try:
        escribir(construir_payload([], "test-negativo"), out_neg)
        raise AssertionError("payload vacio debio fallar antes de escribir")
    except ValueError:
        pass
    assert not os.path.exists(os.path.join(out_neg, "oportunidades_fiverr.json"))
    print(safe("TEST OK a25_minero_fiverr: scores 100/56/14 ordenados, determinista, negativos rechazados sin escribir"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="ranking con datos embebidos verificados")
    ap.add_argument("--data", help="JSON propio (lista o {nichos:[...]})")
    ap.add_argument("--out-dir", default=DEFAULT_OUT)
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.data:
        try:
            with open(a.data, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            print(safe("ERROR DATOS_INVALIDOS: no se pudo leer JSON (%s) - sin ranking, sin archivos" % str(e)[:160]))
            return 2
        try:
            return _construir(construir_payload(data, "archivo:" + a.data), a.out_dir)
        except ValueError as e:
            print(safe("ERROR DATOS_INVALIDOS: %s - sin ranking, sin archivos" % str(e)[:240]))
            return 2
    if a.demo:
        return _construir(construir_payload(DATA_VERIFICADA, "demo_datos_embebidos_verificados_dic2026"), a.out_dir)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
