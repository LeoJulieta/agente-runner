# E9 Preflight — Primer tick controlado de hipótesis (SIN EJECUTAR)

Directiva ChatGPT (2026-12-12): *autorizado preparar E9; prohibido ejecutar
escrituras reales sobre Supabase hasta autorización separada*.
Estado: **preflight documental completo. Ejecución DETENIDA.**
Costo USD 0. Sin tocar baselines. Sin exponer secretos.

## 1. Mecanismo de selección de hipótesis
- Vía agente: `labs_bridge.LabBridge.tick_hipotesis(hid)` →
  `subprocess [python, labs/lab_engine.py, --hypothesis <id>]` (cwd = raíz del repo).
- Vía GitHub Actions: `agente_v2.yml` `workflow_dispatch` con input `hip_id`;
  si no vacío → `orquestador.py --labs <hip_id>`.
- Selección **explícita por ID**: no hay barrido automático. Sin `hip_id`, el tick
  solo sugiere la primera hipótesis del catálogo, no ejecuta ninguna.

## 2. Hipótesis de prueba propuesta (requiere autorización explícita)
- **Candidata: `H990_PRD_TEST_INIT`** — `class: TEST_ONLY`, `test_only: true`,
  métrica `TEST_ONLY_logistic_initiation`, fixtures `TEST_ONLY_*`.
- Alternativa: `H991_PRD_TEST_MAG` (`TEST_ONLY_ols_ln_positive_outcome`).
- Ambas son fixtures de prueba del propio sistema PR-D: existen para ejercitar el
  motor sin tocar hipótesis reales. Las 88 clase A (H001–H080…) quedan **excluidas**
  de E9 por diseño de esta propuesta.

## 3. Tablas y registros que pueden modificarse
Verificado en `labs/lab_engine.py` (clon 2026-12-12):
- Único destino de escritura: **`lab_results`** —
  `supabase.table("lab_results").insert({...})` (L348) y RPC
  `rpc_insert_baseline_and_evidence` (L636), esta última solo para (hipótesis, gen) en curso.
- Lectura: dataset de la hipótesis (`youtube_shorts_log` en H990 vía fixtures TEST_ONLY).
- Ningún otro `insert/update/delete` en el motor.

## 4. Aislamiento respecto del baseline (regla INVIOLABLE 5)
- El baseline se congela en la **primera corrida válida** por (hipótesis, gen) y nunca
  se recalcula; dataset nuevo ⇒ `gen+1` con baseline propio.
- H990 tiene namespace propio de hipótesis/gen ⇒ su baseline **no puede** afectar a
  ninguna clase A. Las corridas con ventana nunca crean ni modifican baselines.
- Test constitucional del motor: ejecución inválida ⇒ `INVALID`, **cero inserts**.

## 5. Idempotencia y reintentos
- Gate `pr_d_single_run_gate.validate_single_run` (corrida única por diseño del contrato PR-D).
- Con ventana y sin baseline ⇒ `INVALID` (cero inserts). Sin ventana: 1ª válida crea
  baseline; posteriores agregan filas de evidencia identificables por `run_id`.
- Reintentar un tick fallido es seguro: lo inválido nunca escribió nada.

## 6. Rollback / recuperación
- Filas de H990/H991 son identificables por `hypothesis_id` ⇒ rollback quirúrgico:
  `DELETE FROM lab_results WHERE hypothesis_id = 'H990_PRD_TEST_INIT'`
  (manual, solo con autorización; no automatizado en v2).
- Alternativa sin borrado: `gen+1` abandona el baseline de prueba anterior.

## 7. Receipt verificable
- Receipt JSON del tick de agente_v2 (nombre con hash SHA-256, en artifact GHA).
- Evidencia del motor: `run_id`, `insert_ok`, `persistence` (respuesta RPC).
- Verificación: SHA-256 de artefactos contra manifiesto (patrón M-02…M-19).

## Riesgos residuales (declarados)
- Si `youtube_shorts_log` carece de columnas `TEST_ONLY_*`, el Derive Gate devuelve
  `INVALID` con **cero inserts** (falla cerrada: tick vacío pero seguro).
- La ejecución real requiere `SUPABASE_URL`/`SUPABASE_KEY` (secrets GHA ya presentes).
- Token `sbp_` legacy creado en E7 = acceso amplio de cuenta; endurecer a token
  acotado por proyecto queda como mejora futura (no bloquea E9).

## Veredicto del preflight
**APTO PARA PREPARAR. Ejecución detenida** hasta autorización explícita y separada
de ChatGPT/usuario, con la hipótesis concreta nombrada (propuesta: H990).

---

# Verificación E7 (cierre según directiva ChatGPT)

- [x] Commits verificados en el clon: `39ae6c2 → 6fd9ee6 → 2c480fa → 10ac8ca →
  bb6828c → 3cf92ba → b8eb42f → e34bb75`.
- [x] `agente_v2/ESCALONES.md` releído tras actualizar (esta verificación incluida).
- [x] Run #6 (`49005585915`): ambos jobs verdes por UI — `deploy-edge-function` ✅ 24s,
  `run-agent-v2` ✅ 30s, cero errores (solo warnings Node 20).
- [x] Receipt recuperable: artifact `agente-v2-receipts-6` (id 16629813817) presente
  en la corrida. Limitación declarada: la descarga directa desde el navegador
  integrado no entregó el zip a disco en esta sesión; el esquema del receipt está
  probado localmente (mismo código, receipts locales en `agente_v2/out/receipts/`).
- [x] Hashes A06/A07/A08 = baselines congelados (`019e467e` / `834fc522` / `906c55f1`).
- [x] Integridad del catálogo: 90 YAML; 88 clase A + 2 TEST_ONLY (H990/H991).
- [x] Estado de secretos sin revelar valores: `SUPABASE_ACCESS_TOKEN` actualizado en
  GitHub (formato `sbp_`, 44 chars, creado 2026-12-12, sin expiración);
  `GMAIL_APP_PASS` consumido por el step de secrets (verde en run #6).

**E7 queda cerrado con evidencia recuperable.**
