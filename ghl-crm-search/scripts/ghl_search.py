"""
Scoop Patrol — GHL CRM Search

Brute-force search across all GoHighLevel contacts.
A contact matches when ALL query terms appear anywhere in its data
(name, address, postcode, dog name, breed, tags, custom fields — everything).

Usage from another script:
    from scripts.ghl_search import search
    results = search(["honey", "dundee"])

Usage from CLI:
    python scripts/ghl_search.py labrador kirkcaldy
    python scripts/ghl_search.py --after 2026-03-01 "KY12"
"""

import os, sys, json, argparse
from datetime import datetime
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

import requests

# ---------------------------------------------------------------------------
# Env setup — hunts for .env in likely locations
# ---------------------------------------------------------------------------
_ENV_SEARCH = [
    Path.cwd() / ".env",
    Path.home() / ".env",
    Path("/mnt/user-data/uploads/_env"),
    Path("/mnt/user-data/uploads/.env"),
]

def _load_env():
    if load_dotenv:
        for p in _ENV_SEARCH:
            if p.exists():
                load_dotenv(p)
                return
    # Fall through — env vars may already be set

_load_env()

GHL_API_KEY = os.getenv("GHL_API_KEY")
GHL_LOCATION_ID = os.getenv("GHL_LOCATION_ID")
BASE_URL = "https://services.leadconnectorhq.com"

HEADERS = {
    "Authorization": f"Bearer {GHL_API_KEY}",
    "Version": "2021-07-28",
    "Content-Type": "application/json",
    "Accept": "application/json",
}

# ---------------------------------------------------------------------------
# Core API
# ---------------------------------------------------------------------------

def get_all_contacts():
    """Fetch every contact from GHL, handling pagination."""
    url = f"{BASE_URL}/contacts/"
    params = {"locationId": GHL_LOCATION_ID, "limit": 100}
    contacts = []

    while url:
        r = requests.get(url, headers=HEADERS, params=params)
        if r.status_code != 200:
            print(f"[GHL] Error {r.status_code}: {r.text[:200]}", file=sys.stderr)
            break
        data = r.json()
        contacts.extend(data.get("contacts", []))
        nxt = data.get("meta", {}).get("nextPageUrl")
        if nxt:
            url = nxt if nxt.startswith("http") else f"{BASE_URL}/contacts/?" + nxt.split("?")[-1]
            params = {}
        else:
            url = None
    return contacts


def _safe_name(c):
    return c.get("contactName") or f"{c.get('firstName', '')} {c.get('lastName', '')}".strip() or "Unknown"


def dynamic_search(query_terms, created_after=None):
    """
    Return raw GHL contact dicts where ALL query_terms appear (case-insensitive)
    anywhere in the contact JSON.  Optional date filter.
    """
    contacts = get_all_contacts()
    terms = [t.lower() for t in query_terms]
    results = []

    for c in contacts:
        blob = json.dumps(c).lower()
        if not all(t in blob for t in terms):
            continue
        if created_after:
            da = c.get("dateAdded", "")
            if da:
                try:
                    dt = datetime.fromisoformat(da.replace("Z", "+00:00")).replace(tzinfo=None)
                    if dt < created_after.replace(tzinfo=None):
                        continue
                except (ValueError, TypeError):
                    continue
        results.append(c)
    return results


def search(query_terms, created_after=None):
    """
    Public API — returns clean summary dicts.

    Args:
        query_terms: list[str] — every term must match.
        created_after: optional datetime.

    Returns:
        list of dicts with: name, id, phone, email, address, city,
        postcode, dateAdded, tags, customFields.
    """
    raw = dynamic_search(query_terms, created_after=created_after)
    out = []
    for c in raw:
        out.append({
            "name": _safe_name(c),
            "id": c.get("id"),
            "phone": c.get("phone"),
            "email": c.get("email"),
            "address": c.get("address1"),
            "city": c.get("city"),
            "postcode": c.get("postalCode"),
            "dateAdded": c.get("dateAdded"),
            "tags": c.get("tags", []),
            "customFields": {
                cf.get("id"): cf.get("value")
                for cf in c.get("customFields", [])
                if cf.get("value")
            },
        })
    return out


def display(c):
    """Pretty-print a raw contact dict."""
    print(f"Name: {_safe_name(c)}")
    print(f"ID:   {c.get('id')}")
    print(f"Phone: {c.get('phone')} | Email: {c.get('email')}")
    addr = ", ".join(x for x in [c.get("address1"), c.get("city"), c.get("postalCode")] if x)
    print(f"Addr: {addr}")
    da = c.get("dateAdded", "")
    if da:
        print(f"Added: {da[:10]}")
    tags = c.get("tags", [])
    if tags:
        print(f"Tags: {', '.join(tags)}")
    cfs = c.get("customFields", [])
    if cfs:
        for cf in cfs:
            v = cf.get("value")
            if v:
                print(f"  {cf.get('id')}: {v}")
    print("-" * 50)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Search GHL contacts by any field.")
    parser.add_argument("queries", nargs="+", help="Terms — contact must match ALL.")
    parser.add_argument("--after", help="Only contacts created on/after YYYY-MM-DD")
    args = parser.parse_args()

    after = datetime.fromisoformat(args.after) if args.after else None
    hits = dynamic_search(args.queries, created_after=after)

    if hits:
        print(f"--- {len(hits)} match(es) ---")
        for c in hits:
            display(c)
    else:
        print("No matches.")
