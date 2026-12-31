"""Every client's and service's own tests against the core's main.

    python tools/family.py list            # the repositories, as JSON for the workflow
    python tools/family.py report DIR      # Markdown from the results; empty when all pass

A repository runs its tests when it changes itself. When the core changes, nobody
runs them, and a break waits until the next change there. .github/workflows/family.yml
runs them all every night. There is no list to keep: a public repository with tests
and a pyproject.toml that names unseenet is in."""
import json
import re
import sys
from pathlib import Path

from repo_health import OWNER, api, text_file


def depends_on_core(pyproject):
    return re.search(r'^\s*"unseenet(\[[^\]]*\])?\s*[@<>=~!"]', pyproject, re.M) is not None


def repositories():
    for r in sorted(api(f"orgs/{OWNER}/repos?type=public&per_page=100"), key=lambda r: r["name"]):
        if not r["archived"] and r["name"] != "unseenet" and depends_on_core(text_file(r["name"], "pyproject.toml")) \
                and api(f"repos/{OWNER}/{r['name']}/contents/tests"):
            yield r["name"]


def report(results, expected, run=""):
    """`results`: {repository: "" when its tests passed, else the end of the output}"""
    bad = {r: results.get(r) for r in expected if results.get(r) != ""}
    if not bad:
        return ""
    lines = [f"{len(expected) - len(bad)} of {len(expected)} clients and services pass their own tests against the "
             f"core's main{f' ([the run]({run}))' if run else ''}. This issue is updated every night and closes by "
             "itself when all pass.", ""]
    for repo, tail in bad.items():
        lines += [f"### [{repo}](https://github.com/{OWNER}/{repo})", ""]
        if tail is None:
            lines += ["Did not get as far as its tests: see the run.", ""]
        else:
            lines += ["```", tail.replace("```", "'''")[-2500:], "```", ""]
    return "\n".join(lines)


def main():
    if sys.argv[1] == "list":
        print(json.dumps(list(repositories())))
    else:
        found = {f.stem: f.read_text(encoding="utf-8", errors="replace") for f in Path(sys.argv[2]).glob("**/*.txt")}
        print(report(found, json.loads(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else ""), end="")


if __name__ == "__main__":
    main()
