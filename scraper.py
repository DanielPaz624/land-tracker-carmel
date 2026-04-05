"""
Yad2 scraper for land listings (מגרשים) in the Hof HaCarmel area.

Yad2 serves its feed through a JSON API used by the website itself.
We replicate browser headers to avoid being blocked.
"""

import time
import logging
import requests
from config import (
    HOF_HACARMEL_CITIES,
    YAD2_TOP_AREA,
    YAD2_PROPERTY_GROUP,
    YAD2_ROWS_PER_PAGE,
    REQUEST_TIMEOUT,
    REQUEST_DELAY_SECONDS,
)

log = logging.getLogger(__name__)

BASE_URL = "https://gw.yad2.co.il/feed-search-legacy/realestate/forsale"
LISTING_BASE_URL = "https://www.yad2.co.il/item/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.yad2.co.il/",
    "Origin": "https://www.yad2.co.il",
}


def _parse_listing(item: dict) -> dict | None:
    """Normalize a raw Yad2 feed item into our standard format."""
    lid = item.get("id") or item.get("link_token")
    if not lid:
        return None

    price_raw = item.get("price")
    try:
        price = int(str(price_raw).replace(",", "").replace("₪", "").strip())
    except (ValueError, TypeError):
        price = None

    area_raw = item.get("AreaSize") or item.get("area_size") or item.get("Square_meters")
    try:
        area_sqm = float(str(area_raw).replace(",", "").strip())
    except (ValueError, TypeError):
        area_sqm = None

    price_per_sqm = None
    if price and area_sqm and area_sqm > 0:
        price_per_sqm = round(price / area_sqm)

    link_token = item.get("link_token") or lid
    url = f"{LISTING_BASE_URL}{link_token}"

    return {
        "id": str(lid),
        "city": item.get("city") or item.get("city_text", ""),
        "neighborhood": item.get("neighborhood") or item.get("neighborhood_text", ""),
        "street": item.get("street") or item.get("street_text", ""),
        "area_sqm": area_sqm,
        "price": price,
        "price_per_sqm": price_per_sqm,
        "url": url,
        "raw": item,
    }


def _fetch_city_page(city_code: str, page: int, session: requests.Session) -> dict | None:
    params = {
        "propertyGroup": YAD2_PROPERTY_GROUP,
        "topArea": YAD2_TOP_AREA,
        "city": city_code,
        "rows_per_page": YAD2_ROWS_PER_PAGE,
        "page": page,
    }
    try:
        resp = session.get(BASE_URL, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.HTTPError as e:
        log.warning("HTTP error for city %s page %d: %s", city_code, page, e)
    except requests.exceptions.RequestException as e:
        log.warning("Request failed for city %s page %d: %s", city_code, page, e)
    except ValueError:
        log.warning("Could not parse JSON for city %s page %d", city_code, page)
    return None


def _fetch_area_page(page: int, session: requests.Session) -> dict | None:
    """Fallback: fetch the entire topArea without filtering by city."""
    params = {
        "propertyGroup": YAD2_PROPERTY_GROUP,
        "topArea": YAD2_TOP_AREA,
        "rows_per_page": YAD2_ROWS_PER_PAGE,
        "page": page,
    }
    try:
        resp = session.get(BASE_URL, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        log.warning("Area-wide fetch failed on page %d: %s", page, e)
    return None


def _extract_items(data: dict) -> list[dict]:
    """Pull listing items out of the Yad2 API response."""
    feed = data.get("data", data)
    items = (
        feed.get("feed_items")
        or feed.get("feed", {}).get("feed_items")
        or []
    )
    return [i for i in items if i.get("type") not in ("ad", "commercial")]


def _get_total_pages(data: dict) -> int:
    feed = data.get("data", data)
    pagination = feed.get("pagination") or {}
    total_pages = pagination.get("last_page") or pagination.get("pages_count") or 1
    return int(total_pages)


def scrape_all() -> list[dict]:
    """
    Scrape all land listings for the Hof HaCarmel area.
    Returns a list of normalized listing dicts.
    """
    session = requests.Session()
    seen_ids: set[str] = set()
    listings: list[dict] = []

    log.info("Starting scrape for %d cities", len(HOF_HACARMEL_CITIES))

    for city_name, city_code in HOF_HACARMEL_CITIES:
        log.info("Fetching: %s (code=%s)", city_name, city_code)
        page = 1

        while True:
            data = _fetch_city_page(city_code, page, session)
            if data is None:
                break

            items = _extract_items(data)
            if not items:
                break

            for item in items:
                parsed = _parse_listing(item)
                if parsed and parsed["id"] not in seen_ids:
                    seen_ids.add(parsed["id"])
                    listings.append(parsed)

            total_pages = _get_total_pages(data)
            log.info("  %s: page %d/%d — %d listings so far", city_name, page, total_pages, len(items))

            if page >= total_pages:
                break
            page += 1
            time.sleep(REQUEST_DELAY_SECONDS)

        time.sleep(REQUEST_DELAY_SECONDS)

    log.info("Scrape complete. Total unique listings: %d", len(listings))
    return listings


def discover_area_codes(session: requests.Session | None = None) -> None:
    """
    Utility: fetch the top-level area and print city codes found in the response.
    Run with:  python run.py --discover
    """
    if session is None:
        session = requests.Session()

    print(f"Fetching area-wide results (topArea={YAD2_TOP_AREA}) …")
    data = _fetch_area_page(1, session)
    if data is None:
        print("Failed to fetch. The API may require a browser session.")
        print("Tip: open the Yad2 search in Chrome, open DevTools → Network,")
        print("     filter for 'forsale', and copy the request URL/headers.")
        return

    items = _extract_items(data)
    city_codes: dict[str, str] = {}
    for item in items:
        cname = item.get("city") or item.get("city_text", "unknown")
        ccode = str(item.get("city_code") or item.get("cityCode") or "")
        if ccode:
            city_codes[cname] = ccode

    if city_codes:
        print("Cities found in response:")
        for name, code in sorted(city_codes.items()):
            print(f"  {name}: {code}")
    else:
        print("No city codes found in response items. Raw keys:", list(items[0].keys()) if items else "[]")
