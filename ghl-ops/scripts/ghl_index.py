"""
Scoop Patrol — GHL Contact Index Loader

Pulls ALL contacts once per session and builds a compact searchable index.
This replaces the brute-force-per-search pattern with a single upfront load.

Usage:
    # Run as script — prints compact index to stdout
    python3 ghl_index.py

    # Or import and use programmatically
    from scripts.ghl_index import load_index, search_index, get_contact_id

    index = load_index()          # ~26s first call, cached after that
    results = search_index(index, ["buchany", "saluki"])
    cid = get_contact_id(index, "Anne-Marie Martin")

The index contains ONLY fields useful for discovery:
    id, name, phone, email, address, city, postcode, tags,
    service_day, frequency, garden_size, dogs, access_info,
    service_status, payment_status, area, fortnightly_group, lat, lon

Write operations should use ghl_ops.py with the contact ID from the index.
"""

import os, sys, json, time
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

import requests

# ---------------------------------------------------------------------------
# Env setup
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

_load_env()

GHL_API_KEY = (os.getenv("GHL_API_KEY") or "").strip().replace("\r", "")
GHL_LOCATION_ID = (os.getenv("GHL_LOCATION_ID") or "").strip().replace("\r", "")
BASE_URL = "https://services.leadconnectorhq.com"
HEADERS = {
    "Authorization": f"Bearer {GHL_API_KEY}",
    "Version": "2021-07-28",
    "Content-Type": "application/json",
}

# ---------------------------------------------------------------------------
# Custom field IDs for index fields (only the discovery-relevant ones)
# ---------------------------------------------------------------------------
INDEX_FIELDS = {
    "LN8ljDGEpB8cfLmnt8vz": "service_day",
    "CRGT8kgLm1LbivQiqqV8": "frequency",
    "VJKQHnIZaSF9FQ5XcUvS": "frequency_2",
    "xMN7bGxjpJ1I8Z8gq678": "garden_size",
    "CJZuwQeGNiK1oiK1gldj": "num_dogs",
    "hTirCfLYHtg8FFsf6NDQ": "dog1_name",
    "8XXvUpSUKAL6Wb1jhaJT": "dog1_breed",
    "NHRvz8jTiDDiHxTojdjP": "dog2_name",
    "LSvl03B7BmLO4BguqIt4": "dog2_breed",
    "pDze6wRZgduBlq5EAwUO": "dog3_name",
    "IupW2U5wQNGysuF7OQXs": "dog3_breed",
    "QgwWo137O4BIHe9ElsZJ": "access_info",
    "aSrbbcb6mhcpLb2wCFrV": "service_status",
    "Vgj52YBcgzxd1jBGmJK1": "payment_status",
    "FAwEQvLDC2GByQ4pPRgq": "fortnightly_group",
    "Zh8R6cXqUtJ9zBWkVdxG": "area",
    "ilDAQoylwKahAIsrvrly": "lat",
    "BUxF44M8JFDEgN2viV5D": "lon",
    "UIsDhRnE3LtchSAUOvKq": "service_count",
    "BEkIldTfzjiLn7DXj2Io": "next_service_date",
    "x2KaRPntMI3JzirN6pRc": "last_serviced_date",
    "zz47hlzPeY8GLswzHllQ": "trial_stage",
    "ne4oq1kQTbN7aXdt4MyW": "build_up_selection",
    "4RgW5egal6QXQXEUKdAl": "deodorisation",
}

# Session-level cache
_CACHE = {"index": None, "loaded_at": None}
CACHE_FILE = Path.home() / ".ghl_index_cache.json"


def _fetch_all_contacts(max_retries=3):
    """Paginate through all GHL contacts."""
    url = f"{BASE_URL}/contacts/"
    params = {"locationId": GHL_LOCATION_ID, "limit": 100}
    contacts = []

    while url:
        for attempt in range(max_retries):
            r = requests.get(url, headers=HEADERS, params=params)
            if r.status_code == 200:
                break
            if r.status_code == 503:
                time.sleep(2 * (attempt + 1))
                continue
            print(f"[GHL Index] Error {r.status_code}: {r.text[:200]}", file=sys.stderr)
            return contacts
        else:
            print(f"[GHL Index] Failed after {max_retries} retries", file=sys.stderr)
            return contacts

        data = r.json()
        contacts.extend(data.get("contacts", []))
        nxt = data.get("meta", {}).get("nextPageUrl")
        if nxt:
            url = nxt if nxt.startswith("http") else f"{BASE_URL}/contacts/?" + nxt.split("?")[-1]
            params = {}
        else:
            url = None
        time.sleep(0.3)  # gentle on rate limits

    return contacts


def _extract_index_entry(raw):
    """Extract compact index entry from a raw GHL contact."""
    name = raw.get("contactName") or f"{raw.get('firstName', '')} {raw.get('lastName', '')}".strip() or "Unknown"

    entry = {
        "id": raw.get("id"),
        "name": name,
        "phone": raw.get("phone"),
        "email": raw.get("email"),
        "address": raw.get("address1"),
        "city": raw.get("city"),
        "postcode": raw.get("postalCode"),
        "tags": raw.get("tags", []),
    }

    # Extract indexed custom fields
    for cf in raw.get("customFields", []):
        key = INDEX_FIELDS.get(cf.get("id"))
        if key and cf.get("value"):
            entry[key] = cf["value"]

    return entry


def load_index(force_refresh=False):
    """
    Load the contact index. Uses session cache if available.

    Args:
        force_refresh: Force a fresh pull even if cached.

    Returns:
        List of compact contact dicts.
    """
    # Check in-memory cache first
    if not force_refresh and _CACHE["index"] is not None:
        return _CACHE["index"]

    # Check file cache (survives within same session/container)
    if not force_refresh and CACHE_FILE.exists():
        try:
            data = json.loads(CACHE_FILE.read_text())
            _CACHE["index"] = data["index"]
            _CACHE["loaded_at"] = data["loaded_at"]
            print(f"[GHL Index] Loaded {len(data['index'])} contacts from cache "
                  f"(cached at {data['loaded_at']})", file=sys.stderr)
            return _CACHE["index"]
        except Exception:
            pass  # Cache corrupted, reload

    # Fresh pull
    print("[GHL Index] Loading all contacts from GHL...", file=sys.stderr)
    start = time.time()
    raw_contacts = _fetch_all_contacts()
    index = [_extract_index_entry(c) for c in raw_contacts]
    elapsed = time.time() - start

    # Cache it
    loaded_at = time.strftime("%Y-%m-%d %H:%M:%S")
    _CACHE["index"] = index
    _CACHE["loaded_at"] = loaded_at

    # Write file cache
    try:
        CACHE_FILE.write_text(json.dumps({"index": index, "loaded_at": loaded_at}))
    except Exception:
        pass

    print(f"[GHL Index] Loaded {len(index)} contacts in {elapsed:.1f}s", file=sys.stderr)
    return index


def search_index(index, terms):
    """
    Search the loaded index. Matches ALL terms against all fields (case-insensitive).

    Args:
        index: List from load_index()
        terms: List of search terms (strings)

    Returns:
        List of matching index entries.
    """
    lower_terms = [t.lower() for t in terms]
    results = []
    for entry in index:
        blob = json.dumps(entry, default=str).lower()
        if all(t in blob for t in lower_terms):
            results.append(entry)
    return results


def get_contact_id(index, name_or_term):
    """
    Quick lookup: find a single contact ID by name or unique term.
    Returns (id, name) tuple or (None, None) if not found / ambiguous.
    """
    hits = search_index(index, [name_or_term])
    if len(hits) == 1:
        return hits[0]["id"], hits[0]["name"]
    elif len(hits) > 1:
        # Try exact name match
        for h in hits:
            if h["name"].lower() == name_or_term.lower():
                return h["id"], h["name"]
        return None, f"Ambiguous: {len(hits)} matches"
    return None, None


def index_summary(index):
    """Print a summary of the loaded index."""
    days = {}
    statuses = {}
    for c in index:
        day = c.get("service_day", ["Unset"])
        if isinstance(day, list):
            for d in day:
                days[d] = days.get(d, 0) + 1
        else:
            days[str(day)] = days.get(str(day), 0) + 1
        ps = c.get("payment_status", "Unknown")
        statuses[ps] = statuses.get(ps, 0) + 1

    print(f"Total contacts: {len(index)}")
    print(f"By service day: {json.dumps(days, indent=2)}")
    print(f"By payment status: {json.dumps(statuses, indent=2)}")


# ---------------------------------------------------------------------------
# CLI — run directly to load and print index
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="GHL Contact Index Loader")
    parser.add_argument("--refresh", action="store_true", help="Force fresh pull")
    parser.add_argument("--summary", action="store_true", help="Print summary stats")
    parser.add_argument("--search", nargs="+", help="Search terms")
    parser.add_argument("--json", action="store_true", help="Output full index as JSON")
    args = parser.parse_args()

    idx = load_index(force_refresh=args.refresh)

    if args.summary:
        index_summary(idx)
    elif args.search:
        hits = search_index(idx, args.search)
        print(f"Found {len(hits)} match(es):")
        for h in hits:
            print(json.dumps(h, indent=2, default=str))
    elif args.json:
        print(json.dumps(idx, indent=2, default=str))
    else:
        # Default: print compact one-liner per contact
        for c in idx:
            day = c.get("service_day", "?")
            dogs = c.get("dog1_name", "")
            pay = c.get("payment_status", "")
            print(f"{c['id'][:8]}.. | {c['name']:<25} | {day} | {dogs} | {pay}")
