"""Migration pre-check rules for SharePoint Online.

Each rule is a function Item-list -> iterable of Issue. Register new rules with @rule.
Limits reflect documented SharePoint Online restrictions; verify against Microsoft's
current "Restrictions and limitations" page before relying on them for a real cutover.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, Iterable

from .models import Issue, Item, Severity

MAX_URL_LENGTH = 400                 # decoded path incl. site + library
MAX_FILE_BYTES = 250 * 1024**3       # 250 GB
LARGE_FILE_BYTES = 2 * 1024**3       # warn above 2 GB (slow / fragile uploads)
MAX_DEPTH_WARN = 8                   # deep trees are hard to browse and hit the URL limit
INVALID_CHARS = set('"*:<>?/\\|')
RESERVED_NAMES = {
    "con", "prn", "aux", "nul", ".lock", "desktop.ini",
    *(f"com{i}" for i in range(10)), *(f"lpt{i}" for i in range(10)),
}
BLOCKED_PREFIXES = ("~$", "_vti_")

RuleFn = Callable[[list[Item], int], Iterable[Issue]]
RULES: dict[str, RuleFn] = {}


def rule(fn: RuleFn) -> RuleFn:
    RULES[fn.__name__] = fn
    return fn


@rule
def path_length(items, base_length):
    for it in items:
        total = base_length + 1 + len(it.path)
        if total > MAX_URL_LENGTH:
            yield Issue("path_length", Severity.ERROR, it.path,
                        f"Full path is {total} chars (limit {MAX_URL_LENGTH}, incl. {base_length} for site/library).")
        elif total > MAX_URL_LENGTH - 40:
            yield Issue("path_length", Severity.WARNING, it.path,
                        f"Full path is {total} chars, within 40 of the {MAX_URL_LENGTH} limit.")


@rule
def invalid_names(items, base_length):
    for it in items:
        for part in it.parts:
            bad = sorted(c for c in part if c in INVALID_CHARS)
            if bad:
                yield Issue("invalid_names", Severity.ERROR, it.path,
                            f"'{part}' contains invalid character(s): {' '.join(bad)}")
            if part.endswith((" ", ".")) or part.startswith(" "):
                yield Issue("invalid_names", Severity.ERROR, it.path,
                            f"'{part}' starts/ends with a space or ends with a period.")
            if part.lower() in RESERVED_NAMES or part.lower().startswith(BLOCKED_PREFIXES):
                yield Issue("invalid_names", Severity.ERROR, it.path, f"'{part}' is a reserved/blocked name.")
            if any(ord(c) > 0xFFFF for c in part):
                yield Issue("invalid_names", Severity.WARNING, it.path, f"'{part}' contains emoji/surrogate characters.")


@rule
def file_size(items, base_length):
    for it in items:
        if it.is_folder:
            continue
        if it.size_bytes > MAX_FILE_BYTES:
            yield Issue("file_size", Severity.ERROR, it.path, f"File is {it.size_bytes / 1024**3:.1f} GB (limit 250 GB).")
        elif it.size_bytes > LARGE_FILE_BYTES:
            yield Issue("file_size", Severity.WARNING, it.path, f"Large file ({it.size_bytes / 1024**3:.1f} GB); plan a chunked/resumable upload.")


@rule
def case_duplicates(items, base_length):
    """SharePoint names are case-insensitive: 'A.docx' and 'a.docx' collide in one folder."""
    seen: dict[str, list[str]] = defaultdict(list)
    for it in items:
        parent = "/".join(it.parts[:-1]).lower()
        seen[f"{parent}/{it.name.lower()}"].append(it.path)
    for paths in seen.values():
        if len(set(paths)) > 1:
            for p in paths:
                yield Issue("case_duplicates", Severity.ERROR, p, f"Case-insensitive name collision with {len(paths) - 1} other item(s).")


@rule
def folder_depth(items, base_length):
    for it in items:
        depth = len(it.parts) - (0 if it.is_folder else 1)
        if depth > MAX_DEPTH_WARN:
            yield Issue("folder_depth", Severity.WARNING, it.path,
                        f"Nested {depth} folders deep; consider flattening into libraries/metadata.")


def run_rules(items: list[Item], base_length: int = 0, only: set[str] | None = None) -> list[Issue]:
    issues: list[Issue] = []
    for name, fn in RULES.items():
        if only and name not in only:
            continue
        issues.extend(fn(items, base_length))
    return sorted(issues, key=lambda i: (i.severity.value, i.path, i.rule))
