#!/usr/bin/env python3
"""Prüft eine trippen-code-review-skill: Schema plus Regeln, die JSON Schema nicht ausdrücken kann.

Aufruf: python3 validate.py <review.json> [schema.json]
Exit-Code 0 = gültig, 1 = Fehler (werden auf stderr ausgegeben).
"""
import json
import sys
from pathlib import Path

KIND_ORDER = {"foundation": 0, "feature": 1, "crosscutting": 2, "noise": 3}


def semantic_errors(data):
    errors = []
    chapters = data.get("chapters", [])

    # Kapitelreihenfolge: foundation → feature+ → crosscutting → noise
    ranks = [KIND_ORDER.get(c.get("kind"), -1) for c in chapters]
    if ranks != sorted(ranks):
        errors.append("Kapitelreihenfolge muss foundation → feature → crosscutting → noise sein")
    for kind in ("foundation", "crosscutting", "noise"):
        if sum(c.get("kind") == kind for c in chapters) > 1:
            errors.append(f"Kapitel vom Typ '{kind}' darf höchstens einmal vorkommen")
    if not any(c.get("kind") == "feature" for c in chapters):
        errors.append("Mindestens ein Kapitel vom Typ 'feature' erforderlich")

    ids = [c.get("id") for c in chapters]
    if len(ids) != len(set(ids)):
        errors.append("Kapitel-IDs müssen eindeutig sein")

    # Jede Datei genau einmal
    files = [f for c in chapters for f in c.get("files", [])]
    attention = {}
    for f in files:
        p = f.get("path")
        if p in attention:
            errors.append(f"Datei kommt mehrfach vor: {p}")
        attention[p] = f.get("attention")

    # Hotspots müssen existieren und 'read' sein
    for h in data.get("overview", {}).get("hotspots", []):
        p = h.get("path")
        if p not in attention:
            errors.append(f"Hotspot ist in keinem Kapitel: {p}")
        elif attention[p] != "read":
            errors.append(f"Hotspot muss attention='read' haben: {p}")

    # Statistik muss zu den Dateien passen
    stats = data.get("meta", {}).get("stats", {})
    checks = {
        "files": len(files),
        "additions": sum(f.get("additions", 0) for f in files),
        "deletions": sum(f.get("deletions", 0) for f in files),
    }
    for key, actual in checks.items():
        if stats.get(key) != actual:
            errors.append(f"meta.stats.{key} = {stats.get(key)}, aus den Dateien berechnet: {actual}")

    return errors


DEFAULT_SCHEMA = Path(__file__).resolve().parent.parent / "schema.json"


def collect_errors(data, schema_path=DEFAULT_SCHEMA):
    """Gibt eine Liste von Fehlermeldungen zurück (leer = gültig)."""
    errors = []
    try:
        import jsonschema
    except ImportError:
        jsonschema = None
        print("Hinweis: Paket 'jsonschema' fehlt — nur die Zusatzregeln werden geprüft.", file=sys.stderr)

    if jsonschema:
        schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        for err in sorted(validator.iter_errors(data), key=lambda e: [str(x) for x in e.path]):
            loc = "/".join(str(x) for x in err.path) or "(root)"
            errors.append(f"Schema: {loc}: {err.message}")

    # Zusatzregeln nur, wenn die Grundstruktur stimmt
    if isinstance(data, dict) and isinstance(data.get("chapters"), list):
        errors += semantic_errors(data)
    return errors


def main():
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 1
    data_path = Path(sys.argv[1])
    schema_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_SCHEMA

    data = json.loads(data_path.read_text(encoding="utf-8"))
    errors = collect_errors(data, schema_path)

    if errors:
        for e in errors:
            print(f"FEHLER: {e}", file=sys.stderr)
        return 1
    print(f"OK: {data_path.name} ist gültig")
    return 0


if __name__ == "__main__":
    sys.exit(main())
