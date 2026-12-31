"""Keep the organisation's project board (https://github.com/orgs/unseenet/projects/1)
in step with the open issues and pull requests of every public repository.

    python tools/project_sync.py [--dry-run]

The rules are in CONVENTIONS.md, "Issues and the board". In short:

- An open issue that is not on the board is added, with Status "New". So is one that is
  open again after Done, or that has lost its Status: nothing disappears.
- An item without an Area gets one, from its repository and, in unseenet, its labels.
  An Area that is set is never changed, so it can be corrected by hand.
- Every item gets "From": "Core" when it was opened by the core team (CORE below, the
  organisation's public members, or a bot), otherwise "Community".
- An open pull request is added too, for the tab Pull requests. Only one from the
  community that no issue covers goes under New: the rest get no Status.

Status is changed on the board, by people; nothing here moves an item that has one.

Run by .github/workflows/project-sync.yml with GH_TOKEN = the PROJECT_TOKEN secret
(fine-grained, owner unseenet: Issues read, Pull requests read, Projects read and write).
The log is public, so it prints numbers only. Private repositories are left out: the
board is public."""
import argparse
import collections
import json
import subprocess
import sys
import time

OWNER, NUMBER = "unseenet", "1"
CORE = {"andlo"}  # core team; public org members are added automatically
NOW_LIMIT = 10

#: repository -> Area; unseenet itself is divided by label (area_of), the rest is SITE
SITE = "Site and tools"
AREAS = {
    "unseenet-gui": "Clients",
    "unseenet-tui": "Clients",
    "unseenet-import": "Clients",
    "unseenet-mcp": "Clients",
    "unseenet-entrance": "Services",
    "unseenet-gateway": "Services",
    "unseenet-bots": "Services",
    "unseenet-helpbot": "Services",
    "unseenet-watchman": "Services",
    "unseenet-scribe": "Services",
    "unseenet-portable": "Installs",
    "unseenet-bootable": "Installs",
    "unseenet-haos-addons": "Installs",
    "unseenet-homeassistant": "Installs",
}
COUNCIL_LABELS = {"council", "node-request", "entrance-request", "hierarchy-request"}


def gh(*a):
    r = subprocess.run(["gh", *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"gh {' '.join(a[:2])} failed: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def area_of(repo, item):
    if repo != "unseenet":
        return AREAS.get(repo, SITE)
    labels = {l["name"] for l in item["labels"]}
    if labels & COUNCIL_LABELS:
        return "Councils"
    if "area: protocol" in labels or item["title"].startswith("UN-RFC"):
        return "Protocol"
    return "Core and node"


def from_of(item, core):
    author = item.get("author") or {}
    return "Core" if author.get("is_bot") or author.get("login") in core else "Community"


def status_of(kind, item, origin, current):
    """The Status an open item must have: `current` when it is to be left alone,
    None for none."""
    if kind == "issue":
        return "New" if current in (None, "Done") else current
    if origin == "Community" and not item.get("closingIssuesReferences"):
        return "New" if current in (None, "Done") else current
    # the project's own "Item added" workflow gives everything New
    return None if current == "New" else current


def open_items(repo):
    """(kind, item) for every open issue and pull request of a repository."""
    for kind, more in (("issue", ""), ("pr", ",closingIssuesReferences")):
        for item in gh(kind, "list", "-R", f"{OWNER}/{repo}", "--state", "open", "--limit", "1000",
                       "--json", "url,labels,title,author" + more):
            yield kind, item


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="change nothing, only count")
    dry = ap.parse_args(argv).dry_run
    count = collections.Counter()

    project = next(p for p in gh("project", "list", "--owner", OWNER, "--format", "json")["projects"]
                   if str(p["number"]) == NUMBER)
    fields = {f["name"]: f for f in
              gh("project", "field-list", NUMBER, "--owner", OWNER, "--limit", "100", "--format", "json")["fields"]}

    def set_field(item_id, field, value):
        if dry:
            return
        where = ["project", "item-edit", "--id", item_id, "--project-id", project["id"],
                 "--field-id", fields[field]["id"]]
        if value is None:
            gh(*where, "--clear")
        else:
            option = next(o["id"] for o in fields[field]["options"] if o["name"] == value)
            gh(*where, "--single-select-option-id", option)

    core = CORE | {m["login"] for m in gh("api", f"orgs/{OWNER}/public_members")}
    have = {i["content"]["url"]: i
            for i in gh("project", "item-list", NUMBER, "--owner", OWNER, "--limit", "5000",
                        "--format", "json")["items"]
            if (i.get("content") or {}).get("url")}
    repos = [r["name"] for r in gh("repo", "list", OWNER, "--limit", "200", "--json", "name,isArchived,visibility")
             if not r["isArchived"] and r["visibility"] == "PUBLIC"]

    statuses = collections.Counter()
    without = []  # added with no Status: the project's own workflow may still give them one
    for repo in sorted(repos):
        for kind, item in open_items(repo):
            on_board = have.get(item["url"])
            new = on_board is None
            if new:
                count[f"{'issues' if kind == 'issue' else 'pull requests'} added"] += 1
                on_board = {"id": None} if dry else gh("project", "item-add", NUMBER, "--owner", OWNER,
                                                       "--url", item["url"], "--format", "json")
            origin = from_of(item, core)
            if not on_board.get("from"):
                set_field(on_board["id"], "From", origin)
                count["given a From"] += not new
            if not on_board.get("area"):
                set_field(on_board["id"], "Area", area_of(repo, item))
                count["given an Area"] += not new
            current = on_board.get("status")
            want = status_of(kind, item, origin, current)
            if want != current:
                set_field(on_board["id"], "Status", want)
                if not new:
                    count["back to New" if want else "pull requests taken off New"] += 1
            elif new:
                without.append(on_board["id"])
            if kind == "issue":
                statuses[want] += 1
    if without and not dry:
        time.sleep(20)
        for item_id in without:
            set_field(item_id, "Status", None)

    print(("Would do: " if dry else "") + (", ".join(f"{n} {what}" for what, n in count.items() if n) or "nothing to do"))
    print("Open issues: " + ", ".join(f"{n} {s}" for s, n in statuses.most_common()))
    if statuses["Now"] > NOW_LIMIT:
        print(f"::warning::{statuses['Now']} issues are under Now, the limit is {NOW_LIMIT}.")


if __name__ == "__main__":
    main()
