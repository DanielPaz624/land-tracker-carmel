import sqlite3
import json
from datetime import datetime
from pathlib import Path
from config import DB_PATH


def get_conn():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS listings (
                id              TEXT PRIMARY KEY,
                first_seen      TEXT NOT NULL,
                last_seen       TEXT NOT NULL,
                is_active       INTEGER NOT NULL DEFAULT 1,
                city            TEXT,
                neighborhood    TEXT,
                street          TEXT,
                area_sqm        REAL,
                current_price   INTEGER,
                price_per_sqm   REAL,
                url             TEXT,
                raw_json        TEXT
            );

            CREATE TABLE IF NOT EXISTS price_history (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id      TEXT NOT NULL,
                recorded_at     TEXT NOT NULL,
                price           INTEGER,
                FOREIGN KEY (listing_id) REFERENCES listings(id)
            );

            CREATE INDEX IF NOT EXISTS idx_price_history_listing
                ON price_history(listing_id);
        """)


def upsert_listing(listing: dict) -> dict:
    """
    Insert a new listing or update an existing one.
    Returns a dict with keys: 'action' ('new'|'price_change'|'unchanged'), 'old_price'.
    """
    now = datetime.now().isoformat(timespec="seconds")
    lid = listing["id"]

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT current_price FROM listings WHERE id = ?", (lid,)
        ).fetchone()

        if existing is None:
            conn.execute(
                """INSERT INTO listings
                   (id, first_seen, last_seen, is_active, city, neighborhood, street,
                    area_sqm, current_price, price_per_sqm, url, raw_json)
                   VALUES (?,?,?,1,?,?,?,?,?,?,?,?)""",
                (
                    lid, now, now,
                    listing.get("city"),
                    listing.get("neighborhood"),
                    listing.get("street"),
                    listing.get("area_sqm"),
                    listing.get("price"),
                    listing.get("price_per_sqm"),
                    listing.get("url"),
                    json.dumps(listing, ensure_ascii=False),
                ),
            )
            conn.execute(
                "INSERT INTO price_history (listing_id, recorded_at, price) VALUES (?,?,?)",
                (lid, now, listing.get("price")),
            )
            return {"action": "new", "old_price": None}

        else:
            old_price = existing["current_price"]
            new_price = listing.get("price")

            conn.execute(
                """UPDATE listings SET
                   last_seen=?, is_active=1, city=?, neighborhood=?, street=?,
                   area_sqm=?, current_price=?, price_per_sqm=?, url=?, raw_json=?
                   WHERE id=?""",
                (
                    now,
                    listing.get("city"),
                    listing.get("neighborhood"),
                    listing.get("street"),
                    listing.get("area_sqm"),
                    new_price,
                    listing.get("price_per_sqm"),
                    listing.get("url"),
                    json.dumps(listing, ensure_ascii=False),
                    lid,
                ),
            )

            if new_price != old_price:
                conn.execute(
                    "INSERT INTO price_history (listing_id, recorded_at, price) VALUES (?,?,?)",
                    (lid, now, new_price),
                )
                return {"action": "price_change", "old_price": old_price}

            return {"action": "unchanged", "old_price": old_price}


def mark_inactive(active_ids: set):
    """Mark listings not seen in this scrape as inactive."""
    now = datetime.now().isoformat(timespec="seconds")
    with get_conn() as conn:
        if not active_ids:
            conn.execute("UPDATE listings SET is_active=0, last_seen=? WHERE is_active=1", (now,))
            return

        placeholders = ",".join("?" * len(active_ids))
        conn.execute(
            f"UPDATE listings SET is_active=0, last_seen=? WHERE is_active=1 AND id NOT IN ({placeholders})",
            [now, *active_ids],
        )


def get_all_listings() -> list:
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT l.*,
                      (SELECT GROUP_CONCAT(ph.price || '|' || ph.recorded_at, ';')
                       FROM price_history ph
                       WHERE ph.listing_id = l.id
                       ORDER BY ph.recorded_at) AS price_history
               FROM listings l
               ORDER BY l.is_active DESC, l.first_seen DESC"""
        ).fetchall()
    return [dict(r) for r in rows]
