"""Conservative, auditable routing for explicitly supported navigation intents.
No contract/oracle access, no fuzzy matching, no implicit site-specific action.
This is not an egress boundary; Browser remains responsible for network policy.
"""
import ast
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit
from .engine import Action, origin

@dataclass(frozen=True)
class Route:
    action: Action | None
    reason: str

# Full grammar only. Never infer intent from a substring of a more complex goal.
GRAMMAR = re.compile(r"""Open the (?P<kind>detail page for the book|link) titled (?P<label>'(?:[^'\\\r\n]|\\.)*'|"(?:[^"\\\r\n]|\\.)*")\.""")
BOOK_PATH = re.compile(r"/catalogue/[^/]+/index\.html")
BLOCKED_SEGMENT = re.compile(r"(?:^|[/_-])(?:logout|signout|delete|remove|checkout|purchase|buy|unsubscribe|confirm|submit|cart|basket|account|admin)(?:$|[/_.-])", re.I)

def normalize(value):
    return " ".join(unicodedata.normalize("NFC", value).split())

def choose_route(goal, start_url, observation, trace):
    """Only choose an exact, uniquely observed, visible same-origin link.
    A miss or ambiguity is an abstention, not a guessed action.
    """
    match = GRAMMAR.fullmatch(goal)
    if not match:
        return Route(None, "unsupported_intent")
    try:
        # literal_eval permits quoted Python string literals, never executable code.
        raw = match["label"]
        if len(raw) > 400 or raw[0] not in "'\"" or raw[-1] != raw[0]:
            return Route(None, "invalid_label")
        label = ast.literal_eval(raw)
        if not isinstance(label, str) or not normalize(label):
            return Route(None, "invalid_label")
        label = normalize(label)
        page = observation["url"]
        if origin(page) != origin(start_url):
            return Route(None, "unexpected_origin")
    except (ValueError, SyntaxError, KeyError, TypeError):
        return Route(None, "invalid_intent_or_observation")
    matches = []
    for el in observation.get("elements", []):
        if el.get("tag") != "A" or el.get("visible") is not True:
            continue
        labels = {normalize(v) for v in (el.get("title"), el.get("text")) if isinstance(v,str)}
        if label in labels:
            matches.append(el)
    if len(matches) != 1:
        return Route(None, "missing_exact_link" if not matches else "ambiguous_exact_link")
    el = matches[0]
    href = el.get("href")
    if not isinstance(href,str) or not href.strip() or el.get("download") is not False:
        return Route(None, "unsupported_link")
    try:
        # Exclude encoded and parameterized URLs for this initial deterministic policy.
        # This is deliberately stricter than ordinary navigation.
        if any(c in href for c in ("\\", "%", "\r", "\n", "\t")):
            return Route(None, "unsupported_link_encoding")
        target = urljoin(page,href)
        p = urlsplit(target)
        if origin(target)!=origin(start_url) or p.query or p.fragment:
            return Route(None, "cross_origin_or_parameterized_link")
        if BLOCKED_SEGMENT.search(p.path):
            return Route(None, "action_like_link")
        if match["kind"] == "detail page for the book" and not BOOK_PATH.fullmatch(p.path):
            return Route(None, "unexpected_book_path")
        if target == page or any(r.get("navigation_url")==target for r in trace):
            return Route(None, "already_attempted")
    except (ValueError, TypeError):
        return Route(None, "invalid_link")
    return Route(Action(op="goto",value=target), "unique_exact_visible_link")
