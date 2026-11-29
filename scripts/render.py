#!/usr/bin/env python3
"""Rendert eine trippen-code-review-skill (JSON) in eine einzelne HTML-Datei, die ohne Server
und ohne Internet funktioniert (CSS, JS und Daten sind eingebettet).

Aufruf:
  python3 render.py <review.json> [-o <ausgabe.html>] [--no-validate]

Ohne -o wird die HTML-Datei neben die JSON-Datei gelegt (gleicher Name, .html).
Exit-Code 0 = geschrieben, 1 = Validierungsfehler (auf stderr), nichts geschrieben.
"""
import argparse
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TEMPLATE = ROOT / "template.html"
SCHEMA = ROOT / "schema.json"

sys.path.insert(0, str(HERE))
from validate import collect_errors  # noqa: E402


def embed_json(data):
    """JSON so serialisieren, dass es sicher in einem <script>-Tag steht.
    '<' kommt in gültigem JSON nur innerhalb von Strings vor, '\\u003c' ist dort gleichwertig."""
    return json.dumps(data, ensure_ascii=False, indent=1).replace("<", "\\u003c")


def render(data, template_text):
    meta = data["meta"]
    title = f'{meta["repo"]} · {meta["branch"]} → {meta["base"]}'
    for marker in ("__REVIEW_TITLE__", "__REVIEW_DATA__"):
        if template_text.count(marker) != 1:
            raise ValueError(f"Template muss {marker} genau einmal enthalten")
    out = template_text.replace("__REVIEW_TITLE__", html.escape(title))
    return out.replace("__REVIEW_DATA__", embed_json(data))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("-o", "--output", type=Path)
    ap.add_argument("--no-validate", action="store_true", help="Validierung überspringen (nicht empfohlen)")
    args = ap.parse_args()

    data = json.loads(args.input.read_text(encoding="utf-8"))

    if not args.no_validate:
        errors = collect_errors(data, SCHEMA)
        if errors:
            for e in errors:
                print(f"FEHLER: {e}", file=sys.stderr)
            print("Nichts geschrieben. JSON korrigieren und erneut rendern.", file=sys.stderr)
            return 1

    out_path = args.output or args.input.with_suffix(".html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render(data, TEMPLATE.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"OK: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
