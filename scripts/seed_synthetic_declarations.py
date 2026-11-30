#!/usr/bin/env python3
"""
scripts/seed_synthetic_declarations.py
=======================================
Generates realistic synthetic farmer declarations spanning all three
saturation risk tiers (LOW < 40%, MEDIUM 40–70%, HIGH ≥ 70%) and
ingests them into the live Neon PostgreSQL crop_declarations table.

Strategy
--------
For each district we pick a PRIMARY crop and assign it a TARGET tier
(LOW / MEDIUM / HIGH) in roughly equal thirds so the saturation map shows
a full spectrum of colours. Area_acres per row is computed by back-solving
from the tier target vs the _HISTORICAL_AREA reference denominator.

Season: "Rabi 2026-2027" (current agronomic season for Karnataka)
"""

import os, sys, random, math, datetime
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

random.seed(99)

DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("DATABASE_URL_UNPOOLED")
if not DATABASE_URL:
    sys.exit("DATABASE_URL not set — check .env")

SEASON = "Rabi 2026-2027"
BASE_DATE = datetime.datetime(2026, 11, 30, 10, 0, 0, tzinfo=datetime.timezone.utc)

# ── Reference area denominator from farmer_service._HISTORICAL_AREA ───────────
# (acres) — used to back-solve how many acres we need to hit a target tier
REFERENCE = {
    "bagalkot":        {"sugarcane": 18000, "onion": 12000, "cotton": 8000, "groundnut": 10000},
    "ballari":         {"cotton": 20000, "maize": 15000, "groundnut": 12000, "ragi": 8000},
    "belagavi":        {"sugarcane": 25000, "maize": 18000, "groundnut": 14000, "potato": 8000, "soybean": 10000},
    "bengaluru rural": {"ragi": 18000, "tomato": 9000, "maize": 7000, "onion": 5000},
    "bengaluru urban": {"tomato": 3000, "cabbage": 2000, "capsicum": 1500},
    "bidar":           {"soybean": 14000, "toor dal": 10000, "maize": 9000},
    "chamarajanagar":  {"ragi": 10000, "maize": 8000, "sugarcane": 6000},
    "chikkaballapur":  {"tomato": 15000, "marigold": 8000, "capsicum": 5000, "ragi": 9000},
    "chikkamagaluru":  {"arecanut": 20000, "ragi": 10000, "maize": 8000},
    "chitradurga":     {"groundnut": 15000, "ragi": 12000, "maize": 9000},
    "dakshina kannada":{"arecanut": 22000, "paddy": 10000},
    "davanagere":      {"maize": 20000, "paddy": 12000, "ragi": 10000},
    "dharwad":         {"cotton": 14000, "maize": 12000, "groundnut": 10000},
    "gadag":           {"onion": 8000, "cotton": 10000, "wheat": 6000},
    "hassan":          {"ragi": 20000, "arecanut": 15000, "maize": 10000},
    "haveri":          {"maize": 18000, "cotton": 12000, "groundnut": 9000},
    "kalaburagi":      {"toor dal": 22000, "maize": 15000, "soybean": 8000},
    "kodagu":          {"arecanut": 18000, "paddy": 12000},
    "kolar":           {"tomato": 12000, "potato": 6000, "onion": 4000},
    "koppal":          {"maize": 14000, "cotton": 10000, "groundnut": 8000},
    "mandya":          {"sugarcane": 22000, "paddy": 14000, "ragi": 10000},
    "mysuru":          {"ragi": 16000, "sugarcane": 14000, "maize": 10000},
    "raichur":         {"paddy": 20000, "cotton": 14000, "maize": 12000},
    "ramanagara":      {"ragi": 8000, "maize": 6000, "tomato": 5000},
    "shivamogga":      {"paddy": 18000, "maize": 12000, "arecanut": 10000},
    "tumakuru":        {"groundnut": 15000, "ragi": 12000, "maize": 9000},
    "udupi":           {"paddy": 15000, "arecanut": 12000},
    "uttara kannada":  {"paddy": 12000, "arecanut": 10000},
    "vijayapura":      {"sugarcane": 20000, "onion": 15000, "cotton": 12000},
    "yadgir":          {"maize": 12000, "toor dal": 10000, "cotton": 8000},
    "vijayanagara":    {"paddy": 16000, "cotton": 12000, "maize": 10000},
}
DEFAULT_REF = 5000

# ── District → target tier & primary crop ─────────────────────────────────────
# Assign tiers roughly evenly: ~10 HIGH, ~11 MEDIUM, ~10 LOW
PLAN = [
    # (district_display, crop, tier)
    # -- HIGH ≥ 70% --
    ("Chikkaballapur",   "Tomato",    "HIGH"),
    ("Belagavi",         "Maize",     "HIGH"),
    ("Kolar",            "Tomato",    "HIGH"),
    ("Davanagere",       "Maize",     "HIGH"),
    ("Raichur",          "Paddy",     "HIGH"),
    ("Haveri",           "Maize",     "HIGH"),
    ("Mandya",           "Sugarcane", "HIGH"),
    ("Vijayapura",       "Onion",     "HIGH"),
    ("Dharwad",          "Cotton",    "HIGH"),
    ("Bagalkot",         "Onion",     "HIGH"),
    # -- MEDIUM 40–70% --
    ("Mysuru",           "Ragi",      "MEDIUM"),
    ("Chitradurga",      "Groundnut", "MEDIUM"),
    ("Tumakuru",         "Groundnut", "MEDIUM"),
    ("Hassan",           "Ragi",      "MEDIUM"),
    ("Shivamogga",       "Paddy",     "MEDIUM"),
    ("Ballari",          "Cotton",    "MEDIUM"),
    ("Gadag",            "Cotton",    "MEDIUM"),
    ("Koppal",           "Maize",     "MEDIUM"),
    ("Bidar",            "Toor Dal",  "MEDIUM"),
    ("Yadgir",           "Maize",     "MEDIUM"),
    ("Vijayanagara",     "Paddy",     "MEDIUM"),
    # -- LOW < 40% --
    ("Bengaluru Rural",  "Tomato",    "LOW"),
    ("Bengaluru Urban",  "Cabbage",   "LOW"),
    ("Chikkamagaluru",   "Arecanut",  "LOW"),
    ("Dakshina Kannada", "Arecanut",  "LOW"),
    ("Ramanagara",       "Tomato",    "LOW"),
    ("Kodagu",           "Paddy",     "LOW"),
    ("Udupi",            "Paddy",     "LOW"),
    ("Uttara Kannada",   "Paddy",     "LOW"),
    ("Chamarajanagar",   "Ragi",      "LOW"),
    ("Kalaburagi",       "Toor Dal",  "LOW"),
]

# Tier → fraction of reference area (we sample within this band)
TIER_RANGE = {
    "HIGH":   (0.75, 1.10),
    "MEDIUM": (0.42, 0.68),
    "LOW":    (0.05, 0.37),
}

# ── Karnataka farmer names ─────────────────────────────────────────────────────
FIRST = ["Ramesh", "Suresh", "Basavaraj", "Manjunath", "Venkatesh", "Laxman",
         "Shivaraj", "Raju", "Puttaswamy", "Lingappa", "Prakash", "Santosh",
         "Girish", "Harish", "Pradeep", "Rajesh", "Kumaraswamy", "Sharanappa",
         "Ningappa", "Devaraju", "Bharath", "Kenchaiah", "Narasimha",
         "Savitha", "Meena", "Latha", "Kamala", "Sharada", "Pushpa", "Geetha",
         "Parvathi", "Bharathi", "Kavitha", "Rekha", "Usha", "Shantha"]
LAST  = ["Gowda", "Reddy", "Naik", "Patil", "Rao", "Sharma", "Hegde", "Nayak",
         "Kumar", "Swamy", "Murthy", "Raju", "Babu", "Setty", "Shetty",
         "Desai", "Kulkarni", "Biradar", "Lamani", "Hiremath", "Kammar",
         "Angadi", "Chowdary", "Pujar", "Madiwalar"]

VILLAGES_BY_DIST = {
    "Chikkaballapur":  ["Gowribidanur", "Gudibanda", "Sidlaghatta", "Chintamani", "Bagepalli"],
    "Belagavi":        ["Gokak", "Chikkodi", "Raibag", "Athani", "Nippani", "Khanapur"],
    "Kolar":           ["Malur", "Srinivaspur", "Mulbagal", "Robertsonpet", "Bangarpet"],
    "Davanagere":      ["Harihar", "Channagiri", "Honnali", "Jagalur", "Nyamathi"],
    "Raichur":         ["Manvi", "Lingasugur", "Sindhanur", "Deodurga", "Maski"],
    "Haveri":          ["Shiggaon", "Byadgi", "Hanagal", "Ranebennur", "Savanur"],
    "Mandya":          ["Maddur", "Pandavapura", "Srirangapatna", "K.R.Pete", "Nagamangala"],
    "Vijayapura":      ["Sindagi", "Basavana Bagewadi", "Indi", "Muddebihal", "Chadachan"],
    "Dharwad":         ["Kundgol", "Navalgund", "Hubli", "Kalghatgi", "Annigeri"],
    "Bagalkot":        ["Mudhol", "Jamkhandi", "Bilgi", "Badami", "Ilkal"],
    "Mysuru":          ["Nanjangud", "Hunsur", "Periyapatna", "K.R.Nagar", "Heggadadevankote"],
    "Chitradurga":     ["Holalkere", "Hiriyur", "Molakalmuru", "Hosadurga", "Challakere"],
    "Tumakuru":        ["Tiptur", "Madhugiri", "Koratagere", "Pavagada", "Sira"],
    "Hassan":          ["Belur", "Sakleshpur", "Alur", "Channarayapatna", "Arkalgud"],
    "Shivamogga":      ["Sagar", "Soraba", "Shikaripura", "Bhadravathi", "Thirthahalli"],
    "Ballari":         ["Hospet", "Sandur", "Siruguppa", "Kampli", "Kudligi"],
    "Gadag":           ["Ron", "Shirhatti", "Mundargi", "Nargund", "Lakshmeshwar"],
    "Koppal":          ["Gangavathi", "Yelbarga", "Kustagi", "Kushtagi", "Kanakagiri"],
    "Bidar":           ["Basavakalyan", "Humnabad", "Bhalki", "Aurad", "Chitgoppa"],
    "Yadgir":          ["Shorapur", "Shahpur", "Gurumitkal", "Surpur"],
    "Vijayanagara":    ["Hospet", "Kampli", "Hagaribommanahalli", "Hagari"],
    "Bengaluru Rural": ["Doddaballapur", "Nelamangala", "Devanahalli", "Hoskote"],
    "Bengaluru Urban": ["Anekal", "Begur", "Sarjapura", "Kengeri"],
    "Chikkamagaluru":  ["Kadur", "Mudigere", "Tarikere", "Sringeri"],
    "Dakshina Kannada":["Mangaluru", "Puttur", "Sullia", "Belthangady"],
    "Ramanagara":      ["Channapatna", "Kanakapura", "Magadi"],
    "Kodagu":          ["Somwarpet", "Virajpet", "Madikeri"],
    "Udupi":           ["Kundapur", "Karkala", "Brahmavar"],
    "Uttara Kannada":  ["Sirsi", "Kumta", "Karwar", "Haliyal"],
    "Chamarajanagar":  ["Gundlupet", "Yelandur", "Kollegal", "Hanur"],
    "Kalaburagi":      ["Afzalpur", "Aland", "Chincholi", "Chittapur", "Jevargi"],
}

# Karnataka centroid lat/lon
COORDS = {
    "Bagalkot": (16.1826, 75.6967), "Ballari": (15.1394, 76.9214),
    "Belagavi": (15.8497, 74.4977), "Bengaluru Rural": (13.1626, 77.5003),
    "Bengaluru Urban": (12.9716, 77.5946), "Bidar": (17.9139, 77.5174),
    "Chamarajanagar": (11.9261, 76.9440), "Chikkaballapur": (13.4355, 77.7280),
    "Chikkamagaluru": (13.3153, 75.7754), "Chitradurga": (14.2297, 76.3978),
    "Dakshina Kannada": (12.8438, 75.2479), "Davanagere": (14.4644, 75.9218),
    "Dharwad": (15.4589, 75.0078), "Gadag": (15.4316, 75.6264),
    "Hassan": (13.0074, 76.1003), "Haveri": (14.7960, 75.4000),
    "Kalaburagi": (17.3297, 76.8343), "Kodagu": (12.3375, 75.8069),
    "Kolar": (13.1368, 78.1297), "Koppal": (15.3486, 76.1532),
    "Mandya": (12.5218, 76.8951), "Mysuru": (12.2958, 76.6394),
    "Raichur": (16.2120, 77.3566), "Ramanagara": (12.7244, 77.2789),
    "Shivamogga": (13.9299, 75.5681), "Tumakuru": (13.3409, 77.1010),
    "Udupi": (13.3409, 74.7421), "Uttara Kannada": (14.7859, 74.6827),
    "Vijayapura": (16.8302, 75.7100), "Yadgir": (16.7627, 77.1385),
    "Vijayanagara": (15.1402, 76.9214),
}


def rand_declared_at():
    days_ago = random.choices(range(1, 61), weights=[2 if d <= 30 else 1 for d in range(1, 61)])[0]
    return BASE_DATE - datetime.timedelta(days=days_ago, hours=random.randint(0, 13), minutes=random.randint(0, 59))

def rand_trust():
    return round(random.uniform(0.70, 1.0), 2)

def rand_satellite():
    return random.choices(["pending", "verified", "unverifiable"], weights=[6, 3, 1])[0]


def build_rows() -> list[dict]:
    rows = []
    used_phones: set[str] = set()
    seen: set[tuple] = set()

    phone_pool_prefix = ["7101", "7202", "7303", "8101", "8202", "8303", "9101", "9202", "9303"]

    def new_phone():
        while True:
            p = random.choice(phone_pool_prefix) + str(random.randint(100000, 999999))
            if p not in used_phones:
                used_phones.add(p)
                return p

    for (district, crop, tier) in PLAN:
        dist_key = district.lower()
        crop_key = crop.lower()
        ref_area = REFERENCE.get(dist_key, {}).get(crop_key, DEFAULT_REF)

        lo, hi = TIER_RANGE[tier]
        target_total = ref_area * random.uniform(lo, hi)

        # Back-solve farmer count so individual farm size stays realistic (5–150 ac)
        max_per_farm = 120.0
        min_per_farm = 3.0
        n_farmers = max(5, math.ceil(target_total / max_per_farm))
        avg_target = target_total / n_farmers
        avg_target = max(min_per_farm, min(max_per_farm, avg_target))

        lat, lon = COORDS.get(district, (14.5, 76.5))
        village_list = VILLAGES_BY_DIST.get(district, [district])

        for _ in range(n_farmers):
            # Use tighter noise so the total stays within the tier band
            area = max(0.5, round(random.gauss(avg_target, avg_target * 0.15) * 2) / 2)
            phone = new_phone()
            key = (phone, crop_key, dist_key, SEASON)
            if key in seen:
                continue
            seen.add(key)
            village = random.choice(village_list)
            rows.append({
                "farmer_name":      f"{random.choice(FIRST)} {random.choice(LAST)}",
                "phone":            phone,
                "channel":          None,
                "sender_id":        None,
                "village":          village,
                "district":         district,
                "taluk":            village,
                "crop":             crop,
                "area_acres":       area,
                "season":           SEASON,
                "trust_score":      rand_trust(),
                "satellite_status": rand_satellite(),
                "latitude":         round(lat + random.uniform(-0.3, 0.3), 5),
                "longitude":        round(lon + random.uniform(-0.3, 0.3), 5),
                "declared_at":      rand_declared_at(),
            })

    return rows


AGMARKNET_DIST_MAP = {
    "bellary": "Ballari",
    "davangere": "Davanagere",
    "bengaluru": "Bengaluru Urban",
    "bengaluru south": "Ramanagara",
    "belgaum": "Belagavi",
    "shimoga": "Shivamogga",
    "tumkur": "Tumakuru",
    "mysore": "Mysuru",
    "bijapur": "Vijayapura",
    "gulbarga": "Kalaburagi",
}


def build_mandi_pair_rows(existing_pairs: set[tuple[str, str]], used_phones: set[str]) -> list[dict]:
    """Generate synthetic Rabi declarations for every active mandi_prices (district, commodity) pair
    not already covered by PLAN, across LOW / MEDIUM / HIGH tiers."""
    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()
    cur.execute("""
        SELECT DISTINCT COALESCE(district, market) AS dist, commodity
        FROM mandi_prices
        WHERE arrival_date >= CURRENT_DATE - INTERVAL '30 days'
          AND commodity IS NOT NULL
        ORDER BY dist, commodity
    """)
    raw_pairs = cur.fetchall()
    conn.close()

    phone_pool_prefix = ["7401", "7502", "7603", "8401", "8502", "8603", "9401", "9502", "9603"]

    def new_phone():
        while True:
            p = random.choice(phone_pool_prefix) + str(random.randint(100000, 999999))
            if p not in used_phones:
                used_phones.add(p)
                return p

    extra_rows: list[dict] = []
    seen_pairs = set(existing_pairs)
    tiers = ["LOW", "MEDIUM", "HIGH"]

    for idx, (raw_dist, raw_crop) in enumerate(raw_pairs):
        if not raw_dist or not raw_crop:
            continue
        dist_clean = AGMARKNET_DIST_MAP.get(raw_dist.strip().lower(), raw_dist.strip().title())
        crop_clean = raw_crop.strip().title()
        pair_key = (dist_clean.lower(), crop_clean.lower())
        if pair_key in seen_pairs:
            continue
        seen_pairs.add(pair_key)

        tier = tiers[idx % 3]
        ref_area = REFERENCE.get(dist_clean.lower(), {}).get(crop_clean.lower(), DEFAULT_REF)
        lo, hi = TIER_RANGE[tier]
        target_total = ref_area * random.uniform(lo, hi)

        # Keep row count compact (6-18 farmers per secondary pair)
        n_farmers = random.randint(6, 16)
        avg_target = max(1.5, target_total / n_farmers)
        lat, lon = COORDS.get(dist_clean, (14.5, 76.5))
        village_list = VILLAGES_BY_DIST.get(dist_clean, [dist_clean])

        for _ in range(n_farmers):
            area = max(0.5, round(random.gauss(avg_target, avg_target * 0.15) * 2) / 2)
            village = random.choice(village_list)
            extra_rows.append({
                "farmer_name":      f"{random.choice(FIRST)} {random.choice(LAST)}",
                "phone":            new_phone(),
                "channel":          None,
                "sender_id":        None,
                "village":          village,
                "district":         dist_clean,
                "taluk":            village,
                "crop":             crop_clean,
                "area_acres":       area,
                "season":           SEASON,
                "trust_score":      rand_trust(),
                "satellite_status": rand_satellite(),
                "latitude":         round(lat + random.uniform(-0.3, 0.3), 5),
                "longitude":        round(lon + random.uniform(-0.3, 0.3), 5),
                "declared_at":      rand_declared_at(),
            })

    return extra_rows


def ingest(rows: list[dict]) -> None:
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()

    # First delete existing synthetic Rabi rows so we start clean
    cur.execute(
        "DELETE FROM crop_declarations WHERE season = %s AND (phone LIKE '7%%' OR phone LIKE '8%%' OR phone LIKE '9%%')",
        (SEASON,)
    )
    deleted = cur.rowcount
    conn.commit()
    print(f"🗑  Removed {deleted} previous synthetic Rabi rows")

    INSERT_SQL = """
        INSERT INTO crop_declarations
            (farmer_name, phone, channel, sender_id, village, district, taluk,
             crop, area_acres, season, trust_score, satellite_status,
             latitude, longitude, declared_at)
        VALUES %s
        ON CONFLICT DO NOTHING
    """

    tuples = [
        (
            r["farmer_name"], r["phone"], r["channel"], r["sender_id"],
            r["village"], r["district"], r["taluk"], r["crop"],
            r["area_acres"], r["season"], r["trust_score"], r["satellite_status"],
            r["latitude"], r["longitude"], r["declared_at"],
        )
        for r in rows
    ]

    batch_size = 500
    for i in range(0, len(tuples), batch_size):
        execute_values(cur, INSERT_SQL, tuples[i:i + batch_size])
        conn.commit()
        print(f"  Batch {i // batch_size + 1}: processed {min(i + batch_size, len(tuples))}/{len(tuples)}")

    cur.execute("SELECT count(*) FROM crop_declarations WHERE season = %s", (SEASON,))
    total_rabi = cur.fetchone()[0]
    conn.close()
    print(f"\n✅ Done — {total_rabi} total {SEASON} declarations now in Neon DB.")


if __name__ == "__main__":
    rows = build_rows()
    existing_pairs = {(d.lower(), c.lower()) for (d, c, _) in PLAN}
    used_phones = {r["phone"] for r in rows}
    extra_rows = build_mandi_pair_rows(existing_pairs, used_phones)
    all_rows = rows + extra_rows

    print(f"🌾 Generated {len(rows)} primary + {len(extra_rows)} mandi-pair = {len(all_rows)} synthetic declarations ({SEASON})")
    print("\nIngesting into Neon DB…")
    ingest(all_rows)
