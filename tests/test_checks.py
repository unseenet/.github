"""The parts of the daily checks that decide something."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import check_issue  # noqa: E402
import family  # noqa: E402
import repo_health as rh  # noqa: E402


def run(flow, day, conclusion, status="completed"):
    return {"workflow_id": flow, "created_at": f"2026-12-{day:02}", "conclusion": conclusion, "status": status}


def test_only_the_newest_finished_run_counts():
    assert rh.failed([run(1, 1, "failure"), run(1, 2, "success")]) == []
    assert rh.failed([run(1, 1, "failure"), run(1, 2, "skipped"), run(1, 3, None, "in_progress")]) == [run(1, 1, "failure")]
    assert rh.failed([run(1, 2, "success"), run(2, 1, "timed_out")]) == [run(2, 1, "timed_out")]


def test_newest_tor_leaves_alphas_out():
    assert rh.newest_tor('<a href="16.0.4/"> <a href="16.0.10/"> <a href="17.0a2/">') == "16.0.10"
    assert rh.newest_tor("") is None


def test_milestones_of_versions_that_are_out():
    ms = [{"title": t} for t in ("0.5.0", "0.6.0", "0.7.0", "Later")]
    assert [m["title"] for m in rh.released_milestones(ms, "v0.6.0")] == ["0.5.0", "0.6.0"]
    assert rh.released_milestones(ms, None) == []


@pytest.mark.parametrize("line,limit", [
    ('"unseenet>=0.5,<0.7",', "0.7"), ('"unseenet[api]>=0.7,<0.8",', None), ('"unseenet",', None),
    ('"unseenet-tui>=0.1,<0.2"', None)])
def test_shut_out_of_the_newest_core(line, limit):
    assert rh.shut_out(f"dependencies = [\n    {line}\n]", "v0.7.1") == limit


def test_who_is_in_the_family():
    assert family.depends_on_core('dependencies = [\n    "unseenet[api]>=0.7,<0.8",\n]')
    assert not family.depends_on_core('dependencies = [\n    "unseenet-tui>=0.1",\n]')


def test_family_report():
    assert family.report({"a": "", "b": ""}, ["a", "b"]) == ""
    text = family.report({"a": "", "b": "boom"}, ["a", "b", "c"])
    assert text.startswith("1 of 3") and "boom" in text and "Did not get as far" in text


@pytest.mark.parametrize("issues,text,did,calls", [
    ([], "", "nothing to report", []),
    ([], "x", "opened", ["create"]),
    ([("OPEN", "x")], "x", "unchanged", []),
    ([("OPEN", "x")], "y", "updated", ["edit"]),
    ([("CLOSED", "x")], "y", "updated", ["reopen", "edit"]),
    ([("OPEN", "x")], "", "closed", ["close"]),
    ([("CLOSED", "x")], "", "nothing to report", []),
])
def test_one_issue_per_check(monkeypatch, issues, text, did, calls):
    made = []

    def gh(*a):
        if a[1] != "list":
            made.append(a[1])
        return json.dumps([{"number": n, "title": "T", "state": s, "body": b} for n, (s, b) in enumerate(issues, 1)])

    monkeypatch.setattr(check_issue, "gh", gh)
    assert check_issue.update("T", text) == did and made == calls
