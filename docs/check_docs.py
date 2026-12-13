"""Check the project documentation offline without importing Django."""

import ast
import hashlib
import re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
SPEC_HASH = "e2ba9b5437a501b3e3f3a06b376feaf049cc383de3af5c13e5a367ed6a9cb7b6"


def source(relative):
    return ast.parse((ROOT / relative).read_text(encoding="utf-8-sig"))


def main():
    errors = []
    paths = sorted(ROOT.glob("*.md")) + sorted(DOCS.glob("*.md"))
    pages = {p: p.read_text(encoding="utf-8-sig") for p in paths}

    def compare(label, expected, actual):
        if set(expected) != set(actual):
            errors.append(f"{label} fehlt {sorted(set(expected) - set(actual))}")
            errors.append(f"{label} überzählig {sorted(set(actual) - set(expected))}")
        for value, count in Counter(actual).items():
            if count > 1:
                errors.append(f"{label} doppelt {value}")

    links = 0
    for path, content in pages.items():
        for raw in re.findall(r"\[[^\]\n]*\]\(([^)\n]+)\)", content):
            url = urlsplit(raw)
            if url.scheme or url.netloc or not url.path:
                continue
            links += 1
            target = (path.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                errors.append(f"{path.name} verweist auf fehlendes lokales Ziel {raw}")

    spec = DOCS / "SPEC_1.0.md"
    if hashlib.sha256(spec.read_bytes()).hexdigest() != SPEC_HASH:
        errors.append("Original-Spec weicht von der archivierten Fassung ab")

    routes = set()
    for node in ast.walk(source("mamrelia/urls.py")):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "path":
            for kw in node.keywords:
                if kw.arg == "name":
                    routes.add(ast.literal_eval(kw.value))
    architecture = pages[DOCS / "ARCHITECTURE.md"]
    described_routes = re.findall(r"^\| `([a-z_]+)` \| `/", architecture, re.M)
    compare("URL-Name", routes, described_routes)

    matrix = pages[DOCS / "TESTMATRIX.md"]
    methods = {
        node.name
        for file in sorted((ROOT / "tests").rglob("test*.py"))
        for node in ast.walk(source(file))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    }
    described_methods = re.findall(r"^\| `(test_\w+)` \|", matrix, re.M)
    compare("Testmethode", methods, described_methods)
    originals = pages[spec] + "\n" + pages[ROOT / "MAMRELIA_REVIEW.md"]
    cases = re.findall(r"^\| (T\d+) \|", originals, re.M)
    compare("Originalfall", {f"T{i:02d}" for i in range(1, 46)}, cases)
    documented = re.findall(r"^\| (T\d+) \|", matrix, re.M)
    compare("Abnahmefall", cases, [x for x in documented if int(x[1:]) <= 45])

    plan = pages[DOCS / "IMPLEMENTATION_PLAN.md"]
    tasks = re.findall(r"^(?:### |\| )([A-G]\d{2}) ·", plan, re.M)
    questions = re.findall(r"^\| (F\d{2}) \|", pages[DOCS / "DISCOVERY.md"], re.M)
    decisions = re.findall(r"^\| (ADR-\d{3}) \|", pages[DOCS / "DISCOVERY.md"], re.M)
    defined = tasks + questions + decisions
    for name, count in Counter(defined).items():
        if count > 1:
            errors.append(f"Mehrfach definierte Kennung {name}")
    for path, content in pages.items():
        if path.name in ("SPEC_1.0.md", "MAMRELIA_REVIEW.md"):
            continue
        for code in set(re.findall(r"\b(?:[A-G]\d{2}|T\d{2}|ADR-\d{3})\b", content)):
            if code not in defined and code not in documented:
                errors.append(f"{path.name} nennt unbekannte Kennung {code}")

    print(f"{len(paths)} Markdown-Dateien, {links} lokale Verweise, {len(routes)} Routen")
    print(f"{len(methods)} Testmethoden, {len(cases)} historische Fälle, {len(tasks)} Aufgaben")
    print(f"{len(decisions)} Entscheidungen, {len(questions)} offene Fragen")
    if errors:
        raise SystemExit("\n".join(errors))
    print("Dokumentationsabgleich erfolgreich.")


if __name__ == "__main__":
    main()
