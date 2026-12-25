"""Pages use the shared styles, scripts and texts instead of their own copies."""

import json
import pathlib
import re

import pytest

PACKAGE = pathlib.Path(__file__).parent.parent / "meshview"
TEMPLATES = PACKAGE / "templates"
LANGUAGES = {
    lang: json.loads((PACKAGE / "lang" / f"{lang}.json").read_text(encoding="utf-8"))
    for lang in ("en", "es", "ru")
}

# Pages that use the shared pieces, such as "chat.html".
CONVERTED = []

KEY_PATTERNS = (
    r"""data-translate-lang(?:-title|-placeholder)?=["']([\w ]+)["']""",
    r"""\bmv\.t\(\s*["'`]([\w ]+)["'`]""",
    r"""\{% block page_key %\}(\w+)\{% endblock %\}""",
)


def used_keys(source):
    return {key for pattern in KEY_PATTERNS for key in re.findall(pattern, source)}


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("page", CONVERTED)
def test_translation_keys_exist(page, lang):
    source = (TEMPLATES / page).read_text(encoding="utf-8")
    section = re.search(r"\{% block lang_section %\}(\w+)\{% endblock %\}", source).group(1)
    known = LANGUAGES[lang]["base"] | LANGUAGES[lang][section]
    missing = sorted(key for key in used_keys(source) if not known.get(key))
    assert missing == []


@pytest.mark.parametrize("page", CONVERTED)
def test_no_page_copies(page):
    source = (TEMPLATES / page).read_text(encoding="utf-8")
    # One line may keep "N/A", because the Nodes CSV does.
    source = re.sub(r".*csv-keeps-na.*", "", source, count=1)
    for text in (
        "function escapeHtml",
        "function applyTranslations",
        "/api/lang",
        "alert(",
        "toLocaleTimeString",
        "N/A",
        ".packet-table",
        ".port-tag {",
    ):
        assert text not in source
    assert not re.search(r"/traceroute/[^>]*_blank", source)  # [^>] also spans line breaks


@pytest.mark.parametrize("lang", LANGUAGES)
def test_base_texts_exist(lang):
    """The texts that ui.js and base.html use, and the names in the menu."""
    script = (PACKAGE / "static" / "ui.js").read_text(encoding="utf-8")
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    menu = re.findall(r"""\bkey: ["'](\w+)["']""", script)
    assert len(menu) == 8
    keys = used_keys(script) | used_keys(base) | set(menu) | {"channel", "all_channels"}
    missing = sorted(key for key in keys if not LANGUAGES[lang]["base"].get(key))
    assert missing == []
