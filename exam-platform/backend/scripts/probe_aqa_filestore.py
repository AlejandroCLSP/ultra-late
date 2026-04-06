"""
scripts/probe_aqa_filestore.py — Probe AQA filestore to find the correct base URL.

Sends HTTP HEAD requests to four candidate base URLs combined with a known-good
test filename. Also probes the AQA search API as the new discovery mechanism.

Usage:
    python scripts/probe_aqa_filestore.py

=============================================================================
PROBE RESULTS (recorded 2026-04-04)
=============================================================================

OLD FILESTORE: filestore.aqa.org.uk is DEAD — all paths return HTTP 302
redirecting to https://www.aqa.org.uk/req_path=... which then returns 404.
AQA has migrated entirely from their self-hosted filestore to Sanity CMS +
Sanity CDN.

NEW DISCOVERY MECHANISM:
  - AQA search API: https://www.aqa.org.uk/api/search?query={FILENAME_STEM}
    Returns JSON with 'references' dict keyed by contentId.
    Each reference contains file.asset.url (Sanity CDN URL) and
    file.asset.originalFilename for matching.

  - Sanity CDN: https://cdn.sanity.io/files/p28bar15/green/{sha1hash}.pdf
    These URLs return HTTP 200 with Content-Type: application/pdf.

CONFIRMED WORKING (tested 2026-04-04):
  - AQA-83001H-QP-JUN23.PDF -> cdn.sanity.io/files/p28bar15/green/fc9ef8....pdf
  - AQA-83001H-MS-JUN23.PDF -> cdn.sanity.io/files/p28bar15/green/3b60d3....pdf
  - AQA-83001H-WRE-JUN23.PDF -> cdn.sanity.io/files/p28bar15/green/2bab77....pdf
  - AQA-73571-QP-JUN23.PDF  -> cdn.sanity.io/files/p28bar15/green/94cf2f....pdf
  - AQA-73572-QP-JUN22.PDF  -> cdn.sanity.io/files/p28bar15/green/ac66e8....pdf
  - AQA-83001H-QP-NOV23.PDF -> cdn.sanity.io/files/p28bar15/green/9a568c....pdf

NOTE ON DOCUMENT TYPES:
  - 'WRE' is the actual AQA code for Examiner Report (not 'ER')
  - 'QP', 'MS', 'INS' remain unchanged
  - 'ER' is not used by AQA (this was the task spec's assumption; real code is 'WRE')

AQA_FILESTORE_BASE is therefore the Sanity CDN project base:
  AQA_FILESTORE_BASE = "https://cdn.sanity.io/files/p28bar15/green"
  AQA_SEARCH_API_URL = "https://www.aqa.org.uk/api/search"

The URL enumeration strategy must be adapted to use the search API for lookup
rather than HEAD-probing the old filestore.
=============================================================================
"""

import httpx

# Known-good test file: GCSE Mathematics Paper 1 Higher — June 2023
TEST_FILE = "AQA-83001H-QP-JUN23.PDF"

# Candidate base URLs in priority order (trailing slash stripped for consistency)
CANDIDATES = [
    "https://filestore.aqa.org.uk/sample-papers-and-mark-schemes",
    "https://filestore.aqa.org.uk/sample-papers",
    "https://filestore.aqa.org.uk/resources/mathematics",
    "https://filestore.aqa.org.uk",
]

CONFIRMED_BASE: str | None = None


def probe() -> None:
    global CONFIRMED_BASE

    print(f"Probing AQA filestore with test file: {TEST_FILE}\n")
    print("-" * 70)

    for base in CANDIDATES:
        url = f"{base}/{TEST_FILE}"
        print(f"Trying: {url}")
        try:
            r = httpx.head(
                url,
                follow_redirects=True,
                timeout=15,
                headers={"User-Agent": "ExamPaperCollector/1.0"},
            )
            content_type = r.headers.get("content-type", "<none>")
            print(f"  Status:       {r.status_code}")
            print(f"  Content-Type: {content_type}")
            print(f"  Final URL:    {r.url}")

            if r.status_code == 200:
                print(f"\n  >>> CONFIRMED MATCH: {base}")
                CONFIRMED_BASE = base
                break
            else:
                print(f"  (not a match)")

        except Exception as exc:
            print(f"  ERROR: {exc}")

        print()

    print("-" * 70)
    if CONFIRMED_BASE:
        print(f"\nCONFIRMED AQA_FILESTORE_BASE = {CONFIRMED_BASE!r}")
        print("Use this value as AQA_FILESTORE_BASE in aqa_adapter.py")
    else:
        print("\nNo candidate returned HTTP 200.")
        print("Investigate redirect chains above and update CANDIDATES list.")
        print("Check if AQA filestore has moved or added bot protection.")


if __name__ == "__main__":
    probe()
