# Agente Superior v2

Orquestador que une las tres capacidades que ya existian en `agente-runner`
pero **nunca estuvieron conectadas** (auditoria P-00, 2026-12-09):
orquestador multi-labs, scheduler de hipotesis y evolution engine figuraban
como "NO construido". Este modulo es ese puente, construido incrementalmente
con la metodologia de escalones del Enjambre (M-02 -> M-19): cada pieza se
verifica antes de pasar a la siguiente.

## Arquitectura

```
agente_v2/
  orquestador.py      Entry point unico. Ciclo: salud LLM -> auditoria n8n
                      (inbox/) -> tick lab -> resumen LLM -> receipt JSON.
  llm_router.py       Failover multi-proveedor SOLO GRATIS:
                      Groq -> OpenRouter -> Cohere -> Gemini -> Ollama.
                      Un 429/TPM/cuota en un backend sigue al siguiente
                      (mismo patron verificado en el llm-router :1100).
  labs_bridge.py      Puente al motor de hipotesis existente:
                      - lee labs/hypotheses/*.yaml (H001-H080 + H990/H991)
                      - valida gates livianos sin ejecutar
                      - delega la ejecucion 100% a labs/lab_engine.py
                      - JAMAS toca el baseline (regla INVIOLABLE 5)
  tools/              Herramientas del Enjambre, baselines congelados:
                      - a06_analizador_n8n.py        (SHA 019e467e...)
                      - a07_analizador_expresiones_code.py (SHA 834fc522...)
                      - a08_benchmark_adversarial_a07.py   (SHA 906c55f1...)
  workflows/
    agente_v2.yml     Workflow GitHub Actions con los 3 fixes del deploy
                      (continue-on-error + CLI v3.5.0 + preflight sbp_).
  inbox_workflows/    Exports n8n anonimizados pendientes de auditar (A06).
  out/receipts/       Receipts JSON por tick (hash en el nombre, patron M-xx).
```

## Que resuelve respecto del agente actual

| Problema actual | Estado v1 (agente-runner) | Estado v2 (este modulo) |
|---|---|---|
| `ejecutar_agente.yml` 617 runs en rojo | Deploy caido tumba todo | `continue-on-error` + preflight + CLI v3.5.0 |
| Orquestador multi-labs | No construido (P-00) | `orquestador.py` + `labs_bridge.py` |
| Herramientas n8n (oportunidad Upwork Scout) | Inexistentes en el repo | A06/A07 integrados como tools/ |
| LLM unico proveedor | Groq/OpenRouter sueltos por script | Router con failover entre 5 backends gratis |
| Evidencia de cada ciclo | Logs sueltos | Receipt JSON hasheado por tick |

## Uso local

```powershell
# Salud de backends + catalogo de hipotesis
python agente_v2/orquestador.py --salud

# Auditoria n8n puntual (export anonimo)
python agente_v2/orquestador.py --auditar ruta/workflow.json

# Tick completo (1 hipotesis del lab + inbox n8n + resumen LLM)
python agente_v2/orquestador.py --tick --root .

# Solo catalogo lab / validar una hipotesis
python agente_v2/labs_bridge.py --catalogo --root .
python agente_v2/labs_bridge.py --validar H041 --root .
```

## Claves (GitHub secrets / .env local)

| Variable | Proveedor | Para que |
|---|---|---|
| `GROQ_API_KEY` | Groq | Rapido, prompts cortos (TPM 8000 free) |
| `OPENROUTER_API_KEY` | OpenRouter | Modelos `:free` con tool-calling |
| `COHERE_API_KEY` | Cohere | Command A/A+, trial 1000/mes |
| `GEMINI_API_KEY` | Google AI Studio | Gemini free tier |
| (ninguna) | Ollama local | Fallback sin internet en dev |

Sin clave, el backend se salta sin romper el ciclo.

## Escalones (metodologia Enjambre)

- [x] **E0** Tools A06/A07/A08 copiadas con hash identico al baseline congelado
- [x] **E1** `llm_router.py` con failover (patron :1100 verificado)
- [x] **E2** `labs_bridge.py` catalogo + gates (modo seguro sin engine)
- [x] **E3** `orquestador.py` tick completo + receipts hasheados
- [x] **E4** Workflow `agente_v2.yml` con fixes de deploy verificados
- [x] **E5** Despliegue en `LeoJulieta/agente-runner` (commits 39ae6c2 + 6fd9ee6, 2026-12-12)
- [x] **E6a** Primera corrida en GitHub Actions (run #1, 43s): run-agent-v2 OK +
      artifact receipt 728B; deploy aislado por continue-on-error y preflight
      detecto el token sin `sbp_` (causa raiz de los 617 runs rojos)
- [ ] **E6b** Tick real de una hipotesis contra Supabase (lab_results) — requiere
      token `sbp_` valido regenerado por el usuario en Supabase Dashboard
- [ ] **E7** Auditoria n8n real (workflow anonimizado del usuario, M-20)

## Reglas respetadas

- Costo USD 0 (solo tiers gratuitos verificados)
- Baseline del lab INVIOLABLE: este modulo nunca calcula ni modifica baselines
- Sin push/publicacion sin aprobacion explicita del usuario
- Baselines A06/A07/A08 intactos (verificar con SHA-256 antes de tocar tools/)
