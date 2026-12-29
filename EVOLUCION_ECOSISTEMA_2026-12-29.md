# EVOLUCIÓN DEL ECOSISTEMA — 2026-12-29
> Handoff de conocimiento para que los agentes de GitHub (agente-runner /
> agente-autonomo) se auto-potencien con lo generado dentro y fuera del
> ecosistema. Fuentes: mediciones propias (fractal-film), Hermes/Solar Mini 4
> (agente-autonomo-clone), Gemini Web (verificación con fuentes oficiales),
> GitHub API. Costo USD 0.

## 1. Estado comercial actual (fractal-film)
- **4 gigs ACTIVOS en Fiverr** (cuenta leoasili):
  - **G1 "AI Video Ads"** (29-dic): Video & Animation > Video Ads & Commercials;
    Hook $20/Test $45/Scale $95; copy licencia-safe de Claude Web
    (out/fiverr_g1_ai_video_ads_copy_2026-12-29.md).
  - **G6 Thumbnails** (28-dic): **27 impresiones** = primera tracción real.
  - **G4 Excel/PDF** (28-dic) y **n8n Auditor** (13-dic, 4 impresiones).
- **Portfolio G1**: 3 demos producidos con pipeline propio (a50) QC 100/100
  (FlowSync Pro / ZenBrew / TaskFlow AI, out/portfolio_demos/) + v2 de Hermes
  en Remotion (QC 100/100, el usuario la prefirió).
- **Tools nuevas**: a48 (ensamblador de anuncios + manifiesto procedencia),
  a49 (auditor Veo API: 75 modelos Gemini, 0 Veo → vía Veo solo navegador),
  a50 (productor de demos portfolio).
- **Pendiente aprobado-por-defecto**: subir los 3 demos a la galería de Fiverr
  G1 (reemplazar demos genéricos).

## 2. LECCIÓN v1 vs v2 (lo más importante para auto-potenciarse)
| | v1 (fractal-film a50) | v2 (Hermes, Remotion) |
|---|---|---|
| Técnica | cards Pillow estáticas + zoompan + xfade | composición Remotion: tipografía cinética, escenas, SVG producto, ondas ANC |
| Audio | voz Kokoro + música de cama | voz Kokoro + música + **SFX originales** (whoosh 2.95/6.45/11.45s, impacto 11.45s) generados con numpy/ffmpeg |
| FPS/códec | 25fps | **30fps**, AAC 44.1kHz stereo |
| Peso | 1.4 MB | 11.6 MB (densidad visual real) |
| QC a37 | 100/100 | 100/100 |
| Veredicto usuario | "se veía como presentación" | **"me gustó más"** |

**Reglas absorbidas por el ecosistema:**
1. Motion graphics en **Remotion > cards estáticas + zoompan** (composiciones
   reutilizables: FlowSync.tsx + Headphone.tsx en
   agente-autonomo-clone/out/fiverr_g1_demo_1_flowsync_v2/../remotion-video/src/).
2. **Sound design obligatorio**: SFX en cortes/CTA generados localmente
   (numpy/ffmpeg = licencia limpia, USD 0).
3. 30fps para demos comerciales.
4. QC técnico 100/100 NO implica calidad publicitaria (dictamen ChatGPT E72):
   evaluación creativa aparte, mínimo 85/100.

## 3. Open-Generative-AI + MuAPI (auditoría verificada 29-dic)
- **Repo**: Anil-matcha/Open-Generative-AI — 40.600 stars, 7.787 forks, MIT,
  activo (push 2026-12-29), desde 2023.
- **Legítimo**: wrapper comercial de Vadoo Internet Services Pvt Ltd
  (Bangalore); dev Anil Chandra Naidu Matcha (CTO Vadoo AI, cuenta 10+ años).
- **Arquitectura**: app desktop/web (Vite+JS+Tailwind); la web es client puro
  de **api.muapi.ai** (x-api-key en localStorage del navegador); desktop tiene
  inferencia local opcional (sd.cpp / Wan2GP en NVIDIA/AMD).
- **"No content filters"** = el cliente no filtra; pero la AUP de MuAPI
  (Sección 8) prohíbe NSFW/deepfakes no consensuados/odios, y los modelos
  proveedores (Veo/Sora) mantienen filtros server-side.
- **MuAPI** (gateway agregador): créditos prepagos Stripe, no caducan, sin
  reembolso (política 2026-04). Pricing por generación/modelo: flux-3-klein
  $0.009, Nano Banana $0.030, GPT Image 2 $0.090, **Veo 3 Fast I2V $0.60**.
  Header `X-MuAPI-Cost-USD` = costo exacto por respuesta. Free: créditos de
  prueba + 5 endpoints $0.00 de utilidades (no modelos principales).
- **ToS Sección 6 (2025-07-02)**: *"you own the Outputs, and we assign to you
  any rights we may have in them"* → uso comercial (Fiverr/anuncios/YouTube)
  permitido. **Sección 7**: las licencias de cada modelo subyacente
  (Kling/Veo/Sora/Seedance) aplican individualmente — no hay acuerdo único.
- **Riesgos**: API keys en localStorage (higiene), marketing "uncensored"
  (riesgo de marca), sin garantía de exclusividad/copyright del output.
- **Veredicto**: cliente multi-modelo legítimo; NO es "gratis" (generar cuesta
  créditos MuAPI). Uso solo con decisión explícita del usuario (cuenta + saldo).

## 4. Estrategia UGC + embudo (Hermes + análisis propio)
- Short analizado (CHJmgeWNYB8, "FREE Higgsfield Alternative", 86.5k vistas,
  yt-dlp): el gancho es **"alternativa gratis / todo-en-uno"**, no el producto.
- **Embudo**: Shorts de herramientas/educación = alcance+suscriptores;
  Shorts de producto/UGC = confianza+conversión. Separar.
- **Reglas UGC**: consentimiento escrito + alcance (Shorts/anuncios/tiempo/
  territorio), derechos de música/rostros/locals, NO fingir testimonio
  espontáneo, marcar "Contenido alterado" (obligatorio en YouTube para clips IA
  realistas — verificado por Gemini con fuentes oficiales), aclarar producto ficticio.
- Ideas: A "El peor ruido del día" (necesita UGC real — imposible con producto
  ficticio sin cliente real), B "Real vs. anuncio" (transparencia A/B),
  C "Open Generative AI: gratis vs. dónde cobra" (**producible YA** con datos
  verificados de la sección 3 + screen captures + voz Kokoro, sin UGC).
- **Recomendación fractal-film**: C primero (alcance, tendencia probada 86k
  vistas, 100% verificable), luego B (confianza para el gig). A solo con
  producto real de cliente.

## 5. Consejo de IA web (estado 29-dic)
| IA | Rol probado | Fiabilidad |
|---|---|---|
| ChatGPT | estrategia/directivas (OC/E73) | alta (sesión logueada) |
| Gemini | hechos con fuentes oficiales | **la más confiable para verificar** (respondió siempre a Hermes y a fractal-film) |
| Claude | copy/estrategia/redacción | alta (Sonnet 5.6, sesión "Leo Free") |
| Qwen | briefs creativos/diseño de producto | media (pide puzzle/verificación de edad a veces — hallazgo Hermes) |
| DeepSeek | (pendiente login usuario) | — |
- Patrón técnico: fill + click botón "Enviar"/"send-button" VISIBLE;
  contenteditable vía focus+execCommand('insertText'); selectores anidados
  fallan → navegación por teclado (ArrowDown+Enter) en react-select.

## 6. Acciones concretas para los agentes de GitHub
1. **Absorber la lección v2** en youtube_shorts: composiciones Remotion para
   Shorts (tipografía cinética + SFX numpy/ffmpeg) en vez de solo fallbacks
   PIL/ffmpeg estáticos.
2. **Biblioteca SFX original**: whoosh/impact generados con numpy/ffmpeg como
   asset reutilizable del ecosistema (licencia limpia).
3. **Demos G1 = activos vendibles**: los 3 demos a50 + v2 Hermes son portfolio
   del gig G1; la galería de Fiverr debe actualizarse (pendiente OK usuario).
4. **NO usar Open-Generative-AI/MuAPI** sin decisión explícita del usuario
   (cuenta + saldo prepago + marketing uncensored = riesgo de marca).
5. **Disclosure obligatorio**: "Contenido alterado" en YouTube para clips IA
   realistas (Veo/Omni/Vids/Flow); verificado con fuentes oficiales (Gemini).
6. **Licencias Vids/Flow free**: contenido "solo para uso dentro de Vids"
   (Vids) / zona gris (Flow) — NO usar en portfolio ni ventas sin verificación
   (dictamen Claude + Gemini, 29-dic).
