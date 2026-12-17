from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path


def get_experiment_params(student_id: str) -> dict[str, int]:
    """Generate deterministic benchmark parameters personalized to student_id.

    Do NOT modify this function. The autograder uses the same formula
    with the student_id from student.json to verify your observations & predictions.
    """
    cleaned = str(student_id).strip()
    digest = int(hashlib.sha256(cleaned.encode("utf-8")).hexdigest(), 16)
    p_exp = 7 + ((digest >> 4) % 3)  # 7, 8, or 9 -> n_sum in {128, 256, 512}
    return {
        "n_fib": 18 + (digest % 5),                  # 18..22
        "n_sum": 2 ** p_exp,                         # 128, 256, or 512 (exact power of 2)
        "n_stack": 2200 + ((digest >> 8) % 5) * 200,  # 2200..3000 (triggers RecursionError)
    }


def _bad_fibonacci(n: int, counter: list[int]) -> int:
    counter[0] += 1
    if n <= 1:
        return n
    return _bad_fibonacci(n - 2, counter) + _bad_fibonacci(n - 1, counter)


def _good_fibonacci(n: int, counter: list[int]) -> tuple[int, int]:
    counter[0] += 1
    if n <= 1:
        return (n, 0)
    a, b = _good_fibonacci(n - 1, counter)
    return (a + b, a)


def _linear_sum(S: list[int], n: int, depth: int, stats: dict[str, int]) -> int:
    stats["calls"] += 1
    if depth > stats["max_depth"]:
        stats["max_depth"] = depth
    if n == 0:
        return 0
    return _linear_sum(S, n - 1, depth + 1, stats) + S[n - 1]


def _binary_sum(S: list[int], start: int, stop: int, depth: int, stats: dict[str, int]) -> int:
    stats["calls"] += 1
    if depth > stats["max_depth"]:
        stats["max_depth"] = depth
    if start >= stop:
        return 0
    if start == stop - 1:
        return S[start]
    mid = (start + stop) // 2
    return (
        _binary_sum(S, start, mid, depth + 1, stats)
        + _binary_sum(S, mid, stop, depth + 1, stats)
    )


def _reverse_recursive(S: list[int], start: int, stop: int) -> None:
    if start < stop - 1:
        S[start], S[stop - 1] = S[stop - 1], S[start]
        _reverse_recursive(S, start + 1, stop - 1)


def _reverse_iterative(S: list[int]) -> None:
    start, stop = 0, len(S)
    while start < stop - 1:
        S[start], S[stop - 1] = S[stop - 1], S[start]
        start, stop = start + 1, stop - 1


def run_benchmarks() -> None:
    student_file = Path(__file__).resolve().parent / "student.json"
    try:
        data = json.loads(student_file.read_text(encoding="utf-8"))
        student_id = str(data.get("student_id", "")).strip()
    except Exception as exc:
        print(f"Could not read student.json: {exc}")
        return

    if not student_id or "REPLACE" in student_id:
        print("Please update student.json with your real student_id first.")
        return

    p = get_experiment_params(student_id)
    print(f"=== Recursion Benchmark Suite for Student ID: {student_id} ===")
    print(f"Python recursion limit: {sys.getrecursionlimit()}")
    print("-" * 68)

    # Experiment A: bad_fibonacci O(2^n) vs good_fibonacci O(n)
    n_fib = p["n_fib"]
    bad_prev_cnt = [0]
    _bad_fibonacci(n_fib - 1, bad_prev_cnt)

    bad_cnt = [0]
    t0 = time.perf_counter()
    fib_val = _bad_fibonacci(n_fib, bad_cnt)
    t_bad = (time.perf_counter() - t0) * 1000

    good_cnt = [0]
    t0 = time.perf_counter()
    good_val, _ = _good_fibonacci(n_fib, good_cnt)
    t_good = (time.perf_counter() - t0) * 1000
    assert fib_val == good_val

    print(f"[Experiment A] Fibonacci (n = {n_fib}, F({n_fib}) = {fib_val})")
    print(f"  bad_fibonacci({n_fib - 1}) calls = {bad_prev_cnt[0]:,}")
    print(f"  bad_fibonacci_calls  = {bad_cnt[0]:,}  ({t_bad:.3f} ms)")
    print(f"  good_fibonacci_calls = {good_cnt[0]:,}  ({t_good:.3f} ms)")
    print(f"  speedup ratio (calls)= {bad_cnt[0] / good_cnt[0]:.1f}x fewer calls\n")

    # Experiment B: linear_sum O(n) space vs binary_sum O(log n) space
    n_sum = p["n_sum"]
    sample = list(range(1, n_sum + 1))

    lin_stats = {"calls": 0, "max_depth": 0}
    s1 = _linear_sum(sample, n_sum, 1, lin_stats)

    bin_stats = {"calls": 0, "max_depth": 0}
    s2 = _binary_sum(sample, 0, n_sum, 1, bin_stats)
    assert s1 == s2

    print(f"[Experiment B] Summing a list of length n = {n_sum} (both O(n) time)")
    print(f"  linear_sum_max_depth = {lin_stats['max_depth']}  (total calls = {lin_stats['calls']})")
    print(f"  binary_sum_max_depth = {bin_stats['max_depth']}  (total calls = {bin_stats['calls']})\n")

    # Experiment C: Tail Recursion Stack Overflow vs Iterative Loop
    n_stack = p["n_stack"]
    arr_rec = list(range(n_stack))
    rec_error = "NONE"
    try:
        _reverse_recursive(arr_rec, 0, len(arr_rec))
    except RecursionError:
        rec_error = "RecursionError"

    arr_iter = list(range(n_stack))
    t0 = time.perf_counter()
    _reverse_iterative(arr_iter)
    t_iter = (time.perf_counter() - t0) * 1000

    print(f"[Experiment C] Reversing a list of length n = {n_stack}")
    print(f"  reverse_recursive_result = {rec_error} (needs ~{n_stack // 2} stack frames)")
    print(f"  reverse_iterative        = SUCCESS ({t_iter:.3f} ms, O(1) stack space)")
    print("-" * 68)
    print("Next step: Record the Part 1 values in experiment.md, then mathematically")
    print("predict the Part 2 values for:")
    print(f"  - bad_fibonacci({n_fib + 2}) total calls")
    print(f"  - linear_sum max stack depth for doubled size 2n = {2 * n_sum}")
    print(f"  - binary_sum max stack depth for doubled size 2n = {2 * n_sum}")
    print(f"  - binary_sum total calls for doubled size 2n = {2 * n_sum}")


if __name__ == "__main__":
    run_benchmarks()
