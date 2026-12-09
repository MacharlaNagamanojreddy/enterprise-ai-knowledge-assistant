"""Generate docs/API.md and docs/openapi.json from the FastAPI app's OpenAPI schema.

    python scripts/export_api_docs.py

Generated from the code, so the API reference cannot drift from the implementation.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import create_app  # noqa: E402

HTTP_METHODS = ("get", "post", "put", "patch", "delete")


def _schema_name(content: dict) -> str:
    for media, spec in content.items():
        schema = spec.get("schema", {})
        ref = schema.get("$ref") or schema.get("items", {}).get("$ref")
        name = ref.rsplit("/", 1)[-1] if ref else schema.get("type", "")
        if schema.get("type") == "array" and ref:
            name = f"{name}[]"
        if media == "multipart/form-data":
            name = f"multipart: {name}"
        return name
    return ""


def _fields(schema: dict, components: dict) -> list[str]:
    rows = []
    required = set(schema.get("required", []))
    for name, prop in schema.get("properties", {}).items():
        typ = prop.get("type") or prop.get("$ref", "").rsplit("/", 1)[-1]
        if not typ and "anyOf" in prop:
            typ = " | ".join(
                p.get("type") or p.get("$ref", "").rsplit("/", 1)[-1] for p in prop["anyOf"]
            )
        if typ == "array":
            item = prop.get("items", {})
            typ = f"{item.get('type') or item.get('$ref', '').rsplit('/', 1)[-1]}[]"
        rows.append(f"`{name}`{'' if name in required else '?'}: {typ}")
    return rows


def main() -> None:
    spec = create_app().openapi()
    components = spec.get("components", {}).get("schemas", {})
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "openapi.json").write_text(json.dumps(spec, indent=2) + "\n")

    by_tag: dict[str, list[str]] = {}
    for path, ops in spec["paths"].items():
        for method in HTTP_METHODS:
            if method not in ops:
                continue
            op = ops[method]
            tag = (op.get("tags") or ["other"])[0]
            secured = "🔒" if op.get("security") else ""
            body = _schema_name(op.get("requestBody", {}).get("content", {}))
            if body and not body.startswith("multipart"):
                fields = _fields(components.get(body, {}), components)
                body = f"{body}<br>{', '.join(fields)}" if fields else body
            ok = next((c for c in op["responses"] if c.startswith("2")), "")
            resp = _schema_name(op["responses"].get(ok, {}).get("content", {})) or "—"
            summary = (op.get("description") or op.get("summary") or "").split("\n")[0]
            cells = [
                f"`{method.upper()}`",
                f"`{path}`",
                secured,
                body or "—",
                f"{ok} {resp}",
                summary,
            ]
            by_tag.setdefault(tag, []).append("| " + " | ".join(cells) + " |")

    lines = [
        "# API reference",
        "",
        "Generated from the OpenAPI schema by `backend/scripts/export_api_docs.py`. "
        "Do not edit by hand.",
        "Interactive docs: http://localhost:8000/docs · Raw schema: [openapi.json](openapi.json)",
        "",
        "Base path: `/api/v1`. 🔒 = requires `Authorization: Bearer <access_token>` "
        "from `/auth/login`.",
        'Errors use `{"detail": "..."}`; validation errors return 422 with a list of '
        "field errors.",
        "Another user's resources return **404** (not 403) so IDs don't reveal existence.",
        "",
    ]
    for tag, rows in by_tag.items():
        lines += [
            f"## {tag.title()}",
            "",
            "| Method | Path | Auth | Request | Success | Description |",
            "|---|---|---|---|---|---|",
            *rows,
            "",
        ]
    (ROOT / "docs" / "API.md").write_text("\n".join(lines))
    count = sum(len(r) for r in by_tag.values())
    print(f"Wrote docs/API.md ({count} endpoints) and docs/openapi.json")


if __name__ == "__main__":
    main()
