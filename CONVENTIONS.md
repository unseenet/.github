# How the Unseenet repositories work

Decided in [unseenet#391](https://github.com/unseenet/unseenet/issues/391);
the shared workflows are in this repository (unseenet#545).

## Layout

| | |
|---|---|
| `src/<package>/` | the code, a Python package |
| `tests/` | pytest |
| `docs/` + `mkdocs.yml` | the docs of what this repository holds, previewable alone (`mkdocs serve`); [unseenet-docs](https://github.com/unseenet/unseenet-docs) gathers them into unseenet.org |
| `CHANGELOG.md` | [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), with `## [Unreleased]` on top |
| `README.md` | what the repository holds, and the section *Part of Unseenet* listing every repository |

Build repositories (`unseenet-portable`, `unseenet-bootable`) hold no client
code: a `versions.toml` naming what to take, the build tools and the
workflows.

## Issues and the board

**An issue lives where the change is made**: the protocol (UN-RFCs), the core, the
node and the CLI in `unseenet`; a client, a build, a service or the site in its own
repository. Something wrong or missing in the graphical client is an issue in
unseenet-gui, not in unseenet.

Every open issue of every public repository is on one board, the organisation's project
[Unseenet](https://github.com/orgs/unseenet/projects/1). It comes there by itself
(`tools/project_sync.py`), usually within some hours.

### Status: when

| Status | |
|---|---|
| New | Just come in, or opened again. Nobody has looked at it yet |
| Now | Being worked on, or first in line. At most 10 |
| Next | Important, after Now |
| Waiting | Waiting for an answer, a person, a release or a machine. A comment says for what |
| Later | Good, but no hurry |
| Done | Closed |

Status is changed on the board and nowhere else. Going through New means giving each issue
a Status, a type and, when it is known, a milestone.

### Type: what

One label on every issue: `bug`, `enhancement`, `idea` (not decided yet), `documentation`
or `task` (a release, keys, tidying up).

### Area: which part

Given from the repository, and in `unseenet` from the labels; free to change by hand.

| Area | |
|---|---|
| Protocol | The UN-RFCs: `area: protocol`, or a title that starts with UN-RFC |
| Core and node | The rest of `unseenet`: the core, the node, the CLI, the local API |
| Councils | The councils, their replicas and the lists: `council`, and requests for the lists |
| Clients | unseenet-gui, unseenet-tui, unseenet-import, unseenet-mcp |
| Services | unseenet-entrance, unseenet-gateway, unseenet-bots, unseenet-helpbot, unseenet-watchman |
| Installs | unseenet-portable, unseenet-bootable, and the two for Home Assistant |
| Site and tools | unseenet-docs, unseenet-demo, unseenet-stats, this repository |

The first three are the **core**. When two things matter equally, the core comes first -
and a core change is not finished before the clients follow.

### Milestone: which release

- **Milestones follow each repository's own versions.** unseenet's next is its next core
  version; unseenet-gui's is the next GUI version, and so on. The build repositories
  (portable, bootable) are versioned as the core they carry, so their milestones are named
  like the core's. unseenet-docs has no releases and no milestones.
- What is not planned for a release has no milestone. "Later" is a Status.
- When a version is out, its milestone is closed and what is left in it is moved.
- **A core change others must follow** gets its issue in `unseenet`, and an issue in every
  repository that must follow it, linked both ways.
- **Work across several repositories** gets one tracking issue in `unseenet`, with an issue
  in each repository as its sub-issues.
- **Every core minor release has a release checklist**: one issue in `unseenet`. What must be
  done first, in any repository, is a sub-issue of it. The order: core, nodes, clients and
  services, the bundles (portable, bootable), signing.

### From other people

- **From** says Core or Community, so an issue somebody waits for an answer on is easy to see.
- **`node-request`, `entrance-request`, `hierarchy-request`** come in under New, in the area
  Councils. Node and entrance requests are checked by themselves; a maintainer adds
  `accepted`. The label is their type. They end when the list council has taken over the lists.
- **Security problems never go in an issue.** They are reported privately
  ([SECURITY.md](SECURITY.md)), which every public repository has switched on. If one is
  written in a public issue anyway, a maintainer opens a private advisory with it and an owner
  deletes the issue: editing it leaves the text in its history. The label `security` is for
  work that gives nothing away.
- **A UN-RFC** starts with an issue, then a draft pull request. While the draft waits for the
  maintainer's yes, the issue is under Waiting.

### Pull requests

All are on the tab *Pull requests*. One from somebody outside the project that no issue
covers also comes in under New; "Closes #12" makes the issue cover it. The project's own and
the bots' have no Status.

**Nothing is merged automatically.** Not code, not a new Tor, not posts a language model
wrote. A bot keeps one pull request up to date instead of opening a new one each time.

### Checks across the repositories

Each keeps one issue in this repository, which closes when all is in order.

| Issue | Finds | |
|---|---|---|
| Repository health | failing or switched-off workflows, an old Tor, milestones of versions that are out, bot pull requests nobody has read, packages behind the core | daily, `tools/repo_health.py` |
| Family tests | clients and services whose tests fail against the core's main | nightly, `tools/family.py` |

## UN-RFCs

- **Accepting is not a status.** When the maintainer accepts a pull request
  to a UN-RFC - a new document, an amendment, a correction - that *change* is
  agreed and may be merged. It never changes the document's `Status:` line.
  Before 1.0 every protocol document is `Draft`; "Accepted" is not a status
  and must never be written in a header ([UN-RFC 0000](https://github.com/unseenet/unseenet/blob/main/rfc/un-rfc-0000.md)
  section 3.3.1). Record what was accepted in the pull request, its issue and
  the CHANGELOG.
- **`Implemented:` says what is built**, right under `Status:` in every
  Standards Track header: `-`, `unseenet 0.5.0`, `unseenet main (unreleased)`,
  several releases (`unseenet 0.4.0, unseenet-gateway 0.1.0`), and
  `; partly - <what is missing> (#issue)`. The pull request that builds
  something - in any repository - updates the line in unseenet (section 3.4).
- **At 1.0** the implemented documents become `Proposed` and are changed only by
  new UN-RFCs with `Updates:`, plus errata; an independent implementation that
  interoperates makes one `Standard` (section 3.3.2).
- `tools/check_rfc_headers.py` in unseenet checks all of this on every pull
  request that touches `rfc/`, and a core release fails while a line still
  says `unseenet main (unreleased)`.

## Versions

- Each repository numbers its own releases with semantic versioning on the
  core's principles. A client or service may release while the core stays on
  one version; which core it needs is in `pyproject.toml`
  (`unseenet>=0.5,<0.6`, one minor version at a time) and at the top of its
  release notes.
- Bundles (portable zips, bootable images) are versioned as the core they
  carry: `0.6.0`. A rebuild with newer clients is `0.6.0.post1`.
- Tags `vX.Y.Z` on `main`. A `release/X.Y` branch is made only when a fix
  for that series is needed. Pre-alpha: no compatibility code for older
  nodes - update the nodes first.

## Workflows

Nothing is built on merge: pull requests and `main` run the tests.

| Workflow here | Use |
|---|---|
| `python-tests.yml` | tests on pull requests and `main`; `core-main: true` in clients and services |
| `docs-check.yml` | `mkdocs build --strict` of `docs/` on pull requests |
| `release-build.yml` + `release-github.yml` | a release on a `v*` tag: version and changelog checked, tests, package, GitHub release with the changelog section; the PyPI step stays in the repository (trusted publishing does not accept reusable workflows) |
| `nightly-gate.yml` | build repositories: build each night only when something changed since the `dev` pre-release |

A short workflow in a repository:

```yaml
name: tests
on:
  push: {branches: [main]}
  pull_request:
jobs:
  tests:
    uses: unseenet/.github/.github/workflows/python-tests.yml@main
    with: {core-main: true}
  docs:
    if: github.event_name == 'pull_request'
    uses: unseenet/.github/.github/workflows/docs-check.yml@main
```

## Builds

Portable and bootable builds run **nightly** (only when something changed),
**by hand** (`publish`: `dev` or `artifact`; `force`) and on **release tags**.
The `dev` pre-release is the newest nightly build; sticks on the development
channel take it, signed with the CI release key. Stable releases are signed
by the maintainer with the project key.
