from __future__ import annotations

import ast
import bisect
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import random
import re
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

AI_TRAILER_RE = re.compile(
    r"co-authored-by\s*:.*(copilot|claude|anthropic|openai|codex|cursor|gemini|windsurf|aider|chatgpt|bot\b)",
    re.IGNORECASE,
)


# ------------------------------------------------------------------------------
# Utilities: Timeout, Expected Benchmarks, AST Inspection, Git Telemetry
# ------------------------------------------------------------------------------


class TestTimeoutError(TimeoutError):
    pass


def run_with_timeout(fn: Callable[[], Any], timeout_sec: float) -> tuple[Any, float]:
    """Run fn() with a hard timeout and return (result, elapsed_seconds)."""
    start = time.perf_counter()

    if hasattr(signal, "SIGALRM") and hasattr(signal, "setitimer"):
        def _handler(_signum: int, _frame: Any) -> None:
            raise TestTimeoutError(f"Exceeded time limit ({timeout_sec:.2f}s)")

        old_handler = signal.signal(signal.SIGALRM, _handler)
        signal.setitimer(signal.ITIMER_REAL, timeout_sec)
        try:
            res = fn()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0.0)
            signal.signal(signal.SIGALRM, old_handler)
        return res, time.perf_counter() - start

    box: dict[str, Any] = {}

    def _target() -> None:
        try:
            box["result"] = fn()
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc

    t = threading.Thread(target=_target, daemon=True)
    t.start()
    t.join(timeout_sec)
    if t.is_alive():
        raise TestTimeoutError(f"Exceeded time limit ({timeout_sec:.2f}s)")
    if "error" in box:
        raise box["error"]
    return box.get("result"), time.perf_counter() - start


def expected_experiment_values(student_id: str) -> dict[str, Any]:
    """Independent copy of personalized benchmark observations & predictions."""
    cleaned = str(student_id).strip()
    digest = int(hashlib.sha256(cleaned.encode("utf-8")).hexdigest(), 16)
    n_fib = 18 + (digest % 5)
    p_exp = 7 + ((digest >> 4) % 3)  # 7, 8, or 9
    n_sum = 2 ** p_exp

    # Exact bad_fibonacci calls: c_0 = 1, c_1 = 1, c_k = 1 + c_{k-2} + c_{k-1}
    c = [1, 1]
    for _ in range(2, n_fib + 3):
        c.append(1 + c[-2] + c[-1])

    return {
        # Part 1: Observed from python benchmark.py
        "bad_fibonacci_calls": c[n_fib],
        "good_fibonacci_calls": n_fib,
        "linear_sum_max_depth": n_sum + 1,
        "binary_sum_max_depth": p_exp + 1,
        "reverse_recursive_result": "recursionerror",
        # Part 2: Scaling predictions for larger inputs (not run by benchmark.py)
        "predict_bad_fib_plus2": c[n_fib + 2],
        "predict_linear_sum_depth_2n": 2 * n_sum + 1,
        "predict_binary_sum_depth_2n": p_exp + 2,
        "predict_binary_sum_calls_2n": 4 * n_sum - 1,
    }


def parse_experiment_metrics(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]\s*`?([a-zA-Z0-9_]+)`?\s*=\s*(.+?)\s*$", line)
        if m:
            key = m.group(1).strip()
            val = m.group(2).strip().strip("`").strip()
            found[key] = val
    return found


def _func_contains_self_call(fn_node: ast.FunctionDef, all_funcs: dict[str, ast.FunctionDef]) -> bool:
    """Return True if fn_node (or a nested/module helper it calls) contains a recursive call."""
    # Check direct recursion in fn_node or any nested FunctionDef inside fn_node
    for node in ast.walk(fn_node):
        if isinstance(node, ast.FunctionDef):
            fname = node.name
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == fname:
                    return True
    # Also check module-level helpers called by fn_node
    called = {
        sub.func.id
        for sub in ast.walk(fn_node)
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name)
    }
    for helper_name in called:
        helper = all_funcs.get(helper_name)
        if helper is not None and helper is not fn_node:
            for sub in ast.walk(helper):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == helper_name:
                    return True
    return False


def inspect_algorithms_ast(file_path: Path) -> dict[str, Any]:
    tree = ast.parse(file_path.read_text(encoding="utf-8"))
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}

    imports_bisect = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(a.name == "bisect" or a.name.startswith("bisect.") for a in node.names):
                imports_bisect = True
        elif isinstance(node, ast.ImportFrom):
            if node.module and (node.module == "bisect" or node.module.startswith("bisect.")):
                imports_bisect = True

    p1 = funcs.get("fast_power_mod")
    p1_uses_pow_op = False
    p1_uses_pow_builtin = False
    p1_recursive = False
    if p1 is not None:
        p1_recursive = _func_contains_self_call(p1, funcs)
        for node in ast.walk(p1):
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
                p1_uses_pow_op = True
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "pow":
                p1_uses_pow_builtin = True
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "pow":
                p1_uses_pow_builtin = True

    p2 = funcs.get("total_file_size")
    p2_recursive = _func_contains_self_call(p2, funcs) if p2 is not None else False

    p3 = funcs.get("find_first_at_least")
    p3_recursive = _func_contains_self_call(p3, funcs) if p3 is not None else False
    p3_has_loop = any(isinstance(n, (ast.While, ast.For)) for n in ast.walk(p3)) if p3 is not None else False

    return {
        "imports_bisect": imports_bisect,
        "p1_recursive": p1_recursive,
        "p1_uses_pow_op": p1_uses_pow_op,
        "p1_uses_pow_builtin": p1_uses_pow_builtin,
        "p2_recursive": p2_recursive,
        "p3_recursive": p3_recursive,
        "p3_has_loop": p3_has_loop,
    }


def git_output(args: list[str]) -> str:
    try:
        return subprocess.check_output(
            ["git", *args],
            cwd=str(ROOT),
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="replace").strip()
    except Exception:
        return ""


def git_commit_count(file_path: str | None = None) -> int:
    args = ["rev-list", "--count", "HEAD"]
    if file_path:
        args += ["--", file_path]
    out = git_output(args)
    return int(out) if out.isdigit() else 0


def collect_git_telemetry() -> dict[str, Any]:
    raw_ts = git_output(["log", "--reverse", "--format=%ct"])
    timestamps = [int(line) for line in raw_ts.splitlines() if line.strip().isdigit()]
    student_ts = timestamps[1:] if len(timestamps) > 1 else []

    if len(student_ts) >= 2:
        commit_span_sec = student_ts[-1] - student_ts[0]
        gaps = [b - a for a, b in zip(student_ts, student_ts[1:])]
        min_commit_gap_sec = min(gaps)
    else:
        commit_span_sec = 0
        min_commit_gap_sec = 0

    raw_msgs = git_output(["log", "--format=%B"])
    ai_trailers = bool(AI_TRAILER_RE.search(raw_msgs))
    return {
        "commit_span_sec": commit_span_sec,
        "min_commit_gap_sec": min_commit_gap_sec,
        "ai_trailers": ai_trailers,
    }


_PRESERVED_NAMES = {
    "fast_power_mod",
    "total_file_size",
    "find_first_at_least",
    "len",
    "range",
    "int",
    "bool",
    "list",
    "dict",
    "str",
    "endswith",
    "get",
    "True",
    "False",
    "None",
}


class _ASTNormalizer(ast.NodeTransformer):
    def __init__(self) -> None:
        self._map: dict[str, str] = {}

    def _alias(self, name: str) -> str:
        if name in _PRESERVED_NAMES:
            return name
        if name not in self._map:
            self._map[name] = f"v{len(self._map)}"
        return self._map[name]

    def _strip_docstring(self, body: list[ast.stmt]) -> list[ast.stmt]:
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            return body[1:]
        return body

    def visit_Module(self, node: ast.Module) -> ast.AST:
        node.body = [
            stmt for stmt in self._strip_docstring(node.body)
            if not isinstance(stmt, (ast.Import, ast.ImportFrom))
        ]
        self.generic_visit(node)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        prev_map = self._map
        self._map = {}
        node.body = self._strip_docstring(node.body)
        node.returns = None
        self.generic_visit(node)
        self._map = prev_map
        return node

    def visit_arg(self, node: ast.arg) -> ast.AST:
        node.arg = self._alias(node.arg)
        node.annotation = None
        return node

    def visit_Name(self, node: ast.Name) -> ast.AST:
        node.id = self._alias(node.id)
        return node


def compute_ast_hash(file_path: Path) -> str:
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        normalized = _ASTNormalizer().visit(tree)
        dumped = ast.dump(normalized, include_attributes=False)
        return hashlib.sha256(dumped.encode("utf-8")).hexdigest()[:16]
    except Exception:
        return "PARSE_ERROR"


# ------------------------------------------------------------------------------
# Reference Oracles & Tree Generators
# ------------------------------------------------------------------------------


def _ref_total_file_size(node: dict[str, Any], ext: str | None = None) -> int:
    if node["type"] == "file":
        if ext is None or node["name"].endswith(ext):
            return node["size"]
        return 0
    total = node["size"] if ext is None else 0
    for child in node.get("children", []):
        total += _ref_total_file_size(child, ext)
    return total


def _gen_random_tree(rng: random.Random, depth: int = 0, max_depth: int = 4) -> dict[str, Any]:
    exts = [".py", ".html", ".md", ".csv", ".txt"]
    if depth >= max_depth or (depth > 0 and rng.random() < 0.55):
        ext = rng.choice(exts)
        return {"type": "file", "name": f"f{rng.randint(1, 99)}{ext}", "size": rng.randint(1, 300)}
    num_children = rng.randint(0, 4)
    children = [_gen_random_tree(rng, depth + 1, max_depth) for _ in range(num_children)]
    return {"type": "folder", "name": f"dir_{depth}_{rng.randint(1, 50)}", "size": 4, "children": children}


def _gen_large_tree(target_files: int = 10_000) -> dict[str, Any]:
    """Generate a deterministic ~10,000-node tree with bounded depth (<= 5)."""
    exts = [".py", ".html", ".md", ".csv"]
    root: dict[str, Any] = {"type": "folder", "name": "root", "size": 4, "children": []}
    per_dir = 100
    num_dirs = target_files // per_dir
    for d in range(num_dirs):
        sub: dict[str, Any] = {"type": "folder", "name": f"pkg_{d}", "size": 4, "children": []}
        for f in range(per_dir):
            ext = exts[(d + f) % len(exts)]
            sub["children"].append({"type": "file", "name": f"mod_{f}{ext}", "size": (f % 50) + 1})
        root["children"].append(sub)
    return root


# ------------------------------------------------------------------------------
# Main Grading Pipeline
# ------------------------------------------------------------------------------


def main() -> None:
    results: list[tuple[str, int, int, str]] = []
    breakdown = {
        "student_info": 0,
        "reflection": 0,
        "problem_1": 0,
        "problem_2": 0,
        "problem_3": 0,
        "git_audit": 0,
    }

    # 1. Check student.json (1 pt)
    student_id = "UNKNOWN"
    full_name = "UNKNOWN"
    student_valid = False
    try:
        data = json.loads((ROOT / "student.json").read_text(encoding="utf-8"))
        student_id = str(data.get("student_id", "")).strip()
        full_name = str(data.get("full_name", "")).strip()
        if (
            student_id
            and "REPLACE" not in student_id
            and full_name
            and "REPLACE" not in full_name
        ):
            student_valid = True
            breakdown["student_info"] = 1
            results.append(("Student Info (`student.json`)", 1, 1, "Pass"))
        else:
            results.append(("Student Info (`student.json`)", 0, 1, "Placeholder not updated"))
    except Exception as exc:
        results.append(("Student Info (`student.json`)", 0, 1, f"Invalid JSON: {exc}"))

    # 2. Check experiment.md (2 pts: 1 pt Part 1 observations + 1 pt Part 2 scaling predictions)
    exp_path = ROOT / "experiment.md"
    if not exp_path.exists():
        results.append(("Benchmark Observations (`experiment.md`)", 0, 1, "experiment.md missing"))
        results.append(("Scaling Predictions (`experiment.md`)", 0, 1, "experiment.md missing"))
    elif not student_valid:
        results.append(("Benchmark Observations (`experiment.md`)", 0, 1, "Update student.json first"))
        results.append(("Scaling Predictions (`experiment.md`)", 0, 1, "Update student.json first"))
    else:
        exp_text = exp_path.read_text(encoding="utf-8")
        exp = expected_experiment_values(student_id)
        parsed = parse_experiment_metrics(exp_text)

        def _check_int_keys(keys: list[str]) -> list[str]:
            bad = []
            for key in keys:
                raw_val = parsed.get(key, "").replace(",", "").replace("_", "").strip()
                if not raw_val.isdigit() or int(raw_val) != exp[key]:
                    bad.append(key)
            return bad

        # 2A: Part 1 Observed values (1 pt)
        obs_bad = _check_int_keys([
            "bad_fibonacci_calls",
            "good_fibonacci_calls",
            "linear_sum_max_depth",
            "binary_sum_max_depth",
        ])
        rec_res = parsed.get("reverse_recursive_result", "").strip().lower()
        if rec_res != exp["reverse_recursive_result"]:
            obs_bad.append("reverse_recursive_result")

        if not obs_bad:
            breakdown["reflection"] += 1
            results.append(("Benchmark Observations (`experiment.md`)", 1, 1, "Pass (5/5 verified)"))
        else:
            results.append((
                "Benchmark Observations (`experiment.md`)",
                0,
                1,
                f"Mismatch/TODO: {', '.join(obs_bad)}",
            ))

        # 2B: Part 2 Scaling predictions (1 pt)
        pred_bad = _check_int_keys([
            "predict_bad_fib_plus2",
            "predict_linear_sum_depth_2n",
            "predict_binary_sum_depth_2n",
            "predict_binary_sum_calls_2n",
        ])
        if not pred_bad:
            breakdown["reflection"] += 1
            results.append(("Scaling Predictions (`experiment.md`)", 1, 1, "Pass (4/4 verified)"))
        else:
            results.append((
                "Scaling Predictions (`experiment.md`)",
                0,
                1,
                f"Mismatch/TODO: {', '.join(pred_bad)}",
            ))

    # 3. Safe import & AST inspect algorithms.py
    algo_path = ROOT / "algorithms.py"
    algo_mod = None
    algo_import_err = ""
    ast_info: dict[str, Any] = {}
    try:
        ast_info = inspect_algorithms_ast(algo_path)
        algo_mod = importlib.import_module("algorithms")
    except Exception as exc:
        algo_import_err = f"{type(exc).__name__}: {exc}"

    if algo_mod is None:
        for label in [
            "P1: `fast_power_mod` Correctness",
            "P1: `fast_power_mod` Recursive O(log n)",
            "P2: `total_file_size` Correctness",
            "P2: `total_file_size` Recursive O(N)",
            "P3: `find_first_at_least` Correctness",
            "P3: `find_first_at_least` Iterative O(log n)",
        ]:
            results.append((label, 0, 1, f"Import error: {algo_import_err}"))
    else:
        rng = random.Random(20260203)

        # ---- Problem 1: fast_power_mod (2 pts) ----
        p1_correct = False
        try:
            def _test_p1_correct() -> None:
                fixed = [
                    (2, 0, 7, 1),
                    (2, 0, 1, 0),
                    (5, 10, 1, 0),
                    (0, 5, 13, 0),
                    (0, 0, 13, 1),
                    (2, 13, 1000, 192),
                    (3, 7, 100, 87),
                    (7, 1, 5, 2),
                    (123, 45, 97, pow(123, 45, 97)),
                ]
                for b, e, m, exp in fixed:
                    got = algo_mod.fast_power_mod(b, e, m)
                    assert got == exp, f"input=({b}, {e}, {m}): expected {exp}, got {got}"
                for _ in range(40):
                    b = rng.randint(0, 10_000)
                    e = rng.randint(0, 200)
                    m = rng.randint(1, 10_000)
                    exp = pow(b, e, m)
                    got = algo_mod.fast_power_mod(b, e, m)
                    assert got == exp, f"input=({b}, {e}, {m}): expected {exp}, got {got}"

            run_with_timeout(_test_p1_correct, 2.0)
            p1_correct = True
            breakdown["problem_1"] += 1
            results.append(("P1: `fast_power_mod` Correctness", 1, 1, "Pass"))
        except Exception as exc:
            results.append(("P1: `fast_power_mod` Correctness", 0, 1, f"{type(exc).__name__}: {exc}"))

        if not p1_correct:
            results.append(("P1: `fast_power_mod` Recursive O(log n)", 0, 1, "Skipped (correctness failed)"))
        elif ast_info.get("p1_uses_pow_op") or ast_info.get("p1_uses_pow_builtin"):
            results.append(("P1: `fast_power_mod` Recursive O(log n)", 0, 1, "Disallowed: do not use pow() or **"))
        elif not ast_info.get("p1_recursive"):
            results.append(("P1: `fast_power_mod` Recursive O(log n)", 0, 1, "Must be implemented recursively"))
        else:
            try:
                def _test_p1_perf() -> None:
                    cases = [
                        (2, 10**18, 1_000_000_007),
                        (123456789, 10**18 - 1, 998_244_353),
                        (7, 10**18 + 7, 10**9 + 9),
                    ]
                    for _ in range(40):
                        cases.append((rng.randint(2, 10**9), rng.randint(10**15, 10**18), 1_000_000_007))
                    for b, e, m in cases:
                        assert algo_mod.fast_power_mod(b, e, m) == pow(b, e, m)

                _, elapsed = run_with_timeout(_test_p1_perf, 1.0)
                if elapsed <= 0.5:
                    breakdown["problem_1"] += 1
                    results.append(("P1: `fast_power_mod` Recursive O(log n)", 1, 1, f"Pass ({elapsed * 1000:.2f} ms)"))
                else:
                    results.append(("P1: `fast_power_mod` Recursive O(log n)", 0, 1, f"Too slow ({elapsed:.2f}s > 0.50s)"))
            except Exception as exc:
                results.append(("P1: `fast_power_mod` Recursive O(log n)", 0, 1, f"{type(exc).__name__}: {exc}"))

        # ---- Problem 2: total_file_size (2 pts) ----
        p2_correct = False
        try:
            def _test_p2_correct() -> None:
                single_file = {"type": "file", "name": "main.py", "size": 42}
                assert algo_mod.total_file_size(single_file) == 42
                assert algo_mod.total_file_size(single_file, ".py") == 42
                assert algo_mod.total_file_size(single_file, ".PY") == 0
                assert algo_mod.total_file_size(single_file, ".html") == 0

                empty_dir = {"type": "folder", "name": "empty", "size": 4, "children": []}
                assert algo_mod.total_file_size(empty_dir) == 4
                assert algo_mod.total_file_size(empty_dir, ".py") == 0

                course_tree = {
                    "type": "folder", "name": "course", "size": 4, "children": [
                        {"type": "folder", "name": "slides", "size": 4, "children": [
                            {"type": "file", "name": "week1.html", "size": 250},
                            {"type": "file", "name": "week2.html", "size": 240},
                        ]},
                        {"type": "folder", "name": "labs", "size": 4, "children": [
                            {"type": "file", "name": "lab1.py", "size": 12},
                            {"type": "file", "name": "lab2.py", "size": 18},
                            {"type": "folder", "name": "data", "size": 4, "children": [
                                {"type": "file", "name": "sample.csv", "size": 85},
                            ]},
                        ]},
                        {"type": "file", "name": "README.md", "size": 6},
                    ],
                }
                assert algo_mod.total_file_size(course_tree) == 627
                assert algo_mod.total_file_size(course_tree, ".py") == 30
                assert algo_mod.total_file_size(course_tree, ".html") == 490
                assert algo_mod.total_file_size(course_tree, ".zip") == 0

                for _ in range(30):
                    tree = _gen_random_tree(rng)
                    for ext in [None, ".py", ".html", ".csv"]:
                        exp = _ref_total_file_size(tree, ext)
                        got = algo_mod.total_file_size(tree, ext)
                        assert got == exp, f"mismatch for ext={ext}: expected {exp}, got {got}"

            run_with_timeout(_test_p2_correct, 2.0)
            p2_correct = True
            breakdown["problem_2"] += 1
            results.append(("P2: `total_file_size` Correctness", 1, 1, "Pass"))
        except Exception as exc:
            results.append(("P2: `total_file_size` Correctness", 0, 1, f"{type(exc).__name__}: {exc}"))

        if not p2_correct:
            results.append(("P2: `total_file_size` Recursive O(N)", 0, 1, "Skipped (correctness failed)"))
        elif not ast_info.get("p2_recursive"):
            results.append(("P2: `total_file_size` Recursive O(N)", 0, 1, "Must be implemented recursively"))
        else:
            try:
                large_tree = _gen_large_tree(10_000)
                exp_all = _ref_total_file_size(large_tree, None)
                exp_py = _ref_total_file_size(large_tree, ".py")

                def _test_p2_perf() -> None:
                    assert algo_mod.total_file_size(large_tree) == exp_all
                    assert algo_mod.total_file_size(large_tree, ".py") == exp_py

                _, elapsed = run_with_timeout(_test_p2_perf, 1.5)
                if elapsed <= 0.5:
                    breakdown["problem_2"] += 1
                    results.append(("P2: `total_file_size` Recursive O(N)", 1, 1, f"Pass ({elapsed * 1000:.1f} ms)"))
                else:
                    results.append(("P2: `total_file_size` Recursive O(N)", 0, 1, f"Too slow ({elapsed:.2f}s > 0.50s)"))
            except Exception as exc:
                results.append(("P2: `total_file_size` Recursive O(N)", 0, 1, f"{type(exc).__name__}: {exc}"))

        # ---- Problem 3: find_first_at_least (2 pts) ----
        p3_correct = False
        try:
            def _test_p3_correct() -> None:
                fixed = [
                    ([], 5, 0),
                    ([10], 5, 0),
                    ([10], 10, 0),
                    ([10], 15, 1),
                    ([1, 3, 3, 3, 7, 9], 3, 1),
                    ([1, 3, 3, 3, 7, 9], 4, 4),
                    ([1, 3, 3, 3, 7, 9], 1, 0),
                    ([1, 3, 3, 3, 7, 9], 0, 0),
                    ([1, 3, 3, 3, 7, 9], 9, 5),
                    ([1, 3, 3, 3, 7, 9], 10, 6),
                    ([-10, -5, -5, 0, 2], -5, 1),
                    ([5, 5, 5, 5, 5], 5, 0),
                ]
                for arr, target, exp in fixed:
                    got = algo_mod.find_first_at_least(list(arr), target)
                    assert got == exp, f"input=({arr}, {target}): expected {exp}, got {got}"
                for _ in range(50):
                    n = rng.randint(0, 60)
                    arr = sorted(rng.randint(-20, 20) for _ in range(n))
                    target = rng.randint(-25, 25)
                    exp = bisect.bisect_left(arr, target)
                    got = algo_mod.find_first_at_least(arr, target)
                    assert got == exp, f"random test failed: expected {exp}, got {got}"

            run_with_timeout(_test_p3_correct, 2.0)
            p3_correct = True
            breakdown["problem_3"] += 1
            results.append(("P3: `find_first_at_least` Correctness", 1, 1, "Pass"))
        except Exception as exc:
            results.append(("P3: `find_first_at_least` Correctness", 0, 1, f"{type(exc).__name__}: {exc}"))

        if not p3_correct:
            results.append(("P3: `find_first_at_least` Iterative O(log n)", 0, 1, "Skipped (correctness failed)"))
        elif ast_info.get("imports_bisect"):
            results.append(("P3: `find_first_at_least` Iterative O(log n)", 0, 1, "Disallowed: do not import bisect"))
        elif ast_info.get("p3_recursive") or not ast_info.get("p3_has_loop"):
            results.append(("P3: `find_first_at_least` Iterative O(log n)", 0, 1, "Must be iterative (while loop, no recursion)"))
        else:
            try:
                n_large = 200_000
                big_sorted = [i // 3 for i in range(n_large)]
                queries = [rng.randint(-5, n_large // 3 + 5) for _ in range(80_000)]
                expected_q = [bisect.bisect_left(big_sorted, q) for q in queries]

                def _test_p3_perf() -> None:
                    for q, exp in zip(queries, expected_q):
                        assert algo_mod.find_first_at_least(big_sorted, q) == exp

                _, elapsed = run_with_timeout(_test_p3_perf, 2.5)
                if elapsed <= 1.2:
                    breakdown["problem_3"] += 1
                    results.append(("P3: `find_first_at_least` Iterative O(log n)", 1, 1, f"Pass ({elapsed * 1000:.1f} ms)"))
                else:
                    results.append(("P3: `find_first_at_least` Iterative O(log n)", 0, 1, f"Too slow ({elapsed:.2f}s > 1.20s)"))
            except Exception as exc:
                results.append(("P3: `find_first_at_least` Iterative O(log n)", 0, 1, f"{type(exc).__name__}: {exc}"))

    # 4. Incremental Commits Audit (1 pt)
    commit_count = git_commit_count()
    student_json_commits = git_commit_count("student.json")
    experiment_commits = git_commit_count("experiment.md")
    algo_commits = git_commit_count("algorithms.py")

    if (
        commit_count >= 6
        and student_json_commits >= 2
        and experiment_commits >= 2
        and algo_commits >= 4
    ):
        breakdown["git_audit"] = 1
        results.append((
            "Incremental Commits Audit",
            1,
            1,
            f"Pass ({commit_count} total; experiment.md: {experiment_commits - 1}, algorithms.py: {algo_commits - 1} edits)",
        ))
    else:
        reasons = []
        if commit_count < 6:
            reasons.append(f"total={commit_count} (need >=6)")
        if student_json_commits < 2:
            reasons.append("student.json not edited")
        if experiment_commits < 2:
            reasons.append("experiment.md not edited")
        if algo_commits < 4:
            reasons.append(f"algorithms.py edits={max(0, algo_commits - 1)} (need >=3)")
        results.append(("Incremental Commits Audit", 0, 1, "Failed: " + ", ".join(reasons)))

    total_score = sum(breakdown.values())

    # Build Markdown Scorecard for GitHub Actions Summary
    lines = [
        "## Algorithms and Data Structures — Assignment 2 Scorecard",
        f"**Student:** `{student_id}` — {full_name}",
        "",
        "| Rubric Item | Score | Status |",
        "| :--- | :---: | :--- |",
    ]
    for name, pts, max_pts, status in results:
        lines.append(f"| {name} | {pts} / {max_pts} | {status} |")
    lines.append(f"| **Total** | **{total_score} / 10** | |")

    (ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    telemetry = collect_git_telemetry()
    ast_hash = compute_ast_hash(algo_path)

    payload = {
        "assignment": "assignment-2",
        "student_id": student_id,
        "full_name": full_name,
        "github_user": os.environ.get("GITHUB_ACTOR", "unknown"),
        "repo_url": f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}",
        "commits": commit_count,
        "score": total_score,
        "breakdown": breakdown,
        "commit_span_sec": telemetry["commit_span_sec"],
        "min_commit_gap_sec": telemetry["min_commit_gap_sec"],
        "ai_trailers": telemetry["ai_trailers"],
        "ast_hash": ast_hash,
        "integrity_hash": os.environ.get("INTEGRITY_HASH", ""),
    }
    (ROOT / "payload.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if total_score < 10:
        sys.exit(1)


if __name__ == "__main__":
    main()
