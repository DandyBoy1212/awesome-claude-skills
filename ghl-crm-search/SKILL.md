---
name: ghl-crm-search
description: Search Scoop Patrol's GoHighLevel CRM for customer data. Use whenever the user asks to find, look up, or search for a customer, contact, or group of contacts — by name, address, postcode, dog name, dog breed, tag, area, service day, frequency, or any other field. Also use when a task requires pulling customer data from GHL (e.g. enriching a spreadsheet with addresses, building a route list, checking who's on a certain frequency, finding customers in a postcode area). Triggers include "find", "look up", "search CRM", "who lives in", "which customers", "pull addresses", "customers in DD5", "who has a labrador", any customer name, or any reference to GHL/GoHighLevel contact data. Always use this skill BEFORE attempting raw GHL API calls for contact searches.
---

# GHL CRM Search Skill

## What It Does

Brute-force searches every contact in GoHighLevel by converting each contact's entire JSON blob to a string and checking if ALL query terms appear. This means it searches across **every field simultaneously** — name, address, postcode, city, dog name, dog breed, tags, custom field values, email, phone, notes, everything.

## When To Use

- User asks to find a customer by any attribute
- User needs to enrich a document/spreadsheet with CRM data (addresses, postcodes, frequencies)
- User wants a filtered list (e.g. "all weekly customers in Dundee", "everyone with the free trial tag")
- User needs a contact ID for a subsequent GHL API call
- User references a customer by partial name, address, or dog name

## Environment Setup

The script needs GHL credentials. Before running, ensure `.env` is available:

```bash
# Copy the env file if not already in the working directory
cp /mnt/user-data/uploads/_env /home/claude/.env
pip install python-dotenv requests --break-system-packages -q
```

The script auto-searches for `.env` in: cwd, home dir, `/mnt/user-data/uploads/_env`.

## How To Use

### From Python (recommended for multi-step tasks)

```python
import sys
sys.path.insert(0, '/path/to/ghl-crm-search')
from scripts.ghl_search import search, get_all_contacts

# Search returns clean summary dicts
results = search(["honey", "dundee"])
# Each result: {name, id, phone, email, address, city, postcode, dateAdded, tags, customFields}

# Multiple terms = AND logic (all must match)
results = search(["weekly", "KY12"])

# Date filter
from datetime import datetime
results = search(["active"], created_after=datetime(2026, 3, 1))
```

### Fetch all contacts once, then filter in Python

When doing bulk work (enriching a spreadsheet, building a report), fetch once and loop:

```python
from scripts.ghl_search import get_all_contacts, _safe_name
import json

contacts = get_all_contacts()

# Then filter locally — much faster than repeated API calls
for c in contacts:
    blob = json.dumps(c).lower()
    if "fortnightly" in blob and "dundee" in blob:
        name = _safe_name(c)
        addr = c.get('address1', '')
        print(f"{name}: {addr}")
```

### From CLI

```bash
python scripts/ghl_search.py "serena collins"
python scripts/ghl_search.py labrador kirkcaldy
python scripts/ghl_search.py --after 2026-03-01 "KY12"
```

## Search Tips

| Goal | Query terms |
|---|---|
| Find by name | `["serena", "collins"]` |
| Find by postcode area | `["DD5"]` or `["KY12"]` |
| Find by dog name | `["honey"]` or `["minnie"]` |
| Find by dog breed | `["labrador"]` or `["chihuahua"]` |
| Find by tag | `["service activated"]` or `["free trial"]` |
| Find by frequency | `["weekly"]` or `["fortnightly"]` |
| Find by area/city | `["dundee"]` or `["perth"]` or `["kirkcaldy"]` |
| Combine filters | `["weekly", "dundee", "labrador"]` |

**Important:** Terms are matched case-insensitively against the entire contact JSON, so they'll hit any field — including custom field values, tags, addresses, and notes.

## Known Tags (as of April 2026)

`service activated`, `add to optimo-route`, `bin collection only`, `commercial contract`, `deep clean`, `follow up sequence activated`, `free trial`, `send quote`, `welcome pack notification recieved`, `welcome pack not recieved`, `scoop_back_n_sides`, `confirmed_partner`, `landscaper_prospect`, `sole_trader`

## Return Shape

`search()` returns a list of dicts:

```python
{
    "name": "Serena Collins",
    "id": "abc123...",
    "phone": "+44...",
    "email": "serena@...",
    "address": "59 Erskine Wynd",
    "city": None,
    "postcode": "KY12 9QY",
    "dateAdded": "2026-02-14T...",
    "tags": ["service activated"],
    "customFields": {
        "fieldId1": "value1",
        ...
    }
}
```

For raw GHL contact dicts (all fields), use `dynamic_search()` instead.

## Gotchas

- **First call is slow** (~5-10s) because it pages through all contacts. For bulk tasks, call `get_all_contacts()` once and filter locally.
- **503 errors** can occur if GHL's API is under load. Retry after a few seconds.
- Custom field IDs are opaque GHL UUIDs — the brute-force search means you don't need to know them, just search by the value (e.g. "Labrador" not the field ID).
- The contact count is ~570+ and growing. Pagination is handled automatically.
