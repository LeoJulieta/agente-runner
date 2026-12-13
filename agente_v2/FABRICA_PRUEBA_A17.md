# Fabrica autonoma - ciclo completo A17 (prueba de agente real)

Fecha: 2026-12-13. Raiz: `C:\Users\Usuario\Documents\Proyecto predeterminado\fractal-film`
Herramienta creada: `agente_v2\tools\a17_verificador_catalogo.py`
Patron seguido: `a16_cierre_protocolo.py` (creada por A15 y completada con logica real).
Costo USD 0. Solo stdlib.

## 1. Necesidad detectada (sin duplicar)

El catalogo guarda el `sha256` de cada herramienta pero nada verificaba que el archivo siguiera coincidiendo: un cambio silencioso (edicion, fin de linea, corrupcion) quedaba indetectado.
A17 recalcula el hash de cada entrada y reporta OK/DRIFT/MISSING con exit 0/1, sin duplicar a A15 (que crea y registra herramientas) ni a ningun validador existente (revision de `agente_v2\tools\` y del catalogo antes de crear).

Verificacion previa de linea base: las 11 entradas existentes daban OK (sin drift) antes de iniciar.

## 2. Creacion con la fabrica (A15)

A15 creo el stub con su plantilla segura, corrio su smoke (`py_compile` + `--demo` + `--test`) y registro la entrada en el catalogo. No sobrescribio nada (A15 rechaza nombres ya existentes).

## 3. Logica real completada en a17

- Lee `agente_v2\CATALOGO_HERRAMIENTAS.json` (o `--catalogo <ruta>` para pruebas aisladas).
- Para cada entrada recalcula el SHA-256 del archivo real (resolviendo `agente_v2/tools/...` desde la raiz del proyecto, o `--base`) y compara contra el hash registrado.
- Sin argumentos / `--demo`: verifica el catalogo real y reporta por herramienta (`OK | DRIFT | MISSING`) mas el resumen `total/ok/drift/missing/veredicto`.
- `--test`: crea un caso temporal aislado (fuera del proyecto) y exige, via subprocesos, limpio = exit 0, drift intencional = exit 1 y `DRIFT` en salida, faltante = exit 1 y `MISSING` en salida, y regresion limpia = exit 0.
- Salida segura para consola Windows: prints ASCII via `safe()` (cp1252, sin acentos problematicos).
- Exit 0 si todo coincide; exit 1 si hay drift, archivo faltante o error de lectura del catalogo. Nunca modifica el catalogo ni los archivos verificados.

## 4. Comandos exactos ejecutados

Todos desde la raiz del proyecto (salvo nota), en PowerShell:

```powershell
python agente_v2\tools\a15_fabrica_herramientas.py --crear a17_verificador_catalogo --proposito "Verifica integridad del catalogo: compara sha256 registrado vs archivo real y reporta drift"
python -m py_compile agente_v2\tools\a17_verificador_catalogo.py
python agente_v2\tools\a17_verificador_catalogo.py --test
python agente_v2\tools\a17_verificador_catalogo.py --demo
python agente_v2\tools\a15_fabrica_herramientas.py --listar
# Caso negativo manual: copia del catalogo alterada SOLO en temp (sha de a06 a ceros)
python -c "import json,os; os.makedirs(r'C:\Users\Usuario\AppData\Local\Temp\opencode\a17_neg',exist_ok=True); cat=json.load(open(r'agente_v2\CATALOGO_HERRAMIENTAS.json',encoding='utf-8')); [e.update({'sha256':'0'*64}) for e in cat if e['name']=='a06_analizador_n8n']; json.dump(cat,open(r'C:\Users\Usuario\AppData\Local\Temp\opencode\a17_neg\CATALOGO_copia.json','w',encoding='utf-8'),indent=1); print(r'C:\Users\Usuario\AppData\Local\Temp\opencode\a17_neg\CATALOGO_copia.json')"
python agente_v2\tools\a17_verificador_catalogo.py --catalogo 'C:\Users\Usuario\AppData\Local\Temp\opencode\a17_neg\CATALOGO_copia.json' --base 'C:\Users\Usuario\Documents\Proyecto predeterminado\fractal-film'
# Re-verificacion final tras actualizar el catalogo
python -m py_compile agente_v2\tools\a17_verificador_catalogo.py
python agente_v2\tools\a17_verificador_catalogo.py --demo
python agente_v2\tools\a17_verificador_catalogo.py --test
python agente_v2\tools\a15_fabrica_herramientas.py --listar
```

## 5. Pruebas y resultados (salidas clave)

| # | Prueba | Resultado | Evidencia |
|---|--------|-----------|-----------|
| 1 | A15 crea a17 (stub + smoke fabrica) | OK | `CREADA ...a17_verificador_catalogo.py smoke_ok=True` |
| 2 | `py_compile` a17 (inicial y final) | OK | `PY_COMPILE_EXIT=0` / `PY_COMPILE_FINAL_EXIT=0` |
| 3 | `a17 --test` (limpio/drift/faltante/regresion, en temp) | OK | `TEST OK a17_verificador_catalogo: limpio=0 drift=1 missing=1 regresion=0`, exit 0 |
| 4 | `a17 --demo` INTERINA (antes de actualizar catalogo) | DRIFT esperado | `total=12 ok=11 drift=1 veredicto=DRIFT`, solo a17 (`esperado=75c27a32c962 actual=82c09968ad30`), exit 1 |
| 5 | `a17 --demo` FINAL (catalogo actualizado) | OK | `total=12 ok=12 drift=0 missing=0 veredicto=OK`, exit 0 |
| 6 | Caso negativo manual (copia temp con sha a06 alterado a `000...`) | OK (detectado) | `a06_analizador_n8n \| DRIFT esperado=000000000000 actual=019e467ee942`, `veredicto=DRIFT`, exit 1. El catalogo real no se toco (demo final sigue 12/12) |
| 7 | Regresion `a15 --listar` | OK | Lista las 12 herramientas (incl. a17 `smoke=True`), `A15_LISTAR_EXIT=0` |

Incidencias menores, corregidas sin bucle:

- Primer intento del caso negativo sin comillas: fallo de quoting de PowerShell por el espacio en `Proyecto predeterminado` (argparse exit 2). Corregido entrecomillando `--catalogo` y `--base`; recien entonces se obtuvo el exit 1 por drift de la prueba 6.
- Primer intento de edicion del catalogo: fallo por indentacion (3 espacios vs los 2 reales del JSON con `indent=1`). Se verifico la indentacion real y se edito correctamente.

## 6. Hashes antes / despues

| Artefacto | Antes | Despues |
|-----------|-------|---------|
| `a17_verificador_catalogo.py` | `75c27a32c96227c752e6f82e355e6bcd4532ddb84b4c50f94e697bb66a1162b1` (stub de fabrica) | `82c09968ad30f95de21e8613036c925fc48586c71418e0b35d9d3497a215dcf8` (logica real) |
| `CATALOGO_HERRAMIENTAS.json` (archivo completo) | - | `0fe3fcd620c8a3ab5900fab56acee732b3f154355a8307c0328855f9a152ebef` |

Entrada a17 en el catalogo tras el cierre: `purpose` real (con `OK/DRIFT/MISSING, exit 0/1`), `sha256` = hash final de arriba, `smoke_ok=true` (solo tras pasar `--test` y `--demo` final), `created=2026-12-13`. Las demas 11 entradas quedaron intactas.

## 7. Condiciones de parada respetadas

- Sin `git push`: no se ejecuto ningun comando git de publicacion.
- Sin secretos: no se leyo `.env`, no se usaron claves ni credenciales de ningun servicio.
- Sin publicacion ni cuentas: nada fue publicado; el caso negativo vivio solo en una copia temporal bajo `%TEMP%\opencode\a17_neg\` (borrada al terminar) y `--test` en temporales del sistema.
- Sin gasto: costo USD 0, solo stdlib (`argparse/hashlib/json/os/subprocess/sys/tempfile`).
- Sin sobrescribir herramientas existentes: A17 es archivo nuevo creado por A15; A06-A16 y demas intactos (la demo final 12/12 lo confirma).

## 8. Reutilizacion

```powershell
python agente_v2\tools\a17_verificador_catalogo.py            # verifica el catalogo real (exit 0/1)
python agente_v2\tools\a17_verificador_catalogo.py --demo     # idem, etiqueta DEMO
python agente_v2\tools\a17_verificador_catalogo.py --test     # pruebas aisladas en temp
python agente_v2\tools\a17_verificador_catalogo.py --catalogo <ruta> --base <raiz>
```
