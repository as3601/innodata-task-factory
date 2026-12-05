"""Repository discovery: a compact, structured map of the codebase's public
surface, plus the source files relevant to each extension-point category.

The generator grounds every proposal in this map, so features extend real
extension points instead of inventing APIs that do not fit the codebase.
"""

from __future__ import annotations

import ast
from pathlib import Path

from .config import RepoProfile

# Which source files an LLM must read to work on each category (click).
CATEGORY_FILES: dict[str, list[str]] = {
    "new-param-type": ["src/click/types.py", "src/click/__init__.py"],
    "param-type-option": ["src/click/types.py"],
    "parameter-behaviour": ["src/click/core.py", "src/click/decorators.py"],
    "command-group": ["src/click/core.py", "src/click/decorators.py"],
    "formatting-help": ["src/click/formatting.py", "src/click/core.py"],
    "testing-utils": ["src/click/testing.py"],
    "termui-utils": ["src/click/termui.py", "src/click/utils.py", "src/click/__init__.py"],
}

CATEGORY_HINTS: dict[str, str] = {
    "new-param-type": "a new ParamType subclass exported from the top-level package",
    "param-type-option": "a new constructor argument on an existing ParamType that changes convert()",
    "parameter-behaviour": "new behaviour for Option/Argument (validation, defaults, envvars, prompts)",
    "command-group": "new Command/Group/Context capabilities (aliases, ordering, lookup, callbacks)",
    "formatting-help": "changes to help output formatting via HelpFormatter or Command.format_*",
    "testing-utils": "new conveniences on click.testing.CliRunner / Result",
    "termui-utils": "new or extended helpers in termui/utils (style, echo, prompt helpers)",
}


def _sig(fn: ast.FunctionDef) -> str:
    try:
        args = ast.unparse(fn.args)
    except Exception:
        args = "..."
    ret = f" -> {ast.unparse(fn.returns)}" if fn.returns is not None else ""
    return f"{fn.name}({args}){ret}"


def _doc(node) -> str:
    d = ast.get_docstring(node) or ""
    return d.strip().splitlines()[0][:110] if d.strip() else ""


def repo_map(profile: RepoProfile) -> str:
    root = profile.local_path / profile.src_dir
    out = [f"# Repo map: {profile.name} {profile.baseline_ref} ({profile.baseline_sha[:12]})"]
    for path in sorted(root.glob("*.py")):
        if path.name.startswith("_") and path.name != "__init__.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        rel = path.relative_to(profile.local_path).as_posix()
        out.append(f"\n## {rel}")
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                bases = ", ".join(ast.unparse(b) for b in node.bases)
                out.append(f"class {node.name}({bases})  # {_doc(node)}")
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and (not item.name.startswith("_") or item.name == "__init__"):
                        out.append(f"    def {_sig(item)}")
            elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                out.append(f"def {_sig(node)}  # {_doc(node)}")
    tests = sorted(p.name for p in (profile.local_path / profile.tests_dir).glob("test_*.py"))
    out.append("\n## existing test modules\n" + ", ".join(tests))
    return "\n".join(out)


def category_sources(profile: RepoProfile, category: str) -> str:
    chunks = []
    for rel in CATEGORY_FILES.get(category, []):
        p = profile.local_path / rel
        chunks.append(f"===== {rel} =====\n{p.read_text(encoding='utf-8')}")
    return "\n\n".join(chunks)


def existing_titles(spec_dir: Path) -> list[str]:
    import json
    titles = []
    for p in sorted(spec_dir.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            titles.append(f"{d['id']}: {d['title']}")
        except Exception:
            pass
    return titles
