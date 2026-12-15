# E42 — Dry-run REAL de A26 sobre datos Supabase (protocolo ChatGPT 9 pasos)

Fecha: 2026-12-15 · Costo USD 0 · Solo lectura (GET) · Motor productivo intacto

## Protocolo de ChatGPT (aprobado para E41) y cumplimiento

| # | Paso | Estado |
|---|------|--------|
| 1 | Exportar únicamente por lectura | OK — solo `GET /rest/v1/evolution_param_observations` con anon key pública (rol `anon`), cero escrituras |
| 2 | Copia local con hash + recuento | OK — 3224 filas, SHA-256 `fdc65aa9cc6d94dccdc6dbf028a946c0525a347f667c85563a6530a484da2c34` |
| 3 | Snapshot congelado antes del análisis | OK — `datos_supabase/evolution_param_observations_snapshot.json` (no se modifica tras el hash) |
| 4 | A26 con `--datos`, sin escribir en Supabase ni aplicar al motor | OK — `a26_exit=0`, salidas solo en `salida_a26/`, notas del informe: "los estados se calculan pero NO se aplica nada" |
| 5 | Reportar filas, duplicados, faltantes, % ceros, cobertura temporal, estados, alertas | OK — sección abajo |
| 6 | Comparar exploratorias / evaluables / reproducidas / insuficientes | OK — sección abajo |
| 7 | Ningún cambio de parámetro basado solo en esta corrida | OK — 0 cambios, 0 aplicaciones (A26 no tiene capacidad de aplicación) |
| 8 | Registrar discrepancias | OK — sección Discrepancias |
| 9 | Evidencia en ESCALONES antes de continuar | OK — entrada E42 en `agente_v2/ESCALONES.md`, pusheada GitHub primero |

## 1. Datos reales (paso 5)

- **Filas**: 3224 (ids únicos 3224, **0 ids duplicados**)
- **Parámetros únicos**: 5 — `CACHE_EVERGREEN_COMPETITIVO_DIAS`, `DECADENCIA_TRENDS_MANUAL_DIAS`, `MIN_VIEWS_CONFIABLE`, `PROB_VARIANTE_CORTA`, `UMBRAL_EVERGREEN`
- **Cobertura temporal**: 2026-08-05 → 2026-12-14 (132 días)
- **Valores faltantes (`valor_en_observacion` null)**: 402 (12.5%); en la ventana analizada: 8 por candidato
- **Veredictos del motor**: `solo_registro`=2095, `muestra_insuficiente`=1129, `con_propuesta`=0
- **% ceros**: 0.0 en todos los grupos → sin ALERTA de ceros
- **Duplicados (fila exacta fecha+valor) eliminados por A26**: 437–564 por candidato (el motor registra varias observaciones idénticas por día)
- **Hash transformación**: entrada A26 `78fb9296b7446b2ccbf2c8ea071500f8d5f13f986accb392e059ce2c56bc7804`

## 2. Estados resultantes (paso 6)

| Candidato / Grupo | n (ventana) | Estado | Detalle |
|---|---|---|---|
| UMBRAL_EVERGREEN / muestra_insuficiente | 127 | **EVALUABLE** | r=-0.4445, efecto=-0.8452, IC95=[-0.0323,-0.0106], p_perm=0.001, ciclo 1 PASÓ en validación congelada; **ciclo 2 no confirmó → NO REPRODUCIDA** (motivo `ciclo_2_no_confirmo_no_reproducida`) |
| PROB_VARIANTE_CORTA / muestra_insuficiente | 127 | INVALID | `sin_varianza_en_grupo` |
| MIN_VIEWS_CONFIABLE / solo_registro | 127 | INVALID | `sin_varianza_en_grupo` |
| DECADENCIA_TRENDS_MANUAL_DIAS / solo_registro | 127 | INVALID | `sin_varianza_en_grupo` |
| CACHE_EVERGREEN_COMPETITIVO_DIAS / solo_registro | 126 | INVALID | `sin_varianza_en_grupo` |

- **REPRODUCIDA**: 0 · **RECHAZADA**: 0 · **EXPLORATORIA**: 0 · **INSUFICIENTE**: 0 · **EVALUABLE**: 1 · **INVALID**: 4
- **Propuestas**: 1 (candidata, NO aplicada; baseline PENDIENTE declarado)
- **Tendencia 7d** informada aparte (2026-12-08→14, n=7 por candidato) — nunca como segunda validación
- **Cortes 70/30** verificados en los 5 grupos: descubrimiento 21 / validación 9
- **Por qué 4 candidatos sin ciclo 2** (verificado en código, no es bug): el ciclo 2 solo se evalúa si el ciclo 1 PASÓ; los 4 INVALID ni llegan a esa rama. Diseño E40 correcto.

## 3. Discrepancias registradas (paso 8)

1. **Supabase no tiene columnas `candidato` ni `grupo`** (esquema real: `id, parametro, valor_en_observacion, evidencia, veredicto, propuesta, creado_en`). Mapeo documentado en `transformar_snapshot.py`: `candidato<=parametro`, `grupo<=veredicto`, `fecha<=creado_en`, `valor<=valor_en_observacion`. El "grupo" resultante es el veredicto del motor, no un segmento experimental propio.
2. **La tabla no tiene métrica de resultado** (la propia `evidencia` lo dice: "sin metrica de resultado automatica todavia") → por eso 4 de 5 candidatos son `sin_varianza`: los valores de parámetro son constantes, no hay correlación posible. Consistente con el hallazgo previo: `con_propuesta=0` en toda la historia (el motor observa, nunca propone).
3. **Ancla temporal al inicio de los datos** (2026-08-10/11): los ciclos 1+2 cubren ~60 días de los 132 disponibles; Oct–Dic no entra en ciclos. El contrato E40 no fija el ancla; anclar al inicio es lo que permite exigir 2 ciclos no solapados. Mejora futura posible: ventanas deslizantes sobre todo el rango (no implementada, sin cambios de motor).
4. **Baseline PENDIENTE** (no congelado): declarado en todos los estados, como exige el contrato. La propuesta de UMBRAL_EVERGREEN queda como candidata no reproducida y sin baseline → **ninguna acción posible**.
5. **12.5% de valores null** excluidos del cálculo y reportados como `valores_faltantes` (8 en ventana).

## 3b. Aclaración de escalas (pedido de ChatGPT al cierre E42 — verificado en código)

Los tres números de UMBRAL_EVERGREEN usan **escalas distintas** y no son comparables entre sí:

| Métrica | Escala | Cálculo (a26 líneas 393-415) | Valor |
|---|---|---|---|
| `ic95_validacion_vs_referencia` | **Unidades originales del parámetro** | IC de la diferencia de medias (validación − referencia congelada): `dif = media_v − media_d` con su error estándar | [-0.0323, -0.0106] |
| `tamano_efecto` | **Adimensional, estandarizada** (tipo Cohen's d) | `efecto = dif / sd` (desv. estándar del descubrimiento) | -0.8452 |
| `correlacion` | **[-1, 1]** | r de Pearson (día vs valor) en el ciclo completo | -0.4445 |

Implicación: el IC95 estrecho y el efecto grande se refieren a la misma diferencia pero en unidades diferentes; ninguno demuestra utilidad ni causalidad (nota de ChatGPT: no interpretar p=0.001 como demostración de utilidad comercial o causalidad).

## 4. Conclusión honesta

Con los datos reales de hoy, **A26 no valida ningún cambio de parámetro**: 4 candidatos INVALID (sin varianza) y 1 EVALUABLE pero no reproducida. Esto es el contrato E40 funcionando: sin varianza no hay señal; con señal en 1 ciclo pero no en 2, no se declara reproducido. **Cero cambios aplicados, cero escrituras en Supabase, motor productivo intacto.**

## 5. Comandos reproducibles

```powershell
# 1) transformar (ya hecho, snapshot congelado)
python out/a26_evolution_sandbox/datos_supabase/transformar_snapshot.py
# 2) dry-run
python agente_v2/tools/a26_evolution_sandbox.py --datos out/a26_evolution_sandbox/datos_supabase/a26_entrada.json --out-dir out/a26_evolution_sandbox/datos_supabase/salida_a26
# 3) verificar integridad
python agente_v2/tools/a26_evolution_sandbox.py --verificar-manifiesto out/a26_evolution_sandbox/datos_supabase/salida_a26/MANIFIESTO_SHA256.txt  # -> MANIFIESTO_OK 3/3
```

## 6. Artefactos (rutas)

- Snapshot: `out/a26_evolution_sandbox/datos_supabase/evolution_param_observations_snapshot.json` (sha `fdc65aa9…`)
- Transformación: `out/a26_evolution_sandbox/datos_supabase/transformar_snapshot.py` (sha del origen y destino impresos en la corrida)
- Salidas A26: `out/a26_evolution_sandbox/datos_supabase/salida_a26/` (informe_datos.json/md, receipt_a26.json, MANIFIESTO_SHA256.txt = 3/3 OK)

Nota: el snapshot crudo NO se sube al repo (datos); sí este informe con sus hashes.
