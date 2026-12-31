"""project_sync.py against a small organisation made of plain data."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import project_sync as ps  # noqa: E402

OWN, BOT, OTHER = {"login": "andlo"}, {"login": "app/github-actions", "is_bot": True}, {"login": "visitor"}


def thing(repo, kind, n, author=OWN, labels=(), title="A title", closes=()):
    where = "issues" if kind == "issue" else "pull"
    return {"url": f"https://github.com/unseenet/{repo}/{where}/{n}", "author": author, "title": title,
            "labels": [{"name": l} for l in labels], "closingIssuesReferences": [{"number": c} for c in closes]}


class Org:
    """Answers the gh calls project_sync makes, and keeps the board."""

    def __init__(self, monkeypatch):
        self.repos = {"unseenet": "PUBLIC", "unseenet-gui": "PUBLIC", ".github": "PUBLIC", "secret-plans": "PRIVATE"}
        self.open, self.board, self.writes = {}, {}, 0
        monkeypatch.setattr(ps, "gh", self.gh)
        monkeypatch.setattr(ps.time, "sleep", lambda s: None)

    def add(self, repo, kind, item, **on_board):
        self.open.setdefault((repo, kind), []).append(item)
        if on_board:
            self.board[item["url"]] = {"id": item["url"], "content": {"url": item["url"]}, **on_board}
        return item["url"]

    def gh(self, *a):
        opt = lambda name: a[a.index(name) + 1]
        if a[:2] == ("project", "list"):
            return {"projects": [{"number": 1, "id": "P"}]}
        if a[:2] == ("project", "field-list"):
            field = lambda n, *o: {"name": n, "id": n, "options": [{"id": x, "name": x} for x in o]}
            return {"fields": [field("Status", "New", "Now", "Next", "Waiting", "Later", "Done"),
                               field("From", "Core", "Community"),
                               field("Area", "Protocol", "Core and node", "Councils", "Clients", "Services",
                                     "Installs", "Site and tools")]}
        if a[0] == "api":
            return []
        if a[:2] == ("project", "item-list"):
            return json.loads(json.dumps({"items": list(self.board.values())}))
        if a[:2] == ("repo", "list"):
            return [{"name": n, "isArchived": False, "visibility": v} for n, v in self.repos.items()]
        if a[1] == "list":
            return self.open.get((opt("-R").split("/")[1], a[0]), [])
        self.writes += 1
        if a[:2] == ("project", "item-add"):
            url = opt("--url")
            self.board[url] = {"id": url, "content": {"url": url}}
            return {"id": url}
        assert a[:2] == ("project", "item-edit"), a
        row, field = self.board[opt("--id")], opt("--field-id").lower()
        if "--clear" in a:
            row.pop(field, None)
        else:
            row[field] = opt("--single-select-option-id")

    def row(self, url):
        r = self.board[url]
        return r.get("status"), r.get("area"), r.get("from")


@pytest.fixture
def org(monkeypatch):
    return Org(monkeypatch)


def test_a_new_issue_lands_in_new(org):
    a = org.add("unseenet", "issue", thing("unseenet", "issue", 1))
    b = org.add("unseenet-gui", "issue", thing("unseenet-gui", "issue", 2, OTHER))
    ps.main([])
    assert org.row(a) == ("New", "Core and node", "Core")
    assert org.row(b) == ("New", "Clients", "Community")


def test_the_dot_github_repository_is_on_the_board(org):
    url = org.add(".github", "issue", thing(".github", "issue", 3, OTHER, title="Maintainer: visitor"))
    ps.main([])
    assert org.row(url) == ("New", "Site and tools", "Community")


def test_a_private_repository_never_is(org, capsys):
    org.add("secret-plans", "issue", thing("secret-plans", "issue", 1))
    ps.main([])
    assert not org.board and "secret" not in capsys.readouterr().out


@pytest.mark.parametrize("labels,title,area", [
    (["council", "area: protocol"], "UN-RFC 0020", "Councils"),
    (["node-request"], "Add node: x", "Councils"),
    (["area: protocol"], "Postage", "Protocol"),
    ([], "UN-RFC 0063 (draft)", "Protocol"),
    (["area: node"], "A node", "Core and node"),
])
def test_area_in_unseenet_comes_from_the_labels(labels, title, area):
    assert ps.area_of("unseenet", thing("unseenet", "issue", 1, labels=labels, title=title)) == area


def test_what_people_set_stays(org):
    url = org.add("unseenet", "issue", thing("unseenet", "issue", 1), status="Later", area="Services", **{"from": "Core"})
    ps.main([])
    assert org.row(url) == ("Later", "Services", "Core") and org.writes == 0


@pytest.mark.parametrize("status", ["Done", None])
def test_opened_again_goes_back_to_new(org, status):
    url = org.add("unseenet", "issue", thing("unseenet", "issue", 1), status=status, area="Protocol")
    ps.main([])
    assert org.row(url)[:2] == ("New", "Protocol")


def test_pull_requests(org):
    own = org.add("unseenet", "pr", thing("unseenet", "pr", 1))
    bot = org.add("unseenet", "pr", thing("unseenet", "pr", 2, BOT))
    other = org.add("unseenet", "pr", thing("unseenet", "pr", 3, OTHER))
    covered = org.add("unseenet", "pr", thing("unseenet", "pr", 4, OTHER, closes=[9]))
    marked = org.add("unseenet", "pr", thing("unseenet", "pr", 5), status="New")
    ps.main([])
    assert [org.row(u)[0] for u in (own, bot, other, covered, marked)] == [None, None, "New", None, None]
    assert org.row(own)[1] == "Core and node"


def test_a_second_run_changes_nothing(org):
    org.add("unseenet", "issue", thing("unseenet", "issue", 1))
    org.add("unseenet", "pr", thing("unseenet", "pr", 2, OTHER))
    ps.main([])
    before = org.writes
    ps.main([])
    assert org.writes == before


def test_dry_run_changes_nothing_and_the_log_has_only_numbers(org, capsys):
    org.add("unseenet", "issue", thing("unseenet", "issue", 1, title="Something odd"))
    ps.main(["--dry-run"])
    out = capsys.readouterr().out
    assert org.writes == 0 and "1 issues added" in out
    assert "http" not in out and "Something odd" not in out


def test_too_many_under_now(org, capsys):
    for n in range(11):
        org.add("unseenet", "issue", thing("unseenet", "issue", n), status="Now", area="Protocol", **{"from": "Core"})
    ps.main([])
    assert "::warning::11 issues are under Now" in capsys.readouterr().out


def test_every_public_repository_has_an_area_that_exists():
    assert set(ps.AREAS.values()) | {ps.SITE} <= {"Clients", "Services", "Installs", "Site and tools"}
