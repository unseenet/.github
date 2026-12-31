"""Keep one issue in unseenet/.github up to date with what a check found.

    python tools/check_issue.py "Repository health" report.md

An empty report closes the issue; anything else writes it into the issue, opening
it again (or for the first time) when needed. One issue per check, never a new one.
The board follows: closed is Done, and opened again goes to New (project_sync.py)."""
import json
import subprocess
import sys

REPO = "unseenet/.github"


def gh(*a):
    return subprocess.run(["gh", *a], check=True, capture_output=True, text=True).stdout


def update(title, report):
    found = [i for i in json.loads(gh("issue", "list", "-R", REPO, "--state", "all", "--limit", "500",
                                      "--json", "number,title,state,body"))
             if i["title"] == title]
    issue = min(found, key=lambda i: i["number"]) if found else None
    if not report.strip():
        if issue and issue["state"] == "OPEN":
            gh("issue", "close", str(issue["number"]), "-R", REPO, "--comment", "All in order again.")
            return "closed"
        return "nothing to report"
    if issue is None:
        gh("issue", "create", "-R", REPO, "--title", title, "--label", "bug", "--body", report)
        return "opened"
    if issue["state"] != "OPEN":
        gh("issue", "reopen", str(issue["number"]), "-R", REPO)
    if issue["body"].strip() != report.strip():
        gh("issue", "edit", str(issue["number"]), "-R", REPO, "--body", report)
        return "updated"
    return "unchanged"


if __name__ == "__main__":
    print(update(sys.argv[1], open(sys.argv[2], encoding="utf-8").read()))
