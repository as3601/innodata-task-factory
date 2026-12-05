"""Targeted AST mutation testing for Python reference solutions.

Only code the reference solution *added or changed* is mutated. If the hidden
feature tests still pass on a mutant, they are too weak to tell a correct
implementation from a subtly wrong one, which is exactly the property an
evaluation task needs.
"""

from __future__ import annotations

import ast
import copy
import random
from dataclasses import dataclass

_CMP_SWAP = {
    ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt,
    ast.Gt: ast.LtE, ast.LtE: ast.Gt, ast.In: ast.NotIn, ast.NotIn: ast.In,
    ast.Is: ast.IsNot, ast.IsNot: ast.Is,
}
_BIN_SWAP = {
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.Div: ast.Mult,
    ast.FloorDiv: ast.Mult, ast.Mod: ast.FloorDiv,
}


@dataclass
class Mutant:
    path: str
    line: int
    operator: str
    source: str  # full mutated file


def _docstring_nodes(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                ids.add(id(body[0].value))
    return ids


def _candidates(tree: ast.AST, lines: set[int]) -> list[tuple[ast.AST, str]]:
    docs = _docstring_nodes(tree)
    in_annotation: set[int] = set()
    for node in ast.walk(tree):
        for ann in _annotations(node):
            in_annotation.update(id(n) for n in ast.walk(ann))
    out: list[tuple[ast.AST, str]] = []
    for node in ast.walk(tree):
        ln = getattr(node, "lineno", None)
        if ln is None or ln not in lines or id(node) in docs or id(node) in in_annotation:
            continue
        if isinstance(node, ast.Compare) and type(node.ops[0]) in _CMP_SWAP:
            out.append((node, f"compare {type(node.ops[0]).__name__}->{_CMP_SWAP[type(node.ops[0])].__name__}"))
        elif isinstance(node, ast.BoolOp):
            out.append((node, "and<->or"))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            out.append((node, "drop not"))
        elif isinstance(node, ast.BinOp) and type(node.op) in _BIN_SWAP:
            out.append((node, f"binop {type(node.op).__name__}->{_BIN_SWAP[type(node.op)].__name__}"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            out.append((node, "flip bool"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, int):
            out.append((node, "int +1"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value:
            out.append((node, "empty string"))
        elif isinstance(node, ast.Return) and node.value is not None and not (
            isinstance(node.value, ast.Constant) and node.value.value is None
        ):
            out.append((node, "return None"))
        elif isinstance(node, ast.If):
            out.append((node, "negate if"))
        elif isinstance(node, ast.Raise):
            out.append((node, "delete raise"))
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            out.append((node, "delete call"))
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            out.append((node, "assign None"))
    return out


def _annotations(node: ast.AST):
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        if node.returns is not None:
            yield node.returns
        for a in [*node.args.args, *node.args.kwonlyargs, *node.args.posonlyargs,
                  node.args.vararg, node.args.kwarg]:
            if a is not None and a.annotation is not None:
                yield a.annotation
    elif isinstance(node, ast.AnnAssign):
        yield node.annotation


def _apply(node: ast.AST, op: str, parents: dict[int, ast.AST]) -> None:
    if op.startswith("compare"):
        node.ops[0] = _CMP_SWAP[type(node.ops[0])]()
    elif op == "and<->or":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif op == "drop not":
        _replace_expr(node, node.operand, parents)
    elif op.startswith("binop"):
        node.op = _BIN_SWAP[type(node.op)]()
    elif op == "flip bool":
        node.value = not node.value
    elif op == "int +1":
        node.value = node.value + 1
    elif op == "empty string":
        node.value = ""
    elif op == "return None":
        node.value = ast.Constant(None)
    elif op == "negate if":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
    elif op in ("delete raise", "delete call"):
        _replace_stmt(node, ast.Pass(), parents)
    elif op == "assign None":
        node.value = ast.Constant(None)


def _replace_expr(old: ast.AST, new: ast.AST, parents: dict[int, ast.AST]) -> None:
    parent = parents[id(old)]
    for name, value in ast.iter_fields(parent):
        if value is old:
            setattr(parent, name, new)
            return
        if isinstance(value, list):
            for i, v in enumerate(value):
                if v is old:
                    value[i] = new
                    return


def _replace_stmt(old: ast.AST, new: ast.AST, parents: dict[int, ast.AST]) -> None:
    _replace_expr(old, new, parents)


def generate_mutants(path: str, source: str, lines: set[int], limit: int = 30,
                     seed: int = 0) -> list[Mutant]:
    tree = ast.parse(source)
    n = len(_candidates(tree, lines))
    order = list(range(n))
    random.Random(seed).shuffle(order)
    mutants: list[Mutant] = []
    for k in sorted(order[:limit]):
        t = copy.deepcopy(tree)
        cands = _candidates(t, lines)
        node, op = cands[k]
        parents = {id(c): p for p in ast.walk(t) for c in ast.iter_child_nodes(p)}
        line = node.lineno
        _apply(node, op, parents)
        ast.fix_missing_locations(t)
        try:
            mutated = ast.unparse(t)
            compile(mutated, path, "exec")
        except Exception:
            continue
        mutants.append(Mutant(path=path, line=line, operator=op, source=mutated + "\n"))
    return mutants
