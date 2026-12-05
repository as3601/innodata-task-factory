"""LLM-backed task generation with a validate-and-repair loop.

Strategy ("extension-point feature synthesis"):
  1. Pick an extension-point category and difficulty (round-robin for variety).
  2. Ground the model in the repo map + the full source of the relevant modules +
     the titles of every existing task (to avoid duplicates) + one seed example.
  3. The model proposes ONE feature as a TaskSpec JSON: instruction, reference
     edits and hidden tests.
  4. The spec runs through the full validation gauntlet. On rejection, the exact
     failing gate and test output go back to the model, which must repair the
     spec (up to N times). Only accepted specs are kept.
"""

from __future__ import annotations

import itertools
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .config import SPECS, RepoProfile
from .discover import CATEGORY_HINTS, category_sources, existing_titles, repo_map
from .spec import TaskSpec
from .validate import MIN_TESTS, MUTATION_THRESHOLD, validate

# Availability on the Gemini API changes often; checked 2026-11-30 (only hydrogen answered).
GEMINI_FALLBACKS = ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.7-flash"]
DEFAULT_MODELS = {"anthropic": "claude-opus-5-5", "gemini": os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen")}

SYSTEM = f"""You are a senior maintainer of the {{repo}} codebase and an expert author of
evaluation tasks for AI coding agents. You design ONE realistic, self-contained
feature request at a time, together with a correct reference implementation and
hidden tests. Your output is checked by an automated gauntlet:

- the reference edits must apply exactly (each `find` string must occur EXACTLY ONCE
  in the current file, copied character-for-character including indentation);
- at least {MIN_TESTS} hidden tests must FAIL on the original code and ALL hidden tests
  must PASS with your reference edits;
- the complete existing test suite must still pass (no regressions);
- mutation testing: at least {int(MUTATION_THRESHOLD * 100)}% of small mutations of the code
  you add (flipped comparisons, changed constants, deleted statements, returning None,
  negated conditions) must make at least one hidden test fail, so test exact values,
  boundaries, error messages and every branch you add;
- every public name, argument, attribute, method and error message the tests rely on
  must be spelled out in the instruction - an agent sees ONLY the instruction.

Instruction style: write it like a precise GitHub issue / product spec in Markdown:
motivation, the exact public API, behaviour rules including edge cases and error
messages, and what must NOT change. Never mention the hidden tests or their file names.
Never edit files under tests/. Hidden test files go in tests/ named test_feature_<slug>.py
and use pytest plus click.testing.CliRunner where useful. Keep the feature realistic for
the library (something a maintainer could plausibly merge), not a toy.

Respond with a single JSON object inside a ```json fenced block and nothing else, with keys:
id (kebab-case), title, difficulty, category, tags (list), instruction (markdown string),
solution_edits (list of {{"path", "find", "replace"}} or {{"path", "content"}} for new files),
test_files (list of {{"path", "content"}})."""

DIFFICULTY_GUIDE = {
    "easy": "a focused change in one module (~20-60 lines of reference code)",
    "medium": "a change touching existing logic with backward-compatibility constraints (~40-120 lines)",
    "hard": "a cross-cutting change spanning 2+ modules or an interaction between features (~80-250 lines)",
}


# --------------------------------------------------------------------------- #
class LLM:
    def __init__(self, provider: str, model: str | None):
        self.provider = provider
        self.model = model or DEFAULT_MODELS[provider]
        if provider == "anthropic":
            import anthropic
            self.client = anthropic.Anthropic()
        else:
            from google import genai
            self.client = genai.Client()  # reads GEMINI_API_KEY / GOOGLE_API_KEY

    def chat(self, system: str, messages: list[dict]) -> tuple[str, object]:
        """Return (text, assistant_turn_for_history)."""
        if self.provider == "anthropic":
            with self.client.beta.messages.stream(
                model=self.model,
                max_tokens=64000,
                system=system,
                messages=messages,
                thinking={"type": "adaptive"},
                output_config={"effort": "high"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                msg = stream.get_final_message()
            if msg.stop_reason == "refusal":
                raise RuntimeError("model refused the request")
            text = "".join(b.text for b in msg.content if b.type == "text")
            return text, {"role": "assistant", "content": msg.content}
        # Gemini: flatten the conversation into contents; retry overloads, then fall back.
        from google.genai import errors, types
        contents = [types.Content(role="user" if m["role"] == "user" else "model",
                                  parts=[types.Part(text=m["content"])])
                    for m in messages]
        last: Exception | None = None
        for model in [self.model, *[m for m in GEMINI_FALLBACKS if m != self.model]]:
            for attempt in range(3):
                try:
                    resp = self.client.models.generate_content(
                        model=model, contents=contents,
                        config=types.GenerateContentConfig(system_instruction=system,
                                                           max_output_tokens=65536))
                    text = resp.text or ""
                    if model != self.model:
                        print(f"    (answered by fallback model {model})", flush=True)
                    return text, {"role": "assistant", "content": text}
                except errors.ServerError as e:  # 5xx: overloaded / unavailable
                    last = e
                    wait = 15 * (attempt + 1)
                    print(f"    {model} unavailable ({e.code}); retry in {wait}s", flush=True)
                    time.sleep(wait)
                except errors.ClientError as e:
                    if e.code == 429:  # rate limited
                        last = e
                        time.sleep(30 * (attempt + 1))
                        continue
                    raise
        raise RuntimeError(f"all Gemini models unavailable: {last}")


def _extract_json(text: str) -> dict:
    m = re.search(r"```json\s*(\{.*\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{"): text.rfind("}") + 1]
    return json.loads(raw)


def _feedback(rep, err: str | None) -> str:
    if err:
        return f"Your previous answer could not be used: {err}\nReturn the full corrected JSON spec."
    lines = ["The validation gauntlet REJECTED your spec. Gate results:"]
    lines += [f"- {g.name}: {'PASS' if g.passed else 'FAIL'} - {g.detail}" for g in rep.gates]
    if rep.mutation.get("survivors"):
        lines.append("Surviving mutants (strengthen the tests so these would fail): "
                     + "; ".join(rep.mutation["survivors"]))
    for k, v in rep.logs.items():
        lines.append(f"\n{k} (tail):\n{v}")
    lines.append("\nFix the root cause (edit the instruction, reference edits and/or tests) and "
                 "return the FULL corrected JSON spec. Keep the same feature and id.")
    return "\n".join(lines)


def generate_one(profile: RepoProfile, llm: LLM, category: str, difficulty: str,
                 repairs: int, example: dict) -> tuple[TaskSpec | None, list[dict]]:
    spec_dir = SPECS / profile.name
    system = SYSTEM.replace("{repo}", profile.name)
    prompt = f"""{repo_map(profile)}

# Source of the modules relevant to this request
{category_sources(profile, category)}

# Existing tasks (do NOT duplicate or closely overlap any of these)
{chr(10).join(existing_titles(spec_dir)) or "(none)"}

# Example of a valid, accepted spec (format reference only - choose a different feature)
```json
{json.dumps(example, indent=1)[:12000]}
```

# Your assignment
Category: **{category}** - {CATEGORY_HINTS.get(category, "")}
Difficulty: **{difficulty}** - {DIFFICULTY_GUIDE[difficulty]}
The repository is at {profile.name} {profile.baseline_ref} (commit {profile.baseline_sha}).
Propose one new feature and return the JSON spec."""
    messages: list[dict] = [{"role": "user", "content": prompt}]
    history = []
    rejected_dir = SPECS / f"{profile.name}-rejected"
    for attempt in range(repairs + 1):
        t0 = time.time()
        try:
            text, turn = llm.chat(system, messages)
        except Exception as e:
            if not history:
                raise
            # API died mid-repair: keep what we have (the last spec is in *-rejected/).
            history.append({"attempt": attempt, "error": f"{type(e).__name__}: {str(e)[:300]}"})
            print(f"  attempt {attempt}: API unavailable, stopping repairs ({type(e).__name__})",
                  flush=True)
            break
        messages.append(turn)
        err, rep, spec = None, None, None
        try:
            d = _extract_json(text)
            d.update(repo=profile.name, category=category, difficulty=difficulty,
                     origin=f"llm:{llm.model}")
            d.setdefault("tags", [])
            spec = TaskSpec.from_dict({k: d[k] for k in TaskSpec.__dataclass_fields__ if k in d})
        except Exception as e:  # malformed output
            err = f"{type(e).__name__}: {e}"
        if spec is not None:
            rep = validate(spec, profile)
            history.append({"attempt": attempt, "id": spec.id, "accepted": rep.accepted,
                            "first_failure": rep.first_failure(), "llm_seconds": round(time.time() - t0)})
            print(f"  attempt {attempt}: {rep.summary()}", flush=True)
            if rep.accepted:
                spec.save(spec_dir / f"{spec.id}.json")
                (rejected_dir / f"{spec.id}.json").unlink(missing_ok=True)
                return spec, history
            # Keep the latest rejected version so it can be re-validated or repaired later.
            rejected_dir.mkdir(parents=True, exist_ok=True)
            spec.save(rejected_dir / f"{spec.id}.json")
        else:
            history.append({"attempt": attempt, "error": err})
            print(f"  attempt {attempt}: unusable output ({err})", flush=True)
        messages.append({"role": "user", "content": _feedback(rep, err)})
    return None, history


def generate_batch(profile: RepoProfile, n: int, provider: str, model: str | None,
                   categories: list[str] | None, difficulty: str | None, repairs: int,
                   jobs: int = 1) -> None:
    llm = LLM(provider, model)
    cats = itertools.cycle(categories or list(profile.extension_points))
    diffs = itertools.cycle([difficulty] if difficulty else ["easy", "medium", "hard", "medium"])
    example_path = next(iter(sorted((SPECS / profile.name).glob("*.json"))), None)
    example = json.loads(example_path.read_text(encoding="utf-8")) if example_path else {}
    log_path = SPECS / profile.name / "_generation_log.jsonl"
    jobs_list = [(i, next(cats), next(diffs)) for i in range(n)]
    lock = threading.Lock()

    def run(job):
        i, cat, diff = job
        print(f"[{i + 1}/{n}] {cat} / {diff} via {llm.model}", flush=True)
        try:
            spec, history = generate_one(profile, llm, cat, diff, repairs, example)
        except Exception as e:  # API errors etc. must not kill the batch
            spec, history = None, [{"error": f"{type(e).__name__}: {e}"}]
            print(f"[{i + 1}/{n}] failed: {e}", flush=True)
        with lock, log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"category": cat, "difficulty": diff, "model": llm.model,
                                "accepted": spec is not None, "id": spec.id if spec else None,
                                "attempts": history}) + "\n")
        return spec

    with ThreadPoolExecutor(max_workers=jobs) as ex:
        accepted = sum(s is not None for s in ex.map(run, jobs_list))
    print(f"\n{accepted}/{n} generated specs accepted (saved under {SPECS / profile.name})")
