from __future__ import annotations

from typing import Any


def fast_power_mod(base: int, exp: int, mod: int) -> int:
    """Compute (base ** exp) % mod using RECURSIVE repeated squaring.

    Requirements:
      - Must be implemented recursively (linear recursion).
      - Do NOT use the built-in pow() function or the ** operator.
      - Handle exp == 0 (note: if mod == 1, return 0; otherwise 1 % mod).
      - Must handle very large exponents (up to exp = 10**18) in O(log exp) time.

    Examples:
      fast_power_mod(2, 13, 1000) -> 192   (since 2^13 = 8192, 8192 % 1000 = 192)
      fast_power_mod(3, 0, 7)     -> 1
      fast_power_mod(5, 10, 1)    -> 0

    Target Time Complexity: O(log exp)
    """
    # TODO (Commit 3): Implement recursive repeated squaring in O(log exp) time
    if mod == 1:
        return 0
    
    if exp == 0:
        return 1 % mod
    
    if base == 0:
        return 0
    
    p = fast_power_mod(base, exp // 2, mod)
    p = (p * p) % mod
    
    if exp % 2 == 1:
        return (base * p) % mod
    return p


def total_file_size(node: dict[str, Any], ext: str | None = None) -> int:
    """Compute total disk usage (in KB) of a nested folder/file tree using MULTIPLE recursion.

    Node schema:
      - File node:
          {"type": "file", "name": "lab1.py", "size": 12}
      - Folder node:
          {"type": "folder", "name": "labs", "size": 4, "children": [ ... ]}

    Rules:
      - Must be implemented recursively.
      - If ext is None:
          Return the total size of ALL folders (including their own metadata `size`)
          and ALL files inside `node`'s subtree.
      - If ext is a string (e.g., ".py", ".html"):
          Return the total size of ONLY file nodes whose `name` ends with `ext`
          (case-sensitive). Do NOT include folder metadata sizes when filtering by ext.
      - A folder may have an empty `children` list [].

    Target Time Complexity: O(N), where N is the total number of nodes in the tree.
    """
    # TODO (Commit 4): Implement multiple recursion over folder children
    if node["type"] == "file":
        if ext is None or node["name"].endswith(ext):
            return node["size"]
        return 0

    total = 0
    
    if ext is None:
        total += node["size"]

    for child in node["children"]:
        total += total_file_size(child, ext)

    return total


def find_first_at_least(sorted_data: list[int], target: int) -> int:
    """Return the smallest index i in [0, len(sorted_data)] such that
    sorted_data[i] >= target (or len(sorted_data) if every element is < target).

    Context (Eliminating Tail Recursion):
      Consider this tail-recursive binary search for the lower bound:

          def _rec(data, target, low, high):
              if low >= high:
                  return low
              mid = (low + high) // 2
              if data[mid] < target:
                  return _rec(data, target, mid + 1, high)
              else:
                  return _rec(data, target, low, mid)

    Requirements:
      - Eliminate tail recursion: implement ITERATIVELY using a `while` loop
        (do NOT call find_first_at_least recursively and do NOT import `bisect`).
      - Must handle empty lists, duplicate values, and targets smaller/larger
        than all elements.

    Examples:
      find_first_at_least([1, 3, 3, 3, 7, 9], 3)  -> 1
      find_first_at_least([1, 3, 3, 3, 7, 9], 4)  -> 4
      find_first_at_least([1, 3, 3, 3, 7, 9], 10) -> 6
      find_first_at_least([], 5)                  -> 0

    Target Time Complexity: O(log n) | Target Space Complexity: O(1)
    """
    # TODO (Commit 5): Implement iteratively (eliminating tail recursion) in O(log n) time, O(1) space
    low = 0
    high = len(sorted_data)

    while low < high:
        mid = (low + high) // 2

        if sorted_data[mid] < target:
            low = mid + 1
        else:
            high = mid

    return low
