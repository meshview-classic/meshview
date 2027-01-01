"""Pages use the shared styles, scripts and texts instead of their own copies."""

import hashlib
import json
import pathlib
import re

import pytest
from aiohttp.test_utils import TestClient, TestServer

from meshtastic.protobuf.config_pb2 import Config
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import mqtt_store, web

PACKAGE = pathlib.Path(__file__).parent.parent / "meshview"
TEMPLATES = PACKAGE / "templates"
LANGUAGES = {
    lang: json.loads((PACKAGE / "lang" / f"{lang}.json").read_text(encoding="utf-8"))
    for lang in ("en", "es", "ru")
}

# Every page built from a template. They all extend base.html.
PAGES = sorted(path.name for path in TEMPLATES.glob("*.html") if path.name != "base.html")

# What visitors and page authors read, without the files of others in static/vendor/.
OWN_FILES = [
    *sorted(TEMPLATES.glob("*.html")),
    *sorted(p for p in (PACKAGE / "static").iterdir() if p.suffix in {".html", ".js", ".css"}),
    *sorted((PACKAGE / "lang").glob("*.json")),
    PACKAGE.parent / "README.md",
    PACKAGE.parent / "docs" / "UI_Guidelines.md",
]

# The forms that Intl.PluralRules gives for each language.
PLURAL_FORMS = {
    "en": ("one", "other"),
    "es": ("one", "many", "other"),
    "ru": ("one", "few", "many", "other"),
}
MV_T = r"\bmv\.t\("
MV_PLURAL = r"\bmv\.plural\("
KEY_PATTERNS = (
    r"""data-translate-lang(?:-title|-placeholder)?=(["'])(.*?)\1""",
    MV_T + r"""\s*(["'`])(.*?)\1\s*[,)]""",
    r"""\{%()\s*block page_key\s*%\}([^{]+)\{%""",
)


def used_keys(source, lang):
    """Every key in the source. A key built at run time, such as "${name}", is never found."""
    literal_calls = re.findall(KEY_PATTERNS[1], source)
    assert len(re.findall(MV_T, source)) == len(literal_calls), "mv.t() needs a literal key"
    plurals = re.findall(MV_PLURAL + r"""\s*(["'`])([^"'`$]*)\1\s*,""", source)
    assert len(re.findall(MV_PLURAL, source)) == len(plurals), "mv.plural() needs a literal key"
    keys = {key for pattern in KEY_PATTERNS for _, key in re.findall(pattern, source)}
    return keys | {f"{key}_{form}" for _, key in plurals for form in PLURAL_FORMS[lang]}


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("page", PAGES)
def test_translation_keys_exist(page, lang):
    source = (TEMPLATES / page).read_text(encoding="utf-8")
    section = re.search(r"\{% block lang_section %\}(\w+)\{% endblock %\}", source).group(1)
    known = LANGUAGES[lang]["base"] | LANGUAGES[lang][section]
    missing = sorted(key for key in used_keys(source, lang) if not known.get(key))
    assert missing == []


@pytest.mark.parametrize(
    "page", ["templates/base.html", "static/api.html", "static/heatmap.html", "static/kiosk.html"]
)
def test_pages_fit_phones(page):
    """Without this line a phone shows the page as wide as a desktop, in miniature."""
    source = (PACKAGE / page).read_text(encoding="utf-8")
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in source


@pytest.mark.parametrize("page", ["base.html", *PAGES])
def test_scripts_and_styles_are_not_outdated(page):
    """Browsers keep our files for a while, and after an update they would not fit the new page."""
    source = (TEMPLATES / page).read_text(encoding="utf-8")
    # The files in vendor/ have their version in the path.
    assert re.findall(r"""["']/static/(?!vendor/)[^"']+\.(?:js|css)["']""", source) == []


def test_static_url_follows_the_content():
    content = (PACKAGE / "static" / "ui.js").read_bytes()
    version = hashlib.sha256(content).hexdigest()[:8]
    page = web.env.get_template("nodelist.html").render()
    assert f'src="/static/ui.js?v={version}"' in page


@pytest.mark.asyncio
async def test_kiosk_scripts_are_not_outdated():
    async with TestClient(TestServer(web.create_app())) as client:
        page = await (await client.get("/kiosk")).text()
    own = re.findall(r'src="/static/(?!vendor/)([^"]+)"', page)
    assert own == [
        web.static_url(n).removeprefix("/static/")
        for n in ("portmaps.js", "html-escape.js", "roles.js", "map.js")
    ]


@pytest.mark.parametrize("page", PAGES)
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
        "history.replaceState",
        "history.pushState",
    ):
        assert text not in source
    assert not re.search(r"/traceroute/[^>]*_blank", source)  # [^>] also spans line breaks


@pytest.mark.parametrize(
    "path",
    [p for p in OWN_FILES if p.suffix in {".html", ".js"}],
    ids=lambda path: path.name,
)
def test_no_fixed_gray_text(path):
    """Bootstrap's text-secondary and text-muted are too dark on the rows of a table."""
    source = path.read_text(encoding="utf-8")
    assert re.findall(r"(?<![\w-])text-(?:secondary|muted)(?![\w-])", source) == []


@pytest.mark.parametrize("path", OWN_FILES, ids=lambda path: path.name)
def test_no_long_dash_or_middle_dot(path):
    source = path.read_text(encoding="utf-8")
    signs = r"\u2014|\u00b7|\\u2014|\\u00b7|&(?:mdash|middot|#8212|#183|#x2014|#xb7);"
    assert re.findall(signs, source, re.IGNORECASE) == []


@pytest.mark.parametrize("lang", LANGUAGES)
def test_base_texts_exist(lang):
    """The texts that ui.js and base.html use, and the names in the menu."""
    script = (PACKAGE / "static" / "ui.js").read_text(encoding="utf-8")
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    menu = re.findall(r"""\bkey: ["'](\w+)["']""", script)
    assert len(menu) == 8
    keys = used_keys(script, lang) | used_keys(base, lang) | set(menu)
    keys |= {"footer", "channel", "all_channels"}
    missing = sorted(key for key in keys if not LANGUAGES[lang]["base"].get(key))
    assert missing == []


def test_every_port_has_a_name_and_a_color():
    source = (PACKAGE / "static" / "portmaps.js").read_text(encoding="utf-8")
    names, colors = (
        dict(re.findall(r"""^ +(\d+): "([^"]+)",""", part, re.MULTILINE))
        for part in source.split("window.PORT_COLOR_MAP = ")
    )
    ports = {str(number) for name, number in PortNum.items() if name != "MAX"}
    assert ports - names.keys() == set()
    assert names.keys() == colors.keys()
    assert len({colors[port] for port in ("36", "37", "65", "66")}) == 4


def test_every_role_has_a_name():
    source = (PACKAGE / "static" / "roles.js").read_text(encoding="utf-8")
    table = re.search(r"ROLE_NAMES = new Map\(\[(.*?)\]\);", source, re.DOTALL)
    names = dict(re.findall(r'''\["(\w+)", "([^"]+)"\]''', table[1] if table else ""))
    assert names.keys() == set(Config.DeviceConfig.Role.keys())
    assert names == web.ROLE_NAMES


def test_every_preset_has_a_spreading_factor():
    source = (PACKAGE / "static" / "ui.js").read_text(encoding="utf-8")
    table = re.search(r"SPREADING_FACTORS = new Map\(\[(.*?)\]\);", source, re.DOTALL)
    factors = dict(re.findall(r'''\["(\w+)", (\d+)\]''', table[1] if table else ""))
    # The design's table, which is the Android app's.
    spec = {
        7: ("ShortFast", "ShortTurbo", "NarrowFast", "TinyFast"),
        8: ("ShortSlow", "NarrowSlow", "TinySlow"),
        9: ("MediumFast", "MediumTurbo", "LiteFast"),
        10: ("MediumSlow", "LiteSlow"),
        11: ("LongFast", "LongMod", "LongModerate", "LongTurbo"),
        12: ("LongSlow", "VeryLongSlow", "VLongSlow"),
    }
    assert factors == {name: str(factor) for factor, names in spec.items() for name in names}
    assert factors.keys() == mqtt_store.PRESET_NAMES


def base_name(key):
    return re.sub(r"_(one|few|many|other)$", "", key)


def placeholders(text):
    return set(re.findall(r"\{\w+\}", text))


@pytest.mark.parametrize("lang", LANGUAGES)
def test_placeholders_match(lang):
    """Each text, and each plural form on its own, has the placeholders of the English text."""
    wrong = []
    for section, texts in LANGUAGES[lang].items():
        english = {}
        for key, text in LANGUAGES["en"].get(section, {}).items():
            english.setdefault(base_name(key), set()).update(placeholders(text))
        wrong += [
            f"{section}.{key}"
            for key, text in texts.items()
            if base_name(key) in english and placeholders(text) != english[base_name(key)]
        ]
    assert wrong == []


@pytest.mark.parametrize("lang", LANGUAGES)
def test_no_unused_composed_texts(lang):
    """These were pieces of a text. Whole texts with plural forms took their place."""
    old = {
        "time_day_ago",
        "time_days_ago",
        "showing_nodes",
        "nodes_suffix",
        "active_in_last",
        "days",
    }
    for section in ("base", "nodelist"):
        assert old & LANGUAGES[lang][section].keys() == set()
