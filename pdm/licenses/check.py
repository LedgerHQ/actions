"""Fail-closed license checker for Python PDM production dependencies."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

ALLOW = frozenset({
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
})

SAFE_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "TMPDIR", "TEMP", "TMP")


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def evaluate(rows: list[dict[str, str]], exceptions: dict[str, set[str]]) -> list[str]:
    if not rows:
        return ["license inventory is empty"]
    errors = []
    for row in rows:
        pkg = row["Name"]
        licenses = {p.strip() for p in row["License"].split(";") if p.strip()}
        expected = exceptions.get(norm(pkg))
        if expected is not None:
            if licenses != expected:
                errors.append(f"{pkg}: expected {sorted(expected)}, got {sorted(licenses)}")
        elif not licenses or not licenses.issubset(ALLOW):
            errors.append(f"{pkg}: unapproved license {sorted(licenses)}")
    return errors


def main() -> int:
    raw = json.loads(os.environ.get("EXCEPTIONS_JSON") or "{}")
    exceptions = {norm(k): set(v) for k, v in raw.items()}

    env = {k: os.environ[k] for k in SAFE_ENV if k in os.environ}
    res = subprocess.run(
        ["pip-licenses", "--python=.venv/bin/python", "--from=mixed", "--with-system", "--format=json"],
        check=True, capture_output=True, text=True, env=env,
    )
    rows = json.loads(res.stdout)

    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        esc = lambda v: str(v).replace("|", "\\|").replace("\n", " ")
        lines = ["## Python dependency licenses", "", "| Name | Version | License |", "| --- | --- | --- |"]
        lines += [
            f"| {esc(r['Name'])} | {esc(r['Version'])} | {esc(r['License'])} |"
            for r in sorted(rows, key=lambda x: (x["License"], x["Name"].lower()))
        ]
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")

    if errors := evaluate(rows, exceptions):
        for err in errors:
            print(f"::error::{err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
