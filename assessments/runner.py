import json
import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

PISTON_DEFAULT_URL = "https://emkc.org/api/v2/piston/execute"
WANDBOX_API_URL = "https://wandbox.org/api/compile.json"

WANDBOX_COMPILERS = {
    "python": "cpython-3.14.10",
    "javascript": "nodejs-20.17.0",
    "c++": "gcc-13.2.0",
    "c": "gcc-13.2.0-c",
}


class RunnerUnavailableError(Exception):
    """Raised when the external sandbox runner is unreachable, unconfigured, or errors."""


@dataclass
class RunnerResult:
    pass_rate: float
    passed: int
    total: int
    details: List[Dict[str, Any]] = field(default_factory=list)


def detect_language(category_name: str = "", test_title: str = "") -> str:
    combined = f"{category_name} {test_title}".lower()
    if "python" in combined or "django" in combined or "scikit" in combined:
        return "python"
    if "javascript" in combined or "node" in combined or "react" in combined:
        return "javascript"
    if "java" in combined:
        return "java"
    if "c++" in combined or "cpp" in combined:
        return "c++"
    if re.search(r"\bc\b", combined):
        return "c"
    return "python"


def _extract_python_func_name(code: str, fallback: Optional[str] = None) -> Optional[str]:
    if fallback:
        return fallback
    match = re.search(r"^\s*def\s+([a-zA-Z_]\w*)\s*\(", code, re.MULTILINE)
    return match.group(1) if match else None


def _extract_js_func_name(code: str, fallback: Optional[str] = None) -> Optional[str]:
    if fallback:
        return fallback
    match = re.search(r"\bfunction\s+([a-zA-Z_]\w*)\s*\(", code)
    if match:
        return match.group(1)
    match = re.search(r"\b(?:const|let|var)\s+([a-zA-Z_]\w*)\s*=\s*(?:\([^)]*\)|[a-zA-Z_]\w*)\s*=>", code)
    return match.group(1) if match else None


class PistonRunner:
    """
    Executes untrusted user submissions strictly inside the external Piston sandbox API.
    Never executes user code in the Django/Celery host process.
    """

    def __init__(self, url: Optional[str] = None, api_key: Optional[str] = None, timeout: int = 15):
        self.url = url or getattr(settings, "RUNNER_URL", "") or PISTON_DEFAULT_URL
        self.api_key = api_key if api_key is not None else getattr(settings, "RUNNER_API_KEY", "")
        self.timeout = timeout

    def _execute_wandbox(self, language: str, content: str, stdin: str = "") -> Dict[str, Any]:
        compiler = WANDBOX_COMPILERS.get(language)
        if not compiler:
            raise RunnerUnavailableError(f"Language '{language}' is not supported on Wandbox sandbox.")

        payload = {
            "compiler": compiler,
            "code": content,
            "stdin": stdin,
        }
        try:
            resp = requests.post(WANDBOX_API_URL, json=payload, timeout=self.timeout)
        except requests.RequestException as exc:
            logger.exception("Wandbox runner request failed: %s", exc)
            raise RunnerUnavailableError(f"Sandbox runner unreachable: {exc}") from exc

        if resp.status_code != 200:
            logger.warning("Wandbox runner returned HTTP %s: %s", resp.status_code, resp.text[:200])
            raise RunnerUnavailableError(f"Sandbox runner returned HTTP {resp.status_code}.")

        try:
            data = resp.json()
        except ValueError as exc:
            raise RunnerUnavailableError("Wandbox runner returned invalid JSON.") from exc

        return {
            "run": {
                "stdout": data.get("program_output") or "",
                "stderr": (data.get("program_error") or data.get("compiler_error") or ""),
                "code": int(data.get("status", 0)) if str(data.get("status", "0")).isdigit() else 1,
            }
        }

    def _execute(self, language: str, filename: str, content: str, stdin: str = "") -> Dict[str, Any]:
        if not self.url:
            raise RunnerUnavailableError("RUNNER_URL is not configured.")

        # If using the default public Piston URL (now whitelist-only as of Feb 2026) and no API key,
        # use the free Wandbox sandbox directly for supported languages.
        using_default_public_piston = (
            self.url == PISTON_DEFAULT_URL and not self.api_key
        )
        if using_default_public_piston and language in WANDBOX_COMPILERS:
            return self._execute_wandbox(language, content, stdin=stdin)

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "language": language,
            "version": "*",
            "files": [{"name": filename, "content": content}],
            "stdin": stdin,
            "compile_timeout": 10000,
            "run_timeout": 5000,
            "run_memory_limit": 128 * 1024 * 1024,
        }

        try:
            resp = requests.post(self.url, json=payload, headers=headers, timeout=self.timeout)
        except requests.RequestException as exc:
            logger.exception("Piston runner request failed: %s", exc)
            if language in WANDBOX_COMPILERS:
                logger.info("Falling back to Wandbox sandbox for %s", language)
                return self._execute_wandbox(language, content, stdin=stdin)
            raise RunnerUnavailableError(f"Sandbox runner unreachable: {exc}") from exc

        if resp.status_code != 200:
            logger.warning("Piston runner returned HTTP %s: %s", resp.status_code, resp.text[:200])
            if language in WANDBOX_COMPILERS and resp.status_code in (401, 403, 429, 500, 502, 503):
                logger.info("Falling back to Wandbox sandbox for %s after HTTP %s", language, resp.status_code)
                return self._execute_wandbox(language, content, stdin=stdin)
            raise RunnerUnavailableError(f"Sandbox runner returned HTTP {resp.status_code}.")

        try:
            data = resp.json()
        except ValueError as exc:
            raise RunnerUnavailableError("Sandbox runner returned invalid JSON.") from exc

        if "run" not in data:
            raise RunnerUnavailableError("Sandbox runner response missing 'run' output.")
        return data

    def run_tests(self, code: str, test_cases: List[Dict[str, Any]], language: str = "python") -> RunnerResult:
        if not test_cases or not isinstance(test_cases, list):
            raise RunnerUnavailableError("No automated test cases configured for this assessment.")

        if language == "python":
            return self._run_python_tests(code, test_cases)
        if language == "javascript":
            return self._run_javascript_tests(code, test_cases)
        return self._run_stdin_tests(code, test_cases, language)

    def _run_python_tests(self, code: str, test_cases: List[Dict[str, Any]]) -> RunnerResult:
        explicit_fn = next((tc.get("function_name") for tc in test_cases if tc.get("function_name")), None)
        fn_name = _extract_python_func_name(code, explicit_fn)
        if not fn_name:
            return RunnerResult(
                pass_rate=0.0,
                passed=0,
                total=len(test_cases),
                details=[{"error": "No function definition found in submission."}],
            )

        harness_cases = [
            {
                "input": tc.get("input", ""),
                "expected": str(tc.get("expected_output", "")).strip(),
                "fn": tc.get("function_name") or fn_name,
            }
            for tc in test_cases
        ]

        harness = (
            f"{code}\n\n"
            "import json as __sp_json, ast as __sp_ast\n"
            f"__sp_cases = {json.dumps(harness_cases)}\n"
            "__sp_results = []\n"
            "for __c in __sp_cases:\n"
            "    try:\n"
            "        __fn = globals().get(__c['fn'])\n"
            "        if not callable(__fn):\n"
            "            __sp_results.append({'passed': False, 'error': 'Function not found'})\n"
            "            continue\n"
            "        __raw_in = __c['input']\n"
            "        try:\n"
            "            __arg = __sp_ast.literal_eval(__raw_in) if isinstance(__raw_in, str) else __raw_in\n"
            "        except Exception:\n"
            "            __arg = __raw_in\n"
            "        if isinstance(__arg, tuple):\n"
            "            __out = __fn(*__arg)\n"
            "        else:\n"
            "            __out = __fn(__arg)\n"
            "        __actual = str(__out).strip()\n"
            "        __expected = str(__c['expected']).strip()\n"
            "        __sp_results.append({'passed': __actual.lower() == __expected.lower(), 'actual': __actual, 'expected': __expected})\n"
            "    except Exception as __e:\n"
            "        __sp_results.append({'passed': False, 'error': str(__e)})\n"
            "print('__SP_JSON__' + __sp_json.dumps(__sp_results))\n"
        )

        data = self._execute("python", "solution.py", harness)
        stdout = (data.get("run", {}).get("stdout") or "").strip()
        marker = "__SP_JSON__"
        if marker not in stdout:
            stderr = (data.get("run", {}).get("stderr") or "Execution error").strip()
            return RunnerResult(
                pass_rate=0.0,
                passed=0,
                total=len(test_cases),
                details=[{"passed": False, "error": stderr[:300]}],
            )

        json_part = stdout.split(marker)[-1].strip()
        try:
            details = json.loads(json_part)
        except ValueError:
            raise RunnerUnavailableError("Could not parse sandbox output.")

        passed = sum(1 for d in details if d.get("passed"))
        total = max(len(test_cases), 1)
        return RunnerResult(pass_rate=passed / total, passed=passed, total=len(test_cases), details=details)

    def _run_javascript_tests(self, code: str, test_cases: List[Dict[str, Any]]) -> RunnerResult:
        explicit_fn = next((tc.get("function_name") for tc in test_cases if tc.get("function_name")), None)
        fn_name = _extract_js_func_name(code, explicit_fn)
        if not fn_name:
            return RunnerResult(
                pass_rate=0.0,
                passed=0,
                total=len(test_cases),
                details=[{"error": "No function definition found in submission."}],
            )

        harness_cases = [
            {
                "input": tc.get("input", ""),
                "expected": str(tc.get("expected_output", "")).strip(),
                "fn": tc.get("function_name") or fn_name,
            }
            for tc in test_cases
        ]

        harness = (
            f"{code}\n\n"
            f"const __spCases = {json.dumps(harness_cases)};\n"
            "const __spResults = __spCases.map((c) => {\n"
            "  try {\n"
            "    const fn = eval(c.fn);\n"
            "    if (typeof fn !== 'function') return { passed: false, error: 'Function not found' };\n"
            "    let arg = c.input;\n"
            "    if (typeof arg === 'string') { try { arg = JSON.parse(arg); } catch {} }\n"
            "    const out = fn(arg);\n"
            "    const actual = String(out).trim();\n"
            "    const expected = String(c.expected).trim();\n"
            "    return { passed: actual.toLowerCase() === expected.toLowerCase(), actual, expected };\n"
            "  } catch (e) {\n"
            "    return { passed: false, error: String(e) };\n"
            "  }\n"
            "});\n"
            "console.log('__SP_JSON__' + JSON.stringify(__spResults));\n"
        )

        data = self._execute("javascript", "solution.js", harness)
        stdout = (data.get("run", {}).get("stdout") or "").strip()
        marker = "__SP_JSON__"
        if marker not in stdout:
            stderr = (data.get("run", {}).get("stderr") or "Execution error").strip()
            return RunnerResult(
                pass_rate=0.0,
                passed=0,
                total=len(test_cases),
                details=[{"passed": False, "error": stderr[:300]}],
            )

        json_part = stdout.split(marker)[-1].strip()
        try:
            details = json.loads(json_part)
        except ValueError:
            raise RunnerUnavailableError("Could not parse sandbox output.")

        passed = sum(1 for d in details if d.get("passed"))
        total = max(len(test_cases), 1)
        return RunnerResult(pass_rate=passed / total, passed=passed, total=len(test_cases), details=details)

    def _run_stdin_tests(self, code: str, test_cases: List[Dict[str, Any]], language: str) -> RunnerResult:
        ext_map = {"java": "Main.java", "c++": "main.cpp", "c": "main.c"}
        filename = ext_map.get(language, "solution.txt")
        details = []
        passed = 0
        for tc in test_cases:
            stdin = str(tc.get("input", ""))
            expected = str(tc.get("expected_output", "")).strip()
            data = self._execute(language, filename, code, stdin=stdin)
            actual = (data.get("run", {}).get("stdout") or "").strip()
            ok = actual.lower() == expected.lower()
            if ok:
                passed += 1
            details.append({"passed": ok, "actual": actual, "expected": expected})
        total = max(len(test_cases), 1)
        return RunnerResult(pass_rate=passed / total, passed=passed, total=len(test_cases), details=details)
