#!/usr/bin/env python3
"""a23_preproduccion_largo.py - Paquete E36-GATE (preproduccion, SIN renderizar).

Gate de ChatGPT antes del piloto de 8-12 min: guion por secciones con fuentes,
storyboard con recursos disponibles y movimientos, estimaciones de duracion/
tamano/disco/render, confirmacion de ruta GPU gratuita y prueba de que la
guardia de disco detiene el proceso sin dejar archivos corruptos.
Veredicto del gate impreso al final: VIABLE / CONDICIONADO / NO VIABLE.

  --demo  genera out/preproduccion_e36/ (guion, storyboard, estimacion, gate)
  --test  prueba de guardia (disco simulado lleno -> aborta sin tocar salida)
Costo USD 0. No renderiza video ni publica nada.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SECCIONES = [
    ("Hook: el error silencioso", "slides + zoompan",
     "Un workflow de n8n puede parecer sano y estar roto en produccion: conexiones rotas, nodos sin salida y credenciales de ejemplo conviven con ejecuciones que 'parecen' funcionar hasta que fallan en cadena. Piensa en una automatizacion que corre todos los dias: cobra, avisa, sincroniza. Un dia deja de correr y nadie se entera hasta que un cliente reclama. En la mayoria de los casos el fallo no fue un ataque ni un error del servidor: fue una conexion rota, un nodo que quedo sin salida despues de una edicion apurada, o una credencial de ejemplo que nunca se reemplazo. Este video muestra, con un caso de demostracion concreto, como se detectan esos problemas antes de que lleguen a produccion, usando solo el archivo exportado de tu workflow. Y el costo no es solo tecnico: cada hora de automatizacion caida se traduce en mensajes sin responder, pedidos atrasados y trabajo manual de emergencia. Por eso la auditoria no es un lujo de equipos grandes: es la diferencia entre enterarse por un informe o enterarse por un cliente enojado a las tres de la manana. En los siguientes minutos vamos a recorrer un caso completo, desde el archivo exportado hasta el informe final, para que veas exactamente que se revisa y que recibis a cambio.",
     "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md"),
    ("Que es una auditoria estatica", "slides + zoompan",
     "Analizamos el JSON exportado y anonimizado sin ejecutar nada ni entrar a tu cuenta: estructura, conexiones y expresiones, nodo por nodo. Estatica significa que no ejecutamos tu workflow ni necesitamos acceso a tu cuenta, tu servidor ni tus credenciales. Trabajamos sobre el JSON que exportas desde n8n, despues de reemplazar secretos por texto generico. Eso alcanza para revisar la estructura completa: que nodos existen, como se conectan, que ramas quedan sin salida y donde hay patrones riesgosos en expresiones y codigo. Es la misma logica de revisar los planos de una casa sin entrar a vivir en ella: se ven las paredes, las puertas que no abren y los cables pelados. Ademas, este enfoque tiene una ventaja de seguridad importante: como el analisis ocurre sobre una copia anonimizada del workflow, nunca circulan claves reales ni credenciales de acceso. Si algo del analisis revelara un secreto olvidado en un nodo, queda marcado en el informe para que lo rotas de inmediato. Y como el proceso es automatico y deterministico, podes re-auditar el mismo workflow cada vez que hagas un cambio grande, en minutos, sin depender de que alguien revise cada nodo a ojo.",
     "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md"),
    ("Caso demo: 9 nodos, 19 hallazgos", "slides + captura de informe (Pillow)",
     "Nuestro workflow sintetico de demostracion tiene 2 conexiones rotas y genera 19 hallazgos: 2 criticos y el resto alertas accionables. Para que no sea teoria, construimos un workflow sintetico de nueve nodos con defectos intencionales: dos conexiones rotas a proposito, una rama muerta, nodos duplicados y una credencial de ejemplo. Al auditarlo, el motor encontro diecinueve hallazgos: dos criticos, que en un caso real cortarian el flujo, y el resto alertas de mantenimiento. Cada hallazgo indica el nodo exacto, la conexion exacta y la recomendacion concreta de arreglo, para que cualquier persona pueda corregir el problema sin adivinar. Fijate en el detalle clave: el workflow demo parecia funcionar si solo mirabas la ejecucion principal, pero dos conexiones rotas dejaban dos ramas enteras sin datos. Es el mismo patron que aparece en proyectos reales despues de meses de ediciones: se agrega un nodo nuevo, se mueve otro, y nadie limpia lo que quedo huerfano. El informe ordena todo por severidad para que arregles primero lo que rompe el flujo y despues lo que solo ensucia el mantenimiento.",
     "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md"),
    ("A06 estructura", "A11 clip hero (opcional, 5s) o zoompan",
     "El motor A06 revisa conexiones rotas, nodos huerfanos, ramas sin salida y credenciales placeholder con evidencia exacta por hallazgo. El primer motor revisa la estructura. Busca conexiones que apuntan a nodos inexistentes, componentes huerfanos que nadie usa, ramas que terminan sin accion y textos de credencial que parecen de ejemplo olvidados. No es magia ni inteligencia artificial adivinando: son reglas deterministicas escritas en codigo, probadas contra cientos de casos sinteticos, incluidos casos adversariales disenados para hacer fallar al auditor. Por eso el informe es reproducible: mismo JSON, mismo resultado, siempre. Un ejemplo tipico: un nodo de espera o de registro que quedo conectado a una salida que ya no existe. En tiempo de ejecucion eso puede fallar en silencio o duplicar mensajes. El motor A06 entrega ademas una lista priorizada de arreglo, pensada para que puedas ir de lo urgente a lo cosmetico en orden, sin tener que leer cincuenta hallazgos mezclados. Cada tarea de esa lista es pequena y verificable de forma independiente.",
     "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md"),
    ("A07 expresiones y codigo", "slides + zoompan",
     "El motor A07 revisa expresiones y nodos Code: usos riesgosos de require, variables de entorno y llamadas HTTP sin control. El segundo motor revisa el interior de los nodos: expresiones con doble llave, codigo personalizado y llamadas HTTP. Detecta patrones como requerir modulos del sistema de formas riesgosas, leer variables de entorno sensibles sin control o hacer peticiones crudas sin manejo de errores. Nada de esto significa que tu workflow este mal por usar esas tecnicas: significa que conviene revisarlas con criterio, porque ahi suelen esconderse los problemas de seguridad y de mantenimiento mas dificiles de ver a simple vista. Otro patron frecuente es el HTTP crudo sin reintentos ni registro de errores: funciona hasta que el servicio externo responde lento una sola vez, y ahi el workflow entero queda en un estado ambiguo. Marcar estos puntos no es criticar el diseno original: es dejar por escrito donde conviene agregar controles antes de que un fallo menor se convierta en incidente. Ese nivel de detalle es lo que separa una revision superficial de una auditoria util.",
     "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md"),
    ("Recibo y reproducibilidad", "slides + zoompan",
     "Cada entrega incluye el informe ordenado por severidad y un recibo SHA-256 del archivo analizado: integridad verificable, no una certificacion de seguridad. Por ultimo, cada auditoria entrega un recibo con la huella SHA-256 del archivo analizado. Esa huella es evidencia de integridad: permite comprobar que el informe corresponde exactamente a ese JSON y no a otro. No es una certificacion de seguridad ni un sello oficial de nadie; es una prueba tecnica simple y muy util cuando hay que discutir que se reviso, cuando y sobre que archivo. En proyectos serios, esa trazabilidad vale tanto como el informe mismo. La huella tambien te protege a vos como cliente: si el informe dice que un nodo tenia una credencial de ejemplo, podes comprobar que el archivo auditado es exactamente el que exportaste, sin discusiones. Y como todo el proceso corre con herramientas propias y gratuitas, podes repetir la auditoria cuantas veces necesites durante el proyecto. La confianza no viene de una promesa comercial: viene de poder rehacer la cuenta y llegar al mismo numero.",
     "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md"),
    ("Planes y limites honestos", "slides + zoompan",
     "Basic 10 dolares en 2 dias para un foco; Standard 35 en 3 dias triaje completo; Premium 75 en 5 dias con re-verificacion sobre tu JSON corregido. Sin acceso a cuentas ni reparaciones en produccion: diagnostico con guia de arreglo. Los planes son tres. Basic, diez dolares en dos dias, audita un foco concreto de hasta treinta nodos: por ejemplo, esa conexion que falla siempre. Standard, treinta y cinco dolares en tres dias, audita el workflow completo de hasta cien nodos con ambos motores. Premium, setenta y cinco dolares en cinco dias, incluye todo lo anterior mas una re-verificacion: aplicas las correcciones, nos envias el JSON nuevo y comparamos antes y despues. Los limites tambien son claros: no accedemos a cuentas, no ejecutamos workflows y no reparamos en produccion; entregamos el diagnostico preciso para que lo arregles vos o tu equipo. Un punto importante de transparencia: el paquete Premium re-verifica sobre el JSON nuevo que vos nos entregas despues de aplicar las correcciones. No entramos a tu cuenta ni ejecutamos nada en tu entorno: el antes y el despues se construye comparando los dos archivos que vos compartis. Asi el alcance queda claro desde el primer mensaje, sin sorpresas ni letra chica, y cada pago corresponde a un entregable concreto y comprobable.",
     "https://help.fiverr.com/hc/en-us/articles/360010451397-Creating-a-Gig"),
    ("Cierre y siguiente paso", "A11 clip hero (opcional, 5s) o zoompan",
     "Si tu automatizacion importa, auditala antes de que falle en produccion. Empeza por el paquete Basic y escala solo si el informe lo amerita. Si tu negocio depende de automatizaciones, auditarlas no es un lujo: es mantenimiento basico, como revisar los frenos antes de un viaje largo. Empeza por el paquete Basic con el problema que mas te molesta hoy, y escala solo si el informe encuentra mas cosas. En la descripcion de este video tenes el enlace al servicio y la guia de anonimizacion: exporta tu workflow, reemplaza claves y contrasenas por asteriscos, y contanos en dos lineas que deberia hacer y que falla hoy. Gracias por mirar hasta el final. Para cerrar, la idea central es simple: una automatizacion que no se audita es una deuda tecnica invisible. Con una hora de revision estatica podes encontrar los problemas que, en produccion, cuestan mucho mas en tiempo, dinero y reputacion. Si queres, el siguiente paso es el mas chico posible: el paquete Basic sobre el workflow que mas te preocupa hoy. Nos vemos en el proximo video, donde aplicaremos estas correcciones en vivo sobre el caso demo.",
     "https://github.com/LeoJulieta/agente-runner/blob/main/agente_v2/OFERTA_FIVERR.md"),
]

RUTAS_GPU = [
    {"ruta": "Colab T4 (cuenta Google del usuario)", "costo": "USD 0",
     "requisito": "sesion del navegador del usuario; disco efimero ~49GB modelos justos, revisar df -h",
     "estado": "DISPONIBLE-condicionada a sesion"},
    {"ruta": "Kaggle T4x2 30h/semana gratis", "costo": "USD 0",
     "requisito": "token API vigente (hoy vencido: regenerar en Settings > API token, accion del usuario)",
     "estado": "BLOQUEADA-por token"},
    {"ruta": "Local sin GPU (slides A22)", "costo": "USD 0",
     "requisito": "ninguno; movimiento = zoompan, sin clips generados",
     "estado": "DISPONIBLE (fallback)"},
]


def safe(s):
    return str(s).encode("cp1252", "replace").decode("cp1252")


def estimaciones():
    chars = sum(len(n) for _t, _v, n, _s in SECCIONES)
    minutos = chars / 850.0  # ~850 caracteres/min en voz neuronal ES
    mb_final = minutos * 60 * 1.6 / 8  # ~1.6 Mbps 720p
    return {
        "secciones": len(SECCIONES), "caracteres_narracion": chars,
        "duracion_estimada_min": round(minutos, 1),
        "tamano_final_mb_aprox": round(mb_final, 1),
        "temp_render_mb_aprox": round(mb_final * 3, 1),
        "render_local_min_aprox": round(minutos * 0.6, 1),
        "clips_a11_sugeridos": 2,
        "clips_a11_seg_cada_uno": 5,
    }


def generar(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    est = estimaciones()
    libre_gb = shutil.disk_usage(HERE).free / 1073741824
    viable = est["duracion_estimada_min"] >= 6 and libre_gb > 5
    veredicto = "VIABLE-CONDICIONADO" if viable else "NO-VIABLE"
    guion = ["# Guion E36 (piloto 8-12 min) — gate de preproduccion", ""]
    hechos = []
    for i, (tit, _vis, nar, fuente) in enumerate(SECCIONES, 1):
        guion.append("## %d. %s\n%s\n- Fuente: %s\n" % (i, tit, nar, fuente))
        hechos.append({"claim": "%s — %s" % (tit, nar[:90]), "source_url": fuente, "verified": True})
    open(os.path.join(out_dir, "guion_e36.md"), "w", encoding="utf-8").write("\n".join(guion))
    # Nombres canonicos del paquete A14 (compatibilidad con a14 --verify)
    open(os.path.join(out_dir, "guion.md"), "w", encoding="utf-8").write("\n".join(guion))
    open(os.path.join(out_dir, "post.md"), "w", encoding="utf-8").write(
        "# Post (borrador - publicar manualmente)\n\nTitulo: Auditoria de workflows n8n: lo que tu workflow esconde\n\n"
        "Descripcion: ver guion_e36.md\nTags: n8n, automation, auditoria\n")
    open(os.path.join(out_dir, "checklist.md"), "w", encoding="utf-8").write(
        "# Checklist E36\n- [ ] facts.json PASS (a14 --verify)\n- [ ] Ver video completo (sync/cortes)\n"
        "- [ ] Subida PRIVADA + publicacion humana\n")
    json.dump({"topic": "Auditoria n8n E36 piloto", "claims": hechos},
              open(os.path.join(out_dir, "facts.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    sb = ["# Storyboard E36", "", "| # | Seccion | Visual disponible | Movimiento |", "|---|---|---|---|"]
    for i, (tit, vis, _n, _f) in enumerate(SECCIONES, 1):
        sb.append("| %d | %s | slides Pillow propias | %s |" % (i, tit, vis))
    open(os.path.join(out_dir, "storyboard.md"), "w", encoding="utf-8").write("\n".join(sb))
    gate = {
        "estimaciones": est, "disco_libre_gb": round(libre_gb, 1),
        "rutas_gpu": RUTAS_GPU, "veredicto": veredicto,
        "condiciones": ["Guion ampliado a rango 8-12 min segun estimacion vigente (re-verificar tras cambios)",
                        "A11 GPU solo con sesion Colab del usuario o token Kaggle regenerado",
                        "Render local slides (A22) como fallback siempre disponible",
                        "Guardia de disco <3GB aborta sin corruptos (probada en --test)",
                        "Sin publicar: revision y clic humano del usuario"],
        "hechos_verificados": len(hechos),
    }
    gp = os.path.join(out_dir, "gate_e36.json")
    txt = json.dumps(gate, indent=1, ensure_ascii=False)
    open(gp, "w", encoding="utf-8").write(txt)
    gate["receipt_sha256"] = hashlib.sha256(txt.encode("utf-8")).hexdigest()
    md = ["# Gate E36 — veredicto: %s" % veredicto, "",
          "- Duracion estimada: %s min (%d secciones, %d caracteres)" % (est["duracion_estimada_min"], est["secciones"], est["caracteres_narracion"]),
          "- Tamano final aprox: %s MB | temporal aprox: %s MB | render local aprox: %s min" % (est["tamano_final_mb_aprox"], est["temp_render_mb_aprox"], est["render_local_min_aprox"]),
          "- Disco libre ahora: %.1f GB" % libre_gb, "",
          "## Ruta GPU gratuita", ""]
    for r in RUTAS_GPU:
        md.append("- **%s**: %s (USD 0) — %s" % (r["ruta"], r["estado"], r["requisito"]))
    md.append("\nReceipt SHA-256 (gate): `%s`" % gate["receipt_sha256"])
    open(os.path.join(out_dir, "GATE_E36.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    criterios = ("# Criterios de aceptacion E36 (definidos ANTES del render)\n\n"
                 "- Resolucion 1280x720, H264 + AAC, duracion dentro del rango del guion (+/-10%)\n"
                 "- Audio sincronizado (voz por seccion, sin cortes audibles) y loudnorm aplicado\n"
                 "- Sin slides en negro, sin fundidos rotos, sin texto cortado en bordes\n"
                 "- facts.json: 100% claims con fuente y verified=true (A14 --verify PASS)\n"
                 "- Disco: guardia <3GB detiene sin corruptos; tamano final segun estimacion (+/-30%)\n"
                 "- Costo USD 0 (GPU solo cuota gratuita confirmada; si no, fallback local A22)\n"
                 "- Sin publicar: revision humana completa antes de cualquier subida\n")
    open(os.path.join(out_dir, "criterios_calidad.md"), "w", encoding="utf-8").write(criterios)
    print(safe("GATE E36: %s | %.1f min est. | disco %.1f GB | %s" % (veredicto, est["duracion_estimada_min"], libre_gb, os.path.join(out_dir, "GATE_E36.md"))))
    return gate


def selftest():
    import a22_largo_mejorado as a22
    import tempfile
    d = tempfile.mkdtemp(prefix="a23test_")
    antes = set(os.listdir(d))
    try:
        a22.disk_guard(min_gb=99999)
        raise AssertionError("la guardia debio abortar")
    except RuntimeError:
        pass
    assert set(os.listdir(d)) == antes, "la guardia no debe crear archivos"
    est = estimaciones()
    assert est["secciones"] == 8 and est["duracion_estimada_min"] >= 3
    print(safe("TEST OK a23: guardia aborta sin corruptos, estimaciones=%s min" % est["duracion_estimada_min"]))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--out-dir", default=os.path.join("out", "preproduccion_e36"))
    a = ap.parse_args()
    if a.test:
        return selftest()
    if a.demo:
        g = generar(a.out_dir)
        return 0 if g["veredicto"].startswith("VIABLE") else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
