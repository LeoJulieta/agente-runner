# Evolución de agentes — publicación autónoma, YouTube y multi-canal

Autorizaciones del usuario (2026-12-12): agentes que ejecuten de punta a punta
con su autorización (sesión logueada en navegador integrado); evolución del
agente de YouTube Shorts (análisis de picos, autoevolución); avanzar E9 pese al
congelamiento de ChatGPT; roadmap multi-canal 10–15 nichos + videos largos.
Costo USD 0 en todo. Publicación externa: gates humanos donde la plataforma los exige.

## 1. E9 ejecutado (controlado) — cadena de gates verificada en vivo

Cadena probada corrida a corrida, siempre **fail-closed (cero escrituras hasta
superar cada gate)**:
- Run #7 (`49026515301`): tick H990 → `execution_manifest_blocked /
  PermissionError` en 0,06 s. Causa: `docs/manifest.json` con
  `execution_status: "fixture"` (Gate 0 single-run: `manifest_not_approved`).
- **Flip de gobernanza** (commit `1ab3dd5`, 1 línea, reversible): el manifiesto
  aprobado solo habilita las familias congeladas = **H990 + H991 TEST_ONLY**;
  las 88 clase A quedan fuera del gate single-run aun aprobado.
- Run #8 (`49027705128`): Gate 0 **superado** → Schema Gate bloquea:
  `INVALID / invalid_hypothesis / no_se_puede_leer_schema_de_TEST_ONLY_fixture`,
  rc=0, **cero inserts** (garantía constitucional cumplida).
- Diagnóstico local complementario: en Windows el manifiesto falla antes por
  `manifest_contract_hash_mismatch` (artefacto CRLF vs LF; en GHA/Linux el hash valida).

**Cadena continuada (misma sesión, autorización del usuario):**
- **E9c fixture creada**: tabla `public."TEST_ONLY_fixture"` (id, created_at,
  TEST_ONLY_condition, TEST_ONLY_views_primeras_3h) vía SQL Editor, 5 filas
  sintéticas verificadas (120–210). Run #9: Schema Gate **OK** → Contract Gate
  `INVALID dependiente_..._no_en_catalogo`.
- **E9d catálogo** (`8736c5c`, aditivo): entradas TEST_ONLY en
  `variable_catalog.yaml` + `var_roles` en H990. Contract Gate local **PASS**.
- Run #10: medición → `engine_execution_failed` rc=1. Causa raíz: el despacho
  de métricas (`lab_engine.py` L483) solo implementa familia correlación;
  `TEST_ONLY_logistic_initiation` no existe → excepción envuelta, cero inserts.

**Qué falta para un tick con insert** (decisión E9e): implementar la métrica
TEST_ONLY en el motor, cambiar la métrica del fixture a una soportada, o aceptar
la frontera actual (pipeline probado hasta medición). Cualquiera exige tocar
código de producción del lab o su fixture: se documenta y se concurre con
ChatGPT antes de ejecutar. Alternativa de gobierno mayor: expandir familias
del manifiesto a una hipótesis clase A (decisión aparte, no tomada).

**Para qué sirve E9 (simple)**: es el primer uso real del laboratorio. Las
hipótesis clase A miden cosas como "¿la hora de publicación afecta vistas?"
(H001) — ese aprendizaje, tick a tick, es el cerebro que hará publicar mejor
al agente de Shorts. E9 prueba el camino completo sin riesgo.

## 2. Agente publicador Fiverr — estado y límite real

Objetivo usuario: agente que publique el gig por él con su autorización.
- Cuenta `leoasili` logueada en navegador integrado ✓.
- Al entrar al flujo de vendedor: **muro anti-bot** de Fiverr
  ("Prueba que no eres un robot", PXCR10002539). Es una verificación humana
  deliberada de la plataforma: el agente no la salta ni la reintenta en bucle.
- **División de trabajo definitiva**: el usuario supera el muro (1 clic/twister
  en su pestaña enfocada); desde ahí, el agente llena perfil (PERFIL_FIVERR.md)
  y gig (OFERTA_FIVERR.md) campo por campo en su sesión, y se detiene solo ante
  gates de identidad/CAPTCHA o el clic final de publicación si la plataforma lo exige.
- Riesgo declarado: automatizar de más en Fiverr puede marcar la cuenta;
  por eso los gates humanos se respetan siempre (también protege la cuenta).

**Avance perfil (misma sesión, tras pasar el muro el usuario):**
- Completado en la sesión logueada: display name "Leo Asili", título
  "n8n Workflow Auditor - static JSON analysis", bio, titular de experiencia,
  1 año, skill **n8n (Intermediate)**, idioma **Spanish (Native/Bilingual)**
  confirmado en pantalla ("Speaks Spanish").
- **Foto pendiente**: el usuario descargó su avatar (`Downloads/image.jpg`);
  se generó versión 400×400 (`agente_v2/avatar_final.jpg`, 21 KB). La subida
  automatizada quedó bloqueada por mecánica del widget: el `input[type=file]`
  no recibe ref del snapshot (excluido del árbol), `files.drop` no ingirió el
  archivo (input.files = 0 verificado). **Micro-paso manual**: arrastrar el
  archivo al área de foto (20 s) o transferencia DataTransfer por bloques (probada
  como vía, pendiente de ejecución completa).
- Continue no avanza (hipótesis principal: foto requerida; sin mensajes de
  error de validación en página). Tras la foto: Continue → creación del gig
  con el copy de `PERFIL_FIVERR.md`/`OFERTA_FIVERR.md` (escalón siguiente).
- **Corrección titular (error en rojo reportado por el usuario):** el
  experience headline tenía 67 caracteres vs límite de **32** de Fiverr
  (`Use up to 32 characters`). Corregido a "Open-source n8n auditor" (23).
- **Input de foto restaurado**: un truco de diagnóstico previo había movido
  el `input[type=file]` fuera de su label (upload del usuario bloqueado);
  restaurado a su lugar. La subida automática sigue sin vía (input excluido
  del snapshot; drop no ingiere): arrastre manual del usuario con el archivo
  ya preparado (`avatar_final.jpg` 400px desde su foto descargada).
- **Titular corregido por reglas reales de Fiverr**: límite 32 caracteres Y
  debe empezar con verbo en -ing en minúscula (pista "Start with an action word
  ending in -ing"). Quedó: "auditing n8n workflows" (22). Ese era el error en
  rojo "a la altura de experiencia" + tooltip "You need to add your experience
  headline to continue" que bloqueaba Continue.
- **VENDEDOR ACTIVADO** ("It's official... You're Fiverr's newest freelancer!",
  diálogo post-Continue; upsell pago US$15 ignorado por regla costo $0).
  Foto aplicada por el usuario. Dashboard de vendedor alcanzado.
  Wizard del gig: el enlace directo `/manage_gigs/new` disparó de nuevo el
  desafío anti-bot (PXCR10002539) → gate humano del usuario en su pestaña;
  tras pasarlo, el agente llena el wizard completo con el copy listo.

## 3. Evolución del agente de YouTube Shorts (repo privado agente-autonomo)

Estado leído en Studio (2026-12-12): canal 18 subs, 7,2K vistas/28d, watch
12,1 h; tráfico del feed; mejor formato: fútbol/facts (555 vistas/48 h).
El agente actual publica 8×/día con `viral_spike_detector` (30 min) y
republicaciones deliberadas (TOPIC_OVERRIDE/viral_followup; hay duplicados
"smart people" ×2). Debilidad detectada: publica casi sin memoria — no aprende
de picos de forma sistemática.

**Plan de evolución (cada ítem = escalón verificable, sin tocar producción
sin autorización de despliegue):**
1. **Memoria de picos**: cada Short deja fila de evidencia (hora, tema, vistas
   1h/24h, retención) en el mismo patrón de receipts del Enjambre; el detector
   de spikes deja de ser efímero y pasa a tener historial consultable.
2. **Aprendizaje por hipótesis**: las clase A del lab (p. ej. H001 hora→vistas)
   se tickean en ventana (solo lectura de métricas) para decidir franjas y
   temas con datos, no por intuición. Requiere expandir familias del manifiesto
   (gobierno, aparte) — E9 es el camino de prueba.
3. **Gate de factualidad graduado**: el `gate_sombra.py` existente (modo sombra
   fail-open) se promueve a gate real solo tras medir su precisión en sombra
   (la auditoría previa: bloquear habría parado 84% de publicaciones con nombres
   no respaldados → primero medir, después bloquear).
4. **Bugfix DEBUG_MODE**: `os.getenv("DEBUG_MODE")` interpreta "false" como True;
   corregir a `.strip().lower() == "true"` (detectado por Claude en el código real).
5. **Embudo**: descripción con CTA al gig de auditoría cuando exista (P1 comercial).

## 4. Multi-canal (10–15 nichos) + videos largos — roadmap honesto

Viable técnicamente (mismo agente, config por canal), pero lanzar 15 canales
el mismo día es mala evidencia y peor señal: YouTube marca lanzamientos
simultáneos idénticos, y cada canal exige identidad/historial propios.
**Rampa por evidencia** (cada nicho se escala solo si su spike detector muestra tracción):
- **Fase 1 (ahora)**: 1 canal optimizado con memoria de picos + embudo a Fiverr.
- **Fase 2**: +2 canales (nichos validados por datos del canal 1: deportes/facts
  y geopolitica/explainer), plantillas compartidas, verificación por canal.
- **Fase 3**: escalar a 10–15 nichos solo con canales Fase 2 en verde sostenido.
- **Videos largos**: 1 pieza semanal reutilizando assets de Shorts ganadores
  (guion/audio/subtítulos ya generados por el pipeline actual) como experimento
  medido, no como apuesta: watch-time es el recurso escaso (12,1 h/28d hoy).

## 5. Reglas vigentes
Costo USD 0 · Sin n8n instalado · Baselines intactos (A06/A07/A08 + lab) ·
Gates humanos de plataforma se respetan (Fiverr/YouTube) · Cada escalón:
documentar en GitHub → informar a ChatGPT → ejecutar con autorización.

## 6. Contexto Enjambre (leído en GitHub) + herramienta A10

La maquinaria de autoevolución ya existe en el repo — no hay que inventarla:
- **`labs/gen_enjambre.py`**: generador determinístico (SEED 42) de 40 hipótesis
  H041–H080 en 5 poblaciones (explorer 10 / exploiter 12 / reexplorer 6 /
  recombiner 6 / discoverer 6), con `var_roles` explícitos y supuestos de
  medición atacables. Es el motor de exploración/explotación del sistema.
- **`labs/taxonomia_ingresos.yaml`**: taxonomía de ingresos ya modelada
  (adsense, afiliados, sponsors, PDFs, cursos, micro-SaaS, APIs, membresías,
  **servicios_productizados** ← nuestro gig de auditoría ya está categorizado,
  datasets, prompts, código, plantillas) + patrones de combinación
  (`activo_x_modelo_x_señal`, `recombinacion_ramas`) + presupuesto unknown 5%.
- **`labs/variable_catalog.yaml`**: diseñado para YouTube (views_primeras_3h,
  hora_publicacion, dia_semana, likes…). Las hipótesis clase A miden exactamente
  las palancas del agente de Shorts (horario, día, timing).
- **Constitución del lab** (labs/README): medición objetiva, trazabilidad en
  `lab_results`, confianza calculada AL LEER (status+evidencia+reproducibilidad+
  antigüedad), genealogía por `gen`, baseline INVIOLABLE.

**Conclusión**: el "aprendizaje" del agente de Shorts = tickear hipótesis clase A
y leer confianza/evidencia antes de cambiar estrategia. Hoy están gateadas a
TEST_ONLY (E9 cerrado por ChatGPT opción C). Expandir familias del manifiesto es
LA decisión de gobierno que habilita el autoaprendizaje real (propuesta E15+).

**A10 `tools/a10_hook_builder.py`** (nueva, verificada): hooks cinematográficos
propios estilo Higgsfield sin APIs pagas — zoompan Ken Burns (push_in/pan_up/
reveal), fundidos y viñeta con Pillow+ffmpeg. Render de prueba: MP4 vertical
1080×1920 de 3,000 s exactos (500 KB) + manifiesto JSON con el filtergraph.

**Integración al agente de Shorts (repo privado, commit `b6c6477`):**
- Leído el repo privado `LeoJulieta/agente-autonomo` (clonado vía credenciales
  locales): el agente **ya analiza** post-publicación (`analizar_video_post_
  publicacion`, métricas y fuentes de tráfico vía API) y alimenta la selección
  de temas con insights; existe `evolution_engine.py` (autoevolución de parámetros
  numéricos con aprobación humana vía approval_manager, reemplazo determinista).
- El bug DEBUG_MODE reportado por Claude **ya estaba corregido** en el código actual.
- A10 quedó integrada de forma segura: fade in/out + viñeta sobre los clips
  zoompan de imagen en `video_generator.py` (4 sitios), con fallback automático
  a la cadena existente si ffmpeg falla. El prepend de hook cinematográfico
  (clip A10 antes de la sección 0) queda como escalón siguiente con diseño de sync A/V.
- Respuesta a "¿usa/sabe las herramientas?": A09/A10 son nuevas (2026-12-12) y no
  las conocía el agente privado; desde `b6c6477` conviven en su repo y el acabado
  A10 ya se aplica en cada render. El lab (clase A) sigue gateado a TEST_ONLY.

## 7. Ingeniería inversa de herramientas + clon gratuito de Higgsfield (A11)

Pedido del usuario: sumar la herramienta que copia software por ingeniería
inversa y construir una copia gratuita de Higgsfield para uso interno del
agente de YouTube. Investigación 2026-12-13:

**La herramienta de clonado** (ecosistema verificado en web):
- `JCodesMore/ai-website-cloner-template` (22–28K★): comando `/clone-website`;
  el agente captura pantallas, extrae design tokens, escribe specs por
  componente y reconstruye como app Next.js limpia (Claude Code/Cursor).
  Pipeline por fases: reconocimiento → fundamento → rebuild por secciones.
- `thenavidm/remaster`: clonador de apps/sitios para agentes con metodología
  clean-room explícita (investigar qué odian los usuarios, investigar si vale
  clonarlo, tokens de diseño, DESIGN.md, rebuild limpio, migración).
- Familia `screenshot-to-code`: captura/sketch → código con LLM.
Uso previsto: teardown funcional de interfaces/productos públicos para
reimplementar **funciones** con código propio (clean-room: mismo espíritu que
Backlot declara en su carpeta `research/higgsfield/`).

**La copia gratuita de Higgsfield elegida: Backlot** (`Arfolomew/backlot`, MIT)
- "The open-source Higgsfield that runs on a 16 GB card": estudio local de
  video/imagen sobre ComfyUI vía Comfy Developer Platform API.
- Video: H3 (text/image-to-video, referencia 9 imágenes, 360 Orbit, latent
  chaining, Camera Motion LoRA, upscale SeedVR2/RIFE) + **LTX-2.5 distilled**
  (borradores rápidos: 5 s en ~62 s sobre 16 GB medidos por el autor).
- Timings autor (RTX 4070 Ti SUPER 16 GB): H3 t2v 3 s ≈116 s; LTX-2.5 t2v 5 s ≈62 s.
  Una T4 de Colab/Kaggle (16 GB) calza en el requisito de hardware.
- API agente-friendly: jobs asíncronos (`X-Backlot-Async: 1`, poll `/api/jobs/<id>`),
  `BACKLOT_PASSWORD` (Basic auth) + cloudflared documentado — mismo patrón de
  endpoint+túnel que ya usamos (`llm-endpoint.json`).

**A11 (andamiaje creado, lanzamiento pendiente):**
- `tools/generar_nb_a11.py` genera `tools/backlot_colab.ipynb` con `json.dump()`
  (regla del proyecto) — 8 celdas, 6 de código que compilan, verificado.
- El notebook: chequea GPU → clona ComfyUI + Backlot → instala nodos → descarga
  set mínimo LTX-2.5 (el completo pesa ~100 GB: se recorta a propósito) →
  levanta ComfyUI con flags 16 GB → studio+proxy con password → túnel →
  marcador `BACKLOT_ENDPOINT` (url+token) → smoke test.
- Integración prevista en `video_generator.py`: nueva fuente en la cadena de
  fallbacks (Pexels real > A11 generado > imagen+zoompan > A10 gradiente).
- **Lanzamiento**: siguiente escalón en sesión Colab/Kaggle del navegador
  (descarga de modelos LTX = primer costo de tiempo, único costo cero en $).
  Nota clean-room: se reimplementan funcionalidades con modelos open-weights;
  no se copia código ni assets propietarios de Higgsfield.

## 8. Video de referencia analizado + honestidad A10 + validación A10.1

**Short de referencia** (`U-U-x6eKbQQ`, @11aicode, analizado por frames locales):
tutorial listicle de 4 pasos ("Reel Editing FREE with Google Antigravity"),
estética neón oscura, tarjetas STEP n° con tipografía cinética, mascota avatar,
inserts de pantalla del agente instalando hyperframes/ffmpeg/whisper/edge-tts.
61 s, 1080×1920, ~2,3K likes y 269 comentarios (engagement tutorial alto).
- **¿Se puede crear? Sí**: el stack del video es literalmente el nuestro
  (ffmpeg + whisper + edge-tts ya están en el pipeline; mascota/tarjetas vía
  Pollinations/PIL; inserts de pantalla vía grabación del navegador/escritorio).
- **¿Conviene?** Como formato **complementario** tutorial/meta (embudo natural
  hacia el gig de auditoría: audiencia de automatización), no como reemplazo
  del pipeline de datos curiosos. Plantilla = tarjetas de pasos con A10 motion.

**Honestidad sobre A10** (observación del usuario, correcta): el clip de prueba
con gradiente NO supera al output actual del agente (Pexels real + composición
por frames). El valor de A10 es otro: hooks/tarjetas con movimiento cinematográfico
y acabado (fade/viñeta) sobre material real; y A11 (Backlot) para clips hero
generados. El test de gradiente solo probó el mecanismo.

**Validación A10.1** (directiva ChatGPT; privado `736e6ca`):
- Mismo input, antes vs después: duración idéntica 10,0 s (617.878 vs 681.614 bytes).
- PSNR frame t=5 s: 13,51 dB → la viñeta PI/5 se nota fuerte (dato para ajustar ángulo si se quiere más sutil).
- Fallback: la rama está verificada por lectura; el truco PATH="" no ejerció la
  falla en Windows (rc=0) — limitación declarada en `validacion_a10_1.json`.
- Hashes muestra: viejo `55008025…A1FB279A6`, nuevo `D02387EF…273ADD86`.

## 9. Herramientas de resiliencia browser (pedido del usuario, antes de seguir)

Apps de widgets hostiles peleadas esta sesión (categorías Fiverr, inputs de
archivo, composer de ChatGPT): se codificaron las lecciones en herramientas
reutilizables en `agente_v2/tools/`:

- **`browser_tricks.js`** (biblioteca `window.__tricks`, cargar una vez por página):
  - `openSelect`: secuencia puntero sobre contenedor + span interno.
  - `selectByText`: scroll interno + secuencia sobre el elemento MÁS PROFUNDO
    con el texto exacto (los handlers suelen vivir en el hijo, no en el LI).
  - `exposeFileInput` / `restoreFileInput`: mueve el input a body visible
    GUARDANDO su lugar exacto y lo restaura (bug de esta sesión: dejarlo
    desenganchado rompe la subida manual del usuario — restaurar siempre).
  - `chatgptState`: detecta banner "Ventana de contexto llena" (manda Chat nuevo
    con continuidad ANTES de insistir) + inventario de botones Enviar
    (hay clon oculto aria-disabled; el visible es el que manda).
  - `clickVisible(label)`: clic solo al botón visible y NO aria-disabled.
  - `probeSelects`: inventario de comboboxes/valores readonly antes de actuar.
- **`a12_file_injector.py`**: genera snippets JS por chunks (7000 chars) que
  acumulan base64 en `window.__fc` y un `assign.js` final que verifica
  SHA-256 por `crypto.subtle` ANTES de asignar el archivo vía DataTransfer
  (si no coincide, no asigna). Probado con `gig_cover.jpg`: 17 chunks +
  assign, los 18 archivos pasan `node --check`. Uso previsto: Gallery Fiverr.

Lección transversal: en widgets con monitoreo anti-bot, los eventos sintéticos
y las refs de snapshot mueren por re-render; el orden ganador es
diagnosticar → método mínimo → verificar estado → recién entonces avanzar.
Cada fracaso nuevo se agrega a esta biblioteca (bola de nieve reutilizable).
