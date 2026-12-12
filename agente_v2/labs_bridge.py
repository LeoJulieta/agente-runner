#!/usr/bin/env python3
"""labs_bridge.py - Puente entre agente_v2 y el motor de hipotesis labs/.

El repo agente-runner ya tiene un sistema maduro (labs/lab_engine.py):
  - Hipotesis YAML en labs/hypotheses/ (H001-H080, H990, H991)
  - Gates constitucionales: schema / derive / contract / class
  - Baseline congelado INVIOLABLE (regla 5): se fija en la 1ra corrida valida
  - Contrato estadistico PR-D (FDR BH q=0.05, ventanas A/B, drift)
  - Poblaciones: EXPR / EXPL / REEX / RECO / DISC (gen_enjambre.py)

Lo que NO existia (auditoria P-00): orquestador que conecte hipotesis ->
ejecucion real -> evidencia -> decision. Este modulo es ese puente.

Uso:
  from labs_bridge import LabBridge
  lab = LabBridge(repo_root=".")
  print(lab.resumen_catalogo())          # cuantas hipotesis, por poblacion
  ok, msg = lab.validar_hipotesis("H041") # gate de schema sin ejecutar
  r = lab.tick_hipotesis("H041")          # 1 corrida via lab_engine (si existe)

Si labs/lab_engine.py no esta presente (dev local sin clone), el puente
opera en modo catalogo: lee los YAML y reporta, sin ejecutar ni insertar.
Costo USD 0. Nunca toca el baseline: eso es exclusivo de lab_engine.
"""
import json
import os
import subprocess
import sys
import time

try:
    import yaml
except ImportError:
    yaml = None


class LabBridge:
    def __init__(self, repo_root="."):
        self.root = os.path.abspath(repo_root)
        self.hyp_dir = os.path.join(self.root, "labs", "hypotheses")
        self.engine = os.path.join(self.root, "labs", "lab_engine.py")
        self.has_engine = os.path.isfile(self.engine)
        self.has_hyp = os.path.isdir(self.hyp_dir)

    # -- catalogo ------------------------------------------------------
    def listar_hipotesis(self):
        """Devuelve lista de ids de hipotesis YAML disponibles."""
        if not self.has_hyp:
            return []
        ids = []
        for fn in sorted(os.listdir(self.hyp_dir)):
            if fn.endswith((".yaml", ".yml")):
                ids.append(os.path.splitext(fn)[0])
        return ids

    def _cargar_yaml(self, hid):
        if yaml is None:
            return None, "pyyaml no instalado (pip install pyyaml)"
        for ext in (".yaml", ".yml"):
            p = os.path.join(self.hyp_dir, hid + ext)
            if os.path.isfile(p):
                try:
                    with open(p, encoding="utf-8") as f:
                        return yaml.safe_load(f), None
                except Exception as e:
                    return None, f"YAML invalido: {e}"
        return None, f"hipotesis {hid} no encontrada"

    def resumen_catalogo(self):
        """Conteos por poblacion y por clase.

        Las hipotesis reales (H001...) declaran `class` (A/B/...) en el YAML;
        la poblacion (EXPR/EXPL/REEX/RECO/DISC) vive en gen_enjambre.py, no
        en cada YAML. Se cuentan ambas si estan, sin inventar ninguna.
        """
        ids = self.listar_hipotesis()
        por_pob = {}
        por_clase = {}
        sin_pob = 0
        for hid in ids:
            data, _ = self._cargar_yaml(hid)
            if isinstance(data, dict):
                pob = data.get("population") or data.get("poblacion") or data.get("lane")
                if pob:
                    por_pob[pob] = por_pob.get(pob, 0) + 1
                else:
                    sin_pob += 1
                cla = data.get("class")
                if cla:
                    por_clase[str(cla)] = por_clase.get(str(cla), 0) + 1
        return {
            "total": len(ids),
            "por_poblacion": por_pob,
            "sin_poblacion_declarada": sin_pob,
            "por_clase": por_clase,
            "engine_presente": self.has_engine,
        }

    # -- gates ---------------------------------------------------------
    def validar_hipotesis(self, hid):
        """Gate liviano: el YAML carga y trae campos minimos. No ejecuta."""
        data, err = self._cargar_yaml(hid)
        if err:
            return False, err
        if not isinstance(data, dict) or not data:
            return False, "YAML vacio o no es un mapping"
        return True, f"OK ({len(data)} claves de primer nivel)"

    # -- ejecucion (delega 100% a lab_engine, nunca inserta directo) ---
    def tick_hipotesis(self, hid, timeout=300):
        """1 corrida de la hipotesis via lab_engine.py.

        lab_engine aplica sus propios gates y la regla INVIOLABLE 5
        (baseline). Este puente solo invoca y captura salida.
        Devuelve dict: ok, rc, stdout_tail, stderr_tail, dur_s.
        """
        if not self.has_engine:
            return {"ok": False, "rc": None,
                    "error": "labs/lab_engine.py no presente (modo catalogo)",
                    "stdout_tail": "", "stderr_tail": "", "dur_s": 0.0}
        ok_gate, msg = self.validar_hipotesis(hid)
        if not ok_gate:
            return {"ok": False, "rc": None, "error": f"gate local: {msg}",
                    "stdout_tail": "", "stderr_tail": "", "dur_s": 0.0}
        t0 = time.time()
        try:
            p = subprocess.run(
                [sys.executable, self.engine, "--hypothesis", hid],
                cwd=self.root, capture_output=True, text=True,
                timeout=timeout, encoding="utf-8", errors="replace",
            )
            return {
                "ok": p.returncode == 0,
                "rc": p.returncode,
                "stdout_tail": (p.stdout or "")[-2000:],
                "stderr_tail": (p.stderr or "")[-2000:],
                "dur_s": round(time.time() - t0, 2),
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "rc": None, "error": f"timeout {timeout}s",
                    "stdout_tail": "", "stderr_tail": "",
                    "dur_s": round(time.time() - t0, 2)}
        except Exception as e:
            return {"ok": False, "rc": None, "error": f"{type(e).__name__}: {e}",
                    "stdout_tail": "", "stderr_tail": "",
                    "dur_s": round(time.time() - t0, 2)}


def main():
    args = sys.argv[1:]
    root = "."
    if "--root" in args:
        root = args[args.index("--root") + 1]
    lab = LabBridge(root)
    if "--catalogo" in args or not args:
        print(json.dumps(lab.resumen_catalogo(), indent=2, ensure_ascii=False))
        return
    if "--validar" in args:
        hid = args[args.index("--validar") + 1]
        ok, msg = lab.validar_hipotesis(hid)
        print(f"{'PASS' if ok else 'FAIL'} {hid}: {msg}")
        sys.exit(0 if ok else 1)
    if "--tick" in args:
        hid = args[args.index("--tick") + 1]
        print(json.dumps(lab.tick_hipotesis(hid), indent=2, ensure_ascii=False))
        return
    print(__doc__)


if __name__ == "__main__":
    main()
