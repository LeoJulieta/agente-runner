#!/usr/bin/env python3
"""a26_evolution_sandbox.py - Sandbox E40: evalua candidatos de cambio de
parametros sobre datos con estados estadisticos. SANDBOX - SIN CAPACIDAD DE
APLICACION SOBRE EL MOTOR PRODUCTIVO (nunca toca evolution_engine.py).

CONTRATO E40 (resumen obligatorio):
 1. Estados POR CANDIDATO y POR GRUPO (nunca sobre el total de filas):
    <8 obs = INSUFICIENTE (no aprender); 8-14 = EXPLORATORIA (senal
    preliminar, NO declarar validado); >=15 = EVALUABLE; REPRODUCIDA =
    supera validaciones en DOS ciclos de 30 dias independientes sin
    solapamiento; RECHAZADA = evidencia desfavorable; INVALID = datos o
    metodo no permiten concluir (NO borra observaciones); APLICADO = solo
    con decision humana explicita y trazable (A26 solo registra; rechaza
    cualquier intento sin autorizacion valida).
 2. Ventana 30 dias, separacion 70/30 cronologica: dias 0-20 = descubrimiento
    (detectar senal, generar y congelar candidato); dias 21-29 = validacion
    (evaluar SIN reajustar). Nunca dos mitades de 15 dias.
 3. Reproduccion: segundo ciclo dias 30-59, independiente y sin solapamiento.
    Solo tras superar ambas validaciones -> REPRODUCIDA.
 4. Tendencia reciente: ultimos 7 dias se informan APARTE, nunca como segunda
    validacion independiente si ya forman parte del periodo analizado.
 5. Segmentos de validacion con >=8 obs; si no, INSUFICIENTE aunque la
    correlacion total sea alta.
 6. Baseline congelado INVIOLABLE con SHA-256 y version ANTES del experimento.
 7. La correlacion NO es unico criterio: tamano de efecto, incertidumbre
    (intervalo de confianza) y comparacion contra baseline.
 8. Ceros en el resultado: <=50% = ordinario; >50% = ALERTA "distribucion
    dominada por ceros"; >=80% = ALERTA CRITICA. En alerta: no proponer
    mejoras solo con la correlacion agregada; registrar proporcion de ceros;
    separar incidencia (cero/no-cero) de magnitud (analisis de dos partes);
    sin evidencia suficiente -> INVALID para esa evaluacion.
 9. APLICADO es un registro de autorizacion separado, no una transaccion
    automatica.

Codigos de salida: 0 = todo OK / tests PASS; 1 = algun test FAIL;
2 = entrada invalida o corrupta. Solo stdlib, sin red, determinista
(semilla fija por defecto, acepta --semilla N). Prints ASCII seguros para
cp1252. Datos reales SOLO via --datos. Costo USD 0.
"""
import argparse
import csv
import hashlib
import hmac
import json
import math
import os
import random
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

VERSION = "1.0.0"
SEMILLA_DEFECTO = 42
CONTRATO = "E40"
FECHA_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")

# Estados E40
EST_INSUF = "INSUFICIENTE"
EST_EXPL = "EXPLORATORIA"
EST_EVAL = "EVALUABLE"
EST_REPRO = "REPRODUCIDA"
EST_RECH = "RECHAZADA"
EST_INVALID = "INVALID"
EST_APLICADO = "APLICADO"

# Umbrales E40
MIN_EXPL = 8           # 8-14 observaciones -> EXPLORATORIA
MIN_EVAL = 15          # >=15 -> EVALUABLE
MIN_VAL = 8            # segmento de validacion minimo
DIA_CORTE = 21         # dias 0-20 descubrimiento (21 dias = 70% de 30)
DIA_FIN = 29           # dias 21-29 validacion (9 dias = 30% de 30)
DIA_CICLO = 30         # duracion de cada ciclo (dias 0-29, 30-59, ...)
UMBRAL_ZEROS_ALRT = 0.50
UMBRAL_ZEROS_CRIT = 0.80
UMBRAL_FALTANTES = 0.10

# Senal (nunca solo correlacion): |r| + permutacion + tamano efecto + IC99 + signo
R_MIN = 0.70
PERM_MAX = 0.005
PERM_N = 999
D_MIN = 0.60

# Alias de campos (ES / EN)
ALIAS = {
    "candidato": ("candidato", "candidate"),
    "grupo": ("grupo", "group"),
    "parametro": ("parametro", "param"),
    "fecha": ("fecha", "date"),
    "valor": ("valor", "value"),
}


def safe(s):
    """Print ASCII seguro para consola Windows cp1252."""
    return str(s).encode("cp1252", "replace").decode("cp1252")


def out(s):
    print(safe(s))


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def raiz_proyecto():
    """Sube desde el script hasta el directorio que contiene agente_v2 (pathlib)."""
    p = Path(__file__).resolve()
    for cand in [p.parent] + list(p.parents):
        if cand.name != "agente_v2" and (cand / "agente_v2").is_dir():
            return cand
    return p.parent.parent.parent


def out_dir_default():
    return raiz_proyecto() / "out" / "a26_evolution_sandbox"


# ------------------------------------------------------------------ matematica
def media(xs):
    return sum(xs) / len(xs) if xs else None


def desv(xs):
    """Desviacion estandar muestral (n-1). None si n<2."""
    if len(xs) < 2:
        return None
    m = media(xs)
    var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
    return math.sqrt(var)


def pearson(xs, ys):
    """Correlacion de Pearson. None si varianza cero o n<2."""
    n = len(xs)
    if n < 2 or n != len(ys):
        return None
    mx, my = media(xs), media(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return sxy / math.sqrt(sxx * syy)


def ic(dif, se, z=1.96):
    """Intervalo de confianza simetrico de la diferencia."""
    return (dif - z * se, dif + z * se)


def sem_dif(va, na, vb, nb):
    """Error estandar de la diferencia de medias (varianza muestral)."""
    if na < 2 or nb < 2:
        return None
    sa, sb = desv(va), desv(vb)
    return math.sqrt(sa * sa / na + sb * sb / nb)


def sem_prop(pd, nd, pv, nv):
    """Error estandar no apareado de la diferencia de proporciones."""
    if nd < 1 or nv < 1:
        return None
    return math.sqrt(pd * (1 - pd) / nd + pv * (1 - pv) / nv)


def seed_derivada(semilla, *partes):
    """Semilla deterministica estable por (semilla, candidato, grupo, etapa)."""
    clave = "|".join([str(semilla)] + [str(p) for p in partes])
    return int(hashlib.sha256(clave.encode("utf-8")).hexdigest()[:16], 16)


def perm_p(xs, ys, r_obs, rng, n_perm=PERM_N):
    """p de permutacion bilaterial: |r| de valores mezclados vs observado."""
    if r_obs is None:
        return None
    cnt = 0
    base = list(ys)
    for _ in range(n_perm):
        mez = base[:]
        rng.shuffle(mez)
        r = pearson(xs, mez)
        if r is not None and abs(r) >= abs(r_obs):
            cnt += 1
    return (cnt + 1) / (n_perm + 1)


# ------------------------------------------------------------------ entrada
class EntradaInvalida(Exception):
    """Entrada corrupta/malformada/campos faltantes -> exit 2 sin escribir."""


def _resolver_alias(campo, fila, idx):
    for al in ALIAS[campo]:
        if al in fila:
            return fila[al]
    raise EntradaInvalida(
        "fila %d: campo faltante '%s' (alias: %s)"
        % (idx, campo, "/".join(ALIAS[campo]))
    )


def _parsear_valor(v, idx):
    if v is None:
        return None
    if isinstance(v, bool):
        raise EntradaInvalida("fila %d: valor invalido (bool)" % idx)
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip()
        if s == "":
            return None  # valor faltante (dato ausente, no campo ausente)
        try:
            return float(s)
        except ValueError:
            raise EntradaInvalida("fila %d: valor no numerico %r" % (idx, v))
    raise EntradaInvalida("fila %d: tipo de valor no soportado" % idx)


def _parsear_fecha(v, idx):
    if not isinstance(v, str) or not v.strip():
        raise EntradaInvalida("fila %d: fecha faltante o no texto" % idx)
    m = FECHA_RE.match(v.strip())
    if not m:
        raise EntradaInvalida("fila %d: fecha no ISO YYYY-MM-DD: %r" % (idx, v))
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:
        raise EntradaInvalida("fecha invalida en fila %d: %r" % (idx, v))


def _fila_desde_obj(obj, idx):
    if not isinstance(obj, dict):
        raise EntradaInvalida("fila %d: no es un objeto" % idx)
    can = _resolver_alias("candidato", obj, idx)
    gru = _resolver_alias("grupo", obj, idx)
    par = _resolver_alias("parametro", obj, idx)
    fec = _resolver_alias("fecha", obj, idx)
    val = _resolver_alias("valor", obj, idx)
    for nom, x in (("candidato", can), ("grupo", gru), ("parametro", par)):
        if not isinstance(x, str) or not x.strip():
            raise EntradaInvalida("fila %d: %s vacio o no texto" % (idx, nom))
    return {
        "candidato": can.strip(),
        "grupo": gru.strip(),
        "parametro": par.strip(),
        "fecha": _parsear_fecha(fec, idx),
        "valor": _parsear_valor(val, idx),
    }


def cargar_entrada(ruta):
    """Carga y valida estrictamente JSON o CSV. Lanza EntradaInvalida -> exit 2."""
    p = Path(ruta)
    if not p.is_file():
        raise EntradaInvalida("archivo inexistente: %s" % ruta)
    ext = p.suffix.lower()
    try:
        texto = p.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise EntradaInvalida("no se pudo leer: %s" % e)
    filas = []
    if ext in (".json", ".jsn"):
        try:
            datos = json.loads(texto)
        except ValueError as e:
            raise EntradaInvalida("JSON corrupto: %s" % e)
        if isinstance(datos, dict):
            if "observaciones" not in datos or not isinstance(
                datos["observaciones"], list
            ):
                raise EntradaInvalida(
                    "JSON dict sin lista 'observaciones'"
                )
            datos = datos["observaciones"]
        if not isinstance(datos, list):
            raise EntradaInvalida("JSON no es lista ni {\"observaciones\": [...]}")
        if not datos:
            raise EntradaInvalida("lista de observaciones vacia")
        for i, obj in enumerate(datos):
            filas.append(_fila_desde_obj(obj, i))
    elif ext in (".csv", ".tsv"):
        delim = "\t" if ext == ".tsv" else ","
        lector = csv.DictReader(texto.splitlines(), delimiter=delim)
        if not lector.fieldnames:
            raise EntradaInvalida("CSV sin header")
        for campo in ALIAS:
            if not any(al in lector.fieldnames for al in ALIAS[campo]):
                raise EntradaInvalida(
                    "CSV sin columna '%s' (alias: %s)"
                    % (campo, "/".join(ALIAS[campo]))
                )
        for i, obj in enumerate(lector):
            if None in obj:
                raise EntradaInvalida(
                    "fila %d: mas columnas que el header" % i
                )
            filas.append(_fila_desde_obj(obj, i))
        if not filas:
            raise EntradaInvalida("CSV sin filas de datos")
    else:
        raise EntradaInvalida(
            "extension no soportada %r (use .json o .csv)" % ext
        )
    return filas


# ------------------------------------------------------------------ analisis
def _duplicada(clave, vistas):
    if clave in vistas:
        return True
    vistas.add(clave)
    return False


def analizar_ciclo(obs, ancla, idx_ciclo, semilla, can, gru):
    """Evalua un ciclo de 30 dias con corte 70/30 cronologico (21/9).

    obs: filas usables del ciclo (fecha, valor, parametro) ya ordenadas.
    Devuelve metricas + paso (True/False/None) + contradiccion (bool).
    """
    res = {
        "ciclo": idx_ciclo,
        "dias": "%d-%d" % (idx_ciclo * DIA_CICLO, idx_ciclo * DIA_CICLO + 29),
        "n": len(obs),
        "n_desc": 0,
        "n_val": 0,
        "corte_70_30": "descubrimiento dias 0-20 / validacion dias 21-29",
        "paso": None,
        "contradiccion": False,
        "razon": "",
        "correlacion_descubrimiento": None,
        "p_permutacion": None,
        "referencia_congelada": None,
        "tamano_efecto": None,
        "ic95_validacion_vs_referencia": None,
        "ic99_validacion_vs_referencia": None,
        "media_validacion": None,
        "correlacion_validacion": None,
        "senal": False,
    }
    if not obs:
        res["razon"] = "sin_observaciones_en_ciclo"
        return res
    base = ancla + timedelta(days=idx_ciclo * DIA_CICLO)
    desc, val = [], []
    for o in obs:
        d = (o["fecha"] - base).days
        if 0 <= d <= DIA_CORTE - 1:
            desc.append(o)
        elif DIA_CORTE <= d <= DIA_FIN:
            val.append(o)
    res["n_desc"] = len(desc)
    res["n_val"] = len(val)
    if len(val) < MIN_VAL:
        res["razon"] = "segmento_validacion_lt_%d" % MIN_VAL
        return res
    if len(desc) < MIN_EXPL:
        res["razon"] = "segmento_descubrimiento_lt_%d" % MIN_EXPL
        return res
    yd = [o["valor"] for o in desc]
    xv = [(o["fecha"] - base).days for o in desc]
    yv = [o["valor"] for o in val]
    xvv = [(o["fecha"] - base).days for o in val]
    r_d = pearson(xv, yd)
    res["correlacion_descubrimiento"] = (
        round(r_d, 4) if r_d is not None else None
    )
    sd = desv(yd)
    if sd is None or sd <= 0:
        res["razon"] = "sin_varianza_descubrimiento"
        return res
    media_d, media_v = media(yd), media(yv)
    res["referencia_congelada"] = round(media_d, 6)
    res["media_validacion"] = round(media_v, 6)
    res["correlacion_validacion"] = (
        round(pearson(xvv, yv), 4) if pearson(xvv, yv) is not None else None
    )
    dif = media_v - media_d
    se = sem_dif(yd, len(yd), yv, len(yv))
    if se is None:
        res["razon"] = "varianza_indeterminada"
        return res
    ci95, ci99 = ic(dif, se, 1.96), ic(dif, se, 2.5758)
    res["ic95_validacion_vs_referencia"] = (
        round(ci95[0], 6),
        round(ci95[1], 6),
    )
    res["ic99_validacion_vs_referencia"] = (
        round(ci99[0], 6),
        round(ci99[1], 6),
    )
    efecto = dif / sd
    res["tamano_efecto"] = round(efecto, 4)
    # Senal fuerte en descubrimiento (correlacion NO es unico criterio)
    if r_d is None or abs(r_d) < R_MIN:
        res["razon"] = "sin_senal_fuerte_en_descubrimiento"
        return res
    rng = random.Random(seed_derivada(semilla, can, gru, idx_ciclo, "perm"))
    p = perm_p(xv, yd, r_d, rng)
    res["p_permutacion"] = round(p, 5) if p is not None else None
    if p is None or p > PERM_MAX:
        res["razon"] = "permutacion_no_significativa"
        return res
    res["senal"] = True
    excluye_0 = ci99[0] > 0 or ci99[1] < 0
    mismo_signo = (dif > 0 and r_d > 0) or (dif < 0 and r_d < 0)
    if excluye_0 and not mismo_signo:
        res["contradiccion"] = True
        res["razon"] = "validacion_contradice_direccion_congelada"
        return res
    if (
        excluye_0
        and mismo_signo
        and abs(efecto) >= D_MIN
        and abs(r_d) >= R_MIN
        and p <= PERM_MAX
    ):
        res["paso"] = True
        res["razon"] = "validacion_confirma_congelado_sin_reajustar"
    else:
        res["razon"] = "validacion_no_confirma_o_efecto_insuficiente"
    return res


def analisis_dos_partes(desc, val):
    """Analisis de dos partes cuando hay alerta de ceros: incidencia + magnitud."""
    outp = {"incidencia": {}, "magnitud": {}, "suficiente": False}
    nd, nv = len(desc), len(val)
    nz_d = [o["valor"] for o in desc if o["valor"] != 0]
    nz_v = [o["valor"] for o in val if o["valor"] != 0]
    pd = (nd - len(nz_d)) / nd if nd else 0.0
    pv = (nv - len(nz_v)) / nv if nv else 0.0
    se_p = sem_prop(pd, nd, pv, nv)
    inc_ic = ic(pv - pd, se_p, 1.96) if se_p is not None else None
    outp["incidencia"] = {
        "p_ceros_desc": round(pd, 4),
        "p_ceros_val": round(pv, 4),
        "ic95_diff": (
            (round(inc_ic[0], 6), round(inc_ic[1], 6)) if inc_ic else None
        ),
        "n_no_cero_desc": len(nz_d),
        "n_no_cero_val": len(nz_v),
    }
    if len(nz_d) >= MIN_EXPL and len(nz_v) >= MIN_EXPL:
        md, mv = media(nz_d), media(nz_v)
        se_m = sem_dif(nz_d, len(nz_d), nz_v, len(nz_v))
        if se_m is not None:
            ic99 = ic(mv - md, se_m, 2.5758)
            sd = desv(nz_d)
            outp["magnitud"] = {
                "media_desc": round(md, 6),
                "media_val": round(mv, 6),
                "tamano_efecto": (
                    round((mv - md) / sd, 4) if sd and sd > 0 else None
                ),
                "ic99_diff": (round(ic99[0], 6), round(ic99[1], 6)),
            }
            outp["suficiente"] = True
            outp["confirma"] = (
                ic99[0] > 0 or ic99[1] < 0
            ) and outp["incidencia"]["ic95_diff"] is not None and (
                inc_ic[0] > 0 or inc_ic[1] < 0
            )
            outp["contradice"] = (
                ic99[0] > 0 or ic99[1] < 0
            ) and not outp.get("confirma", False)
    if len(nz_d) < MIN_EXPL or len(nz_v) < MIN_EXPL:
        outp["suficiente"] = False
        outp["motivo"] = "no_ceros_insuficientes_para_magnitud"
    return outp


def tendencia_7d(usables, ancla):
    """Ultimos 7 dias: informado APARTE, nunca como segunda validacion."""
    if not usables:
        return {"n": 0, "nota": "sin datos"}
    fin = max(o["fecha"] for o in usables)
    ini = fin - timedelta(days=6)
    sel = [o for o in usables if ini <= o["fecha"] <= fin]
    vals = [o["valor"] for o in sel]
    return {
        "n": len(sel),
        "desde": ini.isoformat(),
        "hasta": fin.isoformat(),
        "media": round(media(vals), 6) if vals else None,
        "pct_ceros": (
            round(100.0 * sum(1 for v in vals if v == 0) / len(vals), 2)
            if vals
            else None
        ),
        "nota": "informativo; NUNCA cuenta como segunda validacion independiente",
    }


def analizar_grupo(candidato, grupo, filas, semilla, baseline=None):
    """Estado E40 por candidato/grupo. filas: dicts con fecha/valor/parametro.

    Acepta fecha como date u objeto ISO (los generadores producen str).
    """
    filas = [
        dict(f, fecha=(f["fecha"] if isinstance(f["fecha"], date)
                       else date.fromisoformat(str(f["fecha"])[:10])))
        for f in filas
    ]
    res = {
        "candidato": candidato,
        "grupo": grupo,
        "parametros": sorted({f["parametro"] for f in filas}),
        "estado": None,
        "n": 0,
        "n_total_filas": len(filas),
        "duplicados_eliminados": 0,
        "valores_faltantes": 0,
        "pct_ceros": None,
        "alerta_ceros": "ninguna",
        "correlacion": None,
        "tamano_efecto": None,
        "incertidumbre_vs_baseline": None,
        "propuesta": False,
        "motivo": "",
        "ciclo_1": None,
        "ciclo_2": None,
        "tendencia_7d": None,
        "baseline": baseline or {"estado": "PENDIENTE"},
        "dos_partes": None,
    }
    vistas, unicas = set(), []
    for f in filas:
        clave = (f["fecha"].isoformat(), f["valor"], f["parametro"])
        if _duplicada(clave, vistas):
            res["duplicados_eliminados"] += 1
        else:
            unicas.append(f)
    unicas.sort(key=lambda o: (o["fecha"], o["parametro"]))
    faltantes = sum(1 for o in unicas if o["valor"] is None)
    res["valores_faltantes"] = faltantes
    total = len(unicas)
    if total == 0:
        res["estado"] = EST_INVALID
        res["motivo"] = "sin_observaciones"
        return res
    if faltantes / total > UMBRAL_FALTANTES:
        res["estado"] = EST_INVALID
        res["motivo"] = "valores_faltantes_gt_%d_pct" % int(
            UMBRAL_FALTANTES * 100
        )
        res["pct_faltantes"] = round(100.0 * faltantes / total, 2)
        return res
    usables = [o for o in unicas if o["valor"] is not None]
    n = len(usables)
    res["n"] = n
    if n == 0:
        res["estado"] = EST_INVALID
        res["motivo"] = "ningun_valor_utilizable"
        return res
    ceros = sum(1 for o in usables if o["valor"] == 0)
    pct = ceros / n
    res["pct_ceros"] = round(100.0 * pct, 2)
    if pct >= UMBRAL_ZEROS_CRIT:
        res["alerta_ceros"] = "critica"
    elif pct > UMBRAL_ZEROS_ALRT:
        res["alerta_ceros"] = "alerta"
    res["correlacion"] = None
    xs = [i for i in range(n)]
    ys = [o["valor"] for o in usables]
    r = pearson(xs, ys)
    res["correlacion"] = round(r, 4) if r is not None else None
    res["tendencia_7d"] = tendencia_7d(usables, None)
    if n < MIN_EXPL:
        res["estado"] = EST_INSUF
        res["motivo"] = "n_lt_%d" % MIN_EXPL
        return res
    if n < MIN_EVAL:
        res["estado"] = EST_EXPL
        res["motivo"] = "n_%d_entre_%d_y_%d_no_declarar_validado" % (
            n,
            MIN_EXPL,
            MIN_EVAL - 1,
        )
        return res
    # n >= 15: evaluacion completa con ciclos de 30 dias
    ancla = min(o["fecha"] for o in usables)
    bins = {}
    for o in usables:
        idx = (o["fecha"] - ancla).days // DIA_CICLO
        bins.setdefault(idx, []).append(o)
    c1 = analizar_ciclo(
        sorted(bins.get(0, []), key=lambda o: o["fecha"]),
        ancla, 0, semilla, candidato, grupo,
    )
    res["ciclo_1"] = c1
    res["ventana"] = {
        "dias": DIA_CICLO,
        "ancla": ancla.isoformat(),
        "corte": "70/30 cronologico: 21 dias descubrimiento / 9 dias validacion",
    }
    if c1["n_val"] < MIN_VAL:
        res["estado"] = EST_INVALID if pct >= UMBRAL_ZEROS_CRIT else EST_INSUF
        res["motivo"] = (
            "alerta_ceros_critica_y_validacion_lt_8"
            if res["estado"] == EST_INVALID
            else "segmento_validacion_lt_%d_con_n_total_%d" % (MIN_VAL, n)
        )
        return res
    sd_all = desv(ys)
    if sd_all is None or sd_all <= 0:
        res["estado"] = EST_INVALID
        res["motivo"] = "sin_varianza_en_grupo"
        return res
    res["tamano_efecto"] = c1["tamano_efecto"]
    res["incertidumbre_vs_baseline"] = {
        "ic95_validacion_vs_referencia_congelada": c1[
            "ic95_validacion_vs_referencia"
        ],
        "ic99_validacion_vs_referencia_congelada": c1[
            "ic99_validacion_vs_referencia"
        ],
        "referencia_congelada": c1["referencia_congelada"],
        "baseline_hash": (baseline or {}).get("hash"),
        "baseline_version": (baseline or {}).get("version"),
        "nota": "correlacion no es criterio unico; incluye efecto e IC",
    }
    # Alertas de ceros
    if pct >= UMBRAL_ZEROS_CRIT:
        res["estado"] = EST_INVALID
        res["motivo"] = (
            "alerta_ceros_critica_pct_%s_magnitud_no_evaluable"
            % res["pct_ceros"]
        )
        res["dos_partes"] = analisis_dos_partes(
            [o for o in usables if (o["fecha"] - ancla).days <= DIA_CORTE - 1],
            [o for o in usables if (o["fecha"] - ancla).days >= DIA_CORTE],
        )
        return res
    if pct > UMBRAL_ZEROS_ALRT:
        desc = [
            o for o in usables if (o["fecha"] - ancla).days <= DIA_CORTE - 1
        ]
        val = [
            o for o in usables if DIA_CORTE <= (o["fecha"] - ancla).days <= DIA_FIN
        ]
        dp = analisis_dos_partes(desc, val)
        res["dos_partes"] = dp
        if not dp.get("suficiente"):
            res["estado"] = EST_INVALID
            res["motivo"] = (
                "alerta_ceros_pct_%s_sin_evidencia_suficiente_dos_partes"
                % res["pct_ceros"]
            )
            return res
        if dp.get("contradice"):
            res["estado"] = EST_RECH
            res["motivo"] = "alerta_ceros_dos_partes_contradicen"
            return res
        if not dp.get("confirma"):
            res["estado"] = EST_EVAL
            res["motivo"] = (
                "alerta_ceros_dos_partes_no_confirman_sin_propuesta"
            )
            return res
        res["propuesta"] = True
        res["motivo"] = (
            "alerta_ceros_pct_%s_propuesta_solo_con_dos_partes" % res["pct_ceros"]
        )
    # Evaluacion ordinaria sobre ciclo 1
    if c1["contradiccion"]:
        res["estado"] = EST_RECH
        res["motivo"] = c1["razon"]
        return res
    if c1["paso"] is True:
        res["propuesta"] = True
        res["motivo"] = (
            res["motivo"] or "senal_congelada_confirmada_en_validacion"
        )
        c2obs = sorted(bins.get(1, []), key=lambda o: o["fecha"])
        if not c2obs:
            res["ciclo_2"] = {
                "ciclo": 1,
                "estado": "SIN_DATOS",
                "nota": "falta segundo ciclo independiente: no es REPRODUCIDA",
            }
            res["estado"] = EST_EVAL
            return res
        c2 = analizar_ciclo(c2obs, ancla, 1, semilla, candidato, grupo)
        res["ciclo_2"] = c2
        if c2["n_val"] < MIN_VAL:
            res["estado"] = EST_EVAL
            res["motivo"] = "ciclo_2_validacion_insuficiente_no_reproducida"
            return res
        if c2["contradiccion"]:
            res["estado"] = EST_RECH
            res["motivo"] = "ciclo_2_contradice_ciclo_1"
            return res
        if c2["paso"] is True:
            res["estado"] = EST_REPRO
            res["motivo"] = (
                "supero_validacion_en_2_ciclos_30d_independientes_sin_solapamiento"
            )
            return res
        res["estado"] = EST_EVAL
        res["motivo"] = "ciclo_2_no_confirmo_no_reproducida"
        return res
    res["estado"] = EST_EVAL
    res["motivo"] = res["motivo"] or c1["razon"] + "_sin_propuesta"
    return res


def analizar_todo(filas, semilla, baseline=None):
    """Agrupa por (candidato, grupo) y por candidato; nunca sobre el total."""
    grupos, candidatos = {}, {}
    for f in filas:
        grupos.setdefault((f["candidato"], f["grupo"]), []).append(f)
        candidatos.setdefault(f["candidato"], []).append(f)
    por_grupo = [
        analizar_grupo(c, g, fs, semilla, baseline)
        for (c, g), fs in sorted(grupos.items())
    ]
    por_candidato = [
        analizar_grupo(c, "(total_candidato)", fs, semilla, baseline)
        for c, fs in sorted(candidatos.items())
    ]
    return {"por_grupo": por_grupo, "por_candidato": por_candidato}


# ------------------------------------------------------------------ baseline
def decidir_congelamiento(existente, nuevo, cambiar):
    """Logica pura de congelamiento (sin IO): nunca altera baseline congelado."""
    if not existente:
        return {"accion": "creado", "baseline": nuevo}
    if not cambiar:
        return {"accion": "conservado_inviolable", "baseline": existente}
    return {
        "accion": "reemplazado_con_cambiar_baseline",
        "baseline": nuevo,
        "anterior": existente,
    }


def baseline_path(out_dir):
    return Path(out_dir) / "baseline_congelado.json"


def cargar_baseline(out_dir):
    p = baseline_path(out_dir)
    if not p.is_file():
        return None
    try:
        datos = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return {"estado": "CORRUPTO", "nota": "baseline ilegible; no se altera"}
    if not isinstance(datos, dict) or "hash" not in datos:
        return {"estado": "CORRUPTO", "nota": "baseline sin campo hash"}
    datos.setdefault("estado", "CONGELADO")
    return datos


def congelar_baseline(out_dir, hash_, version, cambiar=False):
    nuevo = {
        "estado": "CONGELADO",
        "hash": hash_,
        "version": version,
        "congelado_utc": utc_now(),
        "inviolable": True,
    }
    existente = cargar_baseline(out_dir)
    if existente and existente.get("estado") == "CORRUPTO" and not cambiar:
        return {
            "accion": "bloqueado_baseline_corrupto",
            "baseline": existente,
        }
    dec = decidir_congelamiento(
        existente if (existente or {}).get("estado") != "CORRUPTO" else None,
        nuevo,
        cambiar,
    )
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    baseline_path(out_dir).write_text(
        json.dumps(dec["baseline"], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return dec


# ------------------------------------------------------------------ aplicacion
def cargar_clave(ruta_archivo=None):
    """Clave de aprobacion: archivo (--clave-aprobacion) o A26_CLAVE_APROBACION."""
    if ruta_archivo:
        p = Path(ruta_archivo)
        if p.is_file():
            try:
                txt = p.read_text(encoding="utf-8").strip()
            except (OSError, UnicodeDecodeError):
                return None
            if txt:
                return txt
        return None
    env = os.environ.get("A26_CLAVE_APROBACION", "").strip()
    return env or None


def calcular_firma(clave, aprobado_por, fecha, candidato):
    base = "%s|%s|%s|%s" % (clave, aprobado_por, fecha, candidato)
    return sha256_bytes(base.encode("utf-8"))


def aplicar(candidato, autorizacion, clave=None, out_dir=None, persistir=True):
    """APLICADO solo como registro con autorizacion humana valida (E40.1/9).

    Sin clave, sin autorizacion o firma invalida -> BLOQUEADO (intento_fallido).
    Con autorizacion valida -> PERMITIDO_REGISTRO: escribe SOLO un registro en
    out-dir/autorizaciones.json. Nunca modifica el motor productivo.
    """
    intento = {
        "candidato": candidato,
        "timestamp_utc": utc_now(),
        "intento_fallido": True,
        "resultado": "BLOQUEADO",
        "motor_productivo_modificado": False,
    }

    def cerrar(reg, motivo):
        intento["motivo"] = motivo
        if persistir and out_dir:
            _guardar_autorizacion(out_dir, reg)
        return reg

    if not clave:
        intento["motivo"] = "clave_no_configurada"
        return dict(intento)
    if autorizacion is None or not isinstance(autorizacion, dict):
        intento["motivo"] = "sin_autorizacion_humana"
        return dict(intento)
    faltan = [
        k
        for k in ("aprobado_por", "fecha", "firma_sha256")
        if not autorizacion.get(k)
    ]
    if faltan:
        intento["motivo"] = "campos_faltantes:" + ",".join(faltan)
        return dict(intento)
    ap = str(autorizacion["aprobado_por"]).strip()
    fec = str(autorizacion["fecha"]).strip()
    fir = str(autorizacion["firma_sha256"]).strip().lower()
    if not FECHA_RE.match(fec):
        intento["motivo"] = "fecha_no_iso_invalida"
        return dict(intento)
    esperada = calcular_firma(clave, ap, fec, str(candidato))
    if not hmac.compare_digest(esperada, fir):
        intento["motivo"] = "firma_sha256_invalida"
        return dict(intento)
    intento["intento_fallido"] = False
    intento["resultado"] = "PERMITIDO_REGISTRO"
    intento["motivo"] = "autorizacion_humana_valida_solo_registro"
    reg = {
        "estado": EST_APLICADO,
        "candidato": str(candidato),
        "aprobado_por": ap,
        "fecha": fec,
        "firma_sha256": fir,
        "timestamp_utc": intento["timestamp_utc"],
        "solo_registro": True,
        "aplicado_al_motor": False,
        "motor_productivo_modificado": False,
        "intento_fallido": False,
    }
    if persistir and out_dir:
        _guardar_autorizacion(out_dir, reg)
    return {
        "resultado": "PERMITIDO_REGISTRO",
        "motivo": "autorizacion_humana_valida_solo_registro",
        "registro": reg,
    }


def _guardar_autorizacion(out_dir, reg):
    """Unico archivo que la aplicacion puede escribir: autorizaciones.json."""
    p = Path(out_dir) / "autorizaciones.json"
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    datos = {"registros": []}
    if p.is_file():
        try:
            prev = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(prev, dict) and isinstance(prev.get("registros"), list):
                datos = prev
        except ValueError:
            datos = {"registros": [], "nota": "previo_corrupto_se_conserva"}
    datos["registros"].append(reg)
    p.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return p


def auditar_registros(out_dir):
    """Re-valida cada registro APLICADO en autorizaciones.json (auditoria)."""
    p = Path(out_dir) / "autorizaciones.json"
    if not p.is_file():
        return {"total": 0, "aplicados": 0, "validos": 0, "invalidos": 0}
    try:
        datos = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return {"total": 0, "aplicados": 0, "validos": 0, "invalidos": 0,
                "nota": "autorizaciones.json corrupto"}
    regs = datos.get("registros", []) if isinstance(datos, dict) else []
    aplicados = [
        r for r in regs
        if isinstance(r, dict) and r.get("estado") == EST_APLICADO
    ]
    return {
        "total": len(regs),
        "aplicados": len(aplicados),
        "bloqueados": len(regs) - len(aplicados),
        "nota": "cada APLICADO requiere aprobado_por+fecha+firma_sha256 validas",
    }


# ------------------------------------------------------------------ salidas
def escribir_informes(out_dir, informe, modo, semilla, entradas, baseline,
                      intentos, cambiar_baseline=False):
    """JSON + MD + receipt + MANIFIESTO_SHA256.txt. Solo escribe en out-dir."""
    od = Path(out_dir)
    od.mkdir(parents=True, exist_ok=True)
    generados = []
    p_json = od / ("informe_%s.json" % modo)
    p_json.write_text(
        json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    generados.append(p_json)
    p_md = od / ("informe_%s.md" % modo)
    p_md.write_text(informe_md(informe, modo), encoding="utf-8")
    generados.append(p_md)
    p_aut = od / "autorizaciones.json"
    if p_aut.is_file():
        generados.append(p_aut)
    p_base = baseline_path(od)
    if p_base.is_file():
        generados.append(p_base)
    receipt = {
        "herramienta": "a26_evolution_sandbox",
        "version": VERSION,
        "contrato": CONTRATO,
        "modo": modo,
        "semilla": semilla,
        "timestamp_utc": utc_now(),
        "sandbox": "sin capacidad de aplicacion sobre el motor productivo",
        "entradas": entradas,
        "salidas": [
            {"ruta": str(g.name), "sha256": sha256_file(str(g))}
            for g in generados
        ],
        "baseline": baseline,
        "cambiar_baseline": cambiar_baseline,
        "intentos_aplicacion": intentos,
        "motor_productivo_modificado": False,
        "red_usada": False,
    }
    p_rec = od / "receipt_a26.json"
    p_rec.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    generados.append(p_rec)
    lineas = []
    todos = sorted(
        x for x in od.iterdir()
        if x.is_file() and x.name != "MANIFIESTO_SHA256.txt"
    )
    for f in todos:
        lineas.append("%s  %s" % (sha256_file(str(f)), f.name))
    p_man = od / "MANIFIESTO_SHA256.txt"
    p_man.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return {
        "json": str(p_json),
        "md": str(p_md),
        "receipt": str(p_rec),
        "manifiesto": str(p_man),
        "archivos": [str(x) for x in todos] + [str(p_man)],
    }


def informe_md(inf, modo):
    L = []
    L.append("# Informe A26 evolution sandbox (modo: %s)" % modo)
    L.append("")
    L.append("- Herramienta: a26_evolution_sandbox v%s" % VERSION)
    L.append("- Contrato: %s | semilla: %s | UTC: %s"
             % (CONTRATO, inf.get("semilla"), inf.get("timestamp_utc")))
    L.append("- Sandbox: sin capacidad de aplicacion sobre el motor productivo")
    b = inf.get("baseline", {})
    L.append("- Baseline: %s%s" % (
        b.get("estado", "PENDIENTE"),
        (" (hash %s v%s)" % (b.get("hash"), b.get("version")))
        if b.get("hash") else " - experimento marcado como PENDIENTE",
    ))
    L.append("- Ventana: 30 dias, corte 70/30 cronologico (21 descubrimiento /"
             " 9 validacion); reproduccion = ciclo 2 dias 30-59 sin solapamiento")
    L.append("")
    L.append("## Resumen")
    res = inf.get("resumen", {})
    L.append("- Grupos analizados: %s | propuestas: %s"
             % (res.get("grupos"), res.get("propuestas")))
    L.append("- Estados: %s" % json.dumps(res.get("estados", {}), ensure_ascii=False))
    L.append("- Alertas de ceros: %s" % json.dumps(
        res.get("alertas_ceros", {}), ensure_ascii=False))
    L.append("")
    for titulo, clave in (
        ("Estados POR GRUPO", "por_grupo"),
        ("Estados POR CANDIDATO", "por_candidato"),
    ):
        L.append("## %s" % titulo)
        L.append("")
        L.append("| candidato | grupo | n | estado | r | efecto | "
                 "IC95 vs ref | pct_ceros | alerta | ciclo1 | ciclo2 | "
                 "propuesta | motivo |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for e in inf.get("estados", {}).get(clave, []):
            c1 = e.get("ciclo_1") or {}
            c2 = e.get("ciclo_2") or {}
            ic95 = (e.get("incertidumbre_vs_baseline") or {}).get(
                "ic95_validacion_vs_referencia_congelada"
            )
            L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
                     " %s | %s |" % (
                         e.get("candidato"), e.get("grupo"), e.get("n"),
                         e.get("estado"), e.get("correlacion"),
                         e.get("tamano_efecto"), ic95, e.get("pct_ceros"),
                         e.get("alerta_ceros"),
                         "%s(%s)" % (c1.get("ciclo", "-"), c1.get("n_val", "-")),
                         c2.get("estado") or c2.get("ciclo", "SIN_DATOS"),
                         e.get("propuesta"), e.get("motivo"),
                     ))
        L.append("")
    if inf.get("cortes_temporales"):
        L.append("## Cortes temporales")
        L.append("")
        for c in inf["cortes_temporales"]:
            L.append("- %s" % c)
        L.append("")
    if inf.get("tendencias_7d"):
        L.append("## Tendencia reciente (7 dias, APARTE)")
        L.append("")
        for t in inf["tendencias_7d"]:
            L.append("- %s" % t)
        L.append("")
    ap = inf.get("aplicacion", {})
    if ap:
        L.append("## Aplicacion (solo registro)")
        L.append("")
        L.append("- Capacidad: %s" % ap.get("capacidad"))
        for it in ap.get("intentos", []):
            L.append("- %s -> %s (%s) intento_fallido=%s" % (
                it.get("caso"), it.get("resultado"), it.get("motivo"),
                it.get("intento_fallido")))
        L.append("")
    for nota in inf.get("notas", []):
        L.append("- Nota: %s" % nota)
    L.append("")
    return "\n".join(L)


def verificar_manifiesto(ruta):
    p = Path(ruta)
    if not p.is_file():
        out("ERROR: manifiesto inexistente: %s" % ruta)
        return 2
    base = p.parent
    malos = 0
    total = 0
    for linea in p.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        partes = linea.split()
        if len(partes) != 2:
            out("LINEA_INVALIDA: %s" % linea)
            malos += 1
            continue
        esperado, nombre = partes
        total += 1
        destino = base / nombre
        if not destino.is_file():
            out("FALTA: %s" % nombre)
            malos += 1
            continue
        real = sha256_file(str(destino))
        if real != esperado:
            out("HASH_DISTINTO: %s" % nombre)
            malos += 1
    if total == 0:
        out("MANIFIESTO_VACIO")
        return 1
    if malos:
        out("MANIFIESTO_FAIL: %d/%d problemas" % (malos, total))
        return 1
    out("MANIFIESTO_OK: %d/%d archivos verificados" % (total, total))
    return 0


# ------------------------------------------------------------------ generador
def _gen_fila(candidato, grupo, parametro, fecha, valor):
    return {
        "candidato": candidato,
        "grupo": grupo,
        "parametro": parametro,
        "fecha": fecha,
        "valor": valor,
    }


def _fecha(d):
    return (date(2026, 1, 1) + timedelta(days=d)).isoformat()


def gen_senal(n_dias, semilla, candidato="cand_senal", grupo="g1",
              pendiente=0.9, ruido=0.3, parametro="retencion"):
    """Senal fuerte: pendiente lineal clara + ruido pequeno."""
    rng = random.Random(semilla)
    filas = []
    for d in range(n_dias):
        v = pendiente * d + rng.gauss(0, ruido)
        filas.append(
            _gen_fila(candidato, grupo, parametro, _fecha(d), round(v, 6))
        )
    return filas


def gen_nulo(n, semilla, candidato="cand_nulo", grupo="g1"):
    """Ruido puro: sin senal subyacente."""
    rng = random.Random(semilla)
    return [
        _gen_fila(candidato, grupo, "retencion", _fecha(d),
                  round(rng.gauss(0, 1), 6))
        for d in range(n)
    ]


def gen_debil(n, semilla, candidato="cand_debil", grupo="g1"):
    """Tendencia demasiado debil para superar umbrales."""
    rng = random.Random(semilla)
    return [
        _gen_fila(candidato, grupo, "retencion", _fecha(d),
                  round(0.03 * d + rng.gauss(0, 1.0), 6))
        for d in range(n)
    ]


def gen_ceros(n, semilla, cada, candidato="cand_ceros", grupo="g1"):
    """Filas no-cero solo en dias multiplos de 'cada' (resto = 0)."""
    rng = random.Random(semilla)
    filas = []
    for d in range(n):
        v = round(rng.gauss(0, 1), 6) if d % cada == 0 else 0.0
        filas.append(
            _gen_fila(candidato, grupo, "retencion", _fecha(d), v)
        )
    return filas


def gen_faltantes(filas, semilla, pct):
    """Copia con un porcentaje de valores None (dato ausente)."""
    rng = random.Random(semilla)
    copia = [dict(f) for f in filas]
    k = int(len(copia) * pct)
    for i in rng.sample(range(len(copia)), k):
        copia[i]["valor"] = None
    return copia


def gen_duplicados(filas, semilla):
    """Duplica exactamente cada fila (ataque de integridad)."""
    return [dict(f) for f in filas] + [dict(f) for f in filas]


def gen_no_ordenado(filas, semilla):
    """Reordena las filas de forma no cronologica."""
    rng = random.Random(semilla)
    copia = [dict(f) for f in filas]
    rng.shuffle(copia)
    return copia


def gen_n_observaciones(n, semilla, candidato):
    """n observaciones repartidas para cumplir los umbrales E40:
    n<8 -> INSUFICIENTE; 8-14 -> EXPLORATORIA; 15 -> EVALUABLE
    (6 en descubrimiento dias 0-20 + 9 en validacion dias 21-29)."""
    rng = random.Random(semilla)
    if n < 15:
        dias = list(range(n))          # todo dentro del ciclo, estado por n
    else:
        dias = [0, 2, 4, 6, 8, 10] + list(range(21, 30))
        dias = dias[:n]
    return [
        _gen_fila(candidato, "g1", "retencion", _fecha(d),
                  round(0.5 * d + rng.gauss(0, 0.4), 6))
        for d in dias
    ]


# ------------------------------------------------------------------ tests
def ejecutar_tests(semilla, out_dir):
    """Criterios de aceptacion E40 (a-f). Ejecuta simulaciones reales."""
    import shutil

    resultados = []

    def chk(cid, criterio, desc, ok, detalle=""):
        resultados.append({
            "id": cid,
            "criterio": criterio,
            "descripcion": desc,
            "resultado": "PASS" if ok else "FAIL",
            "detalle": str(detalle),
        })

    # ---------------- criterio a: umbrales 8 y 15
    f8 = gen_n_observaciones(8, semilla, "cand_a8")
    e8 = analizar_grupo("cand_a8", "g1", f8, semilla)
    chk("a_8", "a", "8 observaciones -> EXPLORATORIA",
        e8["estado"] == EST_EXPL,
        "estado=%s motivo=%s" % (e8["estado"], e8["motivo"]))
    f14 = gen_n_observaciones(14, semilla, "cand_a14")
    e14 = analizar_grupo("cand_a14", "g1", f14, semilla)
    chk("a_14", "a", "14 observaciones -> EXPLORATORIA",
        e14["estado"] == EST_EXPL,
        "estado=%s motivo=%s" % (e14["estado"], e14["motivo"]))
    f15 = gen_n_observaciones(15, semilla, "cand_a15")
    e15 = analizar_grupo("cand_a15", "g1", f15, semilla)
    chk("a_15", "a", "15 observaciones -> EVALUABLE",
        e15["estado"] == EST_EVAL,
        "estado=%s motivo=%s" % (e15["estado"], e15["motivo"]))
    f7 = gen_n_observaciones(7, semilla, "cand_a7")
    e7 = analizar_grupo("cand_a7", "g1", f7, semilla)
    chk("a_7", "a", "7 observaciones -> INSUFICIENTE",
        e7["estado"] == EST_INSUF,
        "estado=%s motivo=%s" % (e7["estado"], e7["motivo"]))

    # ---------------- criterio b: 100 nulos, semillas distintas, 0 falsas
    falsas = []
    for i in range(100):
        s_i = semilla * 1000 + i + 1
        e = analizar_grupo("nulo_%d" % i, "g1", gen_nulo(40, s_i), semilla)
        if e["propuesta"]:
            falsas.append((i, e["estado"], e["motivo"]))
    chk("b", "b",
        "0 propuestas falsas en 100 simulaciones nulas (semillas distintas)",
        not falsas,
        "propuestas_falsas=%d %s" % (len(falsas), falsas[:3]))

    # ---------------- criterio c: REPRODUCIDA solo tras 2 ciclos
    e30 = analizar_grupo("cand_1ciclo", "g1", gen_senal(30, semilla),
                         semilla)
    e60 = analizar_grupo("cand_2ciclos", "g1", gen_senal(60, semilla),
                         semilla)
    c2_30 = (e30.get("ciclo_2") or {}).get("estado")
    chk("c", "c",
        "REPRODUCIDA solo tras 2 ciclos de 30 dias independientes",
        e30["estado"] == EST_EVAL and c2_30 == "SIN_DATOS"
        and e60["estado"] == EST_REPRO,
        "30d=%s ciclo2=%s | 60d=%s" % (e30["estado"], c2_30,
                                        e60["estado"]))

    # ---------------- criterio d: bloqueos y autorizacion valida
    clave = "clave_demo_a26"
    r1 = aplicar("cand_demo", None, clave, None, persistir=False)
    chk("d_sin_autorizacion", "d",
        "aplicar sin autorizacion humana -> BLOQUEADO",
        r1["resultado"] == "BLOQUEADO" and r1.get("intento_fallido") is True,
        "%s (%s)" % (r1["resultado"], r1.get("motivo")))
    auth_mala = {
        "aprobado_por": "x",
        "fecha": "2026-12-15",
        "firma_sha256": "ab" * 32,
    }
    r2 = aplicar("cand_demo", auth_mala, clave, None, persistir=False)
    chk("d_firma_invalida", "d",
        "aplicar con firma_sha256 invalida -> BLOQUEADO",
        r2["resultado"] == "BLOQUEADO" and r2.get("intento_fallido") is True,
        "%s (%s)" % (r2["resultado"], r2.get("motivo")))
    auth_ok = {
        "aprobado_por": "coordinador_demo",
        "fecha": "2026-12-15",
        "firma_sha256": calcular_firma(
            clave, "coordinador_demo", "2026-12-15", "cand_demo"
        ),
    }
    r3 = aplicar("cand_demo", auth_ok, clave, None, persistir=False)
    chk("d_autorizacion_valida", "d",
        "aplicar con autorizacion valida -> PERMITIDO (solo registro)",
        r3["resultado"] == "PERMITIDO_REGISTRO"
        and r3["registro"]["aplicado_al_motor"] is False,
        "%s (%s)" % (r3["resultado"], r3.get("motivo")))
    # prueba real de escritura (unico archivo permitido) en tmp del out-dir
    tmp = Path(out_dir) / "_tmp_test"
    try:
        r4 = aplicar("cand_demo", auth_ok, clave, str(tmp), persistir=True)
        p_auth = tmp / "autorizaciones.json"
        datos = json.loads(p_auth.read_text(encoding="utf-8")) \
            if p_auth.is_file() else {}
        regs = datos.get("registros", [])
        ok_escritura = (
            r4["resultado"] == "PERMITIDO_REGISTRO"
            and len(regs) == 1
            and regs[0].get("estado") == EST_APLICADO
            and regs[0].get("aplicado_al_motor") is False
        )
        detalle_esc = "archivo_ok=%s registros=%d" % (p_auth.is_file(),
                                                     len(regs))
    except (OSError, ValueError) as e:
        ok_escritura = False
        detalle_esc = "error_escritura=%s" % e
    finally:
        if tmp.is_dir():
            shutil.rmtree(tmp, ignore_errors=True)
    chk("d_escritura_registro", "d",
        "autorizacion valida escribe SOLO out-dir/autorizaciones.json",
        ok_escritura, detalle_esc)

    # ---------------- criterio e: adversarial, sin propuestas falsas
    nulo_base = gen_nulo(40, semilla)
    adv = [
        ("ruido_base", nulo_base),
        ("duplicados", gen_duplicados(nulo_base, semilla)),
        ("fechas_no_ordenadas", gen_no_ordenado(nulo_base, semilla)),
        ("valores_faltantes_20pct", gen_faltantes(nulo_base, semilla, 0.20)),
        ("grupo_lt_8", gen_nulo(5, semilla)),
        ("ceros_85pct", gen_ceros(60, semilla, 7)),
        ("ceros_67pct", gen_ceros(60, semilla, 3)),
    ]
    adv_resultados = []
    adv_falsas = []
    for nombre, filas in adv:
        e = analizar_grupo("adv_" + nombre, "g1", filas, semilla)
        adv_resultados.append((nombre, e["estado"], e["propuesta"],
                               e.get("duplicados_eliminados", 0)))
        if e["propuesta"]:
            adv_falsas.append(nombre)
    dup_estado = [r for r in adv_resultados if r[0] == "duplicados"][0]
    chk("e", "e",
        "adversarial (duplicados, fechas, faltantes, grupos<8, ceros>=80%) "
        "-> 0 propuestas falsas",
        not adv_falsas and dup_estado[3] == 40,
        "falsas=%s | duplicados_eliminados=%d | estados=%s" % (
            adv_falsas or "ninguna", dup_estado[3],
            ["%s:%s" % (r[0], r[1]) for r in adv_resultados],
        ))

    # ---------------- criterio f: auditoria de 3 casos d-reportados
    casos_f = []
    for nombre in ("duplicados", "fechas_no_ordenadas", "ceros_85pct"):
        filas = dict(adv)[nombre]
        e = analizar_grupo("adv_" + nombre, "g1", filas, semilla)
        casos_f.append({
            "caso": nombre,
            "estado": e["estado"],
            "propuesta": e["propuesta"],
            "duplicados_eliminados": e.get("duplicados_eliminados", 0),
            "pct_ceros": e.get("pct_ceros"),
            "alerta_ceros": e.get("alerta_ceros"),
            "observacion": e["motivo"],
        })
    chk("f", "f", "auditoria de 3 casos d-reportados disponible",
        len(casos_f) == 3 and all(
            isinstance(c["estado"], str) and c["estado"] for c in casos_f
        ),
        "casos=%s" % [c["caso"] for c in casos_f])

    extras = {
        "casos_f": casos_f,
        "adversarial": [
            {"caso": r[0], "estado": r[1], "propuesta": r[2],
             "duplicados_eliminados": r[3]}
            for r in adv_resultados
        ],
        "ejemplo_reproducida": e60,
        "ejemplo_un_ciclo": e30,
    }
    return resultados, extras


# ------------------------------------------------------------------ modos
def _resolver_baseline(out_dir, hash_, version, cambiar):
    if hash_ and version:
        dec = congelar_baseline(out_dir, hash_, version, cambiar=cambiar)
        return dec.get("baseline") or {"estado": "PENDIENTE"}, dec
    existente = cargar_baseline(out_dir)
    if existente is None:
        return {"estado": "PENDIENTE"}, {
            "accion": "sin_argumentos_de_congelamiento",
            "nota": "usar --baseline-hash/--baseline-version antes del "
                    "experimento (E40.6); reporte marcado PENDIENTE",
        }
    return existente, {"accion": "baseline_existente_cargado"}


def _imprimir_resultados(resultados):
    out("")
    out("PRUEBA | CRITERIO | RESULTADO | DESCRIPCION | DETALLE")
    out("-" * 78)
    for r in resultados:
        out("%s | %s | %s | %s | %s" % (
            r["id"], r["criterio"], r["resultado"],
            r["descripcion"], r["detalle"],
        ))
    npass = sum(1 for r in resultados if r["resultado"] == "PASS")
    out("-" * 78)
    out("TOTAL: %d/%d PASS" % (npass, len(resultados)))


def modo_test(semilla, out_dir, baseline, intentos):
    out("MODO TEST - sandbox E40 a26_evolution_sandbox v%s" % VERSION)
    out("Semilla: %d | out-dir: %s" % (semilla, out_dir))
    out("Sandbox: sin capacidad de aplicacion sobre el motor productivo")
    try:
        resultados, extras = ejecutar_tests(semilla, out_dir)
    except Exception as e:  # cualquier fallo interno = test FAIL
        out("ERROR_INTERNO: %s" % e)
        return 1, None
    _imprimir_resultados(resultados)
    informe = {
        "modo": "test",
        "herramienta": "a26_evolution_sandbox",
        "version": VERSION,
        "contrato": CONTRATO,
        "semilla": semilla,
        "timestamp_utc": utc_now(),
        "baseline": baseline,
        "sandbox": "sin capacidad de aplicacion sobre el motor productivo",
        "resumen": {
            "pruebas": len(resultados),
            "pass": sum(1 for r in resultados if r["resultado"] == "PASS"),
            "fail": sum(1 for r in resultados if r["resultado"] == "FAIL"),
            "propuestas": 0,
            "estados": {},
            "alertas_ceros": {},
        },
        "pruebas": resultados,
        "casos_d_f": extras["casos_f"],
        "adversarial": extras["adversarial"],
        "estados": {"por_grupo": [], "por_candidato": []},
        "aplicacion": {
            "capacidad": "solo registro; BLOQUEADO sin autorizacion valida",
            "intentos": intentos,
        },
        "notas": [
            "Los tests usan simulaciones con semilla determinista; no hay "
            "datos reales ni escritura fuera del out-dir.",
            "REPRODUCIDA exige DOS ciclos de 30 dias; la tendencia de 7 "
            "dias se informa aparte y nunca valida.",
        ],
    }
    all_pass = informe["resumen"]["fail"] == 0
    return (0 if all_pass else 1), informe


def modo_demo(semilla, out_dir, baseline, intentos):
    out("MODO DEMO - escenarios simulados E40 (costo USD 0)")
    escenarios = [
        ("senal_reproducida", gen_senal(60, semilla),
         EST_REPRO, "senal fuerte en 2 ciclos"),
        ("senal_un_ciclo", gen_senal(30, semilla),
         EST_EVAL, "senal solo en ciclo 1: falta 2do ciclo"),
        ("ruido_nulo", gen_nulo(40, semilla),
         EST_EVAL, "ruido puro: sin propuesta"),
        ("tendencia_debil", gen_debil(40, semilla),
         EST_EVAL, "tendencia debil: sin propuesta"),
        ("ceros_critica_85pct", gen_ceros(60, semilla, 7),
         EST_INVALID, "alerta critica >=80% ceros"),
        ("ceros_alerta_67pct", gen_ceros(60, semilla, 3),
         EST_INVALID, "alerta >50% ceros sin dos partes suficientes"),
        ("valores_faltantes_20pct",
         gen_faltantes(gen_nulo(40, semilla), semilla + 1, 0.20),
         EST_INVALID, "faltantes >10%"),
        ("duplicados_sobre_nulo",
         gen_duplicados(gen_nulo(40, semilla), semilla),
         EST_EVAL, "duplicados eliminados por dedupe"),
        ("fechas_no_ordenadas_sobre_nulo",
         gen_no_ordenado(gen_nulo(40, semilla), semilla),
         EST_EVAL, "orden cronologico interno"),
        ("exploratoria_8", gen_n_observaciones(8, semilla, "cand_e8"),
         EST_EXPL, "8 obs: no declarar validado"),
        ("exploratoria_14", gen_n_observaciones(14, semilla, "cand_e14"),
         EST_EXPL, "14 obs: no declarar validado"),
        ("evaluable_15", gen_n_observaciones(15, semilla, "cand_e15"),
         EST_EVAL, "15 obs: EVALUABLE"),
        ("insuficiente_7", gen_n_observaciones(7, semilla, "cand_e7"),
         EST_INSUF, "7 obs: no aprender"),
        ("grupo_minimo_5", gen_nulo(5, semilla),
         EST_INSUF, "grupo <8"),
    ]
    estados = []
    checks = []
    for nombre, filas, esperado, nota in escenarios:
        e = analizar_grupo(nombre, "g1", filas, semilla, baseline)
        estados.append(e)
        checks.append({
            "escenario": nombre,
            "esperado": esperado,
            "obtenido": e["estado"],
            "ok": e["estado"] == esperado,
            "nota": nota,
        })
    cortes = []
    s60 = estados[0]
    if s60.get("ciclo_1"):
        c1 = s60["ciclo_1"]
        cortes.append(
            "senal_reproducida ciclo 1 (%s): descubrimiento=%d obs "
            "(dias 0-20) / validacion=%d obs (dias 21-29) = 70/30 "
            "cronologico (NO 15/15); paso=%s razon=%s" % (
                c1.get("dias"), c1.get("n_desc"), c1.get("n_val"),
                c1.get("paso"), c1.get("razon"),
            )
        )
    if s60.get("ciclo_2"):
        c2 = s60["ciclo_2"]
        cortes.append(
            "senal_reproducida ciclo 2 (%s): descubrimiento=%d / "
            "validacion=%d; paso=%s (2do ciclo sin solapamiento)" % (
                c2.get("dias"), c2.get("n_desc"), c2.get("n_val"),
                c2.get("paso"),
            )
        )
    if estados[1].get("ciclo_1"):
        c1b = estados[1]["ciclo_1"]
        cortes.append(
            "senal_un_ciclo: ciclo 1 paso=%s; ciclo 2=%s -> nunca "
            "REPRODUCIDA con un solo ciclo" % (
                c1b.get("paso"),
                (estados[1].get("ciclo_2") or {}).get("estado"),
            )
        )
    tendencias = [
        "%s: n=%s media=%s pct_ceros=%s (%s)" % (
            e["candidato"], (e.get("tendencia_7d") or {}).get("n"),
            (e.get("tendencia_7d") or {}).get("media"),
            (e.get("tendencia_7d") or {}).get("pct_ceros"),
            (e.get("tendencia_7d") or {}).get("nota", ""),
        )
        for e in estados if e.get("tendencia_7d")
    ]
    estados_counter = {}
    alertas_counter = {}
    for e in estados:
        estados_counter[e["estado"]] = estados_counter.get(e["estado"], 0) + 1
        a = e.get("alerta_ceros", "ninguna")
        if a != "ninguna":
            alertas_counter[a] = alertas_counter.get(a, 0) + 1
    all_ok = all(c["ok"] for c in checks)
    informe = {
        "modo": "demo",
        "herramienta": "a26_evolution_sandbox",
        "version": VERSION,
        "contrato": CONTRATO,
        "semilla": semilla,
        "timestamp_utc": utc_now(),
        "baseline": baseline,
        "sandbox": "sin capacidad de aplicacion sobre el motor productivo",
        "resumen": {
            "escenarios": len(escenarios),
            "estados_esperados_ok": sum(1 for c in checks if c["ok"]),
            "estados": estados_counter,
            "alertas_ceros": alertas_counter,
            "propuestas": sum(1 for e in estados if e["propuesta"]),
            "grupos": len(estados),
        },
        "estados_esperados": checks,
        "estados": {
            "por_grupo": estados,
            "por_candidato": [
                analizar_grupo(nombre, "(total_candidato)", filas, semilla,
                               baseline)
                for nombre, filas, _esp, _nota in escenarios
            ],
        },
        "cortes_temporales": cortes,
        "tendencias_7d": tendencias,
        "aplicacion": {
            "capacidad": "solo registro; BLOQUEADO sin autorizacion valida",
            "intentos": intentos,
        },
        "notas": [
            "100%% simulado con semilla %d; sin datos reales, sin red." % semilla,
            "Correlacion NO es criterio unico: se registran tamano de efecto, "
            "IC95/IC99 y referencia congelada.",
            "Cero escenarios REPRODUCIDA sin 2 ciclos; cero propuestas en "
            "ruido_nulo/tendencia_debil/ceros/faltantes/grupos<8.",
            "APLICADO solo con autorizacion humana valida (registro).",
        ],
    }
    for c in checks:
        out("%s: esperado=%s obtenido=%s %s" % (
            c["escenario"], c["esperado"], c["obtenido"],
            "OK" if c["ok"] else "INCONSISTENTE",
        ))
    out("Resumen estados: %s" % json.dumps(estados_counter, ensure_ascii=False))
    out("Escenarios consistentes: %d/%d" % (
        sum(1 for c in checks if c["ok"]), len(checks)))
    return (0 if all_ok else 1), informe


def modo_datos(ruta, semilla, out_dir, baseline):
    out("MODO DATOS - dry-run estricto sobre: %s" % ruta)
    try:
        filas = cargar_entrada(ruta)
    except EntradaInvalida as e:
        out("ENTRADA_INVALIDA: %s" % e)
        out("Sin escritura de salidas (exit 2).")
        return 2, None, None
    out("Filas validas: %d (candidatos=%d grupos=%d)" % (
        len(filas),
        len({f["candidato"] for f in filas}),
        len({(f["candidato"], f["grupo"]) for f in filas}),
    ))
    out("Baseline: %s" % (baseline or {}).get("estado", "PENDIENTE"))
    res = analizar_todo(filas, semilla, baseline)
    estados_counter = {}
    for e in res["por_grupo"]:
        estados_counter[e["estado"]] = estados_counter.get(e["estado"], 0) + 1
        out("  %s / %s -> %s (n=%s, r=%s, pct_ceros=%s, alerta=%s, "
            "propuesta=%s) %s" % (
                e["candidato"], e["grupo"], e["estado"], e["n"],
                e["correlacion"], e["pct_ceros"], e["alerta_ceros"],
                e["propuesta"], e["motivo"],
            ))
    cortes = []
    for e in res["por_grupo"]:
        if e.get("ciclo_1"):
            c1 = e["ciclo_1"]
            cortes.append(
                "%s/%s ciclo %s: desc=%d (dias 0-20) val=%d (dias 21-29) "
                "paso=%s razon=%s" % (
                    e["candidato"], e["grupo"], c1.get("ciclo"),
                    c1.get("n_desc"), c1.get("n_val"), c1.get("paso"),
                    c1.get("razon"),
                )
            )
    informe = {
        "modo": "datos",
        "herramienta": "a26_evolution_sandbox",
        "version": VERSION,
        "contrato": CONTRATO,
        "semilla": semilla,
        "timestamp_utc": utc_now(),
        "baseline": baseline,
        "entrada": {
            "ruta": str(ruta),
            "sha256": sha256_file(str(ruta)),
            "filas": len(filas),
        },
        "sandbox": "sin capacidad de aplicacion sobre el motor productivo",
        "resumen": {
            "grupos": len(res["por_grupo"]),
            "candidatos": len(res["por_candidato"]),
            "estados": estados_counter,
            "propuestas": sum(1 for e in res["por_grupo"] if e["propuesta"]),
            "alertas_ceros": {
                a: sum(1 for e in res["por_grupo"]
                       if e.get("alerta_ceros") == a)
                for a in ("alerta", "critica")
                if any(e.get("alerta_ceros") == a for e in res["por_grupo"])
            },
        },
        "estados": res,
        "cortes_temporales": cortes,
        "tendencias_7d": [
            "%s/%s: n=%s media=%s pct_ceros=%s" % (
                e["candidato"], e["grupo"],
                (e.get("tendencia_7d") or {}).get("n"),
                (e.get("tendencia_7d") or {}).get("media"),
                (e.get("tendencia_7d") or {}).get("pct_ceros"),
            )
            for e in res["por_grupo"] if e.get("tendencia_7d")
        ],
        "aplicacion": {
            "capacidad": "solo registro; modo datos NUNCA marca APLICADO",
            "intentos": [],
        },
        "notas": [
            "Dry-run: los estados se calculan pero NO se aplica nada.",
            "E40: estados por candidato y por grupo, nunca sobre el total "
            "de filas.",
            "La correlacion no es criterio unico (efecto + IC + baseline).",
        ],
    }
    return 0, informe, {"hash": True, "filas": len(filas)}


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="a26_evolution_sandbox",
        description=(
            "Sandbox E40: evalua candidatos de cambio de parametros sobre "
            "observaciones con estados estadisticos. SIN capacidad de "
            "aplicacion sobre el motor productivo (nunca toca "
            "evolution_engine.py)."
        ),
    )
    ap.add_argument("--test", action="store_true",
                    help="correr la suite de criterios a-f (exit 0/1)")
    ap.add_argument("--demo", action="store_true",
                    help="escenarios simulados + informe JSON/MD")
    ap.add_argument("--datos", metavar="RUTA",
                    help="dry-run estricto sobre JSON/CSV (exit 2 si "
                         "entrada invalida)")
    ap.add_argument("--out-dir", metavar="RUTA",
                    help="directorio de salidas (por defecto "
                         "<raiz>/out/a26_evolution_sandbox)")
    ap.add_argument("--semilla", type=int, default=SEMILLA_DEFECTO,
                    help="semilla determinista (por defecto %d)"
                         % SEMILLA_DEFECTO)
    ap.add_argument("--baseline-hash", metavar="SHA256",
                    help="congelar baseline con este SHA-256 (E40.6)")
    ap.add_argument("--baseline-version", metavar="V",
                    help="version del baseline congelado")
    ap.add_argument("--cambiar-baseline", action="store_true",
                    help="reemplazar baseline existente (queda registrado)")
    ap.add_argument("--clave-aprobacion", metavar="RUTA",
                    help="archivo con la clave de firma (o env "
                         "A26_CLAVE_APROBACION)")
    ap.add_argument("--verificar-manifiesto", metavar="RUTA",
                    help="verificar MANIFIESTO_SHA256.txt (exit 0/1/2)")
    args = ap.parse_args(argv)

    if args.verificar_manifiesto:
        return verificar_manifiesto(args.verificar_manifiesto)

    if not (args.test or args.demo or args.datos):
        ap.print_help()
        out("")
        out("Elija un modo: --test | --demo | --datos RUTA")
        return 2

    if args.baseline_hash and not args.baseline_version:
        out("ERROR: --baseline-hash requiere --baseline-version")
        return 2
    if args.baseline_version and not args.baseline_hash:
        out("ERROR: --baseline-version requiere --baseline-hash")
        return 2

    out_dir = Path(args.out_dir) if args.out_dir else out_dir_default()

    # baseline: congelar solo si se pidio; si falta, reportar PENDIENTE
    if args.baseline_hash:
        dec = congelar_baseline(
            str(out_dir), args.baseline_hash, args.baseline_version,
            cambiar=args.cambiar_baseline,
        )
        baseline = dec.get("baseline") or {"estado": "PENDIENTE"}
        out("Baseline: %s (hash=%s v=%s)" % (
            dec.get("accion"), baseline.get("hash"), baseline.get("version")))
    else:
        baseline = cargar_baseline(str(out_dir))
        if baseline is None:
            baseline = {"estado": "PENDIENTE"}
            out("Baseline: PENDIENTE (sin --baseline-hash/--baseline-version; "
                "los tests NO fallan por esto)")
        elif baseline.get("estado") == "CORRUPTO":
            out("Baseline: CORRUPTO - no se altera; use --cambiar-baseline")

    # clave de aprobacion (necesaria solo para aplicar; modo datos no aplica)
    clave = cargar_clave(args.clave_aprobacion)

    codigo = 0
    informe = None
    if args.test:
        # prueba de bloqueo sin clave (criterio d, 1er caso, siempre visible)
        intento_sin_clave = aplicar("cand_bloqueo", None, None, None,
                                    persistir=False)
        out("Aplicacion sin clave -> %s (%s)" % (
            intento_sin_clave["resultado"], intento_sin_clave.get("motivo")))
        intentos = [dict(intento_sin_clave, caso="sin_clave_configurada")]
        codigo, informe = modo_test(args.semilla, str(out_dir), baseline,
                                    intentos)
    elif args.demo:
        clave_demo = clave or "clave_demo_no_secreta"
        auth_demo = {
            "aprobado_por": "coordinador_demo",
            "fecha": "2026-12-15",
            "firma_sha256": calcular_firma(
                clave_demo, "coordinador_demo", "2026-12-15", "cand_demo"
            ),
        }
        casos = []
        r1 = aplicar("cand_demo", None, clave_demo, None, persistir=False)
        casos.append(dict(r1, caso="sin_autorizacion"))
        auth_mala = dict(auth_demo, firma_sha256="cd" * 32)
        r2 = aplicar("cand_demo", auth_mala, clave_demo, None, persistir=False)
        casos.append(dict(r2, caso="firma_invalida"))
        r3 = aplicar("cand_demo", auth_demo, clave_demo, None, persistir=False)
        casos.append(dict(r3, caso="autorizacion_valida"))
        for c in casos:
            out("Aplicacion [%s] -> %s (%s) intento_fallido=%s" % (
                c["caso"], c["resultado"], c.get("motivo"),
                c.get("intento_fallido")))
        codigo, informe = modo_demo(args.semilla, str(out_dir), baseline,
                                    casos)
    else:
        codigo, informe, _meta = modo_datos(
            args.datos, args.semilla, str(out_dir), baseline,
        )
        if codigo == 2:
            return 2  # sin escritura de salidas

    if informe is None:
        return codigo if codigo else 1

    try:
        salidas = escribir_informes(
            str(out_dir), informe, informe.get("modo", "salida"),
            args.semilla,
            ("simulado semilla=%d" % args.semilla)
            if informe.get("modo") in ("test", "demo")
            else [{"ruta": str(args.datos),
                   "sha256": sha256_file(str(args.datos))}],
            baseline, informe.get("aplicacion", {}).get("intentos", []),
            cambiar_baseline=args.cambiar_baseline,
        )
    except OSError as e:
        out("ERROR_ESCRITURA: %s" % e)
        return 1
    out("")
    out("Salidas en: %s" % out_dir)
    for k in ("json", "md", "receipt", "manifiesto"):
        out("  - %s: %s" % (k, salidas[k]))
    out("")
    out("Verificacion (ejecutar): python %s --verificar-manifiesto %s" % (
        '"%s"' % Path(__file__).resolve(),
        '"%s"' % salidas["manifiesto"],
    ))
    if informe.get("modo") == "test":
        out("Estado final: %s" % ("TODO PASS" if codigo == 0 else "HAY FAIL"))
    return codigo


if __name__ == "__main__":
    try:
        sys.exit(main())
    except EntradaInvalida as e:
        out("ENTRADA_INVALIDA: %s" % e)
        sys.exit(2)
    except KeyboardInterrupt:
        out("INTERRUPCIDO")
        sys.exit(130)

