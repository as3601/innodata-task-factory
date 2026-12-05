"""TaskSpec: the single interchange format between generator, validator and packager.

A spec is plain JSON so that it can come from an LLM, a human, or a template.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

DIFFICULTIES = ("easy", "medium", "hard")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")


@dataclass
class Edit:
    """One change to the repository.

    Either ``find``/``replace`` (``find`` must match exactly once) or
    ``content`` (create or overwrite the whole file).
    """

    path: str
    find: str | None = None
    replace: str | None = None
    content: str | None = None


@dataclass
class TestFile:
    path: str
    content: str


@dataclass
class TaskSpec:
    id: str
    repo: str
    title: str
    difficulty: str
    category: str
    instruction: str
    solution_edits: list[Edit]
    test_files: list[TestFile]
    tags: list[str] = field(default_factory=list)
    origin: str = "human-seed"  # or "llm:<model>"

    # ---- (de)serialisation -------------------------------------------------
    @classmethod
    def from_dict(cls, d: dict) -> "TaskSpec":
        d = dict(d)
        d["solution_edits"] = [Edit(**e) for e in d["solution_edits"]]
        d["test_files"] = [TestFile(**t) for t in d["test_files"]]
        return cls(**d)

    @classmethod
    def load(cls, path: Path) -> "TaskSpec":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def to_dict(self) -> dict:
        return asdict(self)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")

    # ---- static checks (cheap, run before anything touches git) -------------
    def static_problems(self, protected: tuple[str, ...], tests_dir: str) -> list[str]:
        p: list[str] = []
        if not ID_RE.match(self.id):
            p.append(f"id {self.id!r} must be lowercase kebab-case, 3-64 chars")
        if self.difficulty not in DIFFICULTIES:
            p.append(f"difficulty must be one of {DIFFICULTIES}")
        if len(self.instruction.strip()) < 200:
            p.append("instruction is too short to be an unambiguous spec (<200 chars)")
        texts = [self.instruction] + [t.content for t in self.test_files] + [
            x for e in self.solution_edits for x in (e.find, e.replace, e.content) if x
        ]
        if any("�" in x for x in texts):
            p.append("spec contains U+FFFD replacement characters (corrupted encoding)")
        if not self.solution_edits:
            p.append("no solution edits")
        if not self.test_files:
            p.append("no test files")
        for e in self.solution_edits:
            if any(_under(e.path, d) for d in protected):
                p.append(f"solution edits protected path {e.path}")
            has_fr = e.find is not None and e.replace is not None
            if has_fr == (e.content is not None):
                p.append(f"edit {e.path}: give either find+replace or content")
        for t in self.test_files:
            if not _under(t.path, tests_dir):
                p.append(f"test file {t.path} must live under {tests_dir}/")
            if not Path(t.path).name.startswith("test_"):
                p.append(f"test file {t.path} must be named test_*.py")
            if Path(t.path).name in self.instruction:
                p.append("instruction leaks the hidden test file name")
            if "def test_" not in t.content:
                p.append(f"test file {t.path} defines no tests")
        return p


def _under(path: str, directory: str) -> bool:
    path = path.replace("\\", "/").lstrip("./")
    return path == directory or path.startswith(directory.rstrip("/") + "/")
