# Recursion Benchmark: Observe & Predict

> **Instructions (Commit 2):**
> 1. Update `student.json` first.
> 2. Run `python benchmark.py` in your terminal.
> 3. Replace every `TODO` in **Part 1** with your exact measured values.
> 4. Replace every `TODO` in **Part 2** with your **exact mathematical predictions** for the larger input sizes (these are NOT run by `benchmark.py` — derive them using the recurrence & scaling laws from lecture!).

---

## Part 1: Observed Values (from `python benchmark.py`) — 1 Point

<!-- Do NOT rename the keys on the left of '='; replace TODO with exact values -->
- `bad_fibonacci_calls` = 21,891
- `good_fibonacci_calls` = 20
- `linear_sum_max_depth` = 129
- `binary_sum_max_depth` = 8
- `reverse_recursive_result` = RecursionError

---

## Part 2: Scaling Predictions (Derive Mathematically) — 1 Point

Using your personalized `n_fib` and `n_sum` printed by `python benchmark.py`, predict the exact integer values below:

1. **`predict_bad_fib_plus2`**: Total calls made by `bad_fibonacci(n_fib + 2)` *(Hint: $c_k = 1 + c_{k-2} + c_{k-1}$)*
2. **`predict_linear_sum_depth_2n`**: Max stack depth of `linear_sum` if list length doubles from `n_sum` to `2 * n_sum`
3. **`predict_binary_sum_depth_2n`**: Max stack depth of `binary_sum` if list length doubles from `n_sum` to `2 * n_sum`
4. **`predict_binary_sum_calls_2n`**: Total recursive calls of `binary_sum` if list length doubles from `n_sum` to `2 * n_sum` *(Hint: $2m - 1$ for length $m$)*

<!-- Do NOT rename the keys on the left of '='; replace TODO with exact integers -->
- `predict_bad_fib_plus2` = 57,313
- `predict_linear_sum_depth_2n` = 257
- `predict_binary_sum_depth_2n` = 9
- `predict_binary_sum_calls_2n` = 511
