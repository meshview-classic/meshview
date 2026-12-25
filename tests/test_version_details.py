"""/version says the site runs Classic, and the git revision is known without git too."""

import json
import re
import subprocess

import pytest

from meshview import __version__ as version
from meshview.web_api import api

COMMIT = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture
def no_git(monkeypatch):
    def run(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", run)


async def version_response():
    return json.loads((await api.version_endpoint(None)).text)


@pytest.mark.asyncio
async def test_version_endpoint_says_classic():
    assert (await version_response())["version"] == f"classic {version.__version__}"


@pytest.mark.asyncio
async def test_config_and_health_keep_the_plain_number(monkeypatch):
    monkeypatch.setitem(api.CONFIG, "site", {})
    config = json.loads((await api.api_config(None)).text)
    health = json.loads((await api.health_check(None)).text)

    assert re.fullmatch(r"[\d.]+", config["site"]["version"])
    assert re.fullmatch(r"[\d.]+", health["version"])


@pytest.mark.asyncio
async def test_revision_comes_from_the_image(monkeypatch, no_git):
    monkeypatch.setenv("MESHVIEW_GIT_REVISION", COMMIT)
    info = await version_response()

    assert info["git_revision"] == COMMIT
    assert info["git_revision_short"] == "0123456"


@pytest.mark.parametrize("value", [None, ""])
def test_revision_comes_from_git_without_the_variable(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("MESHVIEW_GIT_REVISION", raising=False)
    else:
        monkeypatch.setenv("MESHVIEW_GIT_REVISION", value)

    def run(command, **kwargs):
        output = "0123456\n" if "--short" in command else f"{COMMIT}\n"
        return subprocess.CompletedProcess(command, 0, stdout=output)

    monkeypatch.setattr(subprocess, "run", run)

    assert version.get_git_revision() == COMMIT
    assert version.get_git_revision_short() == "0123456"


def test_revision_is_unknown_without_the_variable_or_git(monkeypatch, no_git):
    monkeypatch.setenv("MESHVIEW_GIT_REVISION", "")

    assert version.get_git_revision() == "unknown"
    assert version.get_git_revision_short() == "unknown"
