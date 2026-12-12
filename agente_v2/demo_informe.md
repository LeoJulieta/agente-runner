# Informe de auditoria - workflow n8n

| Campo | Valor |
|---|---|
| Producto | auditoria-n8n v1.0.0 |
| Generado | 2026-12-12 16:55:01 |
| Workflow | `C:\Users\Usuario\Documents\Proyecto predeterminado\fractal-film\out\producto_auditoria_n8n\ejemplo_workflow.json` |
| Nombre interno | Demo - Captura de leads con defectos intencionales |
| SHA-256 input | `ef0e18b0d6e475199096f44c765bfe06bf20d1578d9bad37ee8c1aa30781e5ec` |
| Nodos | 9 |
| Conexiones | 9 totales / 7 validas / 2 rotas |

## Resumen

- A06 (estructura/conexiones/credenciales/riesgos): 13 hallazgos (CRITICO 2 / ALERTA 11 / INFO 0)
- A07 (expresiones y nodos Code): 6 hallazgos (expresiones=5 en 5 nodos, nodos Code=1, riesgos Code=4)
- **TOTAL: 19 hallazgos**

## Hallazgos A06 (estructura)

### [CRITICO] A06-CNX-002 - Conexion rota: destino inexistente

- **Evidencia**: `connections['Set Normalizar']['main'][0] -> 'Nodo Inexistente'`
- **Detalle**: El destino no existe entre los 9 nodos del workflow; la rama se pierde en ejecucion.
- **Correccion sugerida**: Reconectar la rama a un nodo existente o crear el nodo destino antes de activar el workflow.

### [CRITICO] A06-CNX-001 - Conexion con origen inexistente

- **Evidencia**: `connections['Nodo Fantasma']`
- **Detalle**: La clave de origen no coincide con ningun nodo del workflow (nodos: 9).
- **Correccion sugerida**: Eliminar la clave de origen huerfana en 'connections' o renombrar la conexion al nodo real.

### [ALERTA] A06-NODO-002 - Rama sin salida

- **Evidencia**: `nodo 'Slack Notificar' (id=wf8, type=n8n-nodes-base.slack) <- HTTP Request Notificar`
- **Detalle**: Recibe datos pero no tiene conexion de salida: el flujo termina ahi de forma no declarada.
- **Correccion sugerida**: Anadir el nodo de salida que falta o marcar la rama como terminal de forma intencional.

### [ALERTA] A06-NODO-001 - Nodo huerfano (sin entrada ni salida)

- **Evidencia**: `nodo 'Nodo Huerfano Olvidado' (id=wf9, type=n8n-nodes-base.set)`
- **Detalle**: Ninguna conexion valida apunta a este nodo ni sale de el: nunca se ejecuta.
- **Correccion sugerida**: Conectar el nodo huerfano al flujo o borrarlo; un nodo sin entrada nunca se ejecuta.

### [ALERTA] A06-CRED-002 - Nodo sin credencial configurada

- **Evidencia**: `nodo 'Google Sheets Append' (id=wf3, type=n8n-nodes-base.googleSheets)`
- **Detalle**: El tipo de nodo requiere autenticacion y no declara bloque 'credentials'.
- **Correccion sugerida**: Configurar la credencial del nodo; sin ella el nodo falla en ejecucion real.

### [ALERTA] A06-CRED-001 - Credencial placeholder

- **Evidencia**: `nodo 'Gmail Enviar' credentials.gmailApi.id='reemplazar_con_tu_credencial' name='Cuenta Gmail (pendiente)'`
- **Detalle**: La credencial esta sin configurar (marcador de plantilla): el nodo falla en produccion.
- **Correccion sugerida**: Asignar la credencial real (no placeholder) en el editor de n8n antes de activar.

### [ALERTA] A06-CRED-002 - Nodo sin credencial configurada

- **Evidencia**: `nodo 'OpenAI Clasificar' (id=wf6, type=n8n-nodes-base.openai)`
- **Detalle**: El tipo de nodo requiere autenticacion y no declara bloque 'credentials'.
- **Correccion sugerida**: Configurar la credencial del nodo; sin ella el nodo falla en ejecucion real.

### [ALERTA] A06-CRED-003 - Posible API key en texto plano

- **Evidencia**: `nodo 'OpenAI Clasificar' parameters`
- **Detalle**: El JSON contiene un valor con forma de API key (sk-...); quedaria expuesto al compartir el export.
- **Correccion sugerida**: Quitar la clave del JSON y usar una credencial de n8n; rotar la clave expuesta.

### [ALERTA] A06-CRED-002 - Nodo sin credencial configurada

- **Evidencia**: `nodo 'HTTP Request Notificar' (id=wf7, type=n8n-nodes-base.httpRequest)`
- **Detalle**: El tipo de nodo requiere autenticacion y no declara bloque 'credentials'.
- **Correccion sugerida**: Configurar la credencial del nodo; sin ella el nodo falla en ejecucion real.

### [ALERTA] A06-CRED-002 - Nodo sin credencial configurada

- **Evidencia**: `nodo 'Slack Notificar' (id=wf8, type=n8n-nodes-base.slack)`
- **Detalle**: El tipo de nodo requiere autenticacion y no declara bloque 'credentials'.
- **Correccion sugerida**: Configurar la credencial del nodo; sin ella el nodo falla en ejecucion real.

### [ALERTA] A06-RETRY-001 - Reintento con riesgo de duplicacion

- **Evidencia**: `nodo 'Webhook Entrada' (id=wf1, type=n8n-nodes-base.webhook) retryOnFail=true maxTries=5 waitBetweenTries=2000`
- **Detalle**: Un fallo parcial puede repetir efectos ya aplicados (envio, cobro, escritura); backoff sin clave de idempotencia agrava el riesgo.
- **Correccion sugerida**: Reducir maxTries a 1-2 y limitar el reintento a operaciones idempotentes.

### [ALERTA] A06-RETRY-002 - Webhook con respuesta y reintento

- **Evidencia**: `nodo 'Webhook Entrada' responseMode=onReceived retryOnFail=true maxTries=5`
- **Detalle**: Si el cliente reintenta el POST, se crean ejecuciones duplicadas del mismo evento.
- **Correccion sugerida**: Usar responseMode 'lastNode' o una clave de idempotencia para evitar duplicados.

### [ALERTA] A06-LLM-001 - Nodo LLM sin modelo explicito

- **Evidencia**: `nodo 'OpenAI Clasificar' (id=wf6, type=n8n-nodes-base.openai)`
- **Detalle**: No declara 'model': el nodo depende del valor por defecto del nodo/credencial.
- **Correccion sugerida**: Fijar modelo y maxTokens explicitos para controlar costo y latencia.

## Hallazgos A07 (expresiones y nodos Code)

### [CRITICO] A07-CODE-001 - Nodo Code con riesgos detectados

- **Evidencia**: `nodo 'Code Limpiar' (id=wf4, type=n8n-nodes-base.code)`
- **Detalle**: 4 riesgo(s): usa require(), accede a variables de entorno/global, realiza llamadas HTTP, contiene expresiones ={{...}} dentro del código
- **Correccion sugerida**: Revisar críticamente antes de activar: múltiples vectores de riesgo.

### [INFO] A07-EXPR-001 - Nodo con expresiones dinámicas ={{...}}

- **Evidencia**: `nodo 'Set Normalizar' (id=wf2, type=n8n-nodes-base.set)`
- **Detalle**: 1 expresión(es) dinámica(s) detectada(s) en parámetros.
- **Correccion sugerida**: Revisar que las expresiones no expongan datos sensibles ni realicen lógica no intencionada.

### [INFO] A07-EXPR-001 - Nodo con expresiones dinámicas ={{...}}

- **Evidencia**: `nodo 'Code Limpiar' (id=wf4, type=n8n-nodes-base.code)`
- **Detalle**: 1 expresión(es) dinámica(s) detectada(s) en parámetros.
- **Correccion sugerida**: Revisar que las expresiones no expongan datos sensibles ni realicen lógica no intencionada.

### [INFO] A07-EXPR-001 - Nodo con expresiones dinámicas ={{...}}

- **Evidencia**: `nodo 'Gmail Enviar' (id=wf5, type=n8n-nodes-base.gmail)`
- **Detalle**: 1 expresión(es) dinámica(s) detectada(s) en parámetros.
- **Correccion sugerida**: Revisar que las expresiones no expongan datos sensibles ni realicen lógica no intencionada.

### [INFO] A07-EXPR-001 - Nodo con expresiones dinámicas ={{...}}

- **Evidencia**: `nodo 'OpenAI Clasificar' (id=wf6, type=n8n-nodes-base.openai)`
- **Detalle**: 1 expresión(es) dinámica(s) detectada(s) en parámetros.
- **Correccion sugerida**: Revisar que las expresiones no expongan datos sensibles ni realicen lógica no intencionada.

### [INFO] A07-EXPR-001 - Nodo con expresiones dinámicas ={{...}}

- **Evidencia**: `nodo 'HTTP Request Notificar' (id=wf7, type=n8n-nodes-base.httpRequest)`
- **Detalle**: 1 expresión(es) dinámica(s) detectada(s) en parámetros.
- **Correccion sugerida**: Revisar que las expresiones no expongan datos sensibles ni realicen lógica no intencionada.

## Limites

- Analisis **estatico** del JSON: no ejecuta el workflow, no contacta n8n,
  no usa credenciales y no modifica el archivo original.
- No valida credenciales reales, recursos externos ni comportamiento en ejecucion.

---
Generado por `ejecutar_auditoria.py` (A06 v1.0.0 + A07 v1.1.0). Costo USD 0.
