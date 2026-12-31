"""What nobody notices by itself, across every public repository.

    python tools/repo_health.py > report.md      # empty when all is well

- a workflow whose newest run on the default branch failed, or that GitHub has
  switched off because the repository was quiet
- Tor in the portable builds older than the newest stable Tor Expert Bundle
- an open milestone for a version that is out
- a bot's pull request that has waited for more than 14 days
- a package that cannot use the core's newest release

Run every day by .github/workflows/repo-health.yml, which keeps the issue
"Repository health" up to date (check_issue.py). It only reads, and only public
repositories: the workflow's own token is enough."""
import base64
import datetime
import json
import re
import subprocess
import sys
import urllib.request

OWNER = "unseenet"
DIST = "https://dist.torproject.org/torbrowser/"
WAIT = 14  # days
BAD = {"failure", "timed_out", "startup_failure"}


def api(path):
    """GitHub's answer, or None when there is no such thing."""
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode:
        if "HTTP 404" in r.stderr:
            return None
        sys.exit(f"gh api failed: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def version(text):
    """(0, 7, 1) for v0.7.1 and 0.7.1.post2; None for anything else, like Later."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?(?:\.post\d+)?", text.strip())
    return tuple(int(x or 0) for x in m.groups()) if m else None


def failed(runs):
    """The newest finished run of each workflow, when it failed."""
    newest = {}
    for r in runs:
        if r["status"] == "completed" and r["conclusion"] not in ("skipped", "cancelled"):
            if r["workflow_id"] not in newest or r["created_at"] > newest[r["workflow_id"]]["created_at"]:
                newest[r["workflow_id"]] = r
    return [r for r in newest.values() if r["conclusion"] in BAD]


def newest_tor(listing):
    found = [v for v in re.findall(r'href="(\d+(?:\.\d+)+)/"', listing)]
    return max(found, key=lambda v: [int(x) for x in v.split(".")], default=None)


def released_milestones(milestones, release):
    done = version(release or "")
    return [m for m in milestones if done and version(m["title"]) and version(m["title"]) <= done]


def shut_out(pyproject, core):
    """The upper limit in `unseenet>=a,<b` when the core's release is not below it."""
    m = re.search(r'"unseenet(?:\[[^\]]*\])?\s*(?=[<>=~!])[^"]*<\s*([\d.]+)', pyproject)
    limit = version(m.group(1)) if m else None
    return m.group(1) if limit and version(core) >= limit else None


def text_file(repo, path):
    got = api(f"repos/{OWNER}/{repo}/contents/{path}")
    return base64.b64decode(got["content"]).decode() if got else ""


def main():
    today = datetime.datetime.now(datetime.timezone.utc)
    parts = {k: [] for k in ("Failing or switched off", "Tor", "Milestones of versions that are out",
                             "Bot pull requests waiting", "Behind the core")}
    core = api(f"repos/{OWNER}/unseenet/releases/latest")["tag_name"]
    for r in sorted(api(f"orgs/{OWNER}/repos?type=public&per_page=100"), key=lambda r: r["name"]):
        if r["archived"]:
            continue
        repo, base = r["name"], f"repos/{OWNER}/{r['name']}"
        flows = api(f"{base}/actions/workflows?per_page=100")["workflows"]
        active = {w["id"] for w in flows if w["state"] == "active"}
        for w in flows:
            if w["state"] == "disabled_inactivity":
                parts["Failing or switched off"].append(f"{repo}: [{w['name']}]({w['html_url']}) was switched off by GitHub")
        runs = api(f"{base}/actions/runs?branch={r['default_branch']}&per_page=100&exclude_pull_requests=true")["workflow_runs"]
        for run in failed([x for x in runs if x["workflow_id"] in active]):
            parts["Failing or switched off"].append(
                f"{repo}: [{run['name']}]({run['html_url']}) failed on {run['created_at'][:10]}")
        latest = (api(f"{base}/releases/latest") or {}).get("tag_name")
        for m in released_milestones(api(f"{base}/milestones?state=open&per_page=100"), latest):
            parts["Milestones of versions that are out"].append(
                f"{repo}: [{m['title']}]({m['html_url']}), {m['open_issues']} open - {latest} is out")
        for p in api(f"{base}/pulls?state=open&per_page=100"):
            age = (today - datetime.datetime.fromisoformat(p["created_at"].replace("Z", "+00:00"))).days
            if (p["user"] or {}).get("type") == "Bot" and age > WAIT:
                parts["Bot pull requests waiting"].append(f"{OWNER}/{repo}#{p['number']}, since {p['created_at'][:10]}")
        limit = shut_out(text_file(repo, "pyproject.toml"), core) if repo != "unseenet" else None
        if limit:
            parts["Behind the core"].append(f"{repo} needs unseenet <{limit}, and {core} is out")
    pinned = text_file("unseenet-portable", "tools/tor-version.txt").strip()
    with urllib.request.urlopen(DIST, timeout=60) as f:
        newest = newest_tor(f.read().decode())
    if newest and pinned != newest:
        parts["Tor"].append(f"unseenet-portable pins {pinned}, the newest stable is {newest}")
    if any(parts.values()):
        print("Found by `tools/repo_health.py`, which runs every day and keeps this issue up to date. "
              "It closes by itself when all is in order.\n")
        for title, lines in parts.items():
            if lines:
                print(f"### {title}\n\n" + "\n".join(f"- {l}" for l in lines) + "\n")


if __name__ == "__main__":
    main()
