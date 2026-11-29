"""Match a broker's company name to a Screener search result.

ICICI Direct names are upper-case, abbreviated ("CORP", "ENTP") and cut off at about 30 characters
("PROCTER AND GAMBLE HYGIENE HEA"). Matching is deliberately strict: a wrong company is far worse
than a blank row, so an ambiguous result returns nothing.
"""
from __future__ import annotations

import re

NOISE = {"LTD", "LIMITED", "THE", "AND", "OF", "EQ"}
OPTIONAL = {"INDIA"}          # brokers and Screener disagree about this word
TRUNCATED_AT = 28             # names this long were probably cut off by the broker


def tokens(name: str, aliases: dict[str, str] | None = None) -> list[str]:
    words = re.sub(r"[^A-Z0-9 ]", " ", name.upper().replace("&", " AND ")).split()
    if words and len(name) >= TRUNCATED_AT and "LIMITED".startswith(words[-1]):
        words = words[:-1]                                  # trailing "L" / "LIMIT" = cut-off "LIMITED"
    out: list[str] = []
    run = ""
    for w in words + [""]:
        if len(w) == 1:                                     # "K P R" -> "KPR"
            run += w
            continue
        if run:
            out.append(run)
            run = ""
        if w.endswith("LTD") and len(w) > 3:                # "COLTD" -> "CO"
            w = w[:-3]
        w = (aliases or {}).get(w, w)
        if w and w not in NOISE:
            out.append(w)
    return out


def _abbreviates(short: str, full: str) -> bool:
    """CORP -> CORPORATION, ENTP -> ENTERPRISES, EST -> ESTATE."""
    if full.startswith(short) or short == full + "S":       # ENTERPRISES == ENTERPRISE
        return True
    if len(short) < 3 or short[0] != full[0]:
        return False
    rest = iter(full)
    return all(c in rest for c in short)


def match_score(broker: str, candidate: str, aliases: dict[str, str] | None = None) -> int:
    """0 = not the same company. Higher is a closer match."""
    a, b = tokens(broker, aliases), tokens(candidate, aliases)
    if not a or not b:
        return 0
    if "".join(a) == "".join(b):                            # "VSTTILLERS" == "VST TILLERS"
        return 100
    cut = len(broker) >= TRUNCATED_AT
    i = j = 0
    while i < len(a) and j < len(b):
        if _abbreviates(a[i], b[j]):
            i, j = i + 1, j + 1
        elif a[i] in OPTIONAL:
            i += 1
        elif b[j] in OPTIONAL:
            j += 1
        else:
            return 0
    extra_a = [w for w in a[i:] if w not in OPTIONAL]
    extra_b = [w for w in b[j:] if w not in OPTIONAL]
    if i < 2 and (extra_a or extra_b):                      # one shared word is never enough
        return 0
    if extra_b and not cut:                                 # "TATA MOTORS" must not match "... PASSENGER VEHICLES"
        return 0
    if len(extra_a) > 1:                                    # allow one nickname: "... DMART", "... LIC"
        return 0
    return 90 - 10 * len(extra_a) - 5 * len(extra_b) - 2 * (len(a[i:]) + len(b[j:]))


def search_queries(name: str, aliases: dict[str, str] | None = None) -> list[str]:
    """Progressively shorter searches; Screener finds nothing for abbreviated or cut-off words."""
    words = tokens(name, aliases)
    out = [" ".join(words[:n]) for n in (len(words), 3, 2, 1) if words[:n]]
    return list(dict.fromkeys(out))


def best_match(broker: str, results: list[dict], aliases: dict[str, str] | None = None) -> str | None:
    """results: Screener search items {name, url}. Returns the slug of a single clear winner."""
    scored: dict[str, int] = {}
    for item in results:
        m = re.match(r"^/company/([^/]+)/", item.get("url", ""))
        if not m or m.group(1) == "id" or "PARTLYPAID" in item.get("name", "").upper().replace(" ", ""):
            continue
        if (score := match_score(broker, item.get("name", ""), aliases)) > 0:
            scored[m.group(1)] = max(score, scored.get(m.group(1), 0))
    if not scored:
        return None
    top = max(scored.values())
    winners = [slug for slug, s in scored.items() if s == top]
    return winners[0] if len(winners) == 1 else None
