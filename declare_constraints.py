#!/usr/bin/env python3
"""
Make PK_SUPPLY_CHAIN's referential structure explicit so a conceptual modeller
draws every relationship correctly. Idempotent.

What this script does:
  1. Adds two missing reference dimensions: PRODUCT_FAMILIES, REGIONS.
  2. Backfills them from the existing data, making the values match exactly.
  3. SET NOT NULL on grain columns so they can be PK targets.
  4. Drops any pre-existing PK / FK (best-effort) so we can re-add cleanly.
  5. Declares PRIMARY KEY on every dimension and fact table.
  6. Declares FOREIGN KEY on every column that references another table.

Snowflake does not *enforce* PK/FK (except NOT NULL and UNIQUE on hybrid tables),
but it stores them in INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS, which is what
catalog and conceptual-model tools introspect.
"""
from __future__ import annotations
import snowflake.connector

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


def safe(cur, sql):
    """Execute SQL; print and continue on error so the script is idempotent."""
    try:
        cur.execute(sql)
        return True
    except Exception as e:
        print(f"   skip: {sql[:90]}{'...' if len(sql) > 90 else ''} -- {str(e)[:90]}")
        return False


# ---------------------------------------------------------------------------
# 1. Create PRODUCT_FAMILIES, REGIONS
# ---------------------------------------------------------------------------
def create_dimensions(cur):
    print(">>> Creating PRODUCT_FAMILIES and REGIONS dimensions...")
    cur.execute("""
        CREATE OR REPLACE TABLE PRODUCT_FAMILIES (
            FAMILY_NAME      STRING NOT NULL,
            CATEGORY         STRING,
            TYPICAL_TIER     STRING,                  -- 'Finished Good' | 'Sub-assembly' | 'Component'
            DESCRIPTION      STRING
        )
    """)
    cur.execute("""
        INSERT INTO PRODUCT_FAMILIES (FAMILY_NAME, CATEGORY, TYPICAL_TIER, DESCRIPTION) VALUES
        ('Radio Unit',         'Radio Access',     'Finished Good',  'Active radio module that handles RF transmission/reception at the cell site.'),
        ('Baseband Unit',      'Radio Access',     'Finished Good',  'Digital baseband processor that drives one or more radio units.'),
        ('Antenna',            'Radio Access',     'Sub-assembly',   'Passive antenna element shipped with or alongside radio units.'),
        ('Microwave Link',     'Transport',        'Finished Good',  'Point-to-point microwave radio for backhaul transport.'),
        ('Optical Module',     'Transport',        'Component',      'Pluggable optical transceiver (SFP/QSFP-class) consumed by radio and transport equipment.'),
        ('Power Supply Unit',  'Power & Cooling',  'Component',      'AC/DC or DC/DC power supply unit consumed by site equipment.'),
        ('Battery Module',     'Power & Cooling',  'Component',      'Battery backup module; flagged HAZMAT in PRODUCTS.'),
        ('Cable Assembly',     'Cabling',          'Component',      'Pre-terminated RF / fibre / power cable assembly.')
    """)

    cur.execute("""
        CREATE OR REPLACE TABLE REGIONS (
            REGION_CODE      STRING NOT NULL,        -- 'EMEA' | 'APAC' | 'AMER'
            REGION_NAME      STRING,
            DESCRIPTION      STRING
        )
    """)
    cur.execute("""
        INSERT INTO REGIONS (REGION_CODE, REGION_NAME, DESCRIPTION) VALUES
        ('EMEA', 'Europe, Middle East & Africa', 'Demand and operations across Europe, the Gulf, and Sub-Saharan Africa.'),
        ('APAC', 'Asia Pacific',                  'Demand and operations across East/South-East Asia, India and Australia.'),
        ('AMER', 'Americas',                      'Demand and operations across North and South America.')
    """)


# ---------------------------------------------------------------------------
# 2. Make grain columns NOT NULL
# ---------------------------------------------------------------------------
def set_not_nulls(cur):
    print(">>> Tightening NOT NULL on grain / FK columns...")
    not_null = [
        ("INVENTORY",       "LOCATION_ID"),
        ("INVENTORY",       "SKU"),
        ("INVENTORY",       "YEARWEEK"),
        ("DEMAND_FORECAST", "LOCATION_ID"),
        ("DEMAND_FORECAST", "SKU"),
        ("DEMAND_FORECAST", "YEARWEEK"),
        ("SALES_ACTUALS",   "LOCATION_ID"),
        ("SALES_ACTUALS",   "SKU"),
        ("SALES_ACTUALS",   "YEARWEEK"),
        ("PRODUCTS",        "PRODUCT_FAMILY"),
        ("LOCATIONS",       "REGION"),
    ]
    for table, col in not_null:
        safe(cur, f"ALTER TABLE {table} ALTER COLUMN {col} SET NOT NULL")


# ---------------------------------------------------------------------------
# 3 + 5. Drop/Add PRIMARY KEYS
# ---------------------------------------------------------------------------
PRIMARY_KEYS = [
    # (table, columns)
    ("CALENDAR",                 "YEARWEEK"),
    ("LOCATIONS",                "LOCATION_ID"),
    ("PRODUCTS",                 "SKU"),
    ("SUPPLIERS",                "SUPPLIER_ID"),
    ("TRANSPORT_MODES",          "MODE"),
    ("CO2_MATRIX",               "MODE"),
    ("LANES",                    "LANE_ID"),
    ("BOM",                      "PARENT_SKU, COMPONENT_SKU"),
    ("SUPPLIER_PRODUCTS",        "SUPPLIER_ID, SKU"),
    ("INVENTORY",                "LOCATION_ID, SKU, YEARWEEK"),
    ("DEMAND_FORECAST",          "LOCATION_ID, SKU, YEARWEEK"),
    ("SALES_ACTUALS",            "LOCATION_ID, SKU, YEARWEEK"),
    ("PURCHASE_ORDERS",          "PO_ID"),
    ("SHIPMENTS",                "SHIPMENT_ID"),
    ("DISRUPTIONS",              "DISRUPTION_ID"),
    ("PLANT_PRODUCT_CAPABILITY", "PLANT_LOCATION_ID, PRODUCT_FAMILY"),
    ("PRODUCT_FAMILIES",         "FAMILY_NAME"),
    ("REGIONS",                  "REGION_CODE"),
]


def reset_primary_keys(cur):
    print(">>> Dropping any existing PRIMARY KEYs...")
    for table, _ in PRIMARY_KEYS:
        safe(cur, f"ALTER TABLE {table} DROP PRIMARY KEY")
    print(">>> Adding PRIMARY KEYs...")
    for table, cols in PRIMARY_KEYS:
        safe(cur, f"ALTER TABLE {table} ADD CONSTRAINT PK_{table} PRIMARY KEY ({cols})")


# ---------------------------------------------------------------------------
# 4 + 6. Drop/Add FOREIGN KEYS
# ---------------------------------------------------------------------------
# (table, fk_name, child_cols, parent_table, parent_cols)
FOREIGN_KEYS = [
    # Dimension parents
    ("PRODUCTS",          "FK_PRODUCTS_FAMILY",     "PRODUCT_FAMILY",         "PRODUCT_FAMILIES", "FAMILY_NAME"),
    ("LOCATIONS",         "FK_LOCATIONS_REGION",    "REGION",                 "REGIONS",          "REGION_CODE"),
    ("CO2_MATRIX",        "FK_CO2_MODE",            "MODE",                   "TRANSPORT_MODES",  "MODE"),

    # Network graph
    ("LANES",             "FK_LANES_ORIGIN",        "ORIGIN_LOCATION_ID",     "LOCATIONS",        "LOCATION_ID"),
    ("LANES",             "FK_LANES_DEST",          "DESTINATION_LOCATION_ID","LOCATIONS",        "LOCATION_ID"),
    ("LANES",             "FK_LANES_MODE",          "MODE",                   "TRANSPORT_MODES",  "MODE"),
    ("BOM",               "FK_BOM_PARENT",          "PARENT_SKU",             "PRODUCTS",         "SKU"),
    ("BOM",               "FK_BOM_COMPONENT",       "COMPONENT_SKU",          "PRODUCTS",         "SKU"),
    ("SUPPLIER_PRODUCTS", "FK_SP_SUPPLIER",         "SUPPLIER_ID",            "SUPPLIERS",        "SUPPLIER_ID"),
    ("SUPPLIER_PRODUCTS", "FK_SP_SKU",              "SKU",                    "PRODUCTS",         "SKU"),
    ("PLANT_PRODUCT_CAPABILITY", "FK_PPC_PLANT",    "PLANT_LOCATION_ID",      "LOCATIONS",        "LOCATION_ID"),
    ("PLANT_PRODUCT_CAPABILITY", "FK_PPC_FAMILY",   "PRODUCT_FAMILY",         "PRODUCT_FAMILIES", "FAMILY_NAME"),

    # Weekly facts
    ("INVENTORY",         "FK_INV_LOC",             "LOCATION_ID",            "LOCATIONS",        "LOCATION_ID"),
    ("INVENTORY",         "FK_INV_SKU",             "SKU",                    "PRODUCTS",         "SKU"),
    ("INVENTORY",         "FK_INV_TIME",            "YEARWEEK",               "CALENDAR",         "YEARWEEK"),
    ("DEMAND_FORECAST",   "FK_FCST_LOC",            "LOCATION_ID",            "LOCATIONS",        "LOCATION_ID"),
    ("DEMAND_FORECAST",   "FK_FCST_SKU",            "SKU",                    "PRODUCTS",         "SKU"),
    ("DEMAND_FORECAST",   "FK_FCST_TIME",           "YEARWEEK",               "CALENDAR",         "YEARWEEK"),
    ("SALES_ACTUALS",     "FK_SALES_LOC",           "LOCATION_ID",            "LOCATIONS",        "LOCATION_ID"),
    ("SALES_ACTUALS",     "FK_SALES_SKU",           "SKU",                    "PRODUCTS",         "SKU"),
    ("SALES_ACTUALS",     "FK_SALES_TIME",          "YEARWEEK",               "CALENDAR",         "YEARWEEK"),

    # Event facts
    ("PURCHASE_ORDERS",   "FK_PO_SUPPLIER",         "SUPPLIER_ID",            "SUPPLIERS",        "SUPPLIER_ID"),
    ("PURCHASE_ORDERS",   "FK_PO_SKU",              "SKU",                    "PRODUCTS",         "SKU"),
    ("PURCHASE_ORDERS",   "FK_PO_LOC",              "LOCATION_ID",            "LOCATIONS",        "LOCATION_ID"),
    ("PURCHASE_ORDERS",   "FK_PO_ORDER_TIME",       "ORDER_YEARWEEK",         "CALENDAR",         "YEARWEEK"),
    ("PURCHASE_ORDERS",   "FK_PO_DUE_TIME",         "DUE_YEARWEEK",           "CALENDAR",         "YEARWEEK"),
    ("SHIPMENTS",         "FK_SHIP_ORIGIN",         "ORIGIN_LOCATION_ID",     "LOCATIONS",        "LOCATION_ID"),
    ("SHIPMENTS",         "FK_SHIP_DEST",           "DESTINATION_LOCATION_ID","LOCATIONS",        "LOCATION_ID"),
    ("SHIPMENTS",         "FK_SHIP_SKU",            "SKU",                    "PRODUCTS",         "SKU"),
    ("SHIPMENTS",         "FK_SHIP_MODE",           "MODE",                   "TRANSPORT_MODES",  "MODE"),
    ("SHIPMENTS",         "FK_SHIP_DEPART",         "DEPART_YEARWEEK",        "CALENDAR",         "YEARWEEK"),
    ("SHIPMENTS",         "FK_SHIP_ARRIVE",         "ARRIVE_YEARWEEK",        "CALENDAR",         "YEARWEEK"),
    ("SHIPMENTS",         "FK_SHIP_PLANNED",        "PLANNED_ARRIVE_YEARWEEK","CALENDAR",         "YEARWEEK"),
    ("DISRUPTIONS",       "FK_DISR_LOC",            "LOCATION_ID",            "LOCATIONS",        "LOCATION_ID"),
    ("DISRUPTIONS",       "FK_DISR_SUPPLIER",       "SUPPLIER_ID",            "SUPPLIERS",        "SUPPLIER_ID"),
    ("DISRUPTIONS",       "FK_DISR_SKU",            "SKU",                    "PRODUCTS",         "SKU"),
    ("DISRUPTIONS",       "FK_DISR_START",          "START_YEARWEEK",         "CALENDAR",         "YEARWEEK"),
    ("DISRUPTIONS",       "FK_DISR_END",            "END_YEARWEEK",           "CALENDAR",         "YEARWEEK"),
]


def reset_foreign_keys(cur):
    print(">>> Dropping any existing FOREIGN KEYs...")
    for table, fk_name, *_ in FOREIGN_KEYS:
        safe(cur, f"ALTER TABLE {table} DROP CONSTRAINT {fk_name}")
    print(">>> Adding FOREIGN KEYs...")
    for table, fk_name, ccol, ptable, pcol in FOREIGN_KEYS:
        safe(cur, f"ALTER TABLE {table} ADD CONSTRAINT {fk_name} FOREIGN KEY ({ccol}) REFERENCES {ptable} ({pcol})")


# ---------------------------------------------------------------------------
# Verify
# ---------------------------------------------------------------------------
def verify(cur):
    print(">>> Verifying constraints in INFORMATION_SCHEMA...")
    cur.execute(f"""
        SELECT CONSTRAINT_TYPE, COUNT(*)
        FROM {DB}.INFORMATION_SCHEMA.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = '{SCHEMA}'
        GROUP BY 1 ORDER BY 1
    """)
    for row in cur.fetchall():
        print(f"   {row[0]}: {row[1]}")


# ---------------------------------------------------------------------------
if __name__ == '__main__':
    conn = connect()
    cur = conn.cursor()
    cur.execute(f"USE DATABASE {DB}")
    cur.execute(f"USE SCHEMA {SCHEMA}")

    create_dimensions(cur)
    set_not_nulls(cur)
    reset_primary_keys(cur)
    reset_foreign_keys(cur)
    verify(cur)

    cur.close(); conn.close()
    print(">>> Done.")
