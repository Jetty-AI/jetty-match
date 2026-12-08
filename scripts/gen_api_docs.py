"""Write docs/api.md from the app's OpenAPI schema, so the reference matches the code."""
import os
import tempfile
from pathlib import Path

os.environ.setdefault("JETTY_MATCH_DB", os.path.join(tempfile.mkdtemp(), "docs.db"))
from jetty_match.api import app  # noqa: E402

spec = app.openapi()
schemas = spec.get("components", {}).get("schemas", {})
lines = ["# API reference", "", "Generated from the app by `python scripts/gen_api_docs.py`. Interactive version: "
         "`/docs` on a running server.", ""]
for path, ops in spec["paths"].items():
    for method, op in ops.items():
        lines.append(f"## {method.upper()} `{path}`")
        lines.append("")
        doc = (op.get("description") or "").strip()
        if doc:
            lines += [doc, ""]
        params = op.get("parameters", [])
        if params:
            lines.append("| Parameter | In | Required | Type |")
            lines.append("| --- | --- | --- | --- |")
            for p in params:
                t = p.get("schema", {}).get("type") or "/".join(x.get("type", "") for x in p.get("schema", {}).get("anyOf", []))
                lines.append(f"| `{p['name']}` | {p['in']} | {'yes' if p.get('required') else 'no'} | {t} |")
            lines.append("")
        body = op.get("requestBody", {}).get("content", {})
        for ctype, c in body.items():
            ref = c.get("schema", {}).get("$ref", "")
            name = ref.split("/")[-1]
            if name in schemas:
                req = set(schemas[name].get("required", []))
                fields = ", ".join(f"`{k}`" + ("" if k in req else " (optional)") for k in schemas[name]["properties"])
                lines += [f"Body ({ctype}): {fields}", ""]
Path("docs/api.md").write_text("\n".join(lines) + "\n")
print(f"{sum(len(v) for v in spec['paths'].values())} endpoints written")
