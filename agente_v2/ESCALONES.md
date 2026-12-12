# Agente Superior v2 — Registro de escalones atómicos

Cada escalón se verifica antes de pasar al siguiente (metodología Enjambre M-02 → M-19).
Costo total: **USD 0**. Sin push sin aprobación; sin publicación en redes.

## E0 — Inventario y herramientas reutilizables ✅
- Auditoría del repo `LeoJulieta/agente-runner`: 35 workflows, `labs/` con
  `lab_engine.py` (baseline INVIOLABLE, gates constitucionales), 90 hipótesis YAML.
- Herramientas del Enjambre localizadas en `scripts/atomic/` (A06/A07/A08).

## E1 — Copia de tools con baseline congelado ✅
- `a06_analizador_n8n.py` SHA-256 `019e467e…` (idéntico al baseline)
- `a07_analizador_expresiones_code.py` SHA-256 `834fc522…` (idéntico)
- `a08_benchmark_adversarial_a07.py` SHA-256 `906c55f1…` (idéntico)
- Verificación: `Get-FileHash` en las copias = baselines congelados.

## E2 — `llm_router.py` (failover solo-gratis) ✅
- Cadena: Groq → OpenRouter → Cohere → Gemini → Ollama local.
- Errores reintentables (429/TPM/cuota/5xx) saltan al siguiente backend.
- Test e2e local: Cohere `command-a` → `ROUTER_V2_OK` (clave real de `.keys/`).
- `py_compile` OK en los 3 módulos nuevos.

## E3 — `labs_bridge.py` (puente al motor de hipótesis) ✅
- Modo catálogo: lee `labs/hypotheses/*.yaml` sin ejecutar nada.
- Conteo real contra el repo: **90 hipótesis (88 clase A + 2 TEST_ONLY)**, engine presente.
- `validar_hipotesis H001` → PASS.
- Nunca toca el baseline: la ejecución se delega 100% a `labs/lab_engine.py`.

## E4 — `orquestador.py` + workflow con fixes ✅
- Tick: salud LLM → auditoría n8n (inbox) → catálogo lab → resumen LLM → receipt JSON hasheado.
- Workflow `agente_v2.yml` con 3 fixes verificados sobre `ejecutar_agente.yml`:
  1. `continue-on-error: true` en `deploy-edge-function` (un deploy caído ya no tumba el ciclo)
  2. Supabase CLI `v2.107.0` → `v3.5.0` (asset `supabase_3.5.0_linux_amd64.tar.gz` verificado en la release)
  3. Preflight: valida prefijo `sbp_` del token y avisa en el log si falta

## E5 — Despliegue en `LeoJulieta/agente-runner` ✅
- Commit `39ae6c2`: `agente_v2/` (8 archivos, 2295 inserciones).
- Commit `6fd9ee6`: activación en `.github/workflows/agente_v2.yml`.
- Verificado por navegador con sesión del usuario: carpeta, README y workflow visibles.

## E6a — Primera corrida en GitHub Actions ✅
- Run #1 (`48984911208`, 43s): `run-agent-v2` **OK** (39s) + artifact
  `agente-v2-receipts-1` (728 bytes).
- `deploy-edge-function` falló con exit 127 por bug propio: `supabase --version`
  en el mismo step donde se agrega `$GITHUB_PATH` (aplica al step siguiente).
- El preflight funcionó: anotación "Token sin prefijo sbp_ - probablemente invalido"
  = la causa raíz de los 617 runs en rojo de `ejecutar_agente.yml`.

## E6a-fix — Corrección del exit 127 ✅
- Commit `2c480fa`: verificación con ruta completa
  `$HOME/.local/share/supabase/supabase --version`.
- Run #2 (`48986599512`): instalación del CLI **OK**; deploy exit 1 solo por
  token inválido (esperado). `run-agent-v2` OK + artifact `agente-v2-receipts-2`.

## E7 — Token Supabase nuevo (acción del usuario) ⏳
- Existe token LEGACY `github-actions-agente-autonomo` (`sbp_498a…2d66`), pero su
  valor completo está enmascarado y el secret de GitHub tiene otro formato (sin `sbp_`).
- Acción: generar token `sbp_` nuevo en Supabase Dashboard → Account → Access Tokens
  y actualizar el secret `SUPABASE_ACCESS_TOKEN` en GitHub Settings → Secrets.
- Con el token válido: re-disparar `agente_v2.yml` → deploy verde → E8.

## E8 — n8n gratis, costo cero ✅ (decisión documentada)
Investigación 2026-12-12 (fuentes oficiales n8n):
- **El producto de auditoría (A06/A07) NO requiere n8n instalado**: analiza el
  JSON exportado del workflow de forma estática.
- Para ejecutar/probar workflows (piloto M-20) sin costo:
  - Local: `npx n8n` (Node 20.19–24.x) → editor en `localhost:5678`. Gratuito, sin cuenta.
  - CLI headless: `n8n execute --id <ID>` — corre un workflow una vez desde terminal,
    ideal para GitHub Actions (sin servidor permanente).
- Descartado: tiers gratuitos en la nube (Railway/Render ya no ofrecen free permanente);
  self-host en VPS implicaría costo mensual (viola la regla de costo cero).

## E9 — Tick real de hipótesis contra Supabase ⏳
- Requiere E7 completo. Se dispara con `hip_id` en `workflow_dispatch`
  (vacío = solo catálogo/salud, sin tocar `lab_results`).

## E10 — Auditoría n8n real (M-20) ⏳
- Requiere un workflow n8n real anonimizado entregado por el usuario.
- Sin ese insumo, el piloto queda preparado (procedimientos y formatos ya definidos en M-20).
