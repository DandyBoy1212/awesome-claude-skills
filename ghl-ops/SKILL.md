---
name: ghl-ops
description: Read and write to Scoop Patrol's GoHighLevel CRM. Use whenever the user needs to find, look up, update, or modify customer data — including changing service days, frequencies, tags, garden sizes, dog info, payment status, or any other contact field. Also use for bulk operations like moving customers between routes. This skill REPLACES ghl-crm-search for all CRM operations. Triggers include "update", "change", "move", "set", "add tag", "remove tag", "change service day", "update frequency", plus all the search triggers from ghl-crm-search (find, look up, search CRM, who lives in, which customers, etc).
---

# GHL CRM Operations Skill (Read + Write)

## Architecture: Index-First

This skill uses a **two-tier** approach to avoid hammering the GHL API:

1. **Index loader** (`ghl_index.py`) — Pulls all contacts ONCE per session, extracts a compact searchable subset (~25 fields per contact). All discovery/search queries hit this in-memory index (instant).
2. **Ops script** (`ghl_ops.py`) — All write operations and single-contact reads go direct by ID. One API call per operation (sub-second).

**CRITICAL WORKFLOW:**
- At the START of any session involving CRM work, load the index FIRST.
- All subsequent searches use `search_index()` — NOT `dynamic_search()` or `search()`.
- Writes go via `update_custom_field()` / `update_custom_fields()` using the ID from the index.
- If data may be stale (someone else edited GHL), call `load_index(force_refresh=True)`.

## Environment Setup

```bash
cp /mnt/user-data/uploads/_env /home/claude/.env
pip install python-dotenv requests --break-system-packages -q
```

Required env vars: `GHL_API_KEY`, `GHL_LOCATION_ID`

## Step 1: Load the Index (Do This First)

```python
import sys
sys.path.insert(0, '/home/claude/ghl-ops/scripts')
from ghl_index import load_index, search_index, get_contact_id

# First call pulls all contacts (~26s for ~577 contacts)
# Subsequent calls in same session return instantly from cache
index = load_index()
```

## Step 2: Search (Instant After Index Load)

```python
# All searches hit the in-memory index — zero API calls
results = search_index(index, ["buchany", "saluki"])
results = search_index(index, ["thursday", "weekly", "DD4"])
results = search_index(index, ["labrador", "fortnightly"])

# Quick ID lookup for a known name
cid, name = get_contact_id(index, "Anne-Marie Martin")
```

### Index Fields Available for Search

Each contact in the index contains:
- `id`, `name`, `phone`, `email`, `address`, `city`, `postcode`
- `tags` (list)
- `service_day`, `frequency`, `frequency_2`, `garden_size`, `num_dogs`
- `dog1_name`, `dog1_breed`, `dog2_name`, `dog2_breed`, `dog3_name`, `dog3_breed`
- `access_info`, `service_status`, `payment_status`
- `area`, `fortnightly_group`, `lat`, `lon`
- `service_count`, `next_service_date`, `last_serviced_date`
- `trial_stage`, `build_up_selection`, `deodorisation`

## Step 3: Write Operations (Direct by ID)

```python
from ghl_ops import update_custom_field, update_custom_fields, add_tag, remove_tag

# Single field update
update_custom_field("CONTACT_ID", "Service Day", ["Tuesday"])
update_custom_field("CONTACT_ID", "Collection Frequency", "Weekly")
update_custom_field("CONTACT_ID", "Number of Dogs", 2)

# Multiple fields at once (single API call)
update_custom_fields("CONTACT_ID", {
    "Service Day": ["Wednesday"],
    "Collection Frequency": "Fortnightly",
    "Garden Size": "Large",
})

# Tags
add_tag("CONTACT_ID", "route-changed")
remove_tag("CONTACT_ID", "free trial")
```

## Step 4: Single Contact Read (Direct by ID)

```python
from ghl_ops import get_contact, get_custom_field_value

# Full contact (all fields, 1 API call)
contact = get_contact("CONTACT_ID")

# Single field read (1 API call)
day = get_custom_field_value("CONTACT_ID", "Service Day")
```

## Speed Comparison

| Operation | API Calls | Time |
|---|---|---|
| Load index (first time) | ~6 pages | ~26s |
| Search index (cached) | 0 | <1ms |
| Direct ID lookup | 1 | ~0.1s |
| Update custom field | 1 | ~0.1s |
| **Old: search() per query** | **~6 pages** | **~26s** |

At 577 contacts, the old approach took 26s PER SEARCH. The index approach takes 26s ONCE.

## Key Custom Fields (Most Used)

| Human Name | Field ID | Type |
|---|---|---|
| Service Day | LN8ljDGEpB8cfLmnt8vz | MULTIPLE_OPTIONS |
| Collection Frequency | CRGT8kgLm1LbivQiqqV8 | SINGLE_OPTIONS |
| Collection Frequency 2 | VJKQHnIZaSF9FQ5XcUvS | SINGLE_OPTIONS |
| Service Status | aSrbbcb6mhcpLb2wCFrV | SINGLE_OPTIONS |
| Payment Status | Vgj52YBcgzxd1jBGmJK1 | SINGLE_OPTIONS |
| Number of Dogs | CJZuwQeGNiK1oiK1gldj | NUMERICAL |
| 1st Dog Name | hTirCfLYHtg8FFsf6NDQ | TEXT |
| Dog Breed 1 | 8XXvUpSUKAL6Wb1jhaJT | TEXT |
| Garden Size | xMN7bGxjpJ1I8Z8gq678 | SINGLE_OPTIONS |
| Next Service Date | BEkIldTfzjiLn7DXj2Io | DATE |
| Last Serviced Date | x2KaRPntMI3JzirN6pRc | DATE |
| Service Count | UIsDhRnE3LtchSAUOvKq | NUMERICAL |
| Access Info/ Gate Code | QgwWo137O4BIHe9ElsZJ | TEXT |
| Build Up Selection | ne4oq1kQTbN7aXdt4MyW | SINGLE_OPTIONS |
| Fortnightly Service Group | FAwEQvLDC2GByQ4pPRgq | SINGLE_OPTIONS |
| Location Latitude | ilDAQoylwKahAIsrvrly | TEXT |
| Location Longitude | BUxF44M8JFDEgN2viV5D | TEXT |
| Coupon Code | f921dfxxHcftaRZdkRUC | TEXT |
| Trial Stage | zz47hlzPeY8GLswzHllQ | SINGLE_OPTIONS |

All 97 fields are mapped in `FIELD_MAP` inside ghl_ops.py.

## Compound Operations with OptimoRoute

When moving a customer between days, you need to update BOTH systems:

1. Search index to find the contact: `search_index(index, ["buchany"])`
2. Update GHL: `update_custom_field(contact_id, "Service Day", ["Tuesday"])`
3. Update OptimoRoute: Use the `optimoroute` skill to sync/create the order on the new date

See the `optimoroute` skill SKILL.md for the order management side.

## Gotchas

- **Service Day is MULTIPLE_OPTIONS:** Always pass as a list, e.g. `["Thursday"]` not `"Thursday"`.
- **Two Collection Frequency fields exist:** ID `CRGT8kgLm1LbivQiqqV8` and `VJKQHnIZaSF9FQ5XcUvS`.
- **Date fields** are stored as epoch milliseconds when read, but can be set as `"YYYY-MM-DD"`.
- **503 errors** can occur under load — scripts have built-in retries.
- **Index staleness:** If Liam W or a workflow modified GHL, call `load_index(force_refresh=True)`.
- **The old `search()` and `dynamic_search()` functions still exist** in ghl_ops.py for backward compatibility, but should NOT be used. Use `search_index()` from ghl_index.py instead.

## Known Tags

`service activated`, `add to optimo-route`, `bin collection only`, `commercial contract`, `deep clean`, `follow up sequence activated`, `free trial`, `send quote`, `welcome pack notification recieved`, `welcome pack not recieved`, `scoop_back_n_sides`, `confirmed_partner`, `landscaper_prospect`, `sole_trader`
