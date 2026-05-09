#!/usr/bin/env python3
"""
Build PK_SUPPLY_CHAIN: notional supply-chain demo dataset on Snowflake.

- Connects via PAT in ~/.snowflake/pat_token (account ajb85638, role ACCOUNTADMIN, wh RAI_XS).
- Creates database PK_SUPPLY_CHAIN, schema PUBLIC.
- Generates dimensions + 156 weeks (2023-W01 .. 2025-W52) of weekly facts.
- Loads with write_pandas (uppercased columns to match Snowflake unquoted identifiers).

Run idempotently: drops & recreates each table. Safe to re-run.
"""
from __future__ import annotations
import math, random, datetime as dt
from dataclasses import dataclass
import numpy as np
import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

SEED = 42
random.seed(SEED); np.random.seed(SEED)

DB = "PK_SUPPLY_CHAIN"
SCHEMA = "PUBLIC"

# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------
def connect(database=None, schema=None):
    pat = open('/Users/piotrkraus/.snowflake/pat_token').read().strip()
    return snowflake.connector.connect(
        account='ajb85638',
        user='piotr.kraus@relational.ai',
        password=pat,
        role='ACCOUNTADMIN',
        warehouse='RAI_XS',
        database=database,
        schema=schema,
    )

# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------
DDL = f"""
CREATE DATABASE IF NOT EXISTS {DB};
USE DATABASE {DB};
USE SCHEMA PUBLIC;

CREATE OR REPLACE TABLE CALENDAR (
    YEARWEEK         NUMBER       NOT NULL,
    YEAR             NUMBER       NOT NULL,
    QUARTER          NUMBER       NOT NULL,
    MONTH            NUMBER       NOT NULL,
    WEEK_OF_YEAR     NUMBER       NOT NULL,
    WEEK_START_DATE  DATE         NOT NULL,
    YEARMONTH        STRING,
    YEARQUARTER      STRING,
    IS_HOLIDAY_WEEK  BOOLEAN
);

CREATE OR REPLACE TABLE LOCATIONS (
    LOCATION_ID      STRING       NOT NULL,
    NAME             STRING,
    TYPE             STRING,        -- PLANT | RDC | DC | CUSTOMER | SUPPLIER_SITE
    COUNTRY          STRING,
    REGION           STRING,
    CITY             STRING,
    LAT              FLOAT,
    LNG              FLOAT,
    CAPACITY_UNITS   NUMBER
);

CREATE OR REPLACE TABLE PRODUCTS (
    SKU                 STRING    NOT NULL,
    PRODUCT_NAME        STRING,
    PRODUCT_FAMILY      STRING,
    CATEGORY            STRING,
    UNIT_COST           FLOAT,
    UNIT_PRICE          FLOAT,
    WEIGHT_KG           FLOAT,
    VOLUME_M3           FLOAT,
    HAZMAT_FLAG         BOOLEAN,
    LIFECYCLE_STATUS    STRING     -- ACTIVE | NPI | EOL
);

CREATE OR REPLACE TABLE SUPPLIERS (
    SUPPLIER_ID         STRING    NOT NULL,
    NAME                STRING,
    COUNTRY             STRING,
    TIER                NUMBER,
    RISK_SCORE          FLOAT,                -- 0..1, higher = riskier
    PAYMENT_TERMS_DAYS  NUMBER,
    ON_TIME_RATE        FLOAT,                -- 0..1
    QUALITY_RATING      FLOAT,                -- 0..5
    FINANCIAL_HEALTH    STRING                -- STRONG | NEUTRAL | WEAK
);

CREATE OR REPLACE TABLE CO2_MATRIX (
    MODE             STRING NOT NULL,
    UNIT             STRING,
    FACTOR           FLOAT
);

CREATE OR REPLACE TABLE TRANSPORT_MODES (
    MODE                       STRING NOT NULL,
    AVG_SPEED_KMH              FLOAT,
    COST_PER_KM_PER_UNIT       FLOAT,
    RELIABILITY_SCORE          FLOAT
);

CREATE OR REPLACE TABLE LANES (
    LANE_ID                  STRING  NOT NULL,
    ORIGIN_LOCATION_ID       STRING  NOT NULL,
    DESTINATION_LOCATION_ID  STRING  NOT NULL,
    MODE                     STRING,
    DISTANCE_KM              FLOAT,
    TRANSIT_TIME_DAYS        FLOAT,
    LANE_COST_PER_UNIT       FLOAT
);

CREATE OR REPLACE TABLE BOM (
    PARENT_SKU         STRING NOT NULL,
    COMPONENT_SKU      STRING NOT NULL,
    QTY_PER_ASSEMBLY   FLOAT
);

CREATE OR REPLACE TABLE SUPPLIER_PRODUCTS (
    SUPPLIER_ID        STRING NOT NULL,
    SKU                STRING NOT NULL,
    LEAD_TIME_DAYS     NUMBER,
    MOQ                NUMBER,
    PRICE_PER_UNIT     FLOAT,
    IS_PRIMARY         BOOLEAN
);

CREATE OR REPLACE TABLE INVENTORY (
    LOCATION_ID        STRING,
    SKU                STRING,
    YEARWEEK           NUMBER,
    ON_HAND_QTY        FLOAT,
    SAFETY_STOCK_QTY   FLOAT,
    ON_ORDER_QTY       FLOAT,
    IN_TRANSIT_QTY     FLOAT,
    DOS_DAYS           FLOAT
);

CREATE OR REPLACE TABLE DEMAND_FORECAST (
    LOCATION_ID        STRING,
    SKU                STRING,
    YEARWEEK           NUMBER,
    FORECAST_QTY       FLOAT,
    FORECAST_VERSION   STRING
);

CREATE OR REPLACE TABLE SALES_ACTUALS (
    LOCATION_ID        STRING,
    SKU                STRING,
    YEARWEEK           NUMBER,
    QTY_SOLD           FLOAT,
    REVENUE            FLOAT,
    NUM_ORDERS         NUMBER,
    OTIF_RATE          FLOAT
);

CREATE OR REPLACE TABLE PURCHASE_ORDERS (
    PO_ID              STRING NOT NULL,
    SUPPLIER_ID        STRING,
    SKU                STRING,
    LOCATION_ID        STRING,
    ORDER_YEARWEEK     NUMBER,
    DUE_YEARWEEK       NUMBER,
    ORDERED_QTY        FLOAT,
    RECEIVED_QTY       FLOAT,
    STATUS             STRING,
    UNIT_PRICE         FLOAT
);

CREATE OR REPLACE TABLE SHIPMENTS (
    SHIPMENT_ID                STRING NOT NULL,
    ORIGIN_LOCATION_ID         STRING,
    DESTINATION_LOCATION_ID    STRING,
    SKU                        STRING,
    QTY                        FLOAT,
    MODE                       STRING,
    DEPART_YEARWEEK            NUMBER,
    ARRIVE_YEARWEEK            NUMBER,
    PLANNED_ARRIVE_YEARWEEK    NUMBER,
    DISTANCE_KM                FLOAT,
    COST                       FLOAT,
    CO2_KG                     FLOAT,
    STATUS                     STRING
);

CREATE OR REPLACE TABLE DISRUPTIONS (
    DISRUPTION_ID      STRING NOT NULL,
    LOCATION_ID        STRING,
    SUPPLIER_ID        STRING,
    SKU                STRING,
    START_YEARWEEK     NUMBER,
    END_YEARWEEK       NUMBER,
    TYPE               STRING,
    SEVERITY           STRING,
    IMPACT_QTY         FLOAT,
    DESCRIPTION        STRING
);
"""

# ---------------------------------------------------------------------------
# Reference data definitions
# ---------------------------------------------------------------------------

def gen_calendar(start_year=2023, end_year=2025):
    rows = []
    for y in range(start_year, end_year + 1):
        # Use ISO-like weeks: 52 weeks per year for simplicity in demo
        for w in range(1, 53):
            yw = y * 100 + w
            d = dt.date(y, 1, 1) + dt.timedelta(weeks=w-1)
            month = d.month
            quarter = (month - 1) // 3 + 1
            rows.append({
                'YEARWEEK': yw,
                'YEAR': y,
                'QUARTER': quarter,
                'MONTH': month,
                'WEEK_OF_YEAR': w,
                'WEEK_START_DATE': d,
                'YEARMONTH': f"{y}M{month:02d}",
                'YEARQUARTER': f"{y}Q{quarter}",
                'IS_HOLIDAY_WEEK': w in (1, 26, 52),
            })
    return pd.DataFrame(rows)


# Notional locations: realistic geographic spread, no Ericsson tags
LOCATION_DATA = [
    # PLANTS (manufacturing)
    ('PLT_DE_FRANKFURT',  'Frankfurt Assembly Plant',     'PLANT',         'Germany',       'EMEA',     'Frankfurt',     50.110, 8.682,  500000),
    ('PLT_PL_KRAKOW',     'Krakow Manufacturing Plant',   'PLANT',         'Poland',        'EMEA',     'Krakow',        50.064, 19.945, 350000),
    ('PLT_CN_SUZHOU',     'Suzhou Manufacturing Plant',   'PLANT',         'China',         'APAC',     'Suzhou',        31.298, 120.585,650000),
    ('PLT_MX_GUADALAJARA','Guadalajara Plant',            'PLANT',         'Mexico',        'AMER',     'Guadalajara',   20.659, -103.349,300000),
    ('PLT_IN_PUNE',       'Pune Plant',                   'PLANT',         'India',         'APAC',     'Pune',          18.520, 73.856, 280000),

    # RDCs (regional DCs)
    ('RDC_NL_ROTTERDAM',  'Rotterdam RDC',                'RDC',           'Netherlands',   'EMEA',     'Rotterdam',     51.924, 4.477,  220000),
    ('RDC_US_DALLAS',     'Dallas RDC',                   'RDC',           'United States', 'AMER',     'Dallas',        32.776, -96.797,260000),
    ('RDC_SG_SINGAPORE',  'Singapore RDC',                'RDC',           'Singapore',     'APAC',     'Singapore',     1.290, 103.851,180000),
    ('RDC_BR_SAOPAULO',   'Sao Paulo RDC',                'RDC',           'Brazil',        'AMER',     'Sao Paulo',     -23.551,-46.633,150000),

    # DCs
    ('DC_UK_LONDON',      'London DC',                    'DC',            'United Kingdom','EMEA',     'London',        51.507, -0.128, 80000),
    ('DC_FR_PARIS',       'Paris DC',                     'DC',            'France',        'EMEA',     'Paris',         48.857, 2.352,  75000),
    ('DC_ES_MADRID',      'Madrid DC',                    'DC',            'Spain',         'EMEA',     'Madrid',        40.417, -3.704, 60000),
    ('DC_IT_MILAN',       'Milan DC',                     'DC',            'Italy',         'EMEA',     'Milan',         45.464, 9.190,  55000),
    ('DC_SE_STOCKHOLM',   'Stockholm DC',                 'DC',            'Sweden',        'EMEA',     'Stockholm',     59.329, 18.069, 50000),
    ('DC_ZA_JOHANNESBURG','Johannesburg DC',              'DC',            'South Africa',  'EMEA',     'Johannesburg',  -26.205,28.050, 45000),
    ('DC_AE_DUBAI',       'Dubai DC',                     'DC',            'UAE',           'EMEA',     'Dubai',         25.205, 55.271, 50000),
    ('DC_US_ATLANTA',     'Atlanta DC',                   'DC',            'United States', 'AMER',     'Atlanta',       33.749, -84.388, 80000),
    ('DC_US_LOSANGELES',  'Los Angeles DC',               'DC',            'United States', 'AMER',     'Los Angeles',   34.052, -118.244, 90000),
    ('DC_CA_TORONTO',     'Toronto DC',                   'DC',            'Canada',        'AMER',     'Toronto',       43.651, -79.347, 60000),
    ('DC_JP_TOKYO',       'Tokyo DC',                     'DC',            'Japan',         'APAC',     'Tokyo',         35.676, 139.650, 70000),
    ('DC_KR_SEOUL',       'Seoul DC',                     'DC',            'South Korea',   'APAC',     'Seoul',         37.566, 126.978, 65000),
    ('DC_AU_SYDNEY',      'Sydney DC',                    'DC',            'Australia',     'APAC',     'Sydney',        -33.868,151.209, 55000),
    ('DC_IN_MUMBAI',      'Mumbai DC',                    'DC',            'India',         'APAC',     'Mumbai',        19.076, 72.877, 60000),

    # CUSTOMERS (notional carrier accounts -- network operators)
    ('CUS_UK_VODAGLOBAL', 'VodaGlobal UK',                'CUSTOMER',      'United Kingdom','EMEA',     'London',        51.507, -0.128, None),
    ('CUS_DE_TELESTAR',   'TeleStar Deutschland',         'CUSTOMER',      'Germany',       'EMEA',     'Bonn',          50.738, 7.098,  None),
    ('CUS_US_CONNECTUS',  'ConnectUS Wireless',           'CUSTOMER',      'United States', 'AMER',     'Bellevue',      47.610,-122.187,None),
    ('CUS_US_CITYTEL',    'CityTel Communications',       'CUSTOMER',      'United States', 'AMER',     'Dallas',        32.776, -96.797,None),
    ('CUS_JP_NIPPONNET',  'NipponNet',                    'CUSTOMER',      'Japan',         'APAC',     'Tokyo',         35.676, 139.650,None),
    ('CUS_BR_GLOBALCEL',  'GlobalCel Brasil',             'CUSTOMER',      'Brazil',        'AMER',     'Rio de Janeiro',-22.907,-43.173,None),
    ('CUS_IN_BHARATCOM',  'BharatCom',                    'CUSTOMER',      'India',         'APAC',     'New Delhi',     28.614, 77.209, None),
    ('CUS_AE_GULFTEL',    'GulfTel',                      'CUSTOMER',      'UAE',           'EMEA',     'Abu Dhabi',     24.453, 54.377, None),
]

# Suppliers (notional)
SUPPLIER_DATA = [
    # supplier_id, name, country, tier, risk, terms, otd, qual, financial
    ('SUP_TW_SILICONFAB', 'SiliconFab Taiwan',            'Taiwan',        1, 0.32, 60, 0.96, 4.5, 'STRONG'),
    ('SUP_KR_MEMTECH',    'MemTech Korea',                'South Korea',   1, 0.25, 45, 0.97, 4.7, 'STRONG'),
    ('SUP_JP_PRECISION',  'Precision Components Japan',   'Japan',         1, 0.18, 30, 0.98, 4.8, 'STRONG'),
    ('SUP_DE_RFCOMP',     'RFComp GmbH',                  'Germany',       1, 0.20, 45, 0.95, 4.6, 'STRONG'),
    ('SUP_US_OPTILINK',   'OptiLink Photonics',           'United States', 1, 0.22, 30, 0.94, 4.5, 'STRONG'),
    ('SUP_CN_BAOJINFAB',  'Baojin Fabrication',           'China',         1, 0.55, 60, 0.88, 4.0, 'NEUTRAL'),
    ('SUP_CN_GUANGFENG',  'Guangfeng Electronics',        'China',         2, 0.50, 60, 0.90, 4.1, 'NEUTRAL'),
    ('SUP_VN_HANOITECH',  'Hanoi Tech Assembly',          'Vietnam',       2, 0.42, 45, 0.91, 4.2, 'NEUTRAL'),
    ('SUP_MY_PENANGCO',   'Penang Components',            'Malaysia',      2, 0.38, 45, 0.93, 4.3, 'NEUTRAL'),
    ('SUP_IN_BANGCOMP',   'Bangalore Components',         'India',         2, 0.40, 45, 0.92, 4.2, 'NEUTRAL'),
    ('SUP_PL_PCBCRAFT',   'PCBCraft Poland',              'Poland',        2, 0.28, 45, 0.94, 4.4, 'STRONG'),
    ('SUP_CZ_PRAGUEMECH', 'PragueMech Engineering',       'Czechia',       2, 0.30, 45, 0.93, 4.4, 'STRONG'),
    ('SUP_HU_BUDAPLAST',  'BudaPlast Mouldings',          'Hungary',       3, 0.45, 60, 0.89, 4.0, 'NEUTRAL'),
    ('SUP_RO_DACIAFAB',   'DaciaFab',                     'Romania',       3, 0.48, 60, 0.88, 4.0, 'NEUTRAL'),
    ('SUP_TR_ANATCAST',   'Anatolia Castings',            'Turkey',        3, 0.50, 60, 0.86, 3.9, 'NEUTRAL'),
    ('SUP_MX_MONTERREY',  'Monterrey Manufacturing',      'Mexico',        2, 0.35, 30, 0.93, 4.3, 'STRONG'),
    ('SUP_BR_INDUSTRIAL', 'Sao Paulo Industrial',         'Brazil',        3, 0.52, 45, 0.85, 3.8, 'NEUTRAL'),
    ('SUP_TH_BANGKOKWIRE','Bangkok Wireworks',            'Thailand',      3, 0.43, 45, 0.90, 4.0, 'NEUTRAL'),
    ('SUP_IL_TELAVIVRF',  'Tel Aviv RF Labs',             'Israel',        2, 0.30, 30, 0.95, 4.5, 'STRONG'),
    ('SUP_SE_NORDICCO',   'NordicCo Stockholm',           'Sweden',        2, 0.20, 45, 0.96, 4.6, 'STRONG'),
    ('SUP_FI_HELSINKILT', 'Helsinki Lithium',             'Finland',       1, 0.25, 45, 0.95, 4.5, 'STRONG'),
    ('SUP_FR_LYONELEC',   'Lyon Electric',                'France',        2, 0.25, 45, 0.94, 4.4, 'STRONG'),
    ('SUP_IT_MILANOPRE',  'Milano Precisione',            'Italy',         2, 0.27, 60, 0.93, 4.3, 'NEUTRAL'),
    ('SUP_UK_BRITRF',     'BritRF Solutions',             'United Kingdom',1, 0.22, 30, 0.95, 4.5, 'STRONG'),
    ('SUP_ZA_GAUTENGFAB', 'Gauteng Fabrication',          'South Africa',  3, 0.55, 60, 0.85, 3.8, 'WEAK'),
]

# Product families and SKUs
PRODUCT_FAMILIES = [
    # family, category, count, base_price_range
    ('Radio Unit',        'Radio Access',  10, (8000, 25000)),
    ('Baseband Unit',     'Radio Access',   8, (4000, 12000)),
    ('Antenna',           'Radio Access',   6, (1500, 6000)),
    ('Microwave Link',    'Transport',      5, (3000, 9000)),
    ('Optical Module',    'Transport',      6, (200, 1500)),
    ('Power Supply Unit', 'Power & Cooling',5, (300, 1200)),
    ('Battery Module',    'Power & Cooling',4, (800, 3500)),
    ('Cable Assembly',    'Cabling',        6, (50, 400)),
]

CO2_DATA = [
    ('Truck',     'distance_km/1000', 0.080),
    ('Sea',       'distance_km/1000', 0.017),
    ('Air',       'distance_km/1000', 0.650),
    ('Rail',      'distance_km/1000', 0.030),
    ('Multimode', 'distance_km/1000', 0.169),
    ('Courier',   'distance_km/1000', 0.650),
]

TRANSPORT_MODES = [
    # mode, avg_speed_kmh, cost_per_km_per_unit, reliability_score
    ('Truck',     65,   0.0040, 0.92),
    ('Sea',       30,   0.0006, 0.85),
    ('Air',       800,  0.0250, 0.95),
    ('Rail',      55,   0.0015, 0.90),
    ('Multimode', 45,   0.0020, 0.88),
    ('Courier',   70,   0.0500, 0.97),
]

# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------

def gen_locations():
    cols = ['LOCATION_ID','NAME','TYPE','COUNTRY','REGION','CITY','LAT','LNG','CAPACITY_UNITS']
    return pd.DataFrame(LOCATION_DATA, columns=cols)


def gen_suppliers():
    cols = ['SUPPLIER_ID','NAME','COUNTRY','TIER','RISK_SCORE','PAYMENT_TERMS_DAYS','ON_TIME_RATE','QUALITY_RATING','FINANCIAL_HEALTH']
    return pd.DataFrame(SUPPLIER_DATA, columns=cols)


def gen_products():
    rows = []
    sku_counter = 1
    for family, category, count, (lo, hi) in PRODUCT_FAMILIES:
        for i in range(count):
            sku = f"NW{sku_counter:05d}"
            sku_counter += 1
            cost = round(random.uniform(lo*0.55, lo*0.85), 2)
            price = round(random.uniform(lo, hi), 2)
            rows.append({
                'SKU': sku,
                'PRODUCT_NAME': f"{family} {chr(ord('A') + i)}",
                'PRODUCT_FAMILY': family,
                'CATEGORY': category,
                'UNIT_COST': cost,
                'UNIT_PRICE': price,
                'WEIGHT_KG': round(random.uniform(0.2, 60.0), 2),
                'VOLUME_M3': round(random.uniform(0.001, 0.6), 4),
                'HAZMAT_FLAG': family == 'Battery Module',
                'LIFECYCLE_STATUS': random.choices(['ACTIVE', 'NPI', 'EOL'], weights=[80, 12, 8])[0],
            })
    return pd.DataFrame(rows)


def haversine_km(lat1, lng1, lat2, lng2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1); dl = math.radians(lng2 - lng1)
    a = math.sin(dp/2)**2 + math.cos(p1) * math.cos(p2) * math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))


def gen_lanes(locations: pd.DataFrame):
    """Build a realistic-ish network: plant->RDC->DC->customer, plus some plant->DC."""
    plants     = locations[locations.TYPE == 'PLANT'].LOCATION_ID.tolist()
    rdcs       = locations[locations.TYPE == 'RDC'].LOCATION_ID.tolist()
    dcs        = locations[locations.TYPE == 'DC'].LOCATION_ID.tolist()
    customers  = locations[locations.TYPE == 'CUSTOMER'].LOCATION_ID.tolist()
    geo = locations.set_index('LOCATION_ID')[['LAT', 'LNG', 'REGION']].to_dict(orient='index')

    rows = []
    lane_id = 1

    def add(o, d):
        nonlocal lane_id
        if o == d: return
        dist = haversine_km(geo[o]['LAT'], geo[o]['LNG'], geo[d]['LAT'], geo[d]['LNG'])
        # heuristic mode selection
        if dist > 5000:
            mode = random.choices(['Sea', 'Air', 'Multimode'], weights=[55, 25, 20])[0]
        elif dist > 1500:
            mode = random.choices(['Rail', 'Multimode', 'Air', 'Truck'], weights=[30, 30, 15, 25])[0]
        else:
            mode = random.choices(['Truck', 'Rail', 'Courier'], weights=[70, 20, 10])[0]
        speed = dict((m, s) for m, s, _, _ in TRANSPORT_MODES)[mode]
        # transit time in days, with some buffer / handling
        transit = round(dist / speed / 24.0 + random.uniform(0.5, 3.0), 2)
        cost_per_unit = round(dist * dict((m, c) for m, _, c, _ in TRANSPORT_MODES)[mode] + random.uniform(2, 25), 2)
        rows.append({
            'LANE_ID': f"L{lane_id:05d}",
            'ORIGIN_LOCATION_ID': o,
            'DESTINATION_LOCATION_ID': d,
            'MODE': mode,
            'DISTANCE_KM': round(dist, 1),
            'TRANSIT_TIME_DAYS': transit,
            'LANE_COST_PER_UNIT': cost_per_unit,
        })
        lane_id += 1

    # plant -> all RDCs (each plant ships globally to most RDCs)
    for p in plants:
        for r in rdcs:
            add(p, r)
    # plant -> DCs in same region (direct shipments)
    for p in plants:
        p_region = geo[p]['REGION']
        for d in dcs:
            if geo[d]['REGION'] == p_region and random.random() < 0.6:
                add(p, d)
    # RDC -> DC (mostly intra-region)
    for r in rdcs:
        r_region = geo[r]['REGION']
        for d in dcs:
            if geo[d]['REGION'] == r_region:
                add(r, d)
            elif random.random() < 0.15:
                add(r, d)
    # DC -> customer (intra-region only)
    for d in dcs:
        d_region = geo[d]['REGION']
        for c in customers:
            if geo[c]['REGION'] == d_region and random.random() < 0.7:
                add(d, c)
    return pd.DataFrame(rows)


def gen_bom(products: pd.DataFrame):
    """Higher-level products (Radio/Baseband/Microwave) consume Optical/Power/Battery/Cable components."""
    skus_by_family = products.groupby('PRODUCT_FAMILY').SKU.apply(list).to_dict()
    parents = (
        skus_by_family.get('Radio Unit', []) +
        skus_by_family.get('Baseband Unit', []) +
        skus_by_family.get('Microwave Link', [])
    )
    component_pool = (
        skus_by_family.get('Optical Module', []) +
        skus_by_family.get('Power Supply Unit', []) +
        skus_by_family.get('Battery Module', []) +
        skus_by_family.get('Cable Assembly', []) +
        skus_by_family.get('Antenna', [])
    )
    rows = []
    for parent in parents:
        n = random.randint(2, 5)
        comps = random.sample(component_pool, n)
        for c in comps:
            rows.append({
                'PARENT_SKU': parent,
                'COMPONENT_SKU': c,
                'QTY_PER_ASSEMBLY': random.choice([1, 1, 1, 2, 2, 4, 8]),
            })
    return pd.DataFrame(rows)


def gen_supplier_products(suppliers: pd.DataFrame, products: pd.DataFrame):
    """Each SKU has 1 primary + sometimes 1 secondary supplier."""
    rows = []
    sup_ids = suppliers.SUPPLIER_ID.tolist()
    for _, p in products.iterrows():
        primary = random.choice(sup_ids)
        rows.append({
            'SUPPLIER_ID': primary,
            'SKU': p.SKU,
            'LEAD_TIME_DAYS': random.choice([14, 21, 28, 35, 42, 56, 70]),
            'MOQ': random.choice([10, 25, 50, 100, 250, 500]),
            'PRICE_PER_UNIT': round(p.UNIT_COST * random.uniform(0.95, 1.05), 2),
            'IS_PRIMARY': True,
        })
        if random.random() < 0.55:
            secondary = random.choice([s for s in sup_ids if s != primary])
            rows.append({
                'SUPPLIER_ID': secondary,
                'SKU': p.SKU,
                'LEAD_TIME_DAYS': random.choice([21, 28, 35, 42, 56, 70, 84]),
                'MOQ': random.choice([25, 50, 100, 250, 500, 1000]),
                'PRICE_PER_UNIT': round(p.UNIT_COST * random.uniform(1.00, 1.15), 2),
                'IS_PRIMARY': False,
            })
    return pd.DataFrame(rows)


# ----- weekly facts -----

def gen_weekly_facts(calendar: pd.DataFrame, locations: pd.DataFrame, products: pd.DataFrame, suppliers: pd.DataFrame, lanes: pd.DataFrame):
    yearweeks = calendar.YEARWEEK.tolist()
    yw_to_idx = {yw: i for i, yw in enumerate(yearweeks)}

    customers = locations[locations.TYPE == 'CUSTOMER'].LOCATION_ID.tolist()
    dcs       = locations[locations.TYPE == 'DC'].LOCATION_ID.tolist()
    rdcs      = locations[locations.TYPE == 'RDC'].LOCATION_ID.tolist()
    plants    = locations[locations.TYPE == 'PLANT'].LOCATION_ID.tolist()
    stocking  = dcs + rdcs

    # demand exists at customers; we represent demand at the serving DC (each customer served by closest DC)
    geo = locations.set_index('LOCATION_ID')[['LAT', 'LNG', 'REGION']].to_dict(orient='index')

    def closest_dc(loc_id):
        loc = geo[loc_id]
        return min(dcs, key=lambda d: haversine_km(loc['LAT'], loc['LNG'], geo[d]['LAT'], geo[d]['LNG']))

    customer_to_dc = {c: closest_dc(c) for c in customers}

    # Each SKU has a "popularity"; some SKUs are slow-movers
    products = products.copy()
    products['_popularity'] = np.random.gamma(shape=2.0, scale=15.0, size=len(products))  # mean ~30
    sku_pop = dict(zip(products.SKU, products._popularity))

    # Active SKUs only
    active_skus = products[products.LIFECYCLE_STATUS != 'EOL'].SKU.tolist()

    inv_rows = []
    fcst_rows = []
    sales_rows = []
    po_rows = []
    ship_rows = []
    disrupt_rows = []
    po_id = 1
    ship_id = 1
    disrupt_id = 1

    # Per-(loc, sku) initial state and rolling balance
    state = {}  # (loc, sku) -> dict(on_hand, safety_stock, on_order, in_transit)

    # Pre-generate disruptions (small number of dramatic events)
    disruption_events = []
    disruption_specs = [
        ('weather',      'Tropical storm in Asia', 'HIGH',    202320, 202324, ['DC_JP_TOKYO','DC_KR_SEOUL'], None, None, 0.5),
        ('port_strike',  'Rotterdam port strike',  'MEDIUM',  202410, 202413, ['RDC_NL_ROTTERDAM'],          None, None, 0.4),
        ('geopolitical', 'Red Sea shipping risk',  'HIGH',    202345, 202402, [],                            None, None, 0.3),  # affects sea lanes
        ('quality',      'Battery defect recall',  'HIGH',    202428, 202432, [],                  None, 'Battery Module', 0.6),
        ('capacity',     'Suzhou semiconductor shortage', 'HIGH', 202508, 202518, ['PLT_CN_SUZHOU'], 'SUP_TW_SILICONFAB', None, 0.5),
        ('weather',      'Texas winter storm',     'MEDIUM',  202405, 202407, ['RDC_US_DALLAS'],             None, None, 0.4),
        ('quality',      'Optical module yield drop','MEDIUM',202336, 202340, [],                  'SUP_US_OPTILINK', 'Optical Module', 0.4),
    ]
    for typ, desc, sev, sw, ew, locs, supplier, family, impact in disruption_specs:
        skus_affected = []
        if family:
            skus_affected = products[products.PRODUCT_FAMILY == family].SKU.tolist()
        elif supplier:
            skus_affected = []  # supplier-level
        if not locs and not supplier and not family:
            # global event affecting Sea / inbound from Asia: handled when generating shipments
            pass
        disruption_events.append({
            'type': typ, 'desc': desc, 'severity': sev,
            'start': sw, 'end': ew, 'locations': locs,
            'supplier': supplier, 'family': family, 'impact_factor': impact,
            'skus_affected': skus_affected,
        })
        for loc in (locs or [None]):
            for sku in (skus_affected or [None]):
                disrupt_rows.append({
                    'DISRUPTION_ID': f"DISR{disrupt_id:05d}", 'LOCATION_ID': loc,
                    'SUPPLIER_ID': supplier, 'SKU': sku,
                    'START_YEARWEEK': sw, 'END_YEARWEEK': ew,
                    'TYPE': typ, 'SEVERITY': sev,
                    'IMPACT_QTY': None, 'DESCRIPTION': desc,
                })
                disrupt_id += 1

    # Build (loc, sku) universe: each DC/RDC stocks a subset of active SKUs
    loc_sku = []
    for loc in stocking:
        # Each location stocks ~70% of active SKUs (deterministic per location/SKU)
        rng = np.random.default_rng(abs(hash(loc)) % (2**32))
        for sku in active_skus:
            if rng.random() < 0.7:
                loc_sku.append((loc, sku))

    # baseline weekly demand per (loc, sku)
    base_demand = {}
    for loc, sku in loc_sku:
        # Larger DCs/RDCs serve more demand; popularity matters
        loc_size = locations.loc[locations.LOCATION_ID == loc, 'CAPACITY_UNITS'].iloc[0]
        size_factor = (loc_size or 50000) / 80000
        base_demand[(loc, sku)] = max(1.0, sku_pop[sku] * size_factor * random.uniform(0.5, 1.5))

    # initialize state
    for loc, sku in loc_sku:
        d = base_demand[(loc, sku)]
        state[(loc, sku)] = {
            'on_hand': max(0, np.random.normal(d * 6, d)),       # ~6 weeks cover
            'safety_stock': max(d * 2, 5),
            'on_order': 0.0,
            'in_transit': 0.0,
        }

    # Pending receipts: list of (loc, sku, arrive_yw, qty)
    pending_receipts = []

    # Loop weeks
    for yw in yearweeks:
        # Apply disruptions that affect demand multiplier
        active_disrupts = [e for e in disruption_events if e['start'] <= yw <= e['end']]
        red_sea_active = any(e['desc'].startswith('Red Sea') for e in active_disrupts)

        # -- demand & sales for this week (per loc, sku) --
        weekly_orders_to_replenish = []  # (loc, sku, qty, supplier)
        for loc, sku in loc_sku:
            d = base_demand[(loc, sku)]
            # seasonality: small annual cycle peaking around week 40
            week_idx = yw_to_idx[yw]
            seasonal = 1.0 + 0.20 * math.sin(2 * math.pi * (week_idx % 52) / 52.0 - 0.5)
            trend = 1.0 + 0.08 * (week_idx / 156.0)  # slight 3-year growth
            forecast = d * seasonal * trend
            # actual = forecast * noise + disruption hit
            noise = max(0.0, np.random.normal(1.0, 0.18))
            actual = forecast * noise

            for e in active_disrupts:
                if e['locations'] and loc in e['locations']:
                    actual *= (1.0 - 0.30 * e['impact_factor'])  # service degraded

            actual = round(actual, 2)
            forecast = round(forecast, 2)

            # sales = min(actual, on_hand)
            sold = min(state[(loc, sku)]['on_hand'], actual)
            sold = round(sold, 2)
            unit_price = float(products.loc[products.SKU == sku, 'UNIT_PRICE'].iloc[0])
            otif = round(min(1.0, max(0.4, (sold / actual) if actual > 0 else 1.0) * np.random.uniform(0.92, 1.0)), 3)

            sales_rows.append({
                'LOCATION_ID': loc, 'SKU': sku, 'YEARWEEK': yw,
                'QTY_SOLD': sold, 'REVENUE': round(sold * unit_price, 2),
                'NUM_ORDERS': max(1, int(round(sold / max(1.0, np.random.uniform(2, 8))))),
                'OTIF_RATE': otif,
            })
            fcst_rows.append({
                'LOCATION_ID': loc, 'SKU': sku, 'YEARWEEK': yw,
                'FORECAST_QTY': forecast, 'FORECAST_VERSION': 'v1',
            })

            # consume on_hand
            state[(loc, sku)]['on_hand'] = max(0, state[(loc, sku)]['on_hand'] - sold)

            # reorder logic: if on_hand + on_order < safety_stock + 4*demand, order up to 8 weeks
            target = state[(loc, sku)]['safety_stock'] + 4 * d * seasonal * trend
            position = state[(loc, sku)]['on_hand'] + state[(loc, sku)]['on_order'] + state[(loc, sku)]['in_transit']
            if position < target:
                qty = round(target * 1.5 - position, 2)
                weekly_orders_to_replenish.append((loc, sku, qty))

        # -- generate POs for replenishment (sample to keep volume modest) --
        sample_size = min(len(weekly_orders_to_replenish), 60)
        for loc, sku, qty in random.sample(weekly_orders_to_replenish, sample_size):
            # find supplier: primary supplier for SKU
            sup_row = supplier_products_df[(supplier_products_df.SKU == sku) & (supplier_products_df.IS_PRIMARY)]
            if sup_row.empty: continue
            supplier_id = sup_row.SUPPLIER_ID.iloc[0]
            lead_days = int(sup_row.LEAD_TIME_DAYS.iloc[0])
            unit_price = float(sup_row.PRICE_PER_UNIT.iloc[0])

            due_idx = min(len(yearweeks) - 1, yw_to_idx[yw] + max(2, lead_days // 7))
            due_yw = yearweeks[due_idx]
            status = 'IN_TRANSIT' if due_yw > yw else 'RECEIVED'
            # disruption bumps lead time
            for e in active_disrupts:
                if e['supplier'] == supplier_id:
                    due_idx = min(len(yearweeks) - 1, due_idx + 4)
                    due_yw = yearweeks[due_idx]
                    status = 'DELAYED'

            received_qty = qty if status == 'RECEIVED' else 0.0
            po_rows.append({
                'PO_ID': f"PO{po_id:06d}", 'SUPPLIER_ID': supplier_id, 'SKU': sku,
                'LOCATION_ID': loc, 'ORDER_YEARWEEK': yw, 'DUE_YEARWEEK': due_yw,
                'ORDERED_QTY': qty, 'RECEIVED_QTY': received_qty,
                'STATUS': status, 'UNIT_PRICE': unit_price,
            })
            po_id += 1

            state[(loc, sku)]['on_order'] += qty
            pending_receipts.append((loc, sku, due_yw, qty))

            # generate a shipment from a plant to the DC for this PO (simplification)
            # pick a plant by region match if possible
            loc_region = geo[loc]['REGION']
            same_region_plants = [p for p in plants if geo[p]['REGION'] == loc_region]
            origin = random.choice(same_region_plants if same_region_plants else plants)
            lane = lanes[(lanes.ORIGIN_LOCATION_ID == origin) & (lanes.DESTINATION_LOCATION_ID == loc)]
            if lane.empty:
                # find a route via RDC
                continue
            l = lane.iloc[0]
            mode = l.MODE
            if red_sea_active and mode == 'Sea':
                mode = 'Air' if random.random() < 0.4 else 'Multimode'
            distance_km = float(l.DISTANCE_KM)
            cost = round(distance_km * dict((m, c) for m, _, c, _ in TRANSPORT_MODES)[mode] * qty + random.uniform(50, 500), 2)
            co2_factor = dict((m, f) for m, _, f in CO2_DATA).get(mode, 0.08)
            co2_kg = round(distance_km / 1000.0 * co2_factor * (float(products.loc[products.SKU == sku, 'WEIGHT_KG'].iloc[0]) * qty), 2)
            depart = yw
            arrive_idx = min(len(yearweeks) - 1, yw_to_idx[yw] + max(1, int(round(l.TRANSIT_TIME_DAYS / 7))))
            arrive = yearweeks[arrive_idx]
            planned_arrive = arrive
            ship_status = 'IN_TRANSIT'
            if status == 'RECEIVED':
                ship_status = 'DELIVERED'
            if status == 'DELAYED':
                arrive_idx = min(len(yearweeks) - 1, arrive_idx + 2)
                arrive = yearweeks[arrive_idx]
                ship_status = 'DELAYED'

            ship_rows.append({
                'SHIPMENT_ID': f"SHP{ship_id:06d}",
                'ORIGIN_LOCATION_ID': origin, 'DESTINATION_LOCATION_ID': loc,
                'SKU': sku, 'QTY': qty, 'MODE': mode,
                'DEPART_YEARWEEK': depart, 'ARRIVE_YEARWEEK': arrive,
                'PLANNED_ARRIVE_YEARWEEK': planned_arrive,
                'DISTANCE_KM': distance_km, 'COST': cost, 'CO2_KG': co2_kg,
                'STATUS': ship_status,
            })
            ship_id += 1
            state[(loc, sku)]['in_transit'] += qty

        # -- process receipts due this week --
        still_pending = []
        for (loc, sku, due_yw, qty) in pending_receipts:
            if due_yw == yw:
                state[(loc, sku)]['on_hand'] += qty
                state[(loc, sku)]['on_order'] = max(0, state[(loc, sku)]['on_order'] - qty)
                state[(loc, sku)]['in_transit'] = max(0, state[(loc, sku)]['in_transit'] - qty)
            elif due_yw > yw:
                still_pending.append((loc, sku, due_yw, qty))
        pending_receipts = still_pending

        # -- snapshot inventory for this week --
        for loc, sku in loc_sku:
            s = state[(loc, sku)]
            d = base_demand[(loc, sku)]
            dos = round((s['on_hand'] / d) * 7.0, 1) if d > 0 else None
            inv_rows.append({
                'LOCATION_ID': loc, 'SKU': sku, 'YEARWEEK': yw,
                'ON_HAND_QTY': round(s['on_hand'], 2),
                'SAFETY_STOCK_QTY': round(s['safety_stock'], 2),
                'ON_ORDER_QTY': round(s['on_order'], 2),
                'IN_TRANSIT_QTY': round(s['in_transit'], 2),
                'DOS_DAYS': dos,
            })

    return (
        pd.DataFrame(inv_rows),
        pd.DataFrame(fcst_rows),
        pd.DataFrame(sales_rows),
        pd.DataFrame(po_rows),
        pd.DataFrame(ship_rows),
        pd.DataFrame(disrupt_rows),
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def exec_ddl(conn):
    cur = conn.cursor()
    for stmt in [s.strip() for s in DDL.split(';') if s.strip()]:
        cur.execute(stmt)
    cur.close()


def load_table(conn, df: pd.DataFrame, table: str):
    # write_pandas requires uppercase identifier match
    success, nchunks, nrows, _ = write_pandas(conn, df, table, database=DB, schema=SCHEMA, auto_create_table=False, overwrite=False, quote_identifiers=False)
    print(f"  {table}: success={success} rows={nrows}")


if __name__ == '__main__':
    print(">>> Connecting to Snowflake...")
    conn = connect()
    print(">>> Executing DDL...")
    exec_ddl(conn)
    # Re-establish session DB/schema after CREATE
    conn.cursor().execute(f"USE DATABASE {DB}"); conn.cursor().execute(f"USE SCHEMA {SCHEMA}")

    print(">>> Generating reference data...")
    cal = gen_calendar()
    locs = gen_locations()
    sup = gen_suppliers()
    prods = gen_products()
    co2 = pd.DataFrame(CO2_DATA, columns=['MODE','UNIT','FACTOR'])
    tm = pd.DataFrame(TRANSPORT_MODES, columns=['MODE','AVG_SPEED_KMH','COST_PER_KM_PER_UNIT','RELIABILITY_SCORE'])
    lanes = gen_lanes(locs)
    bom = gen_bom(prods)
    supplier_products_df = gen_supplier_products(sup, prods)
    # expose as global so generators can read
    globals()['supplier_products_df'] = supplier_products_df

    print(">>> Generating weekly facts (this is the heavy bit)...")
    inv, fcst, sales, pos, ships, disr = gen_weekly_facts(cal, locs, prods, sup, lanes)

    print(">>> Loading dimensions...")
    load_table(conn, cal, 'CALENDAR')
    load_table(conn, locs, 'LOCATIONS')
    load_table(conn, prods.drop(columns=['_popularity'], errors='ignore'), 'PRODUCTS')
    load_table(conn, sup, 'SUPPLIERS')
    load_table(conn, co2, 'CO2_MATRIX')
    load_table(conn, tm, 'TRANSPORT_MODES')
    load_table(conn, lanes, 'LANES')
    load_table(conn, bom, 'BOM')
    load_table(conn, supplier_products_df, 'SUPPLIER_PRODUCTS')

    print(">>> Loading facts...")
    load_table(conn, inv, 'INVENTORY')
    load_table(conn, fcst, 'DEMAND_FORECAST')
    load_table(conn, sales, 'SALES_ACTUALS')
    load_table(conn, pos, 'PURCHASE_ORDERS')
    load_table(conn, ships, 'SHIPMENTS')
    load_table(conn, disr, 'DISRUPTIONS')

    print(">>> Done.")
    conn.close()
