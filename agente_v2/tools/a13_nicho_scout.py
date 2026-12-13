#!/usr/bin/env python3
"""a13_nicho_scout.py - Scout de nichos de YouTube (escalon A13, aprobado por ChatGPT).

Puntua un nicho con datos verificables y scoring REPRODUCIBLE (formula fija en
score_niche): demanda (mediana de vistas), competencia (canales distintos),
outliers (vistas vs mediana del canal), senal vistas:subs >=5, breakouts <=5 dias.
Veredicto: pursuing (>=65) / monitor (45-64) / skip (<45).

Modos:
  --demo                 fixture SINTETICA rotulada (prueba el pipeline sin red)
  --data datos.json      puntua JSON propio {nicho, videos:[{title,channel,views,subscribers,days_ago}]}
  --api "consulta"       YouTube Data API v3 (clave en env YOUTUBE_API_KEY,
                         .keys/youtube.key o .env; cache + conteo de unidades <200)
  --test                 auto-pruebas con valores conocidos

Salida: out/nicho_scout/<slug>.json + <slug>.md (informe) con receipt SHA-256.
Costo USD 0. Sin clave: el modo --data/--demo funciona igual (motor de scoring).

CUMPLIMIENTO (verificado en politicas oficiales de YouTube, dic-2026): en
general esta prohibido crear metricas derivadas/scores desde datos de la API;
la excepcion exige caso de uso "Analytics & Reporting" ACEPTADO (auditoria/
enmienda desde 2026-06-01) y rotular los scores como generados
independientemente por esta herramienta, no por YouTube. Por eso: uso INTERNO
de investigacion, disclaimer en cada informe, cache con purga a 30 dias
(datos no autorizados) y NADA de publicar scores como metricas de YouTube.
Sin esa aceptacion, usar solo --data propio (p. ej. analytics de canal propio).
Gate E31 (ChatGPT): --api (con scoring) exige --allow-internal-scoring;
el modo recomendado es --api-inventory (solo lista candidatos recientes con
datos tal cual devuelve la API, SIN score) hasta verificar la via autorizada.
"""
import argparse
import hashlib
import json
import math
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request

VERSION = "1.0.0"


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def median(xs, default=0):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else default


def score_niche(data):
    """Formula fija y auditable. Devuelve dict con metricas, score y veredicto."""
    vids = data.get("videos", [])
    views = [float(v.get("views", 0)) for v in vids]
    med_views = median(views)
    channels = sorted({v.get("channel", "?") for v in vids})
    n_comp = len(channels)
    # mediana por canal para outliers
    by_ch = {}
    for v in vids:
        by_ch.setdefault(v.get("channel", "?"), []).append(float(v.get("views", 0)))
    ch_med = {c: median(vs) for c, vs in by_ch.items()}
    outliers = []
    for v in vids:
        base = ch_med.get(v.get("channel", "?"), 0) or max(float(v.get("subscribers", 0)), 1)
        outliers.append(float(v.get("views", 0)) / base if base else 0)
    ratios = [float(v.get("views", 0)) / max(float(v.get("subscribers", 1)), 1) for v in vids]
    med_ratio = median(ratios)
    breakouts = sum(1 for v, o in zip(vids, outliers) if float(v.get("days_ago", 99)) <= 5 and o >= 3)
    recent30 = sum(1 for v in vids if float(v.get("days_ago", 99)) <= 30)
    velocity = recent30 / 30.0
    # --- score 0..100 (determinista) ---
    demand = min(40.0, 10.0 * math.log10(med_views + 1))          # 0..40 segun mediana de vistas
    compet = max(0.0, 25.0 - min(25.0, n_comp * 1.2))            # menos canales = mas puntos
    outlier_pts = min(20.0, sum(1 for o in outliers if o >= 3) * 5.0)
    ratio_pts = min(10.0, max(0.0, (med_ratio - 1.0)) * 2.0)     # senal >=5 en la mediana
    recency_pts = min(5.0, breakouts * 2.5)
    score = round(demand + compet + outlier_pts + ratio_pts + recency_pts, 1)
    verdict = "pursuing" if score >= 65 else ("monitor" if score >= 45 else "skip")
    return {
        "niche": data.get("nicho", "?"), "n_videos": len(vids),
        "median_views": med_views, "competitors": n_comp,
        "median_views_subs_ratio": round(med_ratio, 2),
        "outliers_ge_3x": sum(1 for o in outliers if o >= 3),
        "breakouts_le_5d_ge_3x": breakouts,
        "velocity_videos_per_day_30d": round(velocity, 3),
        "score": score,
        "score_breakdown": {"demand": round(demand, 1), "competition": round(compet, 1),
                            "outliers": outlier_pts, "views_subs": round(ratio_pts, 1),
                            "recency": recency_pts},
        "verdict": verdict,
    }


def slugify(s):
    out = "".join(c if c.isalnum() else "-" for c in str(s).lower())
    return "-".join(x for x in out.split("-") if x)[:60] or "nicho"


def find_key(explicit=None):
    if explicit:
        return explicit
    if os.environ.get("YOUTUBE_API_KEY"):
        return os.environ["YOUTUBE_API_KEY"]
    here = os.path.dirname(os.path.abspath(__file__))
    for p in [os.path.join(here, "..", "..", ".keys", "youtube.key"),
              os.path.join(here, "..", ".keys", "youtube.key")]:
        if os.path.exists(p):
            return open(p, encoding="utf-8").read().strip()
    return None


def api_fetch(query, key, cache_dir, max_results=25):
    """YouTube Data API v3 con cache por consulta+dia. Unidades: search=100, videos=1, channels=1."""
    os.makedirs(cache_dir, exist_ok=True)
    # Politica: datos no autorizados de la API se borran/refrescan a 30 dias.
    for old in os.listdir(cache_dir):
        p_old = os.path.join(cache_dir, old)
        if old.endswith(".json") and time.time() - os.path.getmtime(p_old) > 30 * 86400:
            os.remove(p_old)
            print(safe("CACHE PURGADA (>30d): " + old))
    cache_f = os.path.join(cache_dir, slugify(query) + "_" + time.strftime("%Y%m%d") + ".json")
    if os.path.exists(cache_f):
        print(safe("CACHE API: " + cache_f))
        return json.load(open(cache_f, encoding="utf-8")), 0
    units = 0

    def get(path, params):
        nonlocal units
        params["key"] = key
        url = "https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(params)
        with urllib.request.urlopen(url, timeout=30) as r:
            units += {"search": 100, "videos": 1, "channels": 1}.get(path, 1)
            return json.loads(r.read().decode("utf-8"))

    s = get("search", {"part": "snippet", "q": query, "type": "video",
                       "maxResults": str(max_results), "order": "viewCount"})
    ids = [it["id"]["videoId"] for it in s.get("items", []) if it.get("id", {}).get("videoId")]
    ch_ids = sorted({it["snippet"]["channelId"] for it in s.get("items", []) if it.get("snippet")})
    vids = get("videos", {"part": "statistics", "id": ",".join(ids)}) if ids else {"items": []}
    chans = get("channels", {"part": "statistics", "id": ",".join(ch_ids)}) if ch_ids else {"items": []}
    vstat = {it["id"]: it.get("statistics", {}) for it in vids.get("items", [])}
    cstat = {it["id"]: (it.get("snippet", {}).get("title", "?"),
                        int(it.get("statistics", {}).get("subscriberCount", 0) or 0)) for it in chans.get("items", [])}
    now = time.time()
    videos = []
    for it in s.get("items", []):
        vid = it["id"]["videoId"]
        sn = it.get("snippet", {})
        from datetime import datetime, timezone
        try:
            pub = datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00")).timestamp()
            days = max(0.0, (now - pub) / 86400.0)
        except Exception:
            days = 99.0
        videos.append({"title": sn.get("title", "?"), "channel": sn.get("channelTitle", "?"),
                       "views": int(vstat.get(vid, {}).get("viewCount", 0) or 0),
                       "subscribers": cstat.get(sn.get("channelId"), ("?", 0))[1],
                       "days_ago": round(days, 1)})
    data = {"nicho": query, "videos": videos, "source": "youtube_api_v3", "units_used": units}
    json.dump(data, open(cache_f, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(safe("API unidades usadas: %d (tope 200; cache en %s)" % (units, cache_f)))
    return data, units


def run(data, out_dir, source_note):
    os.makedirs(out_dir, exist_ok=True)
    res = score_niche(data)
    res["source"] = source_note + (" (" + str(data.get("source", "json")) + ")" if data.get("source") else "")
    res["engine"] = "a13_nicho_scout v" + VERSION
    payload = json.dumps(res, sort_keys=True, ensure_ascii=False).encode("utf-8")
    res["receipt_sha256"] = hashlib.sha256(payload).hexdigest()
    slug = slugify(res["niche"])
    jf = os.path.join(out_dir, slug + ".json")
    mf = os.path.join(out_dir, slug + ".md")
    json.dump(res, open(jf, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    md = ("# Nicho scout: %s\n\n- Veredicto: **%s** (score %s/100)\n- Fuente: %s\n"
          "- Videos analizados: %s | Competidores (canales): %s\n- Mediana de vistas: %s\n"
          "- Mediana vistas:subs: %s | Outliers >=3x: %s | Breakouts <=5d: %s\n"
          "- Velocidad (30d): %s videos/dia\n- Breakdown: %s\n- Receipt SHA-256: `%s`\n"
          % (res["niche"], res["verdict"], res["score"], res["source"], res["n_videos"],
             res["competitors"], res["median_views"], res["median_views_subs_ratio"],
             res["outliers_ge_3x"], res["breakouts_le_5d_ge_3x"],
             res["velocity_videos_per_day_30d"], res["score_breakdown"], res["receipt_sha256"]))
    disclaimer = ("DISCLAIMER: score/veredicto generados independientemente por A13 "
                  "(no son datos ni metricas de YouTube). Uso interno de investigacion.\n")
    open(mf, "w", encoding="utf-8").write(md + "\n" + disclaimer)
    print(safe("NICHO %s -> %s (score %s) | %s" % (res["niche"], res["verdict"].upper(), res["score"], jf)))
    print(safe("informe: " + mf))
    return res


def inventory(data, out_dir):
    """A13.1: inventario de candidatos SIN scoring (datos tal cual los devuelve
    la API, rotulados como datos de API). El scoring queda separado/ofuscado
    hasta verificar la via de autorizacion de metricas derivadas."""
    os.makedirs(out_dir, exist_ok=True)
    slug = slugify(data.get("nicho", "inv"))
    items = [{"title": v.get("title"), "channel": v.get("channel"),
              "views_api": v.get("views"), "subscribers_api": v.get("subscribers"),
              "days_ago": v.get("days_ago")} for v in data.get("videos", [])]
    payload = {"niche": data.get("nicho"), "mode": "inventory_no_scoring",
               "note": "Datos tal cual devuelve la API (sin metricas derivadas).",
               "count": len(items), "candidates": items}
    payload["receipt_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    jf = os.path.join(out_dir, slug + "_inventario.json")
    mf = os.path.join(out_dir, slug + "_inventario.md")
    json.dump(payload, open(jf, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    lines = ["# Inventario A13.1 (sin scoring): %s" % payload["niche"], "",
             "Datos tal cual los devuelve la API. Sin puntajes ni veredictos.", ""]
    for it in items:
        lines.append("- %s | %s | vistas(api)=%s subs(api)=%s hace~%s dias"
                     % (it["title"], it["channel"], it["views_api"], it["subscribers_api"], it["days_ago"]))
    lines.append("\nReceipt SHA-256: `%s`" % payload["receipt_sha256"])
    open(mf, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(safe("INVENTARIO sin scoring: %d candidatos | %s" % (len(items), mf)))
    return payload


def demo_data():
    vids = []
    for i, ch in enumerate(["Alpha", "Beta", "Gamma", "Delta"]):
        for j in range(4):
            vids.append({"title": "demo %s %d" % (ch, j), "channel": ch,
                         "views": 20000 * (i + 1) * (3 if (i == 0 and j == 0) else 1),
                         "subscribers": 5000 * (i + 1), "days_ago": 3 if (i == 0 and j == 0) else 20 + j})
    return {"nicho": "demo-sintetico-n8n", "videos": vids, "source": "SYNTHETIC_FIXTURE"}


def selftest():
    r = score_niche(demo_data())
    assert r["breakouts_le_5d_ge_3x"] == 1, r
    assert r["verdict"] in ("pursuing", "monitor", "skip"), r
    empty = score_niche({"nicho": "vacio", "videos": []})
    assert empty["verdict"] == "skip" and empty["score"] < 45, empty
    # determinismo
    assert score_niche(demo_data())["score"] == r["score"]
    print(safe("TEST OK a13: score=%s verdict=%s (determinista, vacio=skip)" % (r["score"], r["verdict"])))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--data")
    ap.add_argument("--api", help='consulta con scoring SOLO interno: requiere --allow-internal-scoring')
    ap.add_argument("--api-inventory", help='consulta: inventario de candidatos SIN scoring (recomendado)')
    ap.add_argument("--allow-internal-scoring", action="store_true",
                    help="confirma uso interno bajo disclaimer (no sustituye la autorizacion de YouTube)")
    ap.add_argument("--api-key", default=None)
    ap.add_argument("--out-dir", default=os.path.join("out", "nicho_scout"))
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.demo:
        return 0 if run(demo_data(), a.out_dir, "demo SINTETICA") else 1
    if a.data:
        data = json.load(open(a.data, encoding="utf-8"))
        return 0 if run(data, a.out_dir, "archivo JSON") else 1
    if a.api_inventory:
        key = find_key(a.api_key)
        if not key:
            print(safe("SIN CLAVE: crear .keys/youtube.key (YouTube Data API v3 gratis) o usar --data/--demo"))
            return 2
        data, _u = api_fetch(a.api_inventory, key, os.path.join(a.out_dir, "cache"))
        inventory(data, a.out_dir)
        return 0
    if a.api:
        if not a.allow_internal_scoring:
            print(safe("BLOQUEADO por cumplimiento E31: el scoring desde datos API requiere la via"))
            print(safe("autorizada de metricas derivadas. Usar --api-inventory (sin scoring) o"))
            print(safe("confirmar uso interno con --allow-internal-scoring (el disclaimer NO sustituye la autorizacion)."))
            return 2
        key = find_key(a.api_key)
        if not key:
            print(safe("SIN CLAVE: crear .keys/youtube.key (YouTube Data API v3 gratis) o usar --data/--demo"))
            return 2
        data, _u = api_fetch(a.api, key, os.path.join(a.out_dir, "cache"))
        return 0 if run(data, a.out_dir, "youtube_api_v3 cacheada") else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
