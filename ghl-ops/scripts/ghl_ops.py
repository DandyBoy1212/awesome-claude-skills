"""
Scoop Patrol — GHL CRM Operations (Read + Write)

Extends the original ghl_search with write operations:
- Update custom fields by human-readable name
- Update tags (add/remove)
- Update standard contact fields
- Compound operations (e.g. change service day)

Usage:
    from scripts.ghl_ops import search, update_custom_field, add_tag, remove_tag, get_field_id

    # Search (same as original)
    results = search(["honey", "dundee"])

    # Update a custom field by name
    update_custom_field("EkpA1JHLSmfd7GE9ReAF", "Service Day", ["Tuesday"])

    # Add/remove tags
    add_tag("EkpA1JHLSmfd7GE9ReAF", "route-changed")
    remove_tag("EkpA1JHLSmfd7GE9ReAF", "free trial")

    # Get field ID from name
    fid = get_field_id("Service Day")  # -> "LN8ljDGEpB8cfLmnt8vz"
"""

import os, sys, json, time, argparse
from datetime import datetime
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
    "Accept": "application/json",
}

# ---------------------------------------------------------------------------
# Custom Field Mapping (ID <-> Human Name)
# Updated April 2026 — 97 fields
# ---------------------------------------------------------------------------
FIELD_MAP = {
    # Name -> ID  (lowercase name as key for case-insensitive lookup)
    "3rd favourite treats": "0MTmYmgj4Q4fTQVN6tmd",
    "3rd dog dob": "0reyaqOSwEozvl1oDWXm",
    "build up flag": "2hKXGaDchU4OJzxYTQ4i",
    "monthly quoted value (pre-discount)": "3Y8XSkL5VIgM6iCzDJpV",
    "message history": "44IuK9sSq0eFCSyYRfES",
    "2nd photo url": "4EYgH3S88cHvha4gEZ0t",
    "sanitisation/deodorisation": "4RgW5egal6QXQXEUKdAl",
    "four weekly quoted amount": "4p6OWMVD3MeDP19wBr74",
    "potential landscaping required": "5KwY1kqwysDN2uXulAe1",
    "1st profile traits": "6JEDris34cEbvQkxVdw6",
    "1st dog dob": "7H4MoRbjWpPpjxvGIWoo",
    "service area focus": "7rOBVr0P3PUZDiOzo6VJ",
    "customer origin": "89gzRceZWO9J9b2bEdfz",
    "dog breed 1": "8XXvUpSUKAL6Wb1jhaJT",
    "affiliate code": "8cZwreelG3FoByABwH3h",
    "last completed order id": "8uUtRnthGIi4L0ZopuLA",
    "2nd stranger danger": "9QcFUWRKmatHNvfAQnCS",
    "payment paused until": "9rEJ35faoINMfnBmoz8J",
    "total poo picked": "AflzUbeoAk6gHMlFf508",
    "2nd motivators": "B1Ziib440pHTfQRJvIt7",
    "weekly quoted including 25% discount": "BERO1FXDWO5t3t9BAkaR",
    "next service date": "BEkIldTfzjiLn7DXj2Io",
    "location longitude": "BUxF44M8JFDEgN2viV5D",
    "3rd dog ai bio": "BhkTT4eo1Fv9GGEtpOEO",
    "average service duration": "BpM4LYXxBiIP0FGnByfE",
    "number of dogs": "CJZuwQeGNiK1oiK1gldj",
    "collection frequency": "CRGT8kgLm1LbivQiqqV8",
    "general objective 1": "CmApl82JoYq4xnowadxq",
    "self selling voice ai business name": "ELHeJ6k58Sct1O7ywbYC",
    "conversation summary": "EqdfEKPtyOPSg4dSlwRF",
    "company website": "EwYr1TliyYoamsKmK0xT",
    "fortnightly service group": "FAwEQvLDC2GByQ4pPRgq",
    "2nd favourite treats": "Fvq8uvNbUv8YxBMQ2acU",
    "dog breed 3": "IupW2U5wQNGysuF7OQXs",
    "general objective 3": "JjWrOAchkLzWHxfetS8W",
    "affiliate code used": "KwaiyN0lEDC5q65TuVIJ",
    "service day": "LN8ljDGEpB8cfLmnt8vz",
    "dog breed 2": "LSvl03B7BmLO4BguqIt4",
    "3rd motivators": "LXnv5XiN5Rhq1VkZH1AB",
    "last service duration": "LZpii1jmwPPz2OhE667K",
    "would you prefer your quote by": "MI9d6QP1VqOJF9MkEzKI",
    "3rd profile traits": "MJWf2EfdnlMIHeDwLLQT",
    "2nd dog name": "NHRvz8jTiDDiHxTojdjP",
    "text only?": "OLV9EdFbd1YJpGwrn35S",
    "2nd dog ai bio": "PltTf6CmgR0JPAo2feix",
    "cut day": "QH0a5T4VDQGbCJtGuant",
    "latest ai response": "QJkxab2kwzr0h4hjLbtj",
    "payment link": "QSrFxIKmZ8YQRxprsYTE",
    "company website screenshot": "QVRWg2ml4ceA3FmfivPV",
    "access info/ gate code": "QgwWo137O4BIHe9ElsZJ",
    "1st dog personality": "SEB5xeDfFLkHhbMlhwkt",
    "3rd diet": "ScQ94NEe18j8M6HaUC7G",
    "company information": "T4FBYBDlZDD3W9AbWeuJ",
    "weekly total quoted": "TG2bZCoIaKIDw90iir2P",
    "service count": "UIsDhRnE3LtchSAUOvKq",
    "3rd stranger danger": "UNdTBWp3ocbKA02DgmNX",
    "2nd dog personality": "UcJ9sUJXvFu7IyU7Xyoj",
    "goals accomplished": "VAxKei4BadH2OvgokBTv",
    "collection frequency 2": "VJKQHnIZaSF9FQ5XcUvS",
    "payment status": "Vgj52YBcgzxd1jBGmJK1",
    "2nd dog dob": "Vv8FKdivPoKDgpgqJNPi",
    "1st diet": "XIRBS0MBYETlRrxxmXsk",
    "estimated ltv": "ZaVekRke6Z8LkFMxT5Bq",
    "area": "Zh8R6cXqUtJ9zBWkVdxG",
    "1st favourite treats": "ZxfNGVM8ZRDMVaKWwSDM",
    "service status": "aSrbbcb6mhcpLb2wCFrV",
    "billing update status": "aeWnkE5AW9OGJQuVdJ1N",
    "dog allergies": "cDt5yfFv6MrHUdnYoDoJ",
    "preferred payment frequency": "dKsvYHbBKCPCMufZImXD",
    "company services": "dheFZAvL4vqPktAiEf98",
    "coupon code": "f921dfxxHcftaRZdkRUC",
    "2nd diet": "gmG7Q5ojrjynpkDdbyz6",
    "1st dog name": "hTirCfLYHtg8FFsf6NDQ",
    "how will you promote scoop patrol?": "i2FYn3p1dvkvWZT7TG33",
    "payment frequency": "iT8Kry3COiI4UOZHhMZx",
    "location latitude": "ilDAQoylwKahAIsrvrly",
    "deep clean additional info": "jHgbTBrzB0wDJmQB9Jvi",
    "1st dog ai bio": "m3XjbDoTZaxoauNNbCuw",
    "self selling voice ai website url": "mB2a8vdVDrCLstTSQro1",
    "monthly quoted value (including discount)": "mRSf4u2Pn5kajdGqO0ll",
    "skip run cost": "mvxYL5diVCXiSPgLlUV1",
    "build up selection": "ne4oq1kQTbN7aXdt4MyW",
    "3rd dog personality": "oQjEJevaz4Wry9Ne5ayO",
    "preferred payment date": "oldxGLkGXv2UdXZ5TgjA",
    "3rd dog name": "pDze6wRZgduBlq5EAwUO",
    "partner type": "tDG8DaiMkOfPFXZkRQ5T",
    "3rd photo url": "tXKkTPiGyF6kHD0fetxD",
    "1st motivators": "uLzi58NSJg8eBhxcOn6F",
    "next payment date": "urmpE6awSZNozf8hSCbI",
    "general objective 2": "vj1YC636iH83Tv5GJF3x",
    "skip run requested": "wbrp180Hmj0RzyynDigd",
    "last serviced date": "x2KaRPntMI3JzirN6pRc",
    "garden size": "xMN7bGxjpJ1I8Z8gq678",
    "1st photo url": "xjlSFtKNBhMJM7WaHcQU",
    "service week number": "y49CJttZfTv6xIrT8KKi",
    "2nd profile traits": "zn1SjXpyvWsJYtFhYSnH",
    "trial stage": "zz47hlzPeY8GLswzHllQ",
}

# Reverse lookup: ID -> Name
FIELD_ID_TO_NAME = {v: k.title() for k, v in FIELD_MAP.items()}


def get_field_id(field_name):
    """Get GHL custom field ID from human-readable name (case-insensitive)."""
    fid = FIELD_MAP.get(field_name.lower())
    if not fid:
        raise ValueError(
            f"Unknown field '{field_name}'. "
            f"Available: {', '.join(sorted(FIELD_ID_TO_NAME.values()))}"
        )
    return fid


def get_field_name(field_id):
    """Get human-readable name from GHL custom field ID."""
    return FIELD_ID_TO_NAME.get(field_id, field_id)


# ---------------------------------------------------------------------------
# Read operations (ported from ghl_search)
# ---------------------------------------------------------------------------

def get_all_contacts(max_retries=3):
    """Fetch every contact from GHL, handling pagination and retries."""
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
            print(f"[GHL] Error {r.status_code}: {r.text[:200]}", file=sys.stderr)
            return contacts
        else:
            print(f"[GHL] Failed after {max_retries} retries", file=sys.stderr)
            return contacts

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
    """Return raw GHL contact dicts matching ALL query terms."""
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
    """Search contacts — returns clean summary dicts with human-readable field names."""
    raw = dynamic_search(query_terms, created_after=created_after)
    out = []
    for c in raw:
        custom = {}
        for cf in c.get("customFields", []):
            if cf.get("value"):
                name = get_field_name(cf["id"])
                custom[name] = cf["value"]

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
            "customFields": custom,
        })
    return out


def get_contact(contact_id):
    """Fetch a single contact by ID."""
    r = requests.get(f"{BASE_URL}/contacts/{contact_id}", headers=HEADERS)
    if r.status_code != 200:
        raise Exception(f"GHL API error {r.status_code}: {r.text[:300]}")
    return r.json().get("contact", {})


# ---------------------------------------------------------------------------
# Write operations
# ---------------------------------------------------------------------------

def update_contact(contact_id, **fields):
    """
    Update standard contact fields.

    Args:
        contact_id: GHL contact ID
        **fields: Any standard field (firstName, lastName, email, phone,
                  address1, city, postalCode, tags, etc.)

    Returns:
        Updated contact dict on success.

    Example:
        update_contact("abc123", address1="42 New Street", city="Perth")
    """
    r = requests.put(
        f"{BASE_URL}/contacts/{contact_id}",
        headers=HEADERS,
        json=fields,
    )
    if r.status_code not in (200, 201):
        raise Exception(f"GHL update failed ({r.status_code}): {r.text[:300]}")
    return r.json().get("contact", {})


def update_custom_field(contact_id, field_name, value):
    """
    Update a single custom field by human-readable name.

    Args:
        contact_id: GHL contact ID
        field_name: Human-readable field name (e.g. "Service Day", "Garden Size")
        value: The new value. For MULTIPLE_OPTIONS fields, pass a list.
               For SINGLE_OPTIONS, pass a string. For NUMERICAL, pass a number.

    Example:
        update_custom_field("abc123", "Service Day", ["Tuesday"])
        update_custom_field("abc123", "Collection Frequency", "Weekly")
        update_custom_field("abc123", "Number of Dogs", 2)
    """
    fid = get_field_id(field_name)
    payload = {
        "customFields": [
            {"id": fid, "value": value}
        ]
    }
    r = requests.put(
        f"{BASE_URL}/contacts/{contact_id}",
        headers=HEADERS,
        json=payload,
    )
    if r.status_code not in (200, 201):
        raise Exception(f"GHL custom field update failed ({r.status_code}): {r.text[:300]}")
    return r.json().get("contact", {})


def update_custom_fields(contact_id, field_dict):
    """
    Update multiple custom fields at once.

    Args:
        contact_id: GHL contact ID
        field_dict: Dict of {field_name: value} pairs.

    Example:
        update_custom_fields("abc123", {
            "Service Day": ["Tuesday"],
            "Collection Frequency": "Weekly",
        })
    """
    cf_list = []
    for name, value in field_dict.items():
        fid = get_field_id(name)
        cf_list.append({"id": fid, "value": value})

    payload = {"customFields": cf_list}
    r = requests.put(
        f"{BASE_URL}/contacts/{contact_id}",
        headers=HEADERS,
        json=payload,
    )
    if r.status_code not in (200, 201):
        raise Exception(f"GHL bulk custom field update failed ({r.status_code}): {r.text[:300]}")
    return r.json().get("contact", {})


def add_tag(contact_id, tag):
    """Add a tag to a contact (preserves existing tags)."""
    c = get_contact(contact_id)
    existing = c.get("tags", [])
    if tag in existing:
        return c  # Already has it
    existing.append(tag)
    return update_contact(contact_id, tags=existing)


def remove_tag(contact_id, tag):
    """Remove a tag from a contact."""
    c = get_contact(contact_id)
    existing = c.get("tags", [])
    if tag not in existing:
        return c  # Doesn't have it
    existing.remove(tag)
    return update_contact(contact_id, tags=existing)


def get_custom_field_value(contact_id, field_name):
    """Read a single custom field value by name."""
    c = get_contact(contact_id)
    fid = get_field_id(field_name)
    for cf in c.get("customFields", []):
        if cf.get("id") == fid:
            return cf.get("value")
    return None


# ---------------------------------------------------------------------------
# Postcode lookup (postcodes.io — free, no API key)
# ---------------------------------------------------------------------------

def postcode_lookup(postcode):
    """
    Look up a UK postcode to get area, district, ward, and coordinates.
    Uses postcodes.io (free, no auth required).

    Args:
        postcode: UK postcode string (spaces optional, case insensitive)

    Returns:
        Dict with: postcode, admin_district, admin_ward, country,
        latitude, longitude, region, parish. Or None if not found.

    Example:
        info = postcode_lookup("DD8 1SP")
        # -> {"postcode": "DD8 1SP", "admin_district": "Angus",
        #     "admin_ward": "Kirriemuir and Dean", "latitude": 56.598, ...}
    """
    clean = postcode.replace(" ", "").strip()
    try:
        r = requests.get(f"https://api.postcodes.io/postcodes/{clean}", timeout=5)
        if r.status_code == 200:
            d = r.json().get("result", {})
            return {
                "postcode": d.get("postcode"),
                "admin_district": d.get("admin_district"),
                "admin_ward": d.get("admin_ward"),
                "country": d.get("country"),
                "region": d.get("region"),
                "parish": d.get("parish"),
                "latitude": d.get("latitude"),
                "longitude": d.get("longitude"),
            }
    except Exception:
        pass
    return None


def bulk_postcode_lookup(postcodes):
    """
    Look up multiple postcodes in one API call (max 100).

    Args:
        postcodes: List of postcode strings

    Returns:
        Dict of {postcode: result_dict} for successful lookups.
    """
    clean = [pc.replace(" ", "").strip() for pc in postcodes]
    results = {}
    # postcodes.io bulk endpoint: max 100 per call
    for i in range(0, len(clean), 100):
        chunk = clean[i:i + 100]
        try:
            r = requests.post(
                "https://api.postcodes.io/postcodes",
                json={"postcodes": chunk},
                timeout=10,
            )
            if r.status_code == 200:
                for item in r.json().get("result", []):
                    if item.get("result"):
                        d = item["result"]
                        results[d["postcode"]] = {
                            "admin_district": d.get("admin_district"),
                            "admin_ward": d.get("admin_ward"),
                            "country": d.get("country"),
                            "latitude": d.get("latitude"),
                            "longitude": d.get("longitude"),
                        }
        except Exception:
            pass
    return results


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def display(c):
    """Pretty-print a raw contact dict with human-readable field names."""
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
                name = get_field_name(cf.get("id", ""))
                print(f"  {name}: {v}")
    print("-" * 50)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GHL CRM Operations — search + write")
    sub = parser.add_subparsers(dest="command")

    # Search
    sp = sub.add_parser("search", help="Search contacts")
    sp.add_argument("queries", nargs="+")
    sp.add_argument("--after", help="Created after YYYY-MM-DD")

    # Update field
    up = sub.add_parser("update", help="Update a custom field")
    up.add_argument("contact_id")
    up.add_argument("field_name")
    up.add_argument("value")

    # List fields
    sub.add_parser("fields", help="List all custom field names")

    args = parser.parse_args()

    if args.command == "search":
        after = datetime.fromisoformat(args.after) if args.after else None
        hits = dynamic_search(args.queries, created_after=after)
        if hits:
            print(f"--- {len(hits)} match(es) ---")
            for c in hits:
                display(c)
        else:
            print("No matches.")

    elif args.command == "update":
        # Try to parse value as JSON (for lists), fall back to string
        try:
            val = json.loads(args.value)
        except json.JSONDecodeError:
            val = args.value
        result = update_custom_field(args.contact_id, args.field_name, val)
        print(f"Updated {args.field_name} for {_safe_name(result)}")

    elif args.command == "fields":
        for name in sorted(FIELD_ID_TO_NAME.values()):
            print(f"  {name}")

    else:
        parser.print_help()
