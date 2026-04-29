"""
Scoop Patrol — OptimoRoute Operations

CRUD operations for OptimoRoute orders and routes.

Usage:
    from scripts.optimoroute_ops import (
        get_routes, search_orders, get_order, create_order,
        update_order, delete_order, get_scheduling_info
    )

    # Get all routes for a date
    routes = get_routes("2026-04-24")

    # Search orders by date range
    orders = search_orders("2026-04-20", "2026-04-30")

    # Get a specific order
    order = get_order("ORD001")

    # Create/update an order
    create_order({
        "orderNo": "abc123-5",
        "type": "T",
        "date": "2026-04-29",
        "duration": 15,
        "location": {
            "locationName": "John Smith",
            "address": "42 High Street, Dundee, DD1 1AB"
        }
    })

    # Delete orders
    delete_order(["abc123-5"])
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

# Note: env var is OPTIMOROUTE_KEY (not OPTIMOROUTE_API_KEY)
API_KEY = (os.getenv("OPTIMOROUTE_KEY") or "").strip().replace("\r", "")
BASE_URL = "https://api.optimoroute.com/v1"


def _check_key():
    if not API_KEY:
        raise ValueError(
            "OPTIMOROUTE_KEY not found in environment. "
            "Ensure .env file is loaded with OPTIMOROUTE_KEY=your_key"
        )


# ---------------------------------------------------------------------------
# Route operations
# ---------------------------------------------------------------------------

def get_routes(date, driver_name=None):
    """
    Get all routes for a given date.

    Args:
        date: Date string "YYYY-MM-DD"
        driver_name: Optional filter by driver name

    Returns:
        List of route dicts, each with driverName, stops[], etc.
    """
    _check_key()
    r = requests.get(f"{BASE_URL}/get_routes", params={"key": API_KEY, "date": date})
    data = r.json()
    if not data.get("success", True):
        raise Exception(f"OptimoRoute error: {data.get('message', 'Unknown')}")

    routes = data.get("routes", [])
    if driver_name:
        routes = [rt for rt in routes if rt.get("driverName", "").lower() == driver_name.lower()]
    return routes


def get_route_stops(date, driver_name=None):
    """
    Convenience: get a flat list of stops for a date, optionally filtered by driver.

    Returns:
        List of stop dicts with orderNo, locationName, scheduledAt, etc.
    """
    routes = get_routes(date, driver_name=driver_name)
    stops = []
    for route in routes:
        for stop in route.get("stops", []):
            stop["_driverName"] = route.get("driverName")
            stops.append(stop)
    return stops


# ---------------------------------------------------------------------------
# Order operations
# ---------------------------------------------------------------------------

def search_orders(date_from, date_to, include_data=True):
    """
    Search orders within a date range.

    Args:
        date_from: Start date "YYYY-MM-DD"
        date_to: End date "YYYY-MM-DD"
        include_data: Include full order data (default True)

    Returns:
        List of order dicts.
    """
    _check_key()
    payload = {
        "dateRange": {"from": date_from, "to": date_to},
        "includeOrderData": include_data,
    }
    r = requests.post(f"{BASE_URL}/search_orders", params={"key": API_KEY}, json=payload)
    data = r.json()
    if not data.get("success", True):
        raise Exception(f"OptimoRoute error: {data.get('message', 'Unknown')}")
    return data.get("orders", [])


def get_order(order_no):
    """
    Get a single order by order number.

    Args:
        order_no: The order number string

    Returns:
        Order dict or None if not found.
    """
    _check_key()
    r = requests.get(f"{BASE_URL}/get_orders", params={"key": API_KEY, "id": order_no})
    if r.status_code == 200:
        data = r.json()
        orders = data.get("orders", [])
        return orders[0] if orders else None

    # Try POST format
    r = requests.post(
        f"{BASE_URL}/get_orders",
        params={"key": API_KEY},
        json={"orders": [{"orderNo": order_no}]},
    )
    data = r.json()
    orders = data.get("orders", [])
    return orders[0] if orders else None


def get_orders(order_nos):
    """
    Get multiple orders by order number.

    Args:
        order_nos: List of order number strings

    Returns:
        List of order dicts.
    """
    _check_key()
    payload = {"orders": [{"orderNo": ono} for ono in order_nos]}
    r = requests.post(f"{BASE_URL}/get_orders", params={"key": API_KEY}, json=payload)
    data = r.json()
    return data.get("orders", [])


def create_order(order_data, operation="CREATE"):
    """
    Create a new order.

    Args:
        order_data: Dict with at minimum:
            - orderNo: Unique order identifier
            - type: "T" (task/service) or "D" (delivery) or "P" (pickup)
            - date: "YYYY-MM-DD"
            - duration: Service duration in minutes
            - location: {locationName, address} and/or {locationName, latitude, longitude}
            - Optional: locationNo, email, phone, notificationPreference, customFields
        operation: "CREATE", "MERGE", or "SYNC" (default CREATE)
                   SYNC is recommended for recurring orders — it creates or updates.

    Returns:
        API response dict.

    IMPORTANT: After creating/syncing orders that may have been previously
    completed or rejected, call reset_completion_status() to ensure
    notifications fire correctly. See the docstring on that function.

    Example:
        create_order({
            "orderNo": "contact-id-5",
            "type": "T",
            "date": "2026-04-29",
            "duration": 15,
            "location": {
                "locationNo": "ghl-contact-id",
                "locationName": "John Smith",
                "address": "42 High Street, Dundee, DD1 1AB, UK"
            },
            "notificationPreference": "both",
        }, operation="SYNC")
    """
    _check_key()
    payload = dict(order_data)
    payload["operation"] = operation

    r = requests.post(
        f"{BASE_URL}/create_order",
        params={"key": API_KEY},
        json=payload,
    )
    data = r.json()
    if not data.get("success"):
        raise Exception(f"OptimoRoute create_order failed: {data}")
    return data


def sync_order(order_data):
    """
    Create or update an order using SYNC operation.
    This is the proven pattern from the weekly schedule builder.

    SYNC creates the order if it doesn't exist, or updates it if it does.
    Always call reset_completion_status() after this for recurring orders.
    """
    return create_order(order_data, operation="SYNC")


def update_order(order_data):
    """
    Update an existing order using MERGE operation.
    Only updates the fields provided; leaves others untouched.
    """
    return create_order(order_data, operation="MERGE")


def reset_completion_status(order_no, status="unscheduled"):
    """
    Reset an order's completion status.

    CRITICAL: This is required after creating/syncing orders that may have
    previously been completed or rejected. Without this reset, OptimoRoute
    will NOT send customer notifications for the new order because it thinks
    the order has already been dealt with.

    This was a 2.5-week learning — the weekly schedule builder calls this
    after every successful create_order/sync.

    Args:
        order_no: The order number string
        status: Status to set (default "unscheduled")

    Example:
        # After creating an order:
        create_order(order_data, operation="SYNC")
        reset_completion_status(order_data["orderNo"])
    """
    _check_key()
    payload = {
        "updates": [
            {
                "orderNo": order_no,
                "data": {"status": status}
            }
        ]
    }
    r = requests.post(
        f"{BASE_URL}/update_completion_details",
        params={"key": API_KEY},
        json=payload,
    )
    data = r.json()
    if r.status_code == 200 and data.get("success"):
        return True
    # Don't raise — may fail for genuinely new orders with no prior status
    return False


def create_and_reset(order_data, operation="SYNC"):
    """
    Convenience: create/sync an order AND reset its completion status.
    This is the full proven pattern from the weekly schedule builder.

    Use this instead of separate create_order + reset_completion_status calls.
    """
    result = create_order(order_data, operation=operation)
    reset_completion_status(order_data["orderNo"])
    return result


def create_or_update_orders(orders_list):
    """
    Bulk create/update orders.

    Args:
        orders_list: List of order data dicts.
    """
    _check_key()
    r = requests.post(
        f"{BASE_URL}/create_or_update_orders",
        params={"key": API_KEY},
        json={"orders": orders_list},
    )
    data = r.json()
    if not data.get("success"):
        raise Exception(f"OptimoRoute bulk update failed: {data}")
    return data


def delete_order(order_nos):
    """
    Delete one or more orders.

    Args:
        order_nos: List of order number strings to delete.
    """
    _check_key()
    r = requests.post(
        f"{BASE_URL}/delete_order",
        params={"key": API_KEY},
        json={"orders": [{"orderNo": ono} for ono in order_nos]},
    )
    data = r.json()
    if not data.get("success"):
        raise Exception(f"OptimoRoute delete failed: {data}")
    return data


def get_scheduling_info(order_no):
    """
    Get scheduling info for an order (which driver, what time, etc).

    Args:
        order_no: Order number string

    Returns:
        Scheduling info dict.
    """
    _check_key()
    r = requests.get(
        f"{BASE_URL}/get_scheduling_info",
        params={"key": API_KEY, "orderNo": order_no},
    )
    return r.json()


def get_completion_details(order_nos):
    """
    Get completion details for orders (proof of delivery, timestamps).

    Args:
        order_nos: List of order number strings.

    Returns:
        Completion details dict.
    """
    _check_key()
    r = requests.post(
        f"{BASE_URL}/get_completion_details",
        params={"key": API_KEY},
        json={"orders": [{"orderNo": ono} for ono in order_nos]},
    )
    return r.json()


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def display_route(date, driver_name=None):
    """Pretty-print a route."""
    routes = get_routes(date, driver_name=driver_name)
    for route in routes:
        driver = route.get("driverName", "Unknown")
        stops = route.get("stops", [])
        print(f"\n=== {driver} — {date} — {len(stops)} stops ===")
        for i, s in enumerate(stops, 1):
            ono = s.get("orderNo", "?")
            name = s.get("locationName", "?")
            sched = s.get("scheduledAt", "")
            dur = s.get("duration", "?")
            print(f"  {i:>2}. {name:<30} ({ono}) — {sched} ({dur}min)")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="OptimoRoute Operations")
    sub = parser.add_subparsers(dest="command")

    # Routes
    rt = sub.add_parser("routes", help="Get routes for a date")
    rt.add_argument("date", help="YYYY-MM-DD")
    rt.add_argument("--driver", help="Filter by driver name")

    # Search
    sr = sub.add_parser("search", help="Search orders by date range")
    sr.add_argument("date_from", help="YYYY-MM-DD")
    sr.add_argument("date_to", help="YYYY-MM-DD")

    args = parser.parse_args()

    if args.command == "routes":
        display_route(args.date, driver_name=args.driver)

    elif args.command == "search":
        orders = search_orders(args.date_from, args.date_to)
        print(f"Found {len(orders)} orders")
        for o in orders:
            d = o.get("data", {})
            print(f"  {d.get('orderNo', '?')}: {d.get('date', '?')} — {d.get('location', {}).get('locationName', '?')}")

    else:
        parser.print_help()
