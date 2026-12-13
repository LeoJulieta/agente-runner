#!/usr/bin/env python3
"""a12_file_injector.py - Inyector de archivos para inputs[type=file] hostiles.

Genera snippets JS (uno por trozo + asignacion final con verificacion SHA-256)
para asignar un archivo local a un input de upload via DataTransfer, cuando el
input no expone ref en snapshots (caso Fiverr) y files.upload/drop no ingieren.

Uso:
  python a12_file_injector.py --file foto.jpg --selector 'input[name="profile[image]"]' --out-dir snippets/
Emite: snippet_0.js ... snippet_N.js (acumulan window.__fc), assign.js (decodifica,
verifica SHA-256 contra el manifiesto impreso y asigna inp.files + change/input).
VERSION: 1.0.0 (2026-12-13). Limitaciones: requiere input montado en el DOM;
algunos widgets validan isTrusted en el change — si no ingiere, el humano
arrastra el archivo (fallback documentado en browser_tricks.js).
"""
import argparse
import base64
import hashlib
import json
import os

CHUNK = 7000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--selector", required=True, help='CSS ej: input[name="profile[image]"]')
    ap.add_argument("--out-dir", default="snippets")
    ap.add_argument("--type", default="image/jpeg")
    args = ap.parse_args()

    data = open(args.file, "rb").read()
    sha = hashlib.sha256(data).hexdigest()
    b64 = base64.b64encode(data).decode()
    os.makedirs(args.out_dir, exist_ok=True)

    parts = [b64[i:i + CHUNK] for i in range(0, len(b64), CHUNK)]
    for i, part in enumerate(parts):
        body = f"window.__fc = (window.__fc || '') + {json.dumps(part)}; 'APPENDED_' + {i} + '_len=' + window.__fc.length;"
        open(os.path.join(args.out_dir, f"snippet_{i}.js"), "w", encoding="utf-8").write(body)

    assign = (
        "(async () => {\n"
        "  const inp = document.querySelector(" + json.dumps(args.selector) + ");\n"
        "  if (!inp) return 'NO_INPUT';\n"
        "  const bin = atob(window.__fc);\n"
        "  const bytes = new Uint8Array(bin.length);\n"
        "  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);\n"
        "  const digest = await crypto.subtle.digest('SHA-256', bytes);\n"
        "  const hex = [...new Uint8Array(digest)].map(b => b.toString(16).padStart(2, '0')).join('');\n"
        "  if (hex !== " + json.dumps(sha) + ") return 'SHA_MISMATCH no-asignado';\n"
        "  const f = new File([bytes], " + json.dumps(os.path.basename(args.file)) +
        ", {type: " + json.dumps(args.type) + "});\n"
        "  const dt = new DataTransfer(); dt.items.add(f); inp.files = dt.files;\n"
        "  inp.dispatchEvent(new Event('change', {bubbles: true}));\n"
        "  inp.dispatchEvent(new Event('input', {bubbles: true}));\n"
        "  return 'ASSIGNED files=' + inp.files.length + ' size=' + (inp.files[0] ? inp.files[0].size : 0) + ' sha_ok';\n"
        "})()"
    )
    open(os.path.join(args.out_dir, "assign.js"), "w", encoding="utf-8").write(assign)
    print(f"OK file={args.file} bytes={len(data)} b64={len(b64)} sha256={sha[:16]}... chunks={len(parts)} dir={args.out_dir}")
    print("Secuencia: evaluate(snippet_0) ... evaluate(snippet_N) -> evaluate(assign.js)")


if __name__ == "__main__":
    main()
