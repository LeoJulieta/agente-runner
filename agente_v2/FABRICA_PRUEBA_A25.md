# Fabrica A25 - a25_minero_fiverr (ciclo autonomo completo)

- Fecha de investigacion: 2026-12-14 (web fresca, fuentes 2026)
- Costo: USD 0. Sin push, sin secretos, sin cuentas, sin red en la herramienta (solo stdlib).
- Herramienta: `agente_v2/tools/a25_minero_fiverr.py`
- Salidas de la herramienta: `out/oportunidades_fiverr.json` + `out/oportunidades_fiverr.md`

## 1. Necesidad detectada (sin duplicar)

No existia herramienta que convierta investigacion de dolores/oportunidades Fiverr
en un ranking reutilizable, puntuado y con fuentes verificables:

- `agente_v2/tools/a13_nicho_scout.py` puntua nichos de **YouTube** (vistas/subs/outliers),
  no nichos ni precios de Fiverr.
- `agente_v2/tools/a09_validador_gig.py` valida limites/copia de **nuestro** gig ya escrito,
  no descubre oportunidades nuevas.
- `agente_v2/tools/a19_dashboard.py` solo muestra estado; no mina ni rankea.
- Verificado con grep en `agente_v2/tools/`: ningun modulo previo combina
  demanda Fiverr + competencia + encaje con capacidades propias + precio con fuente.

Por eso A25: `--demo` rankea 7 nichos embebidos verificados; `--data` rankea un dataset
propio con la misma validacion estricta (fuente http + fecha obligatorias); `--test`
prueba ranking determinista con valores conocidos.

## 2. Fuentes consultadas (minimo 3, con URL y fecha)

1. **Fiverr (oficial) - 2026 Business Trends Index**, GlobeNewswire, 2026-06-09
   - https://investors.fiverr.com/node/10161/pdf
   - Espejo oficial: https://www.fiverr.com/resources/guides/reports/business-trends-index-june-2026
   - Periodo: busquedas nov-2025..abr-2026 vs may-oct-2025 (millones de busquedas).
   - Datos: Claude Code +938%; n8n AI automation +125%; vibe coding +61%; AI voice agents +49%;
     Video & Animation IA +278% (vs Programming & Tech +94%, Digital Marketing +62%, Data +3%);
     AI UGC video ads +265%; YouTube automation faceless +230% (Video & Animation) / +239% (Digital Marketing);
     YouTube thumbnails +52%; edicion de video humano +36%, short-form +27%.
   - Advertencia de la fuente: son **busquedas**, no ventas ni contrataciones.
2. **Elysian TechBridge - What Zapier, Make and n8n Automation Setup Costs (muestreo Fiverr)**
   - https://elysiantechbridge.com/guides/automation-setup-cost
   - Muestreo: primera pagina de busqueda (~50 gigs por termino) el **2026-11-11**; pagina actualizada 2026-11-30.
   - Precios de inicio (starting price): n8n mediana USD 200 (min 35, cuartil inf. 120, cuartil sup. 315, max 2500);
     Make mediana USD 75 (min 30, max 600); Zapier mediana USD 150 (min 15, max 800).
   - Lectura: nuestro gig activo USD 10/35/75 esta **por debajo** de la mediana de inicio de n8n (200).
3. **Indie Hackers - AI Side Hustles 2026: What Upwork and Fiverr's Own Data Says About AI Freelancing**
   - https://www.indiehackers.com/post/ai-side-hustles-2026-what-upwork-and-fiverrs-own-data-says-about-ai-freelancing-4Je4b0lytdmiuB1BOAZB
   - Fecha: **2026-11-21**. Contrasta Fiverr (busquedas) con Upwork (contratos/ingresos):
     el trabajo generico resoluble con un prompt pierde valor (-13% por contrato en gen-AI creativo Upwork);
     el trabajo complejo con juicio/orquestacion gana (+45% ingresos en trabajo IA complejo Upwork).
   - Conclusion util para A25: vender confiabilidad/auditoria (juicio), no "se usar IA".

### Semillas NO verificadas fresh (descartadas, no usadas en el ranking)

Las semillas del encargo mencionaban Make.com +1083% y n8n +207% en busquedas.
En la busqueda fresca 2026-12-14 esas cifras **no aparecieron** en fuentes oficiales:
la cifra oficial verificada es n8n AI automation **+125%**. Para Make no hay crecimiento
verificado en las fuentes consultadas, por lo que A25 lo registra como
`demand_growth_pct: null` (desconocido, rotulado) y solo puntua su precio mediano (USD 75).
Nunca se inventa un dato faltante.

## 3. Dolores / nichos rankeados (salida --demo)

Formula fija 0..100: demanda 0..40 + competencia invertida 0..20 + encaje 0..30 + precio 0..10.
Competencia y encaje (1..5) son juicio del analista con justificacion escrita por nicho;
demanda y precio solo con fuente o null. Veredicto: priorizar >=65, monitor 45..64, descartar <45.

| # | Nicho | Score | Veredicto | Demanda (busquedas) | Precio mediano |
| - | ----- | ----- | --------- | ------------------- | -------------- |
| 1 | claude_code_agentes_confiables | 75 | priorizar | +938% | desconocido (null) |
| 2 | n8n_automation_auditoria | 67 | priorizar | +125% | USD 200 |
| 3 | ai_ugc_video_ads | 55 | monitor_diferenciar | +265% | desconocido (null) |
| 4 | youtube_automation_faceless | 52 | monitor_diferenciar | +230% | desconocido (null) |
| 5 | vibe_coding | 43 | descartar_diferir | +61% | desconocido (null) |
| 6 | make_automation | 34 | descartar_diferir | desconocido (null) | USD 75 |
| 7 | ai_voice_agents | 30 | descartar_diferir | +49% | desconocido (null) |

Lectura honesta: los dos "priorizar" son exactamente donde ya tenemos capacidad demostrable
(auditoria A06/A07 + gig n8n activo; agentes Claude probados M-02/M-03). Video/faceless tienen
demanda enorme pero tambien saturacion y, en video IA premium, limitacion real (A11 OOM en Colab T4).

## 4. Creacion con la fabrica (paso 3 del ciclo)

```powershell
python agente_v2\tools\a15_fabrica_herramientas.py --crear a25_minero_fiverr --proposito "Mineria de dolores/oportunidades Fiverr: puntua nichos por demanda/competencia/encaje con nuestras capacidades y exporta ranking con fuentes"
# Salida: CREADA ...a25_minero_fiverr.py smoke_ok=True
```

Luego se completo la plantilla con logica real siguiendo el patron a16/a17
(stdlib, `safe()` cp1252, `--demo`/`--test`, receipt SHA-256, sin red).

## 5. Pruebas ejecutadas (comandos y resultados)

```powershell
python agente_v2\tools\a25_minero_fiverr.py --test
# TEST OK a25_minero_fiverr: scores 100/56/14 ordenados, determinista, negativos rechazados sin escribir  -> exit 0

python agente_v2\tools\a25_minero_fiverr.py --demo
# RANKING OK n=7 top=claude_code_agentes_confiables score=75 veredicto=priorizar  -> exit 0
# json: ...\fractal-film\out\oportunidades_fiverr.json
# md:   ...\fractal-film\out\oportunidades_fiverr.md
# receipt_sha256=415fa0e03964a709...

# Casos negativos (input vacio / corrupto / sin fuente): NO generan ranking falso ni tocan la salida
python agente_v2\tools\a25_minero_fiverr.py --data C:\Users\Usuario\AppData\Local\Temp\opencode\a25test_vacio.json
# ERROR DATOS_INVALIDOS: dataset vacio o no es una lista de nichos - sin ranking, sin archivos  -> exit 2

python agente_v2\tools\a25_minero_fiverr.py --data C:\Users\Usuario\AppData\Local\Temp\opencode\a25test_corrupto.json
# ERROR DATOS_INVALIDOS: no se pudo leer JSON (...) - sin ranking, sin archivos  -> exit 2

python agente_v2\tools\a25_minero_fiverr.py --data C:\Users\Usuario\AppData\Local\Temp\opencode\a25test_sinfuente.json
# ERROR DATOS_INVALIDOS: sin_fuente: sin fuentes no hay ranking (fuentes vacias) - sin ranking, sin archivos  -> exit 2
# Verificacion adicional: SHA-256 de out\oportunidades_fiverr.json identico antes/despues (SALIDA_NO_TOCADA_OK)

# Regresion
python agente_v2\tools\a15_fabrica_herramientas.py --listar
# total: 20 herramientas (incluye a25_minero_fiverr smoke=True)  -> exit 0

python agente_v2\tools\a17_verificador_catalogo.py --demo
# DEMO catalogo=CATALOGO_HERRAMIENTAS.json total=20 ok=20 drift=0 missing=0 veredicto=OK  -> exit 0
```

Resumen: `--test` PASS, `--demo` PASS, negativos 3/3 PASS (exit 2 sin escribir),
regresion a15/a17 PASS. Sin FAIL pendientes.

## 6. Registro en catalogo (paso 6)

Entrada `a25_minero_fiverr` en `agente_v2/CATALOGO_HERRAMIENTAS.json` actualizada tras las pruebas:
purpose real (el del `--crear`), sha256 final del archivo, `smoke_ok=true` (solo porque paso).
Verificado por A17: `a25_minero_fiverr | OK | 52e3733b38c1`, total 20/20 sin drift.

## 7. Hashes SHA-256 finales

| Archivo | SHA-256 |
| ------- | ------- |
| `agente_v2/tools/a25_minero_fiverr.py` | `52e3733b38c150e30bcb33c2ca51a6ed5191af9cb3c200a892f23247640c44bc` |
| `agente_v2/CATALOGO_HERRAMIENTAS.json` | `14fe8280f36219e9f946c3caa1f99fd3fa7906f4765ace2653232ca520dfc110` |
| `out/oportunidades_fiverr.json` (archivo) | `27BB7493877BCAAE24866C21791776BF055B84F38F558400F1340BCBDA80BFF0` |
| `out/oportunidades_fiverr.md` | `19b626220e22671cdeeffd6fc8918c2d811c661eb2153ba901da4e712f5b2531` |
| Receipt interno del payload (en json/md) | `415fa0e03964a709854edaae5ed3d9e2506aab42eace2198a41eb64a7c112048` |

## 8. Archivos creados/modificados

- Creado: `agente_v2/tools/a25_minero_fiverr.py` (por A15 + logica real completada en este ciclo)
- Modificado: `agente_v2/CATALOGO_HERRAMIENTAS.json` (entrada a25: purpose, sha final, smoke_ok)
- Creado: `out/oportunidades_fiverr.json`, `out/oportunidades_fiverr.md` (salida --demo)
- Creado: `out/fabrica_prueba_a25.md` (este reporte)
- Temporales de prueba negativa en `%TEMP%\opencode\a25test_*.json` (fuera del repo)

## 9. Limitaciones y detenciones

- Costo USD 0, sin push (el coordinador verifica y pushea), sin cuentas, sin secretos, sin red en la herramienta.
- El crecimiento Fiverr es de busquedas, no garantia de ventas; los precios son starting price medianos de una muestra.
- Datos desconocidos quedan en null (precio de varios nichos; crecimiento de Make): no se inventan.
- Nada requirio permiso/dinero/secreto en este ciclo: **no hubo detenciones**.
