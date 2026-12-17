# Algorithms and Data Structures
## Assignment 2: Recursion, Scaling Experiments & Tail-Recursion Elimination

## Objectives
1. Observe exponential vs. linear/logarithmic recursion and stack depth firsthand by running `benchmark.py`, then **mathematically predict** how call counts and stack depth scale when inputs grow (`experiment.md`).
2. Implement **Linear Recursion** with repeated squaring in $O(\log n)$ time (`fast_power_mod`).
3. Implement **Multiple Recursion** to traverse nested directory trees (`total_file_size`).
4. Apply **Eliminating Tail Recursion** to convert a recursive binary search into an $O(1)$-space iterative loop (`find_first_at_least`).
5. Maintain clean **incremental Git commits** (at least 5 new commits, one per milestone).

---

## AI-Responsible Learning Policy
You **ARE allowed** to use AI tools (ChatGPT, Claude, Gemini, GitHub Copilot, etc.) as a **study partner** to explain concepts, trace call stacks, or help debug your code — on **two strict conditions**:
1. **Understand every line you submit.** Treat AI as a tutor, not a copy-paste machine. Your actual mastery will be verified in class via a **5-minute closed-book Micro-Quiz** (and/or brief oral spot-checks) directly based on these exact problems.
2. **Do NOT tamper** with `tests/grade.py`, `benchmark.py`, or `.github/workflows/autograde.yml` (monitored via integrity hash), and do not copy solutions verbatim from classmates.

---

## Grading Rubric (10 Points)

| Milestone | File | Task | Points |
| :--- | :--- | :--- | :---: |
| Commit 1 | `student.json` | Update with your Student ID and Full Name | 1 |
| Commit 2 | `experiment.md` | Run `python benchmark.py`, record Part 1 observations (1 pt) & derive Part 2 scaling predictions (1 pt) | 2 |
| Commit 3 | `algorithms.py` | Implement `fast_power_mod()` via recursive repeated squaring in $O(\log n)$ *(1 pt correctness + 1 pt speed/recursion)* | 2 |
| Commit 4 | `algorithms.py` | Implement `total_file_size()` via multiple recursion in $O(N)$ *(1 pt correctness + 1 pt speed/recursion)* | 2 |
| Commit 5 | `algorithms.py` | Implement `find_first_at_least()` iteratively (eliminating tail recursion) in $O(\log n)$ time, $O(1)$ space *(1 pt correctness + 1 pt speed/iterative)* | 2 |
| Git Audit | Git history | At least 5 incremental commits covering all milestones (total $\ge 6$ commits) | 1 |

---

## Task Specifications

### Task 1: Student Info (`student.json`) — 1 Point
Replace the placeholder values with your real Student ID and Full Name:
```json
{
  "student_id": "6601012610001",
  "full_name": "Somchai Jaidee"
}
```
> **Important:** Do this step **first**, because `benchmark.py` generates personalized experiment sizes from your `student_id`.

---

### Task 2: Observe & Predict Benchmark (`benchmark.py` $\to$ `experiment.md`) — 2 Points
After updating `student.json`, run:
```bash
python benchmark.py
```
This runs three live experiments tailored to your Student ID:
- **Experiment A:** `bad_fibonacci(n)` ($O(2^n)$) vs. `good_fibonacci(n)` ($O(n)$)
- **Experiment B:** `linear_sum` ($O(n)$ stack depth) vs. `binary_sum` ($O(\log n)$ stack depth)
- **Experiment C:** `reverse_recursive` (hits `RecursionError`!) vs. `reverse_iterative` ($O(1)$ space)

Open `experiment.md` and complete:
- **Part 1 — Observe (1 pt):** Record the 5 exact measured values from your terminal output.
- **Part 2 — Predict (1 pt):** Mathematically derive the 4 exact values for larger sizes (`n_fib + 2` and doubled `2 * n_sum`) using recurrence & doubling laws.

---

### Task 3 (Problem 1): `fast_power_mod(base, exp, mod)` — 2 Points
**File:** `algorithms.py` | **Recursion Type:** Linear Recursion | **Target:** $O(\log \text{exp})$

Compute $(\text{base}^{\text{exp}}) \bmod \text{mod}$ for integers `base >= 0`, `exp >= 0`, and `mod >= 1` using **recursive repeated squaring**:

$$\text{power}(x, n) \bmod m = \begin{cases} 1 \bmod m & \text{if } n = 0 \\ \left(x \cdot p^2\right) \bmod m & \text{if } n > 0 \text{ is odd} \\ p^2 \bmod m & \text{if } n > 0 \text{ is even} \end{cases} \quad \text{where } p = \text{power}\!\left(x, \left\lfloor \frac{n}{2} \right\rfloor\right) \bmod m$$

- Must be **recursive** (do **not** use Python's built-in `pow()` or the `**` operator).
- **Correctness (1 pt):** Base cases (`exp == 0`, `mod == 1`, `base == 0`), even/odd exponents, randomized tests.
- **Speed & Recursion Check (1 pt):** Huge exponents up to $\text{exp} = 10^{18}$ (must finish in $< 0.5\text{ s}$ — naive $O(n)$ recursion crashes with `RecursionError`).

---

### Task 4 (Problem 2): `total_file_size(node, ext=None)` — 2 Points
**File:** `algorithms.py` | **Recursion Type:** Multiple Recursion | **Target:** $O(N)$

Given a nested dictionary representing a file system tree:
- **File node:** `{"type": "file", "name": "week2.html", "size": 240}`
- **Folder node:** `{"type": "folder", "name": "slides", "size": 4, "children": [...]}`

Return the total size (in KB) recursively:
- If `ext is None`: sum the `size` of **all folders and all files** in the subtree.
- If `ext` is a string (e.g., `".py"`): sum the `size` of **only file nodes** whose `name` ends with `ext` (do not include folder metadata sizes).
- Must be **recursive**.
- **Correctness (1 pt):** Single file, empty folders, deeply nested sub-folders, extension filtering, randomized trees.
- **Speed & Recursion Check (1 pt):** Large tree of 10,000+ nodes (must finish in $< 0.5\text{ s}$).

---

### Task 5 (Problem 3): `find_first_at_least(sorted_data, target)` — 2 Points
**File:** `algorithms.py` | **Technique:** Eliminating Tail Recursion | **Target:** $O(\log n)$ time, $O(1)$ space

Given a sorted list of integers `sorted_data` (which may contain duplicates) and an integer `target`, return the **smallest index `i`** ($0 \le i \le n$) such that `sorted_data[i] >= target`, or `len(sorted_data)` if all elements are strictly less than `target`.

- Convert the tail-recursive binary search (shown in `algorithms.py`) into an **iterative `while` loop** using $O(1)$ stack space.
- Do **not** call `find_first_at_least` recursively and do **not** use Python's `bisect` module.
- **Examples:**
  - `find_first_at_least([1, 3, 3, 3, 7, 9], 3)` $\to$ `1`
  - `find_first_at_least([1, 3, 3, 3, 7, 9], 4)` $\to$ `4`
  - `find_first_at_least([1, 3, 3, 3, 7, 9], 10)` $\to$ `6`
  - `find_first_at_least([], 5)` $\to$ `0`
- **Correctness (1 pt):** Empty list, duplicates, boundaries, randomized sorted lists.
- **Speed & Iterative Check (1 pt):** 80,000 queries on a list of size 200,000 (must finish in $< 1.2\text{ s}$).

---

## Step-by-Step Git Workflow

1. **Fork** this repository to your own GitHub account and enable **GitHub Actions** in the Actions tab.
2. **Clone** your fork:
   ```bash
   git clone https://github.com/<your-username>/ads-assignment-2.git
   cd ads-assignment-2
   ```
3. **Milestone 1 (1 pt):** Update `student.json`, then commit:
   ```bash
   git add student.json
   git commit -m "chore: add student info"
   ```
4. **Milestone 2 (2 pts):** Run `python benchmark.py`, fill in `experiment.md`, then commit:
   ```bash
   git add experiment.md
   git commit -m "docs: record benchmark observations and scaling predictions"
   ```
5. **Milestone 3 (2 pts):** Implement `fast_power_mod()` in `algorithms.py`, then commit:
   ```bash
   git add algorithms.py
   git commit -m "feat: implement recursive O(log n) fast_power_mod"
   ```
6. **Milestone 4 (2 pts):** Implement `total_file_size()` in `algorithms.py`, then commit:
   ```bash
   git add algorithms.py
   git commit -m "feat: implement multiple recursion total_file_size"
   ```
7. **Milestone 5 (2 pts):** Implement iterative `find_first_at_least()` in `algorithms.py`, then commit:
   ```bash
   git add algorithms.py
   git commit -m "feat: implement iterative O(log n) find_first_at_least"
   ```
8. **Push & Verify:**
   ```bash
   git push origin main
   ```
   Check the **Actions** tab on GitHub for your **Scorecard** and green checkmark (✓).

---

## Local Testing
Run the autograder locally before pushing:
```bash
python tests/grade.py
cat summary.md
```
