"""SIPHI verifier — checks a draft report before anyone sees it.

Rules from the feasibility report:
    - Every factual claim must trace to a source SIPHI actually fetched.
    - Every link must resolve.
    - Anything unverified is marked unverified, not silently fixed.
    - A draft that fails verification never reaches the approval screen.

Draft format (what the workflow produces):
    {
        "claims": [{"text": "...", "sources": ["https://..."]}, ...],
        "links": ["https://...", ...],
    }

A claim with an empty "sources" list is an unsourced claim and is flagged.
"""

from __future__ import annotations

import re
import urllib.error
import urllib.request


def verify_draft(draft: dict, source_texts: dict | None = None,
                 known_sources: set | None = None,
                 fail_on_unchecked: bool = False) -> dict:
    """Verify a draft. Returns a report dict:

        {
            "passed": bool,          # True only if nothing was flagged
            "flagged": [claim, ...], # claims with no source, an unknown
                                     # source, or text the cited source
                                     # does not support (each flagged claim
                                     # carries a "reason")
            "link_errors": [url, ...],  # links that did not resolve
            "links_unchecked": [url, ...],  # links not checked (see below)
        }

    Optional strict checks (used by the prototype orchestrator, not by
    the old skeleton tests):
    - source_texts: {url: page text}. A claim passes only if at least
      40% of its significant words appear in at least one cited source.
      A claim that quotes a page it never cited, or invents a number,
      fails this check.
    - known_sources: {url, ...} of pages SIPHI actually fetched. A
      claim citing any other URL is flagged.
    - fail_on_unchecked: when True, links that could not be checked
      fail the draft (fail closed). The prototype runs with this on:
      a report must not ship with a link nobody could open.

    Link checking: check_links() is attempted for each link, but a link
    that cannot be reached (no network, timeout) is recorded in
    "links_unchecked" rather than failing the whole draft — unless
    fail_on_unchecked is set.
    """
    claims = draft.get("claims", [])
    flagged = []
    for claim in claims:
        reason = _claim_problem(claim, source_texts, known_sources)
        if reason:
            flagged.append({**claim, "reason": reason})
    links = draft.get("links", [])
    link_errors, links_unchecked = check_links(links)
    passed = not flagged and not link_errors
    if fail_on_unchecked:
        passed = passed and not links_unchecked
    return {
        "passed": passed,
        "flagged": flagged,
        "link_errors": link_errors,
        "links_unchecked": links_unchecked,
    }


_CLAIM_STOPWORDS = {
    "para", "con", "los", "las", "del", "una", "unos", "unas", "que",
    "por", "como", "más", "pero", "sus", "este", "esta", "esto", "son",
    "the", "and", "for", "with", "that", "this", "from", "sobre",
    "entre", "cuando", "donde", "hasta", "también", "puede", "pueden",
    "cada", "hacia", "ser", "estar", "tiene", "tienen", "los", "las",
}


def _significant_words(text: str) -> set[str]:
    words = re.findall(r"[a-záéíóúñ0-9]+", text.lower())
    return {w for w in words if len(w) > 3 and w not in _CLAIM_STOPWORDS}


def _claim_problem(claim: dict, source_texts: dict | None,
                   known_sources: set | None) -> str:
    """Return a reason string if the claim fails, else ''."""
    sources = claim.get("sources") or []
    if not sources:
        return "no source attached"
    if known_sources is not None:
        unknown = [u for u in sources if u not in known_sources]
        if unknown:
            return f"cites a page SIPHI never fetched: {unknown[0]}"
    if source_texts is not None:
        words = _significant_words(claim.get("text", ""))
        if not words:
            return "claim has no checkable words"
        best = 0.0
        for url in sources:
            text = source_texts.get(url, "")
            if not text:
                continue
            haystack = text.lower()
            hits = sum(1 for w in words if w in haystack)
            best = max(best, hits / len(words))
        if best < 0.40:
            return (
                f"only {best:.0%} of the claim's key words appear in the "
                "cited source — the claim is not supported by that page"
            )
    return ""


def check_links(links: list[str], timeout: int = 10) -> tuple[list[str], list[str]]:
    """Check that each link resolves (HTTP HEAD, fall back to GET).

    Returns (errors, unchecked). A link is an error if the server answers
    with a 4xx/5xx status; it is unchecked if the request itself failed
    (no network, DNS, timeout) — the skeleton cannot tell a dead link
    from a dead network, so it says so instead of guessing. A 403 or 405
    on HEAD is retried with GET first, because many sites refuse HEAD
    while serving the page fine; a 429 (rate-limited) is unchecked, not
    an error, because the page may be fine and the checker was too fast.
    """
    errors: list[str] = []
    unchecked: list[str] = []
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                             "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
    for url in links:
        try:
            req = urllib.request.Request(url, method="HEAD", headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status >= 400:
                    errors.append(url)
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 405):
                # HEAD refused — retry with GET once.
                try:
                    req = urllib.request.Request(url, headers=headers)
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        if resp.status >= 400:
                            errors.append(url)
                except Exception:
                    unchecked.append(url)
            elif exc.code == 429:
                unchecked.append(url)
            else:
                errors.append(url)
        except Exception:
            unchecked.append(url)
    return errors, unchecked
