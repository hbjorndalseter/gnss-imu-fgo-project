"""Check local Markdown links/anchors from the repository root; no data processing."""

import re
from pathlib import Path

errors = []
count = 0
for p in [
    Path("README.md"),
    Path("AGENTS.md"),
    *Path("docs").rglob("*.md"),
    *Path("experiments").rglob("*.md"),
    *Path("notes").glob("*.md"),
]:
    for m in re.finditer(r"\]\(([^\s)]+)\)", p.read_text()):
        t = m.group(1)
        if "://" in t or t.startswith(("mailto:", "/")):
            continue
        f, _, a = t.partition("#")
        q = p.parent / f if f else p
        if not q.exists():
            errors.append((str(p), t))
            continue
        if a and q.suffix == ".md":
            anchors = [
                re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-")
                for h in re.findall(r"^#+\s+(.+)$", q.read_text(), re.MULTILINE)
            ]
            if a not in anchors:
                errors.append((str(p), t))
        count += 1
print("links", count, "errors", len(errors))
for e in errors:
    print(*e)
raise SystemExit(bool(errors))
