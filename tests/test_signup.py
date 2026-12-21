"""The sign-up include's script, run in Node with a minimal DOM (skipped where Node is missing)."""

import json
import re
import shutil
import subprocess
from pathlib import Path
import pytest

INCLUDE = Path(__file__).parents[1] / "platforms" / "jekyll" / "_includes" / "montaigne-signup.html"

# A minimal DOM: the script tag with its data- attributes, listeners, closest(), and gtag recording
# the events. Each case clicks links and submits forms, then prints what was sent.
HARNESS = r"""
const [source, attrs, actions] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const listeners = {};
const sent = [];
global.window = global;
window.gtag = (...a) => sent.push(a);
global.document = {
  currentScript: { getAttribute: (name) => (name in attrs ? attrs[name] : null) },
  addEventListener: (type, fn) => (listeners[type] = fn),
};
function el(tag, attributes, parent) {
  return { tag, attributes, parent, href: attributes.href, action: attributes.action,
    closest(sel) {
      for (let n = this; n; n = n.parent) {
        if (sel === '[data-newsletter]' && 'data-newsletter' in n.attributes) return n;
        if (sel === 'a[href]' && n.tag === 'a' && n.href) return n;
      }
      return null;
    } };
}
eval(source);
const box = el('div', { 'data-newsletter': '' }, null);
for (const [kind, url, marked] of actions) {
  const parent = marked ? box : null;
  if (kind === 'click') listeners.click({ target: el('span', {}, el('a', { href: url }, parent)) });
  else listeners.submit({ target: el('form', { action: url }, parent) });
}
console.log(JSON.stringify(sent.map(([, name, p]) => [name, p.method, p.newsletter])));
"""


def script() -> str:
    """The include's JavaScript, the body of its script tag."""
    match = re.search(r"<script[^>]*>(.*?)</script>", INCLUDE.read_text(encoding="utf-8"), re.S)
    assert match, "no script tag in the include"
    return match.group(1)


def run(attrs: dict, actions: list) -> list:
    """Run the script with the script tag's data- attributes and the clicks and submits given."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    payload = json.dumps([script(), attrs, actions])
    done = subprocess.run([node, "-e", HARNESS], input=payload, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_script_has_no_liquid():
    """The editor and the browser see plain JavaScript: Liquid stays in the data- attributes."""
    assert "{{" not in script() and "{%" not in script()


def test_substack_subscribe_page_and_marked_elements():
    attrs = {
        "data-event": "newsletter_signup",
        "data-newsletter": "https://x.substack.com/",
        "data-subscribe": "/subscribe",
    }
    sent = run(
        attrs,
        [
            ["click", "https://x.substack.com/subscribe?utm_source=blog", False],
            ["click", "https://x.substack.com/subscribe/", False],
            ["click", "https://x.substack.com/p/an-issue", False],
            ["click", "https://example.com/join", True],
            ["submit", "https://x.substack.com/api/v1/free", True],
            ["submit", "/search", False],
        ],
    )
    assert sent == [
        ["newsletter_signup", "link", "https://x.substack.com/subscribe?utm_source=blog"],
        ["newsletter_signup", "link", "https://x.substack.com/subscribe/"],
        ["newsletter_signup", "link", "https://example.com/join"],
        ["newsletter_signup", "form", "https://x.substack.com/api/v1/free"],
    ]


def test_buttondown_the_address_is_the_subscribe_page():
    attrs = {"data-event": "signup", "data-newsletter": "https://buttondown.com/x", "data-subscribe": ""}
    sent = run(
        attrs,
        [
            ["click", "https://buttondown.com/x", False],
            ["click", "https://buttondown.com/x/archive/an-issue/", False],
            ["click", "https://buttondown.com/xy", False],
        ],
    )
    assert sent == [["signup", "link", "https://buttondown.com/x"]]


def test_mailchimp_short_link():
    attrs = {"data-event": "newsletter_signup", "data-newsletter": "http://eepurl.com/abc123", "data-subscribe": ""}
    assert run(attrs, [["click", "http://eepurl.com/abc123", False]]) == [
        ["newsletter_signup", "link", "http://eepurl.com/abc123"]
    ]


def test_without_an_address_only_marked_elements_count():
    attrs = {"data-event": "newsletter_signup", "data-newsletter": "", "data-subscribe": "/subscribe"}
    sent = run(attrs, [["click", "/subscribe", False], ["click", "https://example.com/join", True]])
    assert sent == [["newsletter_signup", "link", "https://example.com/join"]]
