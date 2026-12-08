"""Fail-closed production dependency license checker backed by pip-licenses."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

DEFAULT_ALLOW: frozenset[str] = frozenset(
    {
        "0BSD",
        "3-Clause BSD License",
        "Apache Software License",
        "Apache-2.0",
        "Apache-2.0 AND BSD-2-Clause",
        "Apache-2.0 AND CNRI-Python",
        "Apache-2.0 AND MIT",
        "Apache-2.0 OR BSD-2-Clause",
        "Apache-2.0 OR BSD-3-Clause",
        "BSD License",
        "BSD-2-Clause",
        "BSD-2-Clause AND Unlicense AND MIT",
        "BSD-3-Clause",
        "BSD-3-Clause OR Apache-2.0",
        "CNRI-Python",
        "ISC",
        "ISC License (ISCL)",
        "LICENSE.BSD3",
        "MIT",
        "MIT AND PSF-2.0",
        "MIT License",
        "MIT OR Apache-2.0",
        "MIT-0",
        "MIT-CMU",
        "PSF-2.0",
        "Public Domain",
        "Python Software Foundation License",
        "The Unlicense (Unlicense)",
    }
)

SAFE_SUBPROCESS_ENV_KEYS = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "TEMP", "TMP")


def normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def escape_markdown(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def load_inventory(python_bin: str = ".venv/bin/python") -> list[dict[str, str]]:
    env = {k: os.environ[k] for k in SAFE_SUBPROCESS_ENV_KEYS if k in os.environ}
    res = subprocess.run(
        [
            "pip-licenses",
            f"--python={python_bin}",
            "--from=mixed",
            "--with-system",
            "--format=json",
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return json.loads(res.stdout)


def evaluate(
    rows: list[dict[str, str]],
    allow: set[str] | frozenset[str],
    exceptions: dict[str, set[str]],
) -> list[str]:
    if not rows:
        return ["license inventory is empty"]

    errors: list[str] = []
    for row in rows:
        pkg = row["Name"]
        key = normalize_name(pkg)
        licenses = {part.strip() for part in row["License"].split(";") if part.strip()}
        expected = exceptions.get(key)
        if expected is not None:
            if licenses != expected:
                errors.append(f"{pkg}: expected {sorted(expected)}, got {sorted(licenses)}")
        elif not licenses or not licenses.issubset(allow):
            errors.append(f"{pkg}: unapproved license {sorted(licenses)}")
    return errors


def write_summary(rows: list[dict[str, str]], summary_path: str | None) -> None:
    if not summary_path:
        return
    lines = [
        "## Python dependency licenses",
        "",
        "| Name | Version | License |",
        "| --- | --- | --- |",
    ]
    for row in sorted(rows, key=lambda x: (x["License"], x["Name"].lower())):
        lines.append(
            f"| {escape_markdown(row['Name'])} "
            f"| {escape_markdown(row['Version'])} "
            f"| {escape_markdown(row['License'])} |"
        )
    with open(summary_path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main() -> int:
    raw_exceptions = json.loads(os.environ.get("EXCEPTIONS_JSON") or "{}")
    if not isinstance(raw_exceptions, dict):
        print("::error::exceptions input must be a JSON object", file=sys.stderr)
        return 1
    exceptions = {normalize_name(k): set(v) for k, v in raw_exceptions.items()}

    raw_extra = json.loads(os.environ.get("EXTRA_ALLOW_JSON") or "[]")
    if not isinstance(raw_extra, list):
        print("::error::extra-allow input must be a JSON array", file=sys.stderr)
        return 1
    allow = set(DEFAULT_ALLOW) | set(raw_extra)

    rows = load_inventory()
    write_summary(rows, os.environ.get("GITHUB_STEP_SUMMARY"))
    errors = evaluate(rows, allow, exceptions)
    if errors:
        for err in errors:
            print(f"::error::{err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
