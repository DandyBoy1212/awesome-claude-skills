---
name: optimoroute
description: Manage Scoop Patrol's OptimoRoute routing software — search orders, get routes by date, create/sync/update orders, reset completion status, and manage driver schedules. Use whenever the user asks about routes, stops, orders, scheduling, drivers, or anything related to OptimoRoute. Also use in compound operations with ghl-ops when moving customers between service days. Triggers include "route", "stops", "OptimoRoute", "schedule", "driver", "Mick", "order", "move to Tuesday", "reschedule", "completion status".
---

# OptimoRoute Operations Skill

## What It Does

Full CRUD operations on OptimoRoute orders and routes. Handles the critical completion-status-reset pattern that ensures customer notifications fire correctly.

## When To Use

- **View routes:** See all stops for a given date/driver
- **Search orders:** Find orders by date range, customer name, etc.
- **Create/sync orders:** Push new service visits from GHL to OptimoRoute
- **Reset completion status:** Required after syncing recurring orders (see CRITICAL section below)
- **Move customers:** Part of the compound operation with `ghl-ops` to change service days

## Environment Setup

```bash
cp /mnt/user-data/uploads/_env /home/claude/.env
pip install python-dotenv requests --break-system-packages -q
```

Required env var: `OPTIMOROUTE_KEY` (note: NOT `OPTIMOROUTE_API_KEY`)

## How To Use

### View Routes by Date

```python
import sys
sys.path.insert(0, '/path/to/optimoroute')
from scripts.optimoroute_ops import get_routes, get_route_stops

# All routes for a date
routes = get_routes("2026-04-24")
# -> [{"driverName": "Mick Bain", "stops": [...]}]

# Filter by driver
routes = get_routes("2026-04-24", driver_name="Mick Bain")

# Flat list of stops (easier to work with)
stops = get_route_stops("2026-04-24")
for s in stops:
    print(f"{s['locationName']} — {s['orderNo']}")
```

### Search Orders by Date Range

```python
from scripts.optimoroute_ops import search_orders

orders = search_orders("2026-04-20", "2026-04-30")
```

### Create/Sync an Order (The Proven Pattern)

```python
from scripts.optimoroute_ops import create_and_reset

# ALWAYS use create_and_reset for recurring orders.
# This is the battle-tested pattern from the weekly schedule builder.
create_and_reset({
    "orderNo": "CONTACT_ID-5",
    "type": "T",
    "date": "2026-04-29",
    "duration": 15,
    "location": {
        "locationNo": "ghl-CONTACT_ID",
        "locationName": "John Smith",
        "address": "42 High Street, Dundee, DD1 1AB, UK",
        "latitude": 56.319,
        "longitude": -3.025
    },
    "email": "john@example.com",
    "phone": "+447700000000",
    "notificationPreference": "both",
    "customFields": {
        "access_info": "Gate code: 1234",
        "collection_frequency": "Weekly",
        "build_upselection": "",
        "deodorisation": "False"
    }
}, operation="SYNC")
```

### Delete Orders

```python
from scripts.optimoroute_ops import delete_order

delete_order(["order-no-1", "order-no-2"])
```

### Get Completion Details

```python
from scripts.optimoroute_ops import get_completion_details

details = get_completion_details(["order-no-1"])
# Shows status (success/failed/unscheduled), timestamps, driver notes
```

## CRITICAL: Completion Status Reset

**This is the single most important pattern in this skill.**

When OptimoRoute creates a recurring order (via SYNC), if that order number was previously completed or rejected, OptimoRoute does NOT automatically reset its internal status. This means:
- Customer notifications will NOT be sent
- The order appears "done" even though it's a new week's visit

The fix (which took ~2.5 weeks to discover and stabilise): after every `create_order` with SYNC, immediately call `reset_completion_status()` to set the order back to "unscheduled".

```python
from scripts.optimoroute_ops import create_order, reset_completion_status

# Step 1: Create/sync the order
create_order(order_data, operation="SYNC")

# Step 2: Reset its completion status
reset_completion_status(order_data["orderNo"])

# Or use the convenience function that does both:
from scripts.optimoroute_ops import create_and_reset
create_and_reset(order_data, operation="SYNC")
```

## Order Number Convention

The weekly schedule builder uses: `{ghl_contact_id}-{service_count + 1}`

This creates a unique order for each service visit. The `service_count` comes from the GHL custom field "Service Count" (ID: `UIsDhRnE3LtchSAUOvKq`).

## Location Number Convention

`ghl-{contact_id}` — links OptimoRoute locations back to GHL contacts.

## Compound Operation: Moving a Customer Between Days

This requires BOTH the `ghl-ops` and `optimoroute` skills:

```python
# 1. Update GHL (service day field)
from ghl_ops import update_custom_field
update_custom_field(contact_id, "Service Day", ["Tuesday"])

# 2. The next weekly schedule run will pick up the new day.
# OR for immediate effect, create the order on the new date:
from optimoroute_ops import create_and_reset
create_and_reset({
    "orderNo": f"{contact_id}-{new_service_count}",
    "type": "T",
    "date": "2026-04-29",  # The Tuesday
    "duration": 15,
    "location": {...}
}, operation="SYNC")
```

## API Endpoints Used

| Endpoint | Method | Purpose |
|---|---|---|
| `/get_routes` | GET | Routes for a date |
| `/search_orders` | POST | Find orders by date range |
| `/get_orders` | POST | Get specific orders by ID/orderNo |
| `/create_order` | POST | Create/sync/merge orders |
| `/update_completion_details` | POST | Reset completion status |
| `/delete_order` | POST | Delete orders |
| `/get_scheduling_info` | GET | Scheduling details for an order |
| `/get_completion_details` | POST | Completion timestamps, driver notes |

## Gotchas

- **OPTIMOROUTE_KEY** — the env var is `OPTIMOROUTE_KEY`, not `OPTIMOROUTE_API_KEY`.
- **SYNC vs CREATE** — Use SYNC for recurring orders (creates or updates). CREATE fails if order already exists.
- **Always reset completion status** — See CRITICAL section above.
- **Addresses need ", UK" suffix** — The geocoder works better with country suffix.
- **Coordinates preferred over addresses** — If lat/lon are available in GHL, use them. Geocoding is a fallback.
- **Order types:** completed, rejected, scheduled, unscheduled — each needs different handling in the weekly builder.
- **`get_routes` returns stops without addresses** — Cross-reference with GHL or use `get_orders` for full data.
- **503 DNS cache overflow** — Transient error, retry after a few seconds.
