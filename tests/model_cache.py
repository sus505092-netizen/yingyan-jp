"""Offline cache contract checks. Use --db path to inspect just the studio options read-only."""
import argparse
import ast
import json
import sqlite3
from pathlib import Path

root = Path(__file__).resolve().parents[1]
module = ast.parse((root / "classic/render.py").read_text(encoding="utf8"))
module.body = [n for n in module.body if isinstance(n, ast.FunctionDef) and
               n.name in ("cached_preferences", "verified_preferences")]
scope = {"now": lambda: "test"}
exec(compile(module, "classic/render.py", "exec"), scope)

parser = argparse.ArgumentParser()
parser.add_argument("--db", type=Path)
args = parser.parse_args()
if args.db:
    db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        raw = json.loads(db.execute("SELECT val FROM settings WHERE k=?", ("studioOptions",)).fetchone()[0])
    finally:
        db.close()
else:
    raw = dict(models=[dict(name="sample", reason="平台锁定")],
               values=dict(model="sample"), choices=dict(audio=[True]))
before = json.dumps(raw)
cache = scope["cached_preferences"](raw)
assert len(cache["models"]) == len(raw["models"]) > 0
assert cache["values"] == raw["values"] and cache.get("cost") == raw.get("cost")
assert all(m["availability"] == "unverified" and not m["reason"] for m in cache["models"])
assert json.dumps(raw) == before
print("Read-only cache:", len(cache["models"]), "choices,",
      sum(m.get("reason") == "平台锁定" for m in raw["models"]), "legacy locks, 0 disabled after read")

check = scope["verified_preferences"]
selected = cache["values"]["model"]
for invalid in [cache, dict(cache, models=[]), dict(cache, models=[
        dict(name=selected, availability="disabled", reason="locked")])]:
    try:
        check(invalid, {"model": selected})
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted unverified or disabled model")
verified = dict(cache, models=[dict(name=selected, availability="verified")])
assert check(verified, {"model": selected})["values"]["model"] == selected
try:
    check(verified, {"model": selected + " other"})
except ValueError:
    pass
else:
    raise AssertionError("Accepted wrong model")
print("Blocked missing, unverified, explicit disabled, mismatched results; accepted verified result")
