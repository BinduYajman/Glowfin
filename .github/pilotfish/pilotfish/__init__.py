"""Pilotfish, the bot that looks after the Glowfin repository.

It answers commands in issue and pull request comments (claiming issues, labels, closing,
reruns, backports, releases), checks every pull request, keeps a release pull request ready, tags
releases and does daily housekeeping. It runs on GitHub Actions (.github/workflows/pilotfish.yml)
from the default branch only, and never runs code from a pull request. Settings live in
.github/pilotfish.toml; how it works for contributors is in CONTRIBUTING.md and on the website.

Pilotfish is separate from the "Glowfin bot", the product feature that answers ``/glowfin``
commands from the code; Pilotfish's workflow runs that too, so one comment box serves both.
"""
