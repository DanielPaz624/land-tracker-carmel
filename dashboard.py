"""
Generates a self-contained HTML dashboard from the listings database.
"""

import json
from datetime import datetime
from database import get_all_listings
from config import DASHBOARD_PATH


def _format_price(price) -> str:
    if price is None:
        return "—"
    try:
        return f"₪{int(price):,}"
    except (ValueError, TypeError):
        return "—"


def _format_sqm(sqm) -> str:
    if sqm is None:
        return "—"
    try:
        return f"{int(sqm):,} מ\"ר"
    except (ValueError, TypeError):
        return "—"


def _parse_price_history(raw: str | None) -> list[dict]:
    if not raw:
        return []
    entries = []
    for part in raw.split(";"):
        if "|" not in part:
            continue
        price_str, date_str = part.split("|", 1)
        try:
            entries.append({"price": int(price_str), "date": date_str[:10]})
        except ValueError:
            pass
    return entries


def _price_change_badge(history: list[dict]) -> str:
    if len(history) < 2:
        return ""
    first_price = history[0]["price"]
    last_price = history[-1]["price"]
    if first_price is None or last_price is None or first_price == 0:
        return ""
    pct = round((last_price - first_price) / first_price * 100)
    if pct == 0:
        return ""
    color = "#d32f2f" if pct > 0 else "#2e7d32"
    arrow = "▲" if pct > 0 else "▼"
    label = f"{arrow} {abs(pct)}%"
    return f'<span class="badge" style="background:{color}">{label}</span>'


def _listing_row(l: dict) -> str:
    history = _parse_price_history(l.get("price_history"))
    badge = _price_change_badge(history)
    active_class = "active" if l["is_active"] else "inactive"
    status_icon = "🟢" if l["is_active"] else "🔴"

    location_parts = [l.get("city"), l.get("neighborhood"), l.get("street")]
    location = ", ".join(p for p in location_parts if p)

    history_html = ""
    if len(history) > 1:
        rows = "".join(
            f"<tr><td>{e['date']}</td><td>{_format_price(e['price'])}</td></tr>"
            for e in history
        )
        history_html = f"""
        <details class="price-history">
          <summary>{len(history)} שינויי מחיר</summary>
          <table class="history-table">
            <tr><th>תאריך</th><th>מחיר</th></tr>
            {rows}
          </table>
        </details>"""

    return f"""
    <tr class="{active_class}">
      <td>{status_icon}</td>
      <td><a href="{l.get('url', '#')}" target="_blank" rel="noopener">{l['id']}</a></td>
      <td>{location or '—'}</td>
      <td>{_format_sqm(l.get('area_sqm'))}</td>
      <td>{_format_price(l.get('current_price'))} {badge}</td>
      <td>{_format_price(l.get('price_per_sqm'))}</td>
      <td>{(l.get('first_seen') or '')[:10]}</td>
      <td>{(l.get('last_seen') or '')[:10]}</td>
      <td>{history_html}</td>
    </tr>"""


def generate():
    listings = get_all_listings()
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    active = [l for l in listings if l["is_active"]]
    inactive = [l for l in listings if not l["is_active"]]
    total = len(listings)
    price_changes = sum(
        1 for l in listings
        if len(_parse_price_history(l.get("price_history"))) > 1
    )

    rows = "".join(_listing_row(l) for l in listings)

    # Build per-city stats for the summary bar
    city_counts: dict[str, int] = {}
    for l in active:
        c = l.get("city") or "לא ידוע"
        city_counts[c] = city_counts.get(c, 0) + 1
    city_pills = "".join(
        f'<span class="pill">{city} ({count})</span>'
        for city, count in sorted(city_counts.items(), key=lambda x: -x[1])
    )

    html = f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>מגרשים למכירה — חוף הכרמל</title>
  <style>
    :root {{
      --bg: #f5f5f5;
      --card: #ffffff;
      --border: #e0e0e0;
      --accent: #1565c0;
      --text: #212121;
      --muted: #757575;
      --active-row: #ffffff;
      --inactive-row: #fafafa;
      --new-badge: #1b5e20;
      --down-badge: #2e7d32;
      --up-badge: #b71c1c;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: var(--bg); color: var(--text); font-size: 14px; }}
    header {{ background: var(--accent); color: #fff; padding: 16px 24px; }}
    header h1 {{ font-size: 1.4rem; font-weight: 600; }}
    header p {{ font-size: 0.85rem; opacity: 0.8; margin-top: 4px; }}
    .stats {{ display: flex; gap: 16px; padding: 16px 24px; flex-wrap: wrap; }}
    .stat-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 12px 20px; min-width: 120px; }}
    .stat-card .num {{ font-size: 1.8rem; font-weight: 700; color: var(--accent); }}
    .stat-card .label {{ font-size: 0.8rem; color: var(--muted); margin-top: 2px; }}
    .cities {{ padding: 0 24px 12px; display: flex; gap: 8px; flex-wrap: wrap; }}
    .pill {{ background: #e3f2fd; color: var(--accent); border-radius: 12px; padding: 4px 12px; font-size: 0.8rem; }}
    .controls {{ padding: 0 24px 12px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }}
    .controls input {{ padding: 6px 12px; border: 1px solid var(--border); border-radius: 6px; font-size: 14px; width: 240px; }}
    .controls label {{ font-size: 0.85rem; color: var(--muted); }}
    .controls select {{ padding: 6px 10px; border: 1px solid var(--border); border-radius: 6px; font-size: 14px; }}
    .table-wrap {{ overflow-x: auto; padding: 0 24px 40px; }}
    table {{ width: 100%; border-collapse: collapse; background: var(--card); border-radius: 8px; overflow: hidden; border: 1px solid var(--border); }}
    thead {{ background: #e8eaf6; }}
    th {{ padding: 10px 12px; text-align: right; font-weight: 600; font-size: 0.85rem; white-space: nowrap; cursor: pointer; user-select: none; }}
    th:hover {{ background: #c5cae9; }}
    td {{ padding: 10px 12px; border-top: 1px solid var(--border); vertical-align: top; }}
    tr.inactive td {{ color: var(--muted); background: var(--inactive-row); }}
    tr.inactive td a {{ color: var(--muted); }}
    tr:hover td {{ background: #f3f4ff; }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .badge {{ color: #fff; border-radius: 4px; padding: 2px 6px; font-size: 0.75rem; margin-right: 4px; }}
    .price-history summary {{ cursor: pointer; color: var(--accent); font-size: 0.8rem; }}
    .history-table {{ margin-top: 6px; font-size: 0.8rem; border-collapse: collapse; }}
    .history-table td, .history-table th {{ padding: 3px 8px; border: 1px solid var(--border); }}
    .hidden {{ display: none; }}
  </style>
</head>
<body>
  <header>
    <h1>מגרשים למכירה — חוף הכרמל</h1>
    <p>עודכן: {now_str}</p>
  </header>

  <div class="stats">
    <div class="stat-card"><div class="num">{len(active)}</div><div class="label">מגרשים פעילים</div></div>
    <div class="stat-card"><div class="num">{len(inactive)}</div><div class="label">מגרשים שהוסרו</div></div>
    <div class="stat-card"><div class="num">{total}</div><div class="label">סה"כ מגרשים</div></div>
    <div class="stat-card"><div class="num">{price_changes}</div><div class="label">שינויי מחיר</div></div>
  </div>

  <div class="cities">{city_pills}</div>

  <div class="controls">
    <input type="text" id="search" placeholder="חיפוש לפי עיר, שכונה, מחיר…" oninput="filterTable()" />
    <label>מצב:
      <select id="status-filter" onchange="filterTable()">
        <option value="all">הכל</option>
        <option value="active">פעיל בלבד</option>
        <option value="inactive">הוסר</option>
      </select>
    </label>
    <label>מיון:
      <select id="sort-col" onchange="sortTable()">
        <option value="first_seen">תאריך גילוי</option>
        <option value="price">מחיר</option>
        <option value="price_per_sqm">מחיר/מ"ר</option>
        <option value="area_sqm">שטח</option>
      </select>
    </label>
  </div>

  <div class="table-wrap">
    <table id="main-table">
      <thead>
        <tr>
          <th></th>
          <th data-col="id">מזהה</th>
          <th data-col="location">מיקום</th>
          <th data-col="area_sqm">שטח</th>
          <th data-col="price">מחיר</th>
          <th data-col="price_per_sqm">₪/מ"ר</th>
          <th data-col="first_seen">נצפה לראשונה</th>
          <th data-col="last_seen">נצפה לאחרונה</th>
          <th>היסטוריה</th>
        </tr>
      </thead>
      <tbody id="table-body">
        {rows}
      </tbody>
    </table>
  </div>

  <script>
    function filterTable() {{
      const query = document.getElementById('search').value.toLowerCase();
      const status = document.getElementById('status-filter').value;
      const rows = document.querySelectorAll('#table-body tr');
      rows.forEach(row => {{
        const text = row.textContent.toLowerCase();
        const isActive = row.classList.contains('active');
        const matchStatus = status === 'all' ||
          (status === 'active' && isActive) ||
          (status === 'inactive' && !isActive);
        const matchText = !query || text.includes(query);
        row.classList.toggle('hidden', !(matchStatus && matchText));
      }});
    }}

    function sortTable() {{
      const col = document.getElementById('sort-col').value;
      const colIndex = {{ id:1, location:2, area_sqm:3, price:4, price_per_sqm:5, first_seen:6, last_seen:7 }}[col] ?? 6;
      const tbody = document.getElementById('table-body');
      const rows = Array.from(tbody.querySelectorAll('tr'));
      rows.sort((a, b) => {{
        const av = a.cells[colIndex]?.textContent.replace(/[^0-9.-]/g, '') || '';
        const bv = b.cells[colIndex]?.textContent.replace(/[^0-9.-]/g, '') || '';
        const an = parseFloat(av), bn = parseFloat(bv);
        if (!isNaN(an) && !isNaN(bn)) return bn - an;
        return av.localeCompare(bv, 'he');
      }});
      rows.forEach(r => tbody.appendChild(r));
    }}
  </script>
</body>
</html>"""

    with open(DASHBOARD_PATH, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Dashboard saved to {DASHBOARD_PATH}")
    return DASHBOARD_PATH
