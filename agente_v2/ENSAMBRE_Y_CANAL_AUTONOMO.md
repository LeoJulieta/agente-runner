# Enjambre + canal autónomo: qué hacen los videos de Claude Code vs. qué ya tenemos

Fecha: 2026-12-13. Investigación web fresca (videos/webs 2026 verificados) +
inventario real de la cuenta LeoJulieta. Regla: documentar en GitHub primero.

## Lo que muestran los videos de 2026 (verificado en web)

1. **"Claude Code: Build Your Full AI Content Team"** (The Zinny Studio, 2026-05-25):
   pipeline faceless completo — investigación de outliers (0-60 días, señales en
   primeros 5 días) → calendario → miniatura → guion (hook/cuerpo/CTA) → voz +
   lip-sync de avatar → edición → subida con metadatos. 11 skills + 9 agentes +
   Kanban. Regla central: gates humanos en tema, guion y publicación; nunca
   publicar automático ("uploads always private", revisión manual antes).
2. **Agente de investigación de nichos en Claude Code** (Clayton Weber, 2026-06-01):
   YouTube Data API con caché y control de cuota (<200 unidades/corrida); puntúa
   nicho por competidores, demanda y ratio demanda/oferta → pursuing/monitoring/
   skip en ~60 s.
3. **tubecrew** (repo público MIT): 14 skills, 6 revisores, gates en código;
   `facts.json` (cada número con fuente enlazada), veredictos atados a SHA-256
   del archivo exacto, retención post-publicación → diagnóstico por escena.
4. **Faceless Kit (guía 2026-11-23)**: semana tipo — lunes temas+hechos, martes
   guion (para el humano), miércoles render, jueves auditoría de agente distinto,
   viernes Shorts del mismo tema, sábado publicación humana. Claude no postea.

## Qué ya tenemos construido (cuenta LeoJulieta)

Repos públicos verificados hoy (API GitHub): `agente-runner` (push 2026-12-13),
`fractal-film`, `Lot`, `mi-bot-de-trading`, `Tradingbot`, `Forex-backtest`.
Privado: `agente-autonomo` (clonado y auditado en esta sesión).

- **Canal Shorts autónomo (privado):** `youtube_shorts.yml` corre 8×/día en
  GitHub Actions: genera y sube Shorts solo (imágenes Pexels→Pollinations/Gemini,
  voz Edge TTS, composición PIL + zoompan ffmpeg). `viral_spike_detector` cada
  30 min. Análisis post-publicación (métricas + fuentes de tráfico) alimenta la
  selección de temas; `evolution_engine.py` autoevoluciona parámetros numéricos
  con aprobación humana. A10 (hooks/fade/viñeta propios) ya integrado y validado.
- **Enjambre de labs (público):** `gen_enjambre.py` determinístico (SEED 42):
  40 hipótesis H041-H080 en 5 poblaciones; `lab_engine.py` con baseline congelado
  INVIOLABLE y contrato estadístico PR-D. `agente_v2` corre cada 4 h con A06/A07
  (auditoría n8n) y receipts con hash.
- **"Puro ahorro" — qué quise decir:** el Enjambre multi-modelo (M-02 DeepSeek +
  MiMo APTO como agentes OpenCode; M-03 cooperativo APTO CON LIMITACIONES) se
  diseñó para que los modelos gratuitos ejecuten y el modelo principal solo
  coordine: eso ahorra tokens/costo. Pero el resultado no es solo ahorro: es una
  fábrica multiagente real y verificada (receipts, manifiestos SHA-256).

## ¿Lo hacemos? Sí — con estas diferencias honestas

| Capacidad de los videos | Nuestro estado |
|---|---|
| Investigación de nicho con datos (outliers, demanda/oferta) | Parcial: spike detector + insights post-publicación. Sin scoring por API tipo Clayton Weber → próximo escalón A13. |
| Guion → voz → render → subida | HECHO y corriendo 8×/día en la nube (no requiere PC encendida, ventaja vs. carpeta local). |
| Gates humanos tema/guion/publicar | Evolución numérica con aprobación humana sí; publicación de Shorts hoy es automática (canal vivo). Para largos: privado + publicación humana (recomendación kits 2026, y YPP endurece en feb-2027). |
| Hechos con fuente (`facts.json`), gate anti-invención | Parcial: gate_sombra medido en sombra (no bloquea); el LLM inventa nombres si el prompt no trae datos reales. |
| Personaje consistente / lip-sync (Higgsfield) | No: A10 = hooks sobre material real (honesto: el gradiente de prueba no supera Pexels). A11 Backlot (LTX gratis en Colab T4) es el camino sin pagar. |
| Miniaturas evaluadas a tamaño feed / A-B | No implementado como gate (covers Pillow existen). |
| Videos largos | 0 publicados (canal). Plan ya diseñado: 1 largo/semana reutilizando ganadores, rampa multi-canal por evidencia. |

## Próximos escalones atómicos propuestos (en orden)

1. **A13 — Nicho scout:** agente reutilizable con YouTube Data API (cuota gratis,
   caché, <200 u/corrida): outliers vs. mediana del canal, ratio vistas:subs,
   demanda/oferta → informe pursuing/monitor/skip. Alimenta la selección de temas
   existente (`seleccionar_mejor_topic`).
2. **A14 — Largo semanal:** reutilizar el Short ganador → guion largo con
   `facts.json` (cada cifra con fuente), render A10, subida PRIVADA, publicación
   humana. Recién tras primer dólar: rampa +2 nichos → 10-15 canales.
3. **A11 lanzamiento:** Backlot en Colab T4 para planos héroe cuando A13/A14
   lo justifiquen (hoy el material real + A10 rinde más).

Conclusión simple: los videos describen exactamente la arquitectura que ya
construimos y tenemos corriendo en GitHub; lo que falta son piezas concretas
(A13/A14/miniaturas-gate), no el concepto. Costo USD 0 en todo.

## Addendum E27 — Repos extra + validación ChatGPT (protocolo de cierre, pedido del usuario)

**Protocolo nuevo permanente:** antes de cerrar cualquier tarea (aunque quede
incompleta) → rebuscar en internet → consultar a ChatGPT → recién entonces cerrar.

Inventario completo verificado con sesión `gh` (10 repos): 6 públicos +
privados `agente-autonomo`, `infraestructura-ia-inventario`, `opencode-sandbox`,
`trading-bot`.

- **`infraestructura-ia-inventario`** (52 rutas): registro auditable central del
  Swarm — `INVENTARIO_MAESTRO.md`, `ESTADO_ACTUAL`, convenciones VERIFICADO_ACTUAL/
  HISTORICO/DOCUMENTADO/INFERIDO/PENDIENTE/BLOQUEADO, 25+ auditorías fechadas,
  `HOJA_DE_RUTA_MAESTRA_SWARM_GITHUB_PC_OPENCODE` (SwarmBridge planner/executor/
  verifier, misiones, recibos). Es la capa chequeo-resultados de punta a punta.
- **`opencode-sandbox`** (10 rutas): prototipo swarm + auditorías independientes
  (queue cancellation, revisión independiente S49-S55). 11/11 tests simulados
  históricos; no prueba integración live (lección ya registrada ahí).
- **`agente-autonomo`** (1.292 rutas): además de Shorts/evolution: `pain_point_miner`,
  `quality_curator_agent`, `competencia_shorts`, `paso1_competencia`,
  `investigar_por_que_funciono`, `comparar_fuentes_evergreen`, `google_trends`,
  `monetizacion`, `newsletter_integration_agent`, `landing_generator`,
  `approval_manager` — investigación→contenido→monetización con aprobación humana.
- **`fractal-film`** (repo público, 52 rutas): snapshot viejo del proyecto
  (Remotion + scripts); el grueso vive en el workspace local.
- `trading-bot` privado: 1 ruta (vacío práctico).

**Veredicto ChatGPT 2026-12-13 (consulta Muse→ChatGPT):** A13 aprobada ANTES
de escalar canales (nicho-scout con fuentes verificables y scoring reproducible →
validar → piloto de nicho → recién ahí expandir; A14 documentado sin despliegue
simultáneo). Gallery: un solo intento in-situ sin mover el DOM ni eventos
sintéticos; si aparece PX/captcha, parar. Ese intento se probó en paralelo:
`aria-label` in-situ NO generó ref en snapshot (Fiverr excluye file inputs) →
sin upload → corresponde arrastre manual del usuario, sin reintentos.
