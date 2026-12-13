# Investigación Fiverr — selects Delivery Time / Revisions que no se pueden rellenar

Fecha: 2026-12-13 (investigación web fresca, antes de reintentar en el navegador)
Regla aplicada: investigar en internet primero → documentar en GitHub → recién entonces intentar.

## Fuentes oficiales y externas verificadas

1. **Fiverr Help Center — Creating a Gig** (help.fiverr.com/hc/en-us/articles/360010451397)
   - El error `"This option is no longer supported"` al elegir delivery time es conocido.
   - Cura oficial: limpiar caché y recargar; si persiste, probar otro navegador.
   - Fix rápido general: hard refresh (Ctrl/Cmd+Shift+R), desactivar bloqueadores de
     anuncios/scripts, VPN/proxies; probar incognito u otro navegador/dispositivo.
   - Creación de gigs solo en desktop (no móvil/tablet/app).
   - Paso 2 Scope & pricing: cada paquete exige delivery time (días), nº de revisiones
     (mín. 1), precio USD (mínimo $5; nuestra escalera 10/35/75 está por encima).

2. **Fiverr Help Center — Creating and managing Gig packages** (360010559138)
   - Flujo: tab Pricing → activar 3 Packages → nombre/descripción/precio/delivery por
     paquete → Save. Categorías estandarizadas pueden exigir mínimos (no es nuestro caso:
     Programming & Tech / Other, sin mínimo especial aplicable a auditoría n8n).

3. **Reddit r/Fiverr** — reportes 2021, 2023, 2024 y 2025 del mismo síntoma:
   - 2025-06-24: "unable to set a delivery time... no longer supported" → respuesta: limpiar caché.
   - 2024-03-05: al continuar, la página vuelve arriba con "!" sobre el delivery elegido
     (todas las opciones inválidas) → ocurre en móvil/tablet; en desktop Chrome funciona.
   - 2023-03-21: mismo error en iPad/móvil; en Chrome desktop OK.

## Hallazgo técnico propio (diagnóstico en vivo, dic-2026)

- Al abrir el contenedor `.pkg-duration-input`, Fiverr monta la lista **anidada dentro
  del mismo contenedor** como botones `<button>` con texto `"N days Delivery"`
  (1 day Delivery, 2 days Delivery, … 90 days Delivery).
- Los probes anteriores filtraban por `offsetParent !== null` o por elementos hoja con
  regex `/^\d+\s*days?$/` sobre el texto completo: el texto real es "2 days Delivery",
  por eso los probes daban vacío aunque la lista SÍ estaba abierta.
- **Error de método propio corregido:** al no cerrar la lista de Basic, quedaron 3 listas
  abiertas simultáneas en el DOM (todas con botones idénticos). Elegir `cand[0]` siempre
  caía en la primera lista → Standard/Premium parecían no cambiar. La selección debe ser
  **scoped**: buscar botones solo dentro del contenedor abierto.
- Escape y clic en body NO cierran estas listas. La única limpieza confiable es recargar
  la página (lo guardado persiste en servidor) y trabajar UNA lista por vez.

## Plan de reintento (método corregido)

1. Hard reload de la tab Pricing (equivalente a Ctrl+Shift+R vía navigate).
2. SCROLL a la fila Delivery Time (render perezoso: los contenedores montan al entrar
   en viewport).
3. Abrir UN contenedor vacío ("Delivery Time") con secuencia puntero sobre el
   contenedor y su span interno.
4. Esperar y verificar lista abierta **dentro de ese contenedor** (botones
   "N days Delivery" descendientes con rect visible).
5. Elegir opción scoped a ese contenedor (Basic=2, Standard=3, Premium=5).
6. Verificar que el trigger cambió de texto; recargar si quedan listas abiertas antes
   del siguiente paquete.
7. Revisions: mismo procedimiento (botones tipo "Unlimited revisions"/"N revisions";
   primero PROBEAR el texto real antes de elegir: Basic=1, Standard=2, Premium=3).
8. Save & Continue y leer errores de validación puntuales (snapshot).

## Valores objetivo

| Paquete | Delivery | Revisions | Precio |
|---|---|---|---|
| Basic (Single-Issue Diagnosis) | 2 days | 1 | USD 10 |
| Standard (Full Workflow Triage) | 3 days | 2 | USD 35 |
| Premium (Extended Audit + Re-test) | 5 days | 3 | USD 75 |

Estado previo guardado en servidor: título, categoría Programming & Tech/Other,
5 tags, nombres/descripciones/precios de paquetes. Pendiente: Delivery+Revisions,
luego Description/FAQ, Requirements, Gallery. Publish = clic final del usuario.

## Resultado del reintento 2026-12-13 (mismo día, tras documentar en GitHub)

- Se aplicó reload con `ignoreCache` (equivalente a hard-refresh oficial).
- Fiverr respondió la página anti-bot **"It needs a human touch" / "Prueba que no eres
  un robot" (ERRCODE PXCR10002539)**: el captcha humano lo debe completar el usuario
  en su pestaña (ya quedó enfocada). No se insiste en bucle ni se evade el control.
- Lecciones nuevas agregadas a `tools/browser_tricks.js` v1.1.0:
  - `pickScoped(contenedor, texto)`: elige la opción SOLO dentro del contenedor abierto
    y aborta si hay más de una lista con esa opción abierta en el DOM.
  - `firstUnsetDelivery()`: primer contenedor aún en "Delivery Time" (sin depender de
    índices, que se corren al abrir listas).
  - Preferir `navigate` normal antes que `reload ignoreCache` en Fiverr (el hard-reload
    disparó PX en esta sesión; si la página ya carga, no forzar caché).
- Próximo paso (tras que el usuario pase el captcha): navigate a la tab Pricing de
  organic (sin reload forzado), una lista por vez con pickScoped, verificar cada
  trigger, luego Revisions con el mismo método (probe de texto real primero).
