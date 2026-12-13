# Oferta Fiverr — Auditoría de workflows n8n (agente_v2)

Escalera comercial según directiva ChatGPT 2026-12-12 (prioridad: primera venta,
reutilizando la infraestructura existente A06/A07/A08 — sin soluciones paralelas).
**Diagnóstico solamente**: no se prometen reparaciones productivas ni ejecución
en producción. Costo de producción USD 0 (herramientas propias verificadas).

## Títulos sugeridos para el gig (copiar/adaptar en Fiverr)
1. *I will audit your n8n workflow JSON and find broken connections and risky nodes*
2. *Static n8n workflow audit: broken paths, orphan nodes, risky Code expressions*
3. *n8n workflow triage report with severity-ranked findings and fix guidance*

## Paquetes

### BASIC — USD 10 · Diagnóstico de un fallo concreto
- **Entregable**: informe corto (Markdown) sobre **1 foco** a elegir:
  conexiones rotas *o* un nodo problemático indicado por el cliente.
- **Incluye**: hallazgos del foco con evidencia (nodo/conexión exacta),
  severidad, causa probable y recomendación de reparación.
- **Tiempo**: 2 días. **Revisiones**: 1.
- **Límites**: 1 workflow (≤ 30 nodos), 1 foco, análisis estático de JSON exportado.
- **Aceptación**: informe entregado con evidencia reproducible por código de hallazgo.

### STANDARD — USD 35 · Triage completo de un workflow
- **Entregable**: informe completo A06+A07 (estructura, conexiones, nodos huérfanos,
  ramas sin salida, credenciales placeholder, expresiones `={{...}}` y nodos Code
  con riesgos `require`/`process.env`/HTTP).
- **Incluye**: tabla de hallazgos por severidad (CRÍTICO/ALERTA/INFO) con
  evidencia y recomendación por hallazgo + lista priorizada de arreglo.
- **Tiempo**: 3 días. **Revisiones**: 2.
- **Límites**: 1 workflow (≤ 100 nodos). Sin ejecución ni acceso a cuentas.
- **Aceptación**: informe + receipt con hashes del JSON analizado.

### PREMIUM — USD 75 · Diagnóstico ampliado con pruebas reproducibles
- **Entregable**: todo STANDARD + **re-auditoría de verificación**: el cliente
  aplica correcciones y se repite el análisis entregando antes/después con
  métricas (precisión/recall del benchmark A08 como referencia de método).
  La re-verificación se realiza sobre el nuevo JSON exportado y entregado por
  el comprador: no implica acceder a su cuenta, ejecutar workflows ni verificar
  entornos productivos.
- **Incluye**: informe comparativo, casos de regresión sugeridos, sesión de
  preguntas por mensaje (asincrónica).
- **Tiempo**: 5 días. **Revisiones**: 3.
- **Límites**: 1 workflow (≤ 100 nodos), 1 ciclo de re-verificación.
- **Aceptación**: informe final con delta cuantificado de hallazgos.

## Qué necesita enviar el cliente (guía de anonimización)
1. Exportar el workflow: n8n → menú del workflow → **Download** (JSON).
2. Borrar/reemplazar secretos: claves API, tokens, contraseñas, emails reales,
   URLs internas con credenciales → reemplazar por `***` o texto genérico.
   (El auditor solo necesita estructura y expresiones; los valores no se usan.)
3. Adjuntar 2-3 frases: qué debería hacer el workflow y qué falla hoy.

## Límites generales (declarados en el gig)
- Análisis **estático** del JSON: no se ejecuta el workflow ni se accede a cuentas.
- **Revisiones**: cubren aclaraciones o correcciones del informe dentro del
  alcance contratado; no son auditorías ilimitadas de nuevos workflows o nuevas versiones.
- Sin credenciales, sin acceso a producción, **sin reparaciones productivas**:
  se entrega diagnóstico + guía de arreglo para que el cliente (o su dev) repare.
- n8n no se instala en el proceso: el análisis no lo requiere.
- Lo que no se cubre: lógica de negocio interna de nodos HTTP/LLM más allá de
  riesgos estructurales y de código visibles en el JSON.

## Evidencia del método (para la galería del gig)
- Demo real: workflow sintético de 9 nodos con 2 conexiones rotas →
  **19 hallazgos** (2 CRÍTICOS, 11 ALERTAS de estructura; 6 de expresiones/Code).
- Motor: misma infraestructura que corre autónomamente cada 4 hs en GitHub
  Actions (identificable en el perfil cuando el cliente lo pida).
- Cada entrega incluye receipt con SHA-256 del archivo analizado.

## FAQ
- **¿Necesitás n8n instalado?** No. Solo el JSON exportado.
- **¿Pueden ver mis datos?** Solo lo que incluyas en el JSON; la guía de
  anonimización de arriba elimina secretos antes de enviar.
- **¿Reparan el workflow?** No en estos paquetes: entregamos diagnóstico con
  recomendaciones precisas por hallazgo (eso mantiene precio y plazo).
- **¿Qué formatos entregan?** Informe Markdown (+ JSON de hallazgos en STANDARD/PREMIUM).

## Proceso de entrega (reutiliza agente_v2 tal cual)
1. Cliente envía JSON anonimizado → se deposita en `inbox_workflows/`.
2. El tick programado (o corrida manual `--auditar`) ejecuta A06+A07.
3. Se entrega informe + receipt; PREMIUM agrega ciclo de re-verificación A08.
4. Cada entrega queda registrada con hashes (trazabilidad tipo M-xx).
