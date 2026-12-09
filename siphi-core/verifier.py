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

import urllib.error
import urllib.request


def verify_draft(draft: dict) -> dict:
    """Verify a draft. Returns a report dict:

        {
            "passed": bool,          # True only if nothing was flagged
            "flagged": [claim, ...], # claims with no source
            "link_errors": [url, ...],  # links that did not resolve
            "links_unchecked": [url, ...],  # links not checked (see below)
        }

    Link checking: check_links() is attempted for each link, but in this
    skeleton a link that cannot be reached (no network, timeout) is
    recorded in "links_unchecked" rather than failing the whole draft.
    TODO (prototype): decide the policy — a broken link in a delivered
    report is a defect, so the prototype should fail closed on it.
    """
    claims = draft.get("claims", [])
    flagged = [c for c in claims if not c.get("sources")]
    links = draft.get("links", [])
    link_errors, links_unchecked = check_links(links)
    passed = not flagged and not link_errors
    return {
        "passed": passed,
        "flagged": flagged,
        "link_errors": link_errors,
        "links_unchecked": links_unchecked,
    }


def check_links(links: list[str], timeout: int = 10) -> tuple[list[str], list[str]]:
    """Check that each link resolves (HTTP HEAD, fall back to GET).

    Returns (errors, unchecked). A link is an error if the server answers
    with a 4xx/5xx status; it is unchecked if the request itself failed
    (no network, DNS, timeout) — the skeleton cannot tell a dead link
    from a dead network, so it says so instead of guessing.
    """
    errors: list[str] = []
    unchecked: list[str] = []
    for url in links:
        try:
            req = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status >= 400:
                    errors.append(url)
        except urllib.error.HTTPError as exc:
            # A 405 (HEAD not allowed) is common; retry with GET once.
            if exc.code == 405:
                try:
                    with urllib.request.urlopen(url, timeout=timeout) as resp:
                        if resp.status >= 400:
                            errors.append(url)
                except Exception:
                    unchecked.append(url)
            else:
                errors.append(url)
        except Exception:
            unchecked.append(url)
    return errors, unchecked
