---
title: Pilotfish, the project bot
description: "The bot that looks after the Glowfin repository: claiming issues, the pull request check, releases, daily housekeeping, and every command it answers."
sidebar:
  order: 15
---

Pilotfish is the bot that looks after the Glowfin repository: it keeps track of who works on
which issue, checks every pull request, prepares releases and does the daily housekeeping. Like a
pilot fish swimming alongside a bigger fish, it isn't part of Glowfin itself; the
[GitHub bot](/docs/guides/github-bot/) that answers `/glowfin` commands is a Glowfin feature you
can use on your own repositories.

Pilotfish runs on GitHub Actions from the code on `main` (`.github/pilotfish/`, settings in
`.github/pilotfish.toml`) and never runs code from a pull request.

## Commands

Write a command on a line of its own in an issue or pull request comment. Pilotfish reacts with
👍 when it worked, or 😕 with a reply saying why not.

| Command | Who | What it does |
|---|---|---|
| `/assign` (or `/claim`) | anyone | Take this issue |
| `/unassign` (or `/unclaim`) | anyone | Give this issue back |
| `/assign @user`, `/unassign @user` | maintainers | Assign or unassign someone else |
| `/label name`, `/remove-label name` | maintainers | Add or remove labels; separate several with commas |
| `/close`, `/reopen` | the author, maintainers | Close or reopen; `/close not planned` for an issue that won't be done |
| `/duplicate #12` | maintainers | Close as a duplicate of #12 |
| `/retest` | the author, maintainers | Run a pull request's failed checks again |
| `/update` | the author, maintainers | Bring a pull request's branch up to date with its base |
| `/backport 0.2` | maintainers | Copy a merged pull request to the 0.2 release branch |
| `/release`, `/release 0.3.0`, `/release refresh` | maintainers | Prepare the release pull request ([Releases and versions](/docs/project/releasing/)) |
| `/glowfin where`, `/glowfin ask`, `/glowfin check` | anyone for `where`, maintainers for the others | Answers from the code, by Glowfin's [GitHub bot](/docs/guides/github-bot/) |
| `/help` | anyone | The commands you may use |

Commands inside code blocks or quotes are ignored, and so are comments from bots.

## Claiming an issue

Comment `/assign` on an issue to work on it. Pilotfish assigns it to you unless:

- someone already holds it;
- you hold two open issues already;
- it's labelled `good first issue` and you have a merged pull request already, or hold another
  `good first issue` (those are kept for first contributions, one at a time);
- it's labelled `needs-decision`: the approach isn't agreed yet, so discuss it on the issue first.

When an issue is assigned to a contributor, Glowfin's own bot replies with where the issue lives
in the code and which tests cover it, as a place to start.

A claim stays yours while there's activity. With no update from you for 7 days (a comment, or an
open pull request of yours that links the issue), Pilotfish asks how it's going; with no answer 3
days after that, it unassigns you so others can pick the issue up. You can claim it again if it's
still free.

## The pull request check

Every pull request gets the **Pilotfish / pull request** check, and one comment that lists
anything to fix and is updated as you push or edit the description:

- **Title:** a [Conventional Commit](https://www.conventionalcommits.org/) such as
  `fix(drift): skip vendored folders`, since it becomes the commit message on `main`.
- **Linked issue:** contributors say which issue they fix with `Fixes #12`. The issue must not be
  assigned to someone else. A maintainer can add the `no-issue` label for a small fix with no
  issue.
- **Changelog entry:** `feat`, `fix` and `perf` pull requests, and breaking ones, add an entry in
  `changelog.d/`. A maintainer can add the `skip-changelog` label when none is needed.
- **AI use:** the section of the pull request template is filled in, as the
  [AI policy](https://github.com/glowfin-dev/Glowfin/blob/main/AI_POLICY.md) asks. Pull requests
  that used AI tools are labelled `ai-assisted`.

It labels the pull request by area (`area/drift`, `area/website`, ...) and size, counted in
changed lines outside lock files and generated pages: `size/XS` under 10, `size/S` under 50,
`size/M` under 200, `size/L` under 500 and `size/XL` above. A first pull request to Glowfin gets
a welcome with what to expect.

## Every day

- **Quiet claims** get the reminder, and later the unassignment, described above.
- **Issues labelled `needs-info`** are closed after 14 days without an answer from their author;
  the label comes off as soon as the author comments, and anyone can ask for a closed issue to be
  reopened.
- **The maintainer dashboard**, an issue Pilotfish keeps up to date, lists the issues and pull
  requests waiting on a maintainer for 2 days or more, the claimed issues and their state, the
  next release and open backports.
