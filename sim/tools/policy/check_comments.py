from __future__ import annotations

import argparse
import re
import sys
import tokenize
from io import StringIO
from pathlib import Path

EXEMPT_DIRS = {"vendor", ".cache", ".venv", ".artifacts", "build", "__pycache__", ".git"}
CPP_SUFFIXES = {".cpp", ".cc", ".cxx", ".h", ".hpp", ".hh"}
PY_SUFFIXES = {".py"}
PS_SUFFIXES = {".ps1", ".psm1"}
CRITICAL = re.compile(r"^critical:\s*\S")
PY_DIRECTIVE = re.compile(
    r"^(?:"
    r"type:\s*ignore|noqa\b|fmt:\s*(?:off|on|skip)|pylint:|pragma:\s*no\s*cover|"
    r"pyright:|ruff:|nosec\b|mypy:|isort:|flake8:|pytest:|coverage:|bandit:|"
    r"yapf:|docformatter:|pyre-|pytype:|coding[:=]|-\*- coding"
    r")"
)
PS_DIRECTIVE = re.compile(r"^(?:requires\b|region\b|endregion\b|PSScriptAnalyzer\w*)", re.IGNORECASE)


def _allowed_cpp(content: str) -> bool:
    return bool(CRITICAL.match(content.strip()))


def _allowed_py(content: str) -> bool:
    text = content.strip()
    if text.startswith("!"):
        return True
    return bool(CRITICAL.match(text) or PY_DIRECTIVE.match(text))


def _allowed_ps(content: str) -> bool:
    text = content.strip()
    return bool(CRITICAL.match(text) or PS_DIRECTIVE.match(text))


def _scan_cpp(text: str, rel: str) -> list[str]:
    findings: list[str] = []
    i = 0
    n = len(text)
    line = 1
    col = 1

    def advance(chunk: str) -> None:
        nonlocal line, col
        newlines = chunk.count("\n")
        if newlines:
            line += newlines
            col = len(chunk) - chunk.rfind("\n")
        else:
            col += len(chunk)

    def report(at_line: int, at_col: int, message: str) -> None:
        findings.append(f"{rel}:{at_line}:{at_col}: {message}")

    while i < n:
        ch = text[i]
        if ch == "\n":
            advance(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            start_line, start_col = line, col
            end = text.find("\n", i)
            if end == -1:
                end = n
            body = text[i + 2:end]
            if not _allowed_cpp(body):
                report(start_line, start_col, "comment must be '// critical: <reason>'")
            advance(text[i:end])
            i = end
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            start_line, start_col = line, col
            end = text.find("*/", i + 2)
            if end == -1:
                end = n
            else:
                end += 2
            report(start_line, start_col, "block comments are banned; use '// critical: <reason>'")
            advance(text[i:end])
            i = end
            continue
        if ch == "R" and i + 1 < n and text[i + 1] == '"' and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            paren = text.find("(", i + 2)
            if paren != -1:
                delim = text[i + 2:paren]
                closing = ")" + delim + '"'
                end = text.find(closing, paren + 1)
                end = n if end == -1 else end + len(closing)
                advance(text[i:end])
                i = end
                continue
        if ch == '"':
            start_line, start_col = line, col
            j = i + 1
            while j < n:
                if text[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            advance(text[i:j])
            i = j
            continue
        if ch == "'":
            if i > 0 and (text[i - 1].isalnum()):
                advance(ch)
                i += 1
                continue
            start_line, start_col = line, col
            j = i + 1
            while j < n:
                if text[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if text[j] == "'":
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            advance(text[i:j])
            i = j
            continue
        advance(ch)
        i += 1
    return findings


def _scan_py(text: str, rel: str) -> list[str]:
    findings: list[str] = []
    lines = text.splitlines()
    try:
        for tok in tokenize.generate_tokens(StringIO(text).readline):
            if tok.type != tokenize.COMMENT:
                continue
            body = tok.string[1:]
            if tok.start[0] == 1 and body.startswith("!"):
                continue
            if not _allowed_py(body):
                findings.append(f"{rel}:{tok.start[0]}:{tok.start[1] + 1}: comment must be '# critical: <reason>' or a tool directive")
    except (tokenize.TokenError, IndentationError) as exc:
        where = getattr(exc, "args", ["", (1, 1)])[1] if exc.args else (1, 1)
        line = where[0] if isinstance(where, tuple) else 1
        findings.append(f"{rel}:{line}:1: python tokenizer error: {exc}")
    return findings


def _scan_ps(text: str, rel: str) -> list[str]:
    findings: list[str] = []
    i = 0
    n = len(text)
    line = 1
    col = 1

    def advance(chunk: str) -> None:
        nonlocal line, col
        newlines = chunk.count("\n")
        if newlines:
            line += newlines
            col = len(chunk) - chunk.rfind("\n")
        else:
            col += len(chunk)

    def report(at_line: int, at_col: int, message: str) -> None:
        findings.append(f"{rel}:{at_line}:{at_col}: {message}")

    def token_boundary(idx: int) -> bool:
        if idx == 0:
            return True
        prev = text[idx - 1]
        return prev.isspace() or prev in ";({|,"

    while i < n:
        ch = text[i]
        if ch == "\n":
            advance(ch)
            i += 1
            continue
        if ch == "@" and i + 1 < n and text[i + 1] in "'\"":
            quote = text[i + 1]
            newline = text.find("\n", i + 2)
            if newline != -1:
                closing = "\n" + quote + "@"
                end = text.find(closing, newline)
                if end != -1:
                    end += len(closing)
                    advance(text[i:end])
                    i = end
                    continue
        if ch == "'" or ch == '"':
            quote = ch
            start_line, start_col = line, col
            j = i + 1
            while j < n:
                if quote == '"' and text[j] == "`" and j + 1 < n:
                    j += 2
                    continue
                if quote == "'" and text[j] == "'" and j + 1 < n and text[j + 1] == "'":
                    j += 2
                    continue
                if text[j] == quote:
                    j += 1
                    break
                j += 1
            if j >= n and (n == 0 or text[n - 1] != quote):
                report(start_line, start_col, "unterminated string literal")
            advance(text[i:j])
            i = j
            continue
        if ch == "<" and i + 1 < n and text[i + 1] == "#" and token_boundary(i):
            start_line, start_col = line, col
            end = text.find("#>", i + 2)
            if end == -1:
                end = n
            else:
                end += 2
            report(start_line, start_col, "block comments are banned; use '# critical: <reason>'")
            advance(text[i:end])
            i = end
            continue
        if ch == "#" and token_boundary(i):
            start_line, start_col = line, col
            end = text.find("\n", i)
            if end == -1:
                end = n
            body = text[i + 1:end]
            if not _allowed_ps(body):
                report(start_line, start_col, "comment must be '# critical: <reason>' or a tool directive")
            advance(text[i:end])
            i = end
            continue
        advance(ch)
        i += 1
    return findings


def scan_file(path: Path, base: Path) -> list[str]:
    rel = path.relative_to(base).as_posix()
    text = path.read_text(encoding="utf-8-sig")
    suffix = path.suffix.lower()
    if suffix in CPP_SUFFIXES:
        return _scan_cpp(text, rel)
    if suffix in PY_SUFFIXES:
        return _scan_py(text, rel)
    if suffix in PS_SUFFIXES:
        return _scan_ps(text, rel)
    return []


def scan(root: Path) -> list[str]:
    findings: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in EXEMPT_DIRS for part in path.relative_to(root).parts):
            continue
        if path.suffix.lower() not in CPP_SUFFIXES | PY_SUFFIXES | PS_SUFFIXES:
            continue
        findings.extend(scan_file(path, root))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args(argv)
    default_root = Path(__file__).resolve().parents[2]
    roots = [Path(p).resolve() for p in args.paths] if args.paths else [default_root]
    all_findings: list[str] = []
    for root in roots:
        if root.is_file():
            all_findings.extend(scan_file(root, root.parent))
        else:
            all_findings.extend(scan(root))
    for finding in all_findings:
        print(finding)
    if all_findings:
        print(f"comment_policy=fail findings={len(all_findings)}")
        return 1
    print("comment_policy=ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
