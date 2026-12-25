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
CONVERTED = [
    "chat.html",
    "firehose.html",
    "map.html",
    "net.html",
    "nodegraph.html",
    "node.html",
    "nodelist.html",
    "packet.html",
    "reliability.html",
    "stats.html",
    "top.html",
    "traceroute.html",
]

MV_T = r"\bmv\.t\("
KEY_PATTERNS = (
    r"""data-translate-lang(?:-title|-placeholder)?=(["'])(.*?)\1""",
    MV_T + r"""\s*(["'`])(.*?)\1\s*[,)]""",
    r"""\{%()\s*block page_key\s*%\}([^{]+)\{%""",
)


def used_keys(source):
    """Every key in the source. A key built at run time, such as "${name}", is never found."""
    literal_calls = re.findall(KEY_PATTERNS[1], source)
    assert len(re.findall(MV_T, source)) == len(literal_calls), "mv.t() needs a literal key"
    return {key for pattern in KEY_PATTERNS for _, key in re.findall(pattern, source)}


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
    keys = used_keys(script) | used_keys(base) | set(menu)
    keys |= {"footer", "channel", "all_channels"}
    missing = sorted(key for key in keys if not LANGUAGES[lang]["base"].get(key))
    assert missing == []
