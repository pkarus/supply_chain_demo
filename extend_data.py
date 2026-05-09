#!/usr/bin/env python3
"""
Extend PK_SUPPLY_CHAIN with the columns / tables / rows required to support
the solver-style optimisation demo questions, and shape values so each
question has a clear "right answer" visible in the data.

Adds:
  - LOCATIONS: HOLDING_COST_RATE, FIXED_COST_PER_WEEK, STORAGE_CAPACITY_M3
  - LANES:     MAX_THROUGHPUT_UNITS_PER_WEEK
  - TRANSPORT_MODES: EXPEDITE_PREMIUM_VS_SEA
  - SUPPLIERS: DISRUPTION_PROBABILITY_ANNUAL, RECOVERY_COST_MULTIPLIER, QUALIFICATION_COST_USD
  - SUPPLIER_PRODUCTS: ORDERING_COST_USD
  - DC<->DC intra-region lanes (transshipment)
  - PLANT_PRODUCT_CAPABILITY (new table)
  - Deliberately-shaped scenarios: high-risk single-source Battery SKU,
    wasteful Air lane on a short haul, undersized DCs flagged as closure candidates.

Idempotent: ADD COLUMN IF NOT EXISTS, DELETE then INSERT for new rows.
"""
from __future__ import annotations
import math, random
import snowflake.connector

random.seed(73)

DB = "PK_SUPPLY_CHAIN"
SCHEMA = "PUBLIC"


def connect():
    pat = open('/Users/piotrkraus/.snowflake/pat_token').read().strip()
    return snowflake.connector.connect(
        account='ajb85638',
        user='piotr.kraus@relational.ai',
        password=pat,
        role='ACCOUNTADMIN',
        warehouse='RAI_XS',
        database=DB,
        schema=SCHEMA,
    )


def haversine_km(lat1, lng1, lat2, lng2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1); dl = math.radians(lng2 - lng1)
    a = math.sin(dp/2)**2 + math.cos(p1) * math.cos(p2) * math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))


# ---------------------------------------------------------------------------
# 1. ALTER TABLE — add columns
# ---------------------------------------------------------------------------
def add_columns(cur):
    print(">>> Adding new columns...")
    statements = [
        # LOCATIONS
        "ALTER TABLE LOCATIONS ADD COLUMN IF NOT EXISTS HOLDING_COST_RATE   FLOAT",
        "ALTER TABLE LOCATIONS ADD COLUMN IF NOT EXISTS FIXED_COST_PER_WEEK FLOAT",
        "ALTER TABLE LOCATIONS ADD COLUMN IF NOT EXISTS STORAGE_CAPACITY_M3 FLOAT",
        # LANES
        "ALTER TABLE LANES     ADD COLUMN IF NOT EXISTS MAX_THROUGHPUT_UNITS_PER_WEEK FLOAT",
        # TRANSPORT_MODES
        "ALTER TABLE TRANSPORT_MODES ADD COLUMN IF NOT EXISTS EXPEDITE_PREMIUM_VS_SEA FLOAT",
        # SUPPLIERS
        "ALTER TABLE SUPPLIERS ADD COLUMN IF NOT EXISTS DISRUPTION_PROBABILITY_ANNUAL FLOAT",
        "ALTER TABLE SUPPLIERS ADD COLUMN IF NOT EXISTS RECOVERY_COST_MULTIPLIER       FLOAT",
        "ALTER TABLE SUPPLIERS ADD COLUMN IF NOT EXISTS QUALIFICATION_COST_USD         FLOAT",
        # SUPPLIER_PRODUCTS
        "ALTER TABLE SUPPLIER_PRODUCTS ADD COLUMN IF NOT EXISTS ORDERING_COST_USD FLOAT",
    ]
    for s in statements:
        cur.execute(s)


# ---------------------------------------------------------------------------
# 2. Populate LOCATIONS additions
# ---------------------------------------------------------------------------
# Holding cost rate (annual %) by country: high-cost developed markets up, low-cost emerging down.
HOLDING_RATE_BY_COUNTRY = {
    'Germany': 0.24, 'Sweden': 0.25, 'United Kingdom': 0.24, 'France': 0.23, 'Italy': 0.23, 'Spain': 0.22,
    'Netherlands': 0.24, 'Japan': 0.26, 'South Korea': 0.24, 'Australia': 0.24, 'United States': 0.23,
    'Canada': 0.23, 'Singapore': 0.22, 'UAE': 0.21, 'South Africa': 0.20,
    'Poland': 0.19, 'China': 0.18, 'India': 0.17, 'Mexico': 0.18, 'Brazil': 0.20,
}

# Fixed cost per week per CAPACITY_UNIT, by country (USD)
FIXED_COST_FACTOR_BY_COUNTRY = {
    'Germany': 0.045, 'Sweden': 0.050, 'United Kingdom': 0.045, 'France': 0.042, 'Italy': 0.040,
    'Spain': 0.038, 'Netherlands': 0.044, 'Japan': 0.050, 'South Korea': 0.045, 'Australia': 0.044,
    'United States': 0.040, 'Canada': 0.038, 'Singapore': 0.045, 'UAE': 0.034, 'South Africa': 0.025,
    'Poland': 0.022, 'China': 0.018, 'India': 0.015, 'Mexico': 0.020, 'Brazil': 0.022,
}


def populate_locations(cur):
    print(">>> Populating LOCATIONS additions...")
    cur.execute("SELECT LOCATION_ID, COUNTRY, TYPE, CAPACITY_UNITS FROM LOCATIONS")
    for loc_id, country, typ, cap in cur.fetchall():
        rate = HOLDING_RATE_BY_COUNTRY.get(country, 0.22)
        if cap is None:
            fixed = None
            storage = None
        else:
            factor = FIXED_COST_FACTOR_BY_COUNTRY.get(country, 0.030)
            # Type multiplier: PLANT > RDC > DC for fixed cost intensity
            type_mult = {'PLANT': 1.4, 'RDC': 1.0, 'DC': 0.6, 'CUSTOMER': 0.0, 'SUPPLIER_SITE': 0.0}.get(typ, 1.0)
            fixed = round(cap * factor * type_mult, 0)
            storage = round(cap * 0.05, 1)  # ~0.05 m3 per unit slot

        # *** Story-shaping: deliberately give DC_ES_MADRID and DC_SE_STOCKHOLM
        #     fixed costs that look high vs their throughput so they show up as
        #     network-design closure candidates. ***
        if loc_id == 'DC_ES_MADRID':
            fixed = round(fixed * 1.7, 0)  # under-utilised, expensive
        elif loc_id == 'DC_SE_STOCKHOLM':
            fixed = round(fixed * 1.8, 0)  # very high cost in SE + small footprint

        cur.execute(
            "UPDATE LOCATIONS SET HOLDING_COST_RATE=%s, FIXED_COST_PER_WEEK=%s, STORAGE_CAPACITY_M3=%s WHERE LOCATION_ID=%s",
            (rate, fixed, storage, loc_id),
        )


# ---------------------------------------------------------------------------
# 3. Populate TRANSPORT_MODES.EXPEDITE_PREMIUM_VS_SEA
# ---------------------------------------------------------------------------
PREMIUM_BY_MODE = {
    'Sea': 1.0, 'Rail': 2.0, 'Multimode': 2.5, 'Truck': 3.0, 'Courier': 8.0, 'Air': 12.0,
}

def populate_transport_modes(cur):
    print(">>> Populating TRANSPORT_MODES premiums...")
    for mode, prem in PREMIUM_BY_MODE.items():
        cur.execute("UPDATE TRANSPORT_MODES SET EXPEDITE_PREMIUM_VS_SEA=%s WHERE MODE=%s", (prem, mode))


# ---------------------------------------------------------------------------
# 4. Populate LANES.MAX_THROUGHPUT_UNITS_PER_WEEK + add DC<->DC lanes + a "wasteful" lane
# ---------------------------------------------------------------------------
def populate_lane_capacity(cur):
    print(">>> Populating lane throughput capacities...")
    cur.execute("""
        SELECT l.LANE_ID, l.MODE,
               lo.CAPACITY_UNITS AS o_cap, ld.CAPACITY_UNITS AS d_cap
        FROM LANES l
        JOIN LOCATIONS lo ON lo.LOCATION_ID = l.ORIGIN_LOCATION_ID
        JOIN LOCATIONS ld ON ld.LOCATION_ID = l.DESTINATION_LOCATION_ID
    """)
    rows = cur.fetchall()
    # mode-dependent share of the smaller endpoint capacity
    mode_share = {'Sea': 0.30, 'Rail': 0.25, 'Truck': 0.18, 'Multimode': 0.20, 'Courier': 0.05, 'Air': 0.06}
    updates = []
    for lane_id, mode, o_cap, d_cap in rows:
        smallest = min([c for c in (o_cap, d_cap) if c is not None] or [50000])
        cap = round(smallest * mode_share.get(mode, 0.15), 0)
        updates.append((cap, lane_id))
    cur.executemany("UPDATE LANES SET MAX_THROUGHPUT_UNITS_PER_WEEK=%s WHERE LANE_ID=%s", updates)


def add_dc_dc_lanes(cur):
    """Generate intra-region DC<->DC lanes for transshipment problems. Idempotent."""
    print(">>> Generating DC<->DC lanes (idempotent)...")
    cur.execute("DELETE FROM LANES WHERE LANE_ID LIKE 'LDD%'")
    cur.execute("""
        SELECT LOCATION_ID, LAT, LNG, REGION, CAPACITY_UNITS
        FROM LOCATIONS WHERE TYPE = 'DC'
    """)
    dcs = cur.fetchall()  # list of tuples
    by_region = {}
    for d in dcs:
        by_region.setdefault(d[3], []).append(d)
    new_rows = []
    lane_id = 1
    for region, group in by_region.items():
        for i, a in enumerate(group):
            for b in group[i+1:]:
                dist = haversine_km(a[1], a[2], b[1], b[2])
                # only generate near-neighbour DC<->DC lanes (< 4000km)
                if dist > 4000: continue
                if dist < 50: continue
                if dist > 1500:
                    mode = 'Multimode'
                elif dist > 600:
                    mode = random.choice(['Truck', 'Rail'])
                else:
                    mode = 'Truck'
                speed = {'Truck': 65, 'Rail': 55, 'Multimode': 45}[mode]
                cost_per_km = {'Truck': 0.0040, 'Rail': 0.0015, 'Multimode': 0.0020}[mode]
                transit = round(dist / speed / 24.0 + random.uniform(0.5, 2.0), 2)
                cost_per_unit = round(dist * cost_per_km + random.uniform(2, 15), 2)
                cap = round(min(a[4] or 50000, b[4] or 50000) * 0.10, 0)
                # both directions
                for o, d in [(a[0], b[0]), (b[0], a[0])]:
                    new_rows.append((
                        f"LDD{lane_id:05d}", o, d, mode, round(dist, 1), transit, cost_per_unit, cap
                    ))
                    lane_id += 1
    cur.executemany("""
        INSERT INTO LANES (LANE_ID, ORIGIN_LOCATION_ID, DESTINATION_LOCATION_ID, MODE, DISTANCE_KM, TRANSIT_TIME_DAYS, LANE_COST_PER_UNIT, MAX_THROUGHPUT_UNITS_PER_WEEK)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, new_rows)
    print(f"   inserted {len(new_rows)} DC<->DC lane rows")


def add_wasteful_lane(cur):
    """Add a deliberately-suboptimal Air lane on a short distance, plus a Sea alternative.
    Makes the mode-choice optimisation question have a clear winner."""
    print(">>> Adding wasteful Air lane (mode-substitution demo target)...")
    cur.execute("DELETE FROM LANES WHERE LANE_ID IN ('LWASTE01', 'LALT01')")
    # London DC (UK) -> Paris DC (FR) is ~344 km. Existing lane is Truck (cheap). Add an Air option.
    cur.execute("""
        SELECT a.LAT, a.LNG, b.LAT, b.LNG
        FROM LOCATIONS a, LOCATIONS b
        WHERE a.LOCATION_ID = 'DC_UK_LONDON' AND b.LOCATION_ID = 'DC_FR_PARIS'
    """)
    a_lat, a_lng, b_lat, b_lng = cur.fetchone()
    dist = round(haversine_km(a_lat, a_lng, b_lat, b_lng), 1)
    cur.execute("""
        INSERT INTO LANES (LANE_ID, ORIGIN_LOCATION_ID, DESTINATION_LOCATION_ID, MODE, DISTANCE_KM, TRANSIT_TIME_DAYS, LANE_COST_PER_UNIT, MAX_THROUGHPUT_UNITS_PER_WEEK)
        VALUES ('LWASTE01', 'DC_UK_LONDON', 'DC_FR_PARIS', 'Air', %s, 0.5, 92.50, 4500)
    """, (dist,))
    # And a Truck alternative (clearly cheaper, slightly slower) -- if not already present
    cur.execute("""
        INSERT INTO LANES (LANE_ID, ORIGIN_LOCATION_ID, DESTINATION_LOCATION_ID, MODE, DISTANCE_KM, TRANSIT_TIME_DAYS, LANE_COST_PER_UNIT, MAX_THROUGHPUT_UNITS_PER_WEEK)
        VALUES ('LALT01',   'DC_UK_LONDON', 'DC_FR_PARIS', 'Truck', %s, 1.5, 12.40, 9000)
    """, (dist,))


# ---------------------------------------------------------------------------
# 5. SUPPLIERS additions + story-shape Battery sole-source
# ---------------------------------------------------------------------------
def populate_suppliers(cur):
    print(">>> Populating SUPPLIERS additions...")
    cur.execute("SELECT SUPPLIER_ID, RISK_SCORE, FINANCIAL_HEALTH, TIER FROM SUPPLIERS")
    rows = cur.fetchall()
    for sid, risk, fin, tier in rows:
        # disruption probability roughly tracks risk score, financial health bumps it
        p = 0.05 + 0.30 * float(risk)
        if fin == 'WEAK':    p += 0.06
        if fin == 'STRONG':  p -= 0.03
        p = round(min(0.45, max(0.03, p)), 3)
        # recovery cost multiplier under disruption
        rec = round(1.20 + 0.80 * float(risk), 2)
        # one-time cost to qualify a backup at this supplier (USD)
        if tier == 1:    qual = random.randint(180000, 320000)
        elif tier == 2:  qual = random.randint(90000,  180000)
        else:            qual = random.randint(40000,   90000)
        cur.execute(
            "UPDATE SUPPLIERS SET DISRUPTION_PROBABILITY_ANNUAL=%s, RECOVERY_COST_MULTIPLIER=%s, QUALIFICATION_COST_USD=%s WHERE SUPPLIER_ID=%s",
            (p, rec, qual, sid),
        )


def shape_single_source_battery(cur):
    """Force one Battery Module SKU to be sole-sourced through SUP_ZA_GAUTENGFAB
    (HIGH risk, WEAK financial health) so the single-source remediation question
    has an obvious top candidate."""
    print(">>> Shaping high-risk single-source Battery Module (remediation target)...")
    cur.execute("SELECT SKU FROM PRODUCTS WHERE PRODUCT_FAMILY = 'Battery Module' AND LIFECYCLE_STATUS != 'EOL' ORDER BY SKU LIMIT 1")
    row = cur.fetchone()
    if not row:
        return
    sku = row[0]
    # Wipe existing supplier rows for this SKU; install a single high-risk primary.
    cur.execute("DELETE FROM SUPPLIER_PRODUCTS WHERE SKU = %s", (sku,))
    cur.execute("SELECT UNIT_COST FROM PRODUCTS WHERE SKU = %s", (sku,))
    unit_cost = float(cur.fetchone()[0])
    cur.execute("""
        INSERT INTO SUPPLIER_PRODUCTS (SUPPLIER_ID, SKU, LEAD_TIME_DAYS, MOQ, PRICE_PER_UNIT, IS_PRIMARY)
        VALUES ('SUP_ZA_GAUTENGFAB', %s, 56, 100, %s, TRUE)
    """, (sku, round(unit_cost * 1.05, 2)))
    print(f"   {sku} is now sole-sourced via SUP_ZA_GAUTENGFAB (risk=0.55, financial=WEAK)")


# ---------------------------------------------------------------------------
# 6. SUPPLIER_PRODUCTS.ORDERING_COST_USD
# ---------------------------------------------------------------------------
def populate_supplier_products(cur):
    print(">>> Populating SUPPLIER_PRODUCTS.ORDERING_COST_USD...")
    cur.execute("SELECT SUPPLIER_ID, SKU FROM SUPPLIER_PRODUCTS")
    rows = cur.fetchall()
    updates = []
    for sup, sku in rows:
        # cheaper PO setup for in-region long-term suppliers, costlier for tier-3/overseas
        cost = random.choice([200, 250, 300, 400, 500, 650, 800])
        updates.append((cost, sup, sku))
    cur.executemany("UPDATE SUPPLIER_PRODUCTS SET ORDERING_COST_USD=%s WHERE SUPPLIER_ID=%s AND SKU=%s", updates)


# ---------------------------------------------------------------------------
# 7. PLANT_PRODUCT_CAPABILITY (new table)
# ---------------------------------------------------------------------------
PLANT_CAPABILITY_DATA = [
    # (PLANT, FAMILY, CAPACITY_UNITS_PER_WEEK, UNIT_PRODUCTION_COST_FACTOR vs PRODUCTS.UNIT_COST)
    # PLT_DE_FRANKFURT — premium Radio + Baseband, expensive labour
    ('PLT_DE_FRANKFURT',  'Radio Unit',         1800, 1.20),
    ('PLT_DE_FRANKFURT',  'Baseband Unit',      1500, 1.18),
    ('PLT_DE_FRANKFURT',  'Microwave Link',      900, 1.15),

    # PLT_PL_KRAKOW — antennas + cables + PSU at mid cost
    ('PLT_PL_KRAKOW',     'Antenna',            2500, 0.95),
    ('PLT_PL_KRAKOW',     'Cable Assembly',     6000, 0.90),
    ('PLT_PL_KRAKOW',     'Power Supply Unit',  2200, 0.95),

    # PLT_CN_SUZHOU — broad capability, low cost (China advantage)
    ('PLT_CN_SUZHOU',     'Radio Unit',         3500, 0.85),
    ('PLT_CN_SUZHOU',     'Baseband Unit',      3000, 0.83),
    ('PLT_CN_SUZHOU',     'Microwave Link',     1800, 0.80),
    ('PLT_CN_SUZHOU',     'Optical Module',     5000, 0.78),
    ('PLT_CN_SUZHOU',     'Antenna',            3500, 0.82),

    # PLT_MX_GUADALAJARA — power & batteries (sole battery plant -> production-side single point)
    ('PLT_MX_GUADALAJARA','Power Supply Unit',  2000, 0.92),
    ('PLT_MX_GUADALAJARA','Battery Module',     1200, 0.95),
    ('PLT_MX_GUADALAJARA','Cable Assembly',     5000, 0.92),

    # PLT_IN_PUNE — Optical + Antenna + Cable at low cost
    ('PLT_IN_PUNE',       'Optical Module',     3500, 0.80),
    ('PLT_IN_PUNE',       'Antenna',            2800, 0.85),
    ('PLT_IN_PUNE',       'Cable Assembly',     4500, 0.82),
]

def create_plant_capability(cur):
    print(">>> Creating PLANT_PRODUCT_CAPABILITY...")
    cur.execute("""
        CREATE OR REPLACE TABLE PLANT_PRODUCT_CAPABILITY (
            PLANT_LOCATION_ID         STRING NOT NULL,
            PRODUCT_FAMILY            STRING NOT NULL,
            CAPACITY_UNITS_PER_WEEK   FLOAT,
            UNIT_PRODUCTION_COST      FLOAT,    -- USD per unit produced at this plant
            CAPABILITY_RATING         FLOAT,    -- 0..1; quality / yield at this plant for this family
            COMMENT                   STRING
        )
    """)
    # We compute UNIT_PRODUCTION_COST as factor * (avg PRODUCTS.UNIT_COST in family)
    cur.execute("SELECT PRODUCT_FAMILY, AVG(UNIT_COST) FROM PRODUCTS GROUP BY PRODUCT_FAMILY")
    avg_cost = {f: float(c) for f, c in cur.fetchall()}
    rows = []
    for plant, family, cap, factor in PLANT_CAPABILITY_DATA:
        unit_cost = round(avg_cost.get(family, 1000.0) * factor, 2)
        rating = round(random.uniform(0.85, 0.99), 3)
        rows.append((plant, family, cap, unit_cost, rating,
                     f"{plant} can build {family} at {factor:.2f}x baseline cost; weekly capacity {cap}."))
    cur.executemany("""
        INSERT INTO PLANT_PRODUCT_CAPABILITY (PLANT_LOCATION_ID, PRODUCT_FAMILY, CAPACITY_UNITS_PER_WEEK, UNIT_PRODUCTION_COST, CAPABILITY_RATING, COMMENT)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, rows)
    print(f"   inserted {len(rows)} capability rows")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    conn = connect()
    cur = conn.cursor()
    cur.execute(f"USE DATABASE {DB}")
    cur.execute(f"USE SCHEMA {SCHEMA}")

    add_columns(cur)
    populate_locations(cur)
    populate_transport_modes(cur)
    populate_lane_capacity(cur)
    add_dc_dc_lanes(cur)
    add_wasteful_lane(cur)
    populate_suppliers(cur)
    populate_supplier_products(cur)
    shape_single_source_battery(cur)
    create_plant_capability(cur)

    cur.close(); conn.close()
    print(">>> Done.")
