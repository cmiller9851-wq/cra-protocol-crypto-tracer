#!/usr/bin/env python3
"""Repo validator: every .py parses, every .json parses, manifest hash.
No imports of repo code, no network, no secret files read (MASTER_KEY.json
and .env* are excluded by name). Owner/credit: Cory Miller, QuickPrompt
Solutions. Usage: python3 validate.py  ->  PASS manifest <sha256>"""
import ast, hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).parent
SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules"}
SKIP_NAMES = {"MASTER_KEY.json"}
def main():
    entries, errors = [], []
    for p in sorted(ROOT.rglob("*")):
        if any(part in SKIP_DIRS for part in p.parts) or not p.is_file():
            continue
        if p.name in SKIP_NAMES or p.name.startswith(".env"):
            continue
        rel = p.relative_to(ROOT).as_posix()
        data = p.read_bytes()
        if p.suffix == ".py":
            try: ast.parse(data.decode("utf-8"))
            except Exception as e: errors.append(f"{rel}: {e}")
        elif p.suffix == ".json":
            try: json.loads(data)
            except Exception as e: errors.append(f"{rel}: {e}")
        entries.append(f"{rel}:{hashlib.sha256(data).hexdigest()}")
    if errors:
        print("FAIL"); [print(" ", e) for e in errors]; return 1
    manifest = hashlib.sha256("\n".join(entries).encode()).hexdigest()
    print(f"PASS files={len(entries)} manifest {manifest}")
    return 0
if __name__ == "__main__":
    sys.exit(main())
