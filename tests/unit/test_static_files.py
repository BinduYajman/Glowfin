"""The web app's file route serves only files inside the built app."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute

from glowfin import server


def spa_route(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> APIRoute:
    static = tmp_path / "static"
    (static / "docs").mkdir(parents=True)
    (static / "index.html").write_text("<p>app</p>", encoding="utf-8")
    (static / "docs" / "page.txt").write_text("a page", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    monkeypatch.setattr(server, "STATIC_DIR", static)
    app = FastAPI()
    server._mount_frontend(app)
    return next(r for r in app.routes if isinstance(r, APIRoute) and "full_path" in r.path)


def served(route: APIRoute, path: str) -> str:
    response = asyncio.run(route.endpoint(full_path=path))
    return Path(response.path).name


def test_files_inside_the_app_are_served(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    route = spa_route(tmp_path, monkeypatch)
    assert served(route, "docs/page.txt") == "page.txt"
    assert served(route, "briefs/42") == "index.html"  # a client-side route


@pytest.mark.parametrize("path", ["../secret.txt", "docs/../../secret.txt", "link.txt"])
def test_paths_outside_the_app_get_the_app_instead(
    path: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    route = spa_route(tmp_path, monkeypatch)
    if path == "link.txt":
        try:
            (tmp_path / "static" / "link.txt").symlink_to(tmp_path / "secret.txt")
        except OSError:  # Windows without the right to make symlinks
            pytest.skip("can't make a symlink here")
    assert served(route, path) == "index.html"
