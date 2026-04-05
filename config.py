# Configuration for land-tracker-carmel
# ----------------------------------------
# Yad2 area codes for חוף הכרמל
# topArea=2  →  מחוז חיפה
# To find area/city codes: run  python run.py --discover
# ----------------------------------------

HOF_HACARMEL_CITIES = [
    # (name, city_code)  — Yad2 city codes
    ("עתלית",        "3800"),
    ("טירת כרמל",    "7600"),
    ("כפר ים",       "3510"),
    ("עין הים",      "6335"),
    ("נווה ים",      "5260"),
    ("דור",          "1510"),
    ("עין כרמל",     "6340"),
    ("מעגן מיכאל",   "3850"),
    ("פוריידיס",      "6600"),
    ("בית חנניה",    "1050"),
]

# Yad2 search parameters
YAD2_TOP_AREA = "2"      # מחוז חיפה
YAD2_PROPERTY_GROUP = "lands"
YAD2_ROWS_PER_PAGE = 100

# Database path
DB_PATH = "data/listings.db"

# Dashboard output path
DASHBOARD_PATH = "data/dashboard.html"

# Requests config
REQUEST_TIMEOUT = 30
REQUEST_DELAY_SECONDS = 2  # delay between city requests to avoid rate limiting
