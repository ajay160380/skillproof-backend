import random
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


QUESTION_BANK: List[Dict[str, Any]] = [
    # ───────────────────────── PYTHON (Medium / Hard) ─────────────────────────
    {
        "id": "py_longest_consecutive",
        "title": "Longest Consecutive Sequence",
        "difficulty": "medium",
        "language": "python",
        "skills": ["python", "algorithms", "dsa", "backend", "django"],
        "problem_statement": (
            "Write a function `longest_consecutive(nums)` that takes an unsorted list of integers "
            "and returns the length of the longest consecutive elements sequence.\n\n"
            "Requirement: Aim for O(n) time complexity using a hash set rather than sorting.\n\n"
            "Example: Input `[100, 4, 200, 1, 3, 2]` -> Output `4` (sequence: 1, 2, 3, 4)."
        ),
        "starter_code": "def longest_consecutive(nums):\n    # Return the length of the longest consecutive integer sequence in O(n)\n    pass\n",
        "test_cases": [
            {"input": "[100, 4, 200, 1, 3, 2]", "expected_output": "4", "function_name": "longest_consecutive"},
            {"input": "[0, 3, 7, 2, 5, 8, 4, 6, 0, 1]", "expected_output": "9", "function_name": "longest_consecutive"},
            {"input": "[]", "expected_output": "0", "function_name": "longest_consecutive"},
            {"input": "[9, 1, 4, 7, 3, -1, 0, 5, 8, -1, 6]", "expected_output": "7", "function_name": "longest_consecutive"},
        ],
    },
    {
        "id": "py_group_anagrams_count",
        "title": "Largest Anagram Group Size",
        "difficulty": "medium",
        "language": "python",
        "skills": ["python", "nlp", "data", "pandas", "algorithms", "backend"],
        "problem_statement": (
            "Write a function `max_anagram_group(words)` that groups strings that are anagrams "
            "of each other (case-insensitive) and returns the size of the largest anagram group.\n\n"
            "If the list is empty, return `0`.\n\n"
            "Example: Input `[\"eat\", \"tea\", \"tan\", \"ate\", \"nat\", \"bat\"]` -> Output `3`."
        ),
        "starter_code": "def max_anagram_group(words):\n    # Group words by anagram signature and return the largest group size\n    pass\n",
        "test_cases": [
            {"input": "['eat', 'tea', 'tan', 'ate', 'nat', 'bat']", "expected_output": "3", "function_name": "max_anagram_group"},
            {"input": "['Listen', 'Silent', 'Enlist', 'Hello']", "expected_output": "3", "function_name": "max_anagram_group"},
            {"input": "['a']", "expected_output": "1", "function_name": "max_anagram_group"},
            {"input": "[]", "expected_output": "0", "function_name": "max_anagram_group"},
        ],
    },
    {
        "id": "py_merge_intervals_total",
        "title": "Merge Intervals & Total Covered Length",
        "difficulty": "hard",
        "language": "python",
        "skills": ["python", "data", "sql", "pandas", "analytics", "backend", "django"],
        "problem_statement": (
            "Given a list of closed integer intervals `[start, end]`, write a function "
            "`covered_length(intervals)` that merges all overlapping intervals and returns the "
            "total non-overlapping span covered.\n\n"
            "For an interval `[a, b]`, its span is `b - a`.\n\n"
            "Example: Input `[[1, 3], [2, 6], [8, 10]]` -> Merged `[[1, 6], [8, 10]]` -> Output `7`."
        ),
        "starter_code": "def covered_length(intervals):\n    # Merge overlapping intervals and return sum of (end - start)\n    pass\n",
        "test_cases": [
            {"input": "[[1, 3], [2, 6], [8, 10]]", "expected_output": "7", "function_name": "covered_length"},
            {"input": "[[1, 4], [4, 5]]", "expected_output": "4", "function_name": "covered_length"},
            {"input": "[[5, 10], [1, 3], [2, 6]]", "expected_output": "9", "function_name": "covered_length"},
            {"input": "[]", "expected_output": "0", "function_name": "covered_length"},
        ],
    },
    {
        "id": "py_subarray_sum_k",
        "title": "Subarray Sum Equals K",
        "difficulty": "hard",
        "language": "python",
        "skills": ["python", "ml", "machine learning", "data", "algorithms", "scikit-learn"],
        "problem_statement": (
            "Write a function `count_subarrays(nums, k)` that returns the total number of "
            "contiguous subarrays whose sum equals `k`. Numbers may be negative or zero.\n\n"
            "Requirement: Use prefix sums + hash map for O(n) time.\n\n"
            "Example: Input `([1, 1, 1], 2)` -> Output `2`."
        ),
        "starter_code": "def count_subarrays(nums, k):\n    # Count contiguous subarrays summing to k using prefix sums\n    pass\n",
        "test_cases": [
            {"input": "([1, 1, 1], 2)", "expected_output": "2", "function_name": "count_subarrays"},
            {"input": "([1, 2, 3], 3)", "expected_output": "2", "function_name": "count_subarrays"},
            {"input": "([1, -1, 0], 0)", "expected_output": "3", "function_name": "count_subarrays"},
            {"input": "([3, 4, 7, 2, -3, 1, 4, 2], 7)", "expected_output": "4", "function_name": "count_subarrays"},
        ],
    },
    {
        "id": "py_valid_parentheses_extended",
        "title": "Balanced Brackets Validator",
        "difficulty": "medium",
        "language": "python",
        "skills": ["python", "django", "backend", "api", "sql"],
        "problem_statement": (
            "Write a function `is_balanced(expr)` that ignores non-bracket characters and returns "
            "`True` if all parentheses `()`, brackets `[]`, and braces `{}` are properly nested "
            "and closed in the exact right order, otherwise `False`.\n\n"
            "Example: Input `\"{a + [b * (c - d)]}\"` -> Output `True`."
        ),
        "starter_code": "def is_balanced(expr):\n    # Validate bracket nesting while ignoring non-bracket characters\n    pass\n",
        "test_cases": [
            {"input": "'{a + [b * (c - d)]}'", "expected_output": "True", "function_name": "is_balanced"},
            {"input": "'([)]'", "expected_output": "False", "function_name": "is_balanced"},
            {"input": "'((({[]})))'", "expected_output": "True", "function_name": "is_balanced"},
            {"input": "'{[}'", "expected_output": "False", "function_name": "is_balanced"},
        ],
    },
    {
        "id": "py_moving_average_outlier",
        "title": "Peak Rolling Sum (Window K)",
        "difficulty": "medium",
        "language": "python",
        "skills": ["python", "pandas", "numpy", "data", "analytics", "ml", "scikit-learn", "tensorflow"],
        "problem_statement": (
            "Write a function `max_window_sum(values, k)` that computes the maximum sum of any "
            "contiguous window of length `k` inside `values`.\n\n"
            "If `k <= 0` or `k > len(values)`, return `0`.\n\n"
            "Example: Input `([2, 1, 5, 1, 3, 2], 3)` -> Output `9` (window `[5, 1, 3]`)."
        ),
        "starter_code": "def max_window_sum(values, k):\n    # Use a sliding window to find the maximum sum of k consecutive elements\n    pass\n",
        "test_cases": [
            {"input": "([2, 1, 5, 1, 3, 2], 3)", "expected_output": "9", "function_name": "max_window_sum"},
            {"input": "([2, 3, 4, 1, 5], 2)", "expected_output": "7", "function_name": "max_window_sum"},
            {"input": "([-5, -2, -8, -1], 2)", "expected_output": "-7", "function_name": "max_window_sum"},
            {"input": "([1, 2], 5)", "expected_output": "0", "function_name": "max_window_sum"},
        ],
    },
    {
        "id": "py_top_k_frequent_sum",
        "title": "Sum of Top-K Frequent Elements",
        "difficulty": "medium",
        "language": "python",
        "skills": ["python", "data", "ml", "pandas", "sql", "django", "backend"],
        "problem_statement": (
            "Write a function `sum_top_k_frequent(nums, k)` that identifies the `k` most frequent "
            "distinct integers in `nums` and returns their sum.\n\n"
            "Assume the top-k frequencies are uniquely determined for the provided inputs.\n\n"
            "Example: Input `([1, 1, 1, 2, 2, 3], 2)` -> Top 2 are `1` and `2` -> Output `3`."
        ),
        "starter_code": "def sum_top_k_frequent(nums, k):\n    # Return the sum of the k most frequent distinct numbers\n    pass\n",
        "test_cases": [
            {"input": "([1, 1, 1, 2, 2, 3], 2)", "expected_output": "3", "function_name": "sum_top_k_frequent"},
            {"input": "([4, 4, 4, 6, 6, 1], 1)", "expected_output": "4", "function_name": "sum_top_k_frequent"},
            {"input": "([5, 5, 2, 2, 2, 9, 9, 9, 9], 2)", "expected_output": "11", "function_name": "sum_top_k_frequent"},
        ],
    },
    {
        "id": "py_min_coin_change",
        "title": "Minimum Coins for Amount (DP)",
        "difficulty": "hard",
        "language": "python",
        "skills": ["python", "algorithms", "dsa", "ml", "backend"],
        "problem_statement": (
            "Write a function `min_coins(coins, amount)` that returns the fewest number of coins "
            "needed to make up `amount`. You may use each coin denomination an unlimited number of times.\n\n"
            "If `amount` cannot be formed, return `-1`.\n\n"
            "Example: Input `([1, 2, 5], 11)` -> Output `3` (5 + 5 + 1)."
        ),
        "starter_code": "def min_coins(coins, amount):\n    # Use dynamic programming to compute minimum coins needed\n    pass\n",
        "test_cases": [
            {"input": "([1, 2, 5], 11)", "expected_output": "3", "function_name": "min_coins"},
            {"input": "([2], 3)", "expected_output": "-1", "function_name": "min_coins"},
            {"input": "([1, 3, 4], 6)", "expected_output": "2", "function_name": "min_coins"},
            {"input": "([1, 5, 10], 0)", "expected_output": "0", "function_name": "min_coins"},
        ],
    },
    # ───────────────────────── JAVASCRIPT (Medium / Hard) ─────────────────────
    {
        "id": "js_longest_unique_substr",
        "title": "Longest Substring Without Repeating Characters",
        "difficulty": "medium",
        "language": "javascript",
        "skills": ["javascript", "react", "frontend", "node", "typescript"],
        "problem_statement": (
            "Write a function `lengthOfLongestSubstring(s)` that returns the length of the "
            "longest substring without repeating characters.\n\n"
            "Requirement: Use a sliding window in O(n) time.\n\n"
            "Example: Input `\"abcabcbb\"` -> Output `3` (\"abc\")."
        ),
        "starter_code": "function lengthOfLongestSubstring(s) {\n  // Sliding window solution\n}\n",
        "test_cases": [
            {"input": "\"abcabcbb\"", "expected_output": "3", "function_name": "lengthOfLongestSubstring"},
            {"input": "\"bbbbb\"", "expected_output": "1", "function_name": "lengthOfLongestSubstring"},
            {"input": "\"pwwkew\"", "expected_output": "3", "function_name": "lengthOfLongestSubstring"},
            {"input": "\"\"", "expected_output": "0", "function_name": "lengthOfLongestSubstring"},
        ],
    },
    {
        "id": "js_flatten_sum",
        "title": "Deep Nested Array Sum",
        "difficulty": "medium",
        "language": "javascript",
        "skills": ["javascript", "react", "frontend", "node"],
        "problem_statement": (
            "Write a function `deepSum(arr)` that recursively traverses an arbitrarily nested "
            "array of integers and returns the sum of all numeric elements.\n\n"
            "Example: Input `[1, [2, [3, 4], 5], 6]` -> Output `21`."
        ),
        "starter_code": "function deepSum(arr) {\n  // Sum all numbers across arbitrarily nested arrays\n}\n",
        "test_cases": [
            {"input": "[1, [2, [3, 4], 5], 6]", "expected_output": "21", "function_name": "deepSum"},
            {"input": "[[[10]], [-3, [3]]]", "expected_output": "10", "function_name": "deepSum"},
            {"input": "[]", "expected_output": "0", "function_name": "deepSum"},
        ],
    },
    {
        "id": "js_product_except_self_max",
        "title": "Valid Palindrome After Ignoring Non-Alphanumerics",
        "difficulty": "medium",
        "language": "javascript",
        "skills": ["javascript", "react", "frontend", "typescript"],
        "problem_statement": (
            "Write a function `isCleanPalindrome(s)` that returns `true` if `s` is a palindrome "
            "after converting all uppercase letters into lowercase and removing all non-alphanumeric "
            "characters, otherwise `false`.\n\n"
            "Example: Input `\"A man, a plan, a canal: Panama\"` -> Output `true`."
        ),
        "starter_code": "function isCleanPalindrome(s) {\n  // Normalize string and check using two pointers\n}\n",
        "test_cases": [
            {"input": "\"A man, a plan, a canal: Panama\"", "expected_output": "true", "function_name": "isCleanPalindrome"},
            {"input": "\"race a car\"", "expected_output": "false", "function_name": "isCleanPalindrome"},
            {"input": "\"0P\"", "expected_output": "false", "function_name": "isCleanPalindrome"},
        ],
    },
    {
        "id": "js_balanced_brackets",
        "title": "Balanced Brackets Validator (JS)",
        "difficulty": "hard",
        "language": "javascript",
        "skills": ["javascript", "react", "node", "algorithms"],
        "problem_statement": (
            "Write a function `isBalanced(str)` that returns `true` if all `()`, `[]`, and `{}` "
            "brackets in `str` are balanced and properly nested, ignoring any other characters.\n\n"
            "Example: Input `\"fn({a: [1, 2]})\"` -> Output `true`."
        ),
        "starter_code": "function isBalanced(str) {\n  // Use a stack to verify proper nesting\n}\n",
        "test_cases": [
            {"input": "\"fn({a: [1, 2]})\"", "expected_output": "true", "function_name": "isBalanced"},
            {"input": "\"([)]\"", "expected_output": "false", "function_name": "isBalanced"},
            {"input": "\"{[()()]}\"", "expected_output": "true", "function_name": "isBalanced"},
        ],
    },
]


def _get_user_resume_skills(user) -> set:
    try:
        from resumes.models import Resume
        resume = Resume.objects.filter(user=user).order_by("-uploaded_at").first()
        if not resume or not resume.extracted_skills:
            return set()
        raw = resume.extracted_skills
        skills = set()
        if isinstance(raw, list):
            for s in raw:
                if isinstance(s, str):
                    skills.add(s.lower().strip())
                elif isinstance(s, dict) and s.get("name"):
                    skills.add(str(s["name"]).lower().strip())
        elif isinstance(raw, dict):
            for vals in raw.values():
                if isinstance(vals, list):
                    for s in vals:
                        if isinstance(s, str):
                            skills.add(s.lower().strip())
        return skills
    except Exception as exc:
        logger.debug("Could not read resume skills for user %s: %s", getattr(user, "id", None), exc)
        return set()


def pick_question_for_attempt(user, test, language: str = "python") -> Optional[Dict[str, Any]]:
    """
    Pick a non-repeating, medium/hard, resume-aware coding question for a new attempt.
    Falls back to cycling unseen questions only after the user has seen every question
    in that language pool.
    """
    from assessments.models import TestAttempt

    pool = [q for q in QUESTION_BANK if q["language"] == language]
    if not pool:
        return None

    # Find previously assigned question IDs for this user & test
    past_ids = []
    for past_q in (
        TestAttempt.objects.filter(user=user, test=test)
        .exclude(assigned_question__isnull=True)
        .order_by("-started_at")
        .values_list("assigned_question", flat=True)
    ):
        if isinstance(past_q, dict) and past_q.get("id"):
            past_ids.append(past_q["id"])

    seen_set = set(past_ids)
    unseen = [q for q in pool if q["id"] not in seen_set]

    if not unseen:
        # User completed all questions in this language; exclude only the most recent one
        last_id = past_ids[0] if past_ids else None
        unseen = [q for q in pool if q["id"] != last_id] or pool

    # Score unseen pool by overlap with candidate's resume skills + prefer tough questions
    resume_skills = _get_user_resume_skills(user)

    def _score(q: Dict[str, Any]) -> int:
        overlap = sum(
            1 for sk in q.get("skills", [])
            if any(sk in rs or rs in sk for rs in resume_skills)
        )
        difficulty_bonus = 2 if q.get("difficulty") == "hard" else 1
        return overlap * 3 + difficulty_bonus

    scored = sorted(unseen, key=_score, reverse=True)
    best_score = _score(scored[0])
    # Keep candidates within 2 points of top match so repeated attempts stay varied & challenging
    top_candidates = [q for q in scored if _score(q) >= max(best_score - 2, 0)]
    chosen = random.choice(top_candidates)
    return dict(chosen)
