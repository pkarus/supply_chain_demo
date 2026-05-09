#!/usr/bin/env python3
"""
Apply Snowflake-native metadata to PK_SUPPLY_CHAIN, then generate DATA_DICTIONARY.md
from the same source of truth so the doc and the database can't drift.

What gets written to Snowflake:
  - COMMENT ON DATABASE / SCHEMA / TABLE / COLUMN
  - Tags in PK_SUPPLY_CHAIN.META: DATA_DOMAIN, TABLE_ROLE, GRAIN, DEMO_AREA, OWNER, SENSITIVITY
  - Tag assignments on tables and selected columns

Re-runnable: tags use CREATE OR REPLACE, comments use ALTER ... SET COMMENT.
"""
from __future__ import annotations
import textwrap
import snowflake.connector

DB = "PK_SUPPLY_CHAIN"
SCHEMA = "PUBLIC"
META = "META"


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


# ---------------------------------------------------------------------------
# Tag definitions: (name -> [allowed values])
# ---------------------------------------------------------------------------
TAGS = {
    'DATA_DOMAIN': ['INVENTORY', 'DEMAND', 'SALES', 'SOURCING', 'NETWORK', 'TRANSPORT', 'RISK', 'TIME', 'PRODUCT', 'LOCATION'],
    'TABLE_ROLE':  ['DIMENSION', 'FACT', 'REFERENCE', 'NETWORK_GRAPH', 'EVENT'],
    'GRAIN':       ['WEEKLY', 'EVENT', 'STATIC'],
    'DEMO_AREA':   ['SC_CORE', 'SC_RISK', 'SC_NETWORK', 'SC_SUSTAINABILITY', 'SC_FINANCE'],
    'OWNER':       ['DEMO_TEAM'],
    'SENSITIVITY': ['PUBLIC', 'INTERNAL', 'CONFIDENTIAL'],
}

DB_COMMENT = (
    "Notional supply-chain demo dataset. Models a fictional telecom-equipment supply chain across plants, "
    "regional DCs, DCs, customers and tiered suppliers, with 156 weeks of weekly inventory, demand forecast, "
    "sales, POs, shipments, and named disruption events. No real-company data. Modelled after a generic "
    "ontology pattern (calendar, network edges, CO2 matrix, weekly inventory snapshots)."
)
SCHEMA_COMMENT = "Public, demo-ready supply-chain dataset. All tables joinable on LOCATION_ID / SKU / SUPPLIER_ID / YEARWEEK."
META_SCHEMA_COMMENT = "Holds tag definitions used to classify supply-chain demo objects (DATA_DOMAIN, TABLE_ROLE, GRAIN, DEMO_AREA, OWNER, SENSITIVITY)."


# ---------------------------------------------------------------------------
# Per-table metadata: comment, tags, columns -> (comment, tags?)
# ---------------------------------------------------------------------------
TABLES: dict = {
    # ---------------- TIME ----------------
    'CALENDAR': {
        'comment': 'Weekly time dimension covering 2023-W01..2025-W52. Use YEARWEEK as the canonical join key for all weekly facts (INVENTORY, DEMAND_FORECAST, SALES_ACTUALS, PURCHASE_ORDERS, SHIPMENTS).',
        'tags': {'DATA_DOMAIN': 'TIME', 'TABLE_ROLE': 'DIMENSION', 'GRAIN': 'WEEKLY', 'DEMO_AREA': 'SC_CORE', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'YEARWEEK':        ('Composite week key in YYYYWW form (e.g. 202405 = 2024 week 5). Primary join key for all weekly facts.', None),
            'YEAR':            ('4-digit calendar year.', None),
            'QUARTER':         ('Calendar quarter, 1-4.', None),
            'MONTH':           ('Calendar month, 1-12.', None),
            'WEEK_OF_YEAR':    ('Week number within the year, 1-52.', None),
            'WEEK_START_DATE': ('Date of the Monday that starts this week.', None),
            'YEARMONTH':       ('Roll-up label "YYYYMmm" (e.g. 2024M07). Useful for monthly aggregation.', None),
            'YEARQUARTER':     ('Roll-up label "YYYYQq" (e.g. 2024Q3).', None),
            'IS_HOLIDAY_WEEK': ('TRUE when the week contains a major holiday window (W01, W26, W52). Demo flag, not exhaustive.', None),
        },
    },

    # ---------------- PRODUCT_FAMILIES ----------------
    'PRODUCT_FAMILIES': {
        'comment': 'Reference dimension for the eight product families used by PRODUCTS and PLANT_PRODUCT_CAPABILITY. Exists so a conceptual modeller can draw an explicit Product -> Product Family edge instead of inferring it from a string column.',
        'tags': {'DATA_DOMAIN': 'PRODUCT', 'TABLE_ROLE': 'DIMENSION', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_CORE', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'FAMILY_NAME':  ('Primary key. Matches PRODUCTS.PRODUCT_FAMILY exactly. Eight values: Radio Unit, Baseband Unit, Antenna, Microwave Link, Optical Module, Power Supply Unit, Battery Module, Cable Assembly.', None),
            'CATEGORY':     ('Higher-level grouping (Radio Access, Transport, Power & Cooling, Cabling).', None),
            'TYPICAL_TIER': ('Finished Good | Sub-assembly | Component. Hint about where in the bill of materials this family typically sits.', None),
            'DESCRIPTION':  ('Free-text definition of the family for catalog tooling.', None),
        },
    },

    # ---------------- REGIONS ----------------
    'REGIONS': {
        'comment': 'Reference dimension for the three operational regions used by LOCATIONS. Makes Region a first-class entity so the conceptual model has an explicit Location -> Region edge.',
        'tags': {'DATA_DOMAIN': 'LOCATION', 'TABLE_ROLE': 'DIMENSION', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_NETWORK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'REGION_CODE': ('Primary key. EMEA | APAC | AMER. Joins to LOCATIONS.REGION.', None),
            'REGION_NAME': ('Long-form region name.', None),
            'DESCRIPTION': ('Free-text region description.', None),
        },
    },

    # ---------------- LOCATIONS ----------------
    'LOCATIONS': {
        'comment': 'Master list of nodes in the supply-chain network. TYPE distinguishes manufacturing PLANTs, regional DCs (RDC), distribution centres (DC), CUSTOMERs and SUPPLIER_SITEs. Joins to inventory/sales facts via LOCATION_ID, and to LANES as origin or destination. HOLDING_COST_RATE and FIXED_COST_PER_WEEK enable inventory-policy and facility-location optimisation.',
        'tags': {'DATA_DOMAIN': 'LOCATION', 'TABLE_ROLE': 'DIMENSION', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_NETWORK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'LOCATION_ID':         ('Stable code with TYPE_COUNTRY_CITY pattern (e.g. DC_DE_FRANKFURT, RDC_NL_ROTTERDAM). Primary key.', None),
            'NAME':                ('Human-readable site name. Notional, no real company.', None),
            'TYPE':                ('PLANT | RDC | DC | CUSTOMER | SUPPLIER_SITE. Drives flow direction in the network.', None),
            'COUNTRY':             ('ISO-style country name. Use for country-level roll-ups.', None),
            'REGION':              ('EMEA | APAC | AMER. Coarsest geographic grouping used in the demo.', None),
            'CITY':                ('City of the site.', None),
            'LAT':                 ('Latitude in decimal degrees, used to compute great-circle lane distances.', None),
            'LNG':                 ('Longitude in decimal degrees.', None),
            'CAPACITY_UNITS':      ('Approximate weekly throughput capacity in units. NULL for CUSTOMER nodes.', None),
            'HOLDING_COST_RATE':   ('Annual carrying-cost rate as a fraction of inventory value (e.g. 0.22 = 22% per year). Drives ON_HAND_QTY * UNIT_COST * HOLDING_COST_RATE * (weeks/52) holding cost in safety-stock and lot-size optimisation.', None),
            'FIXED_COST_PER_WEEK': ('Fixed weekly operating cost (USD) for plants/RDCs/DCs. Used as the open/close cost in DC-footprint MIPs. NULL for CUSTOMER nodes. Two EMEA DCs (Madrid, Stockholm) carry deliberately high fixed cost vs throughput as closure candidates.', None),
            'STORAGE_CAPACITY_M3': ('Physical storage capacity in cubic metres. Combine with PRODUCTS.VOLUME_M3 for volumetric capacity constraints in lot-size MIPs.', None),
        },
    },

    # ---------------- PRODUCTS ----------------
    'PRODUCTS': {
        'comment': 'Material master for finished goods and components. SKU is the join key to all fact tables. PRODUCT_FAMILY is the natural roll-up; CATEGORY groups families into Radio Access / Transport / Power & Cooling / Cabling.',
        'tags': {'DATA_DOMAIN': 'PRODUCT', 'TABLE_ROLE': 'DIMENSION', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_CORE', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'SKU':              ('Stock keeping unit, NW##### pattern. Primary key.', None),
            'PRODUCT_NAME':     ('Family + variant letter, e.g. "Radio Unit C".', None),
            'PRODUCT_FAMILY':   ('Engineering family: Radio Unit, Baseband Unit, Antenna, Microwave Link, Optical Module, Power Supply Unit, Battery Module, Cable Assembly.', None),
            'CATEGORY':         ('Higher-level grouping over families: Radio Access, Transport, Power & Cooling, Cabling.', None),
            'UNIT_COST':        ('Standard cost per unit in USD. Use to compute inventory value (ON_HAND_QTY * UNIT_COST) and COGS.', None),
            'UNIT_PRICE':       ('Standard list price per unit in USD. Drives revenue in SALES_ACTUALS.', None),
            'WEIGHT_KG':        ('Per-unit weight in kg. Used to compute shipment CO2 (CO2_KG = distance/1000 * factor * qty * weight).', None),
            'VOLUME_M3':        ('Per-unit volume in cubic metres.', None),
            'HAZMAT_FLAG':      ('TRUE for Battery Module SKUs; affects feasible transport modes in real-world routing.', None),
            'LIFECYCLE_STATUS': ('ACTIVE | NPI (new product introduction) | EOL (end-of-life). Filter ACTIVE for current demand demos; flag EOL with cover for write-off questions.', None),
        },
    },

    # ---------------- SUPPLIERS ----------------
    'SUPPLIERS': {
        'comment': 'Vendor master. TIER is sourcing tier (1=primary direct, 2/3=upstream). RISK_SCORE, ON_TIME_RATE, QUALITY_RATING and FINANCIAL_HEALTH together define a composite supplier-risk profile used by the SC_RISK demo questions. DISRUPTION_PROBABILITY_ANNUAL, RECOVERY_COST_MULTIPLIER and QUALIFICATION_COST_USD are the inputs to stochastic-sourcing and single-source-remediation optimisation models.',
        'tags': {'DATA_DOMAIN': 'SOURCING', 'TABLE_ROLE': 'DIMENSION', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_RISK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'INTERNAL'},
        'columns': {
            'SUPPLIER_ID':                   ('SUP_<COUNTRY>_<TAG> pattern. Primary key, FK from SUPPLIER_PRODUCTS, PURCHASE_ORDERS, DISRUPTIONS.', None),
            'NAME':                          ('Notional vendor name.', None),
            'COUNTRY':                       ('Country of the supplier headquarters / primary site.', None),
            'TIER':                          ('1 = direct supplier of finished components; 2/3 = upstream.', None),
            'RISK_SCORE':                    ('0..1 composite risk score; higher = riskier (geo, financial, single-source factors).', {'SENSITIVITY': 'INTERNAL'}),
            'PAYMENT_TERMS_DAYS':            ('Net payment terms in days, e.g. 30/45/60.', None),
            'ON_TIME_RATE':                  ('Historical on-time delivery rate, 0..1.', None),
            'QUALITY_RATING':                ('Vendor quality scorecard, 0..5.', None),
            'FINANCIAL_HEALTH':              ('STRONG | NEUTRAL | WEAK. Demo proxy for credit risk.', {'SENSITIVITY': 'CONFIDENTIAL'}),
            'DISRUPTION_PROBABILITY_ANNUAL': ('Annual probability that the supplier suffers a material disruption, 0..0.45. Derived from RISK_SCORE + financial health. Use as scenario probability in two-stage stochastic-sourcing models.', {'SENSITIVITY': 'INTERNAL'}),
            'RECOVERY_COST_MULTIPLIER':      ('During a disruption, spot-buy unit price = PRICE_PER_UNIT * RECOVERY_COST_MULTIPLIER. Scales with risk (~1.2 for STRONG suppliers, ~1.7 for HIGH risk).', None),
            'QUALIFICATION_COST_USD':        ('One-time cost (USD) to qualify a backup of this supplier. Used as the per-supplier cost in single-source-remediation knapsacks.', None),
        },
    },

    # ---------------- CO2_MATRIX ----------------
    'CO2_MATRIX': {
        'comment': 'CO2 emission factors per transport mode. FACTOR is kg CO2 per (distance_km/1000) per unit-of-weight; multiply by distance/1000 * shipment weight to estimate CO2_KG. Same shape as the original ontology table for compatibility.',
        'tags': {'DATA_DOMAIN': 'TRANSPORT', 'TABLE_ROLE': 'REFERENCE', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_SUSTAINABILITY', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'MODE':   ('Transport mode label (Truck, Sea, Air, Rail, Multimode, Courier). Joins to SHIPMENTS.MODE and TRANSPORT_MODES.MODE.', None),
            'UNIT':   ('Unit basis for FACTOR; constant "distance_km/1000" in the demo.', None),
            'FACTOR': ('CO2 factor (kg CO2 per unit-distance-per-weight). Air ~0.65 vs Sea ~0.017 illustrates the cost/CO2 trade-off.', None),
        },
    },

    # ---------------- TRANSPORT_MODES ----------------
    'TRANSPORT_MODES': {
        'comment': 'Operational characteristics of each transport mode: typical speed, variable cost per km per unit, and a 0..1 reliability score. Pair with CO2_MATRIX to do cost / CO2 / speed trade-offs. EXPEDITE_PREMIUM_VS_SEA gives the cost ratio used in expediting-knapsack and disruption-recourse models.',
        'tags': {'DATA_DOMAIN': 'TRANSPORT', 'TABLE_ROLE': 'REFERENCE', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_NETWORK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'MODE':                    ('Transport mode label, joins to CO2_MATRIX, LANES.MODE, SHIPMENTS.MODE.', None),
            'AVG_SPEED_KMH':           ('Average door-to-door speed in km/h. Used to compute transit time = distance/speed.', None),
            'COST_PER_KM_PER_UNIT':    ('Variable cost per km per unit shipped, USD.', None),
            'RELIABILITY_SCORE':       ('0..1, higher = more reliable. Useful for risk-weighted lane scoring.', None),
            'EXPEDITE_PREMIUM_VS_SEA': ('Cost premium relative to Sea (Sea=1.0, Truck=3.0, Air=12.0, Courier=8.0). Use to estimate expedite cost = base_cost * EXPEDITE_PREMIUM_VS_SEA in knapsack-style expediting decisions.', None),
        },
    },

    # ---------------- LANES ----------------
    'LANES': {
        'comment': 'Directed network edges between LOCATIONS — the supply chain graph. Each lane has a fixed mode, distance, transit time, per-unit cost and weekly throughput cap. PLANT->RDC->DC->CUSTOMER is the typical flow plus intra-region DC<->DC arcs (LANE_ID prefix LDD) for transshipment problems. A deliberately wasteful Air lane (LWASTE01) pairs with a Truck alternative (LALT01) to make the mode-choice optimisation concrete.',
        'tags': {'DATA_DOMAIN': 'NETWORK', 'TABLE_ROLE': 'NETWORK_GRAPH', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_NETWORK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'LANE_ID':                       ('Synthetic lane key. Prefixes: L = standard plant/RDC/DC/customer arcs, LDD = DC<->DC, LWASTE/LALT = pedagogical mode-choice example.', None),
            'ORIGIN_LOCATION_ID':            ('Source LOCATIONS.LOCATION_ID.', None),
            'DESTINATION_LOCATION_ID':       ('Destination LOCATIONS.LOCATION_ID.', None),
            'MODE':                          ('Single transport mode for the lane (joins TRANSPORT_MODES, CO2_MATRIX).', None),
            'DISTANCE_KM':                   ('Great-circle (haversine) distance between origin and destination in km.', None),
            'TRANSIT_TIME_DAYS':             ('Planned end-to-end transit time in days, including handling buffer.', None),
            'LANE_COST_PER_UNIT':            ('Average cost per unit shipped on this lane in USD.', None),
            'MAX_THROUGHPUT_UNITS_PER_WEEK': ('Weekly capacity of the lane in units. Becomes the binding constraint in capacitated min-cost-flow models. Scales with the smaller endpoint capacity and mode (Air ~6%, Sea ~30%).', None),
        },
    },

    # ---------------- BOM ----------------
    'BOM': {
        'comment': 'Bill of materials. Parent SKUs (Radio Unit, Baseband Unit, Microwave Link) consume component SKUs (Optical Module, PSU, Battery, Cable, Antenna). Use to do BOM explosions, e.g. "if supplier X is down, which finished goods are exposed?"',
        'tags': {'DATA_DOMAIN': 'PRODUCT', 'TABLE_ROLE': 'NETWORK_GRAPH', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_RISK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'PARENT_SKU':       ('Finished/sub-assembly SKU.', None),
            'COMPONENT_SKU':    ('Component SKU consumed by PARENT_SKU.', None),
            'QTY_PER_ASSEMBLY': ('Quantity of COMPONENT_SKU required to build one PARENT_SKU.', None),
        },
    },

    # ---------------- SUPPLIER_PRODUCTS ----------------
    'SUPPLIER_PRODUCTS': {
        'comment': 'Sourcing relationships. Each SKU has one IS_PRIMARY=TRUE row and may have a secondary supplier. Use to find single-source SKUs (the most common SC_RISK question). One Battery Module SKU (NW00041) is deliberately sole-sourced via SUP_ZA_GAUTENGFAB (HIGH risk, WEAK financial health) so the remediation knapsack has an obvious top-pick.',
        'tags': {'DATA_DOMAIN': 'SOURCING', 'TABLE_ROLE': 'NETWORK_GRAPH', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_RISK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'INTERNAL'},
        'columns': {
            'SUPPLIER_ID':       ('FK to SUPPLIERS.SUPPLIER_ID.', None),
            'SKU':                ('FK to PRODUCTS.SKU.', None),
            'LEAD_TIME_DAYS':    ('Quoted manufacturing + transit lead time in days from this supplier.', None),
            'MOQ':               ('Minimum order quantity.', None),
            'PRICE_PER_UNIT':    ('Negotiated price from this supplier in USD.', None),
            'IS_PRIMARY':        ('TRUE for the default supplier of this SKU. SKUs with no FALSE row are single-sourced.', None),
            'ORDERING_COST_USD': ('Fixed cost per PO placed with this supplier (setup, paperwork, QA). Drives the trade-off between large/infrequent and small/frequent batches in lot-size optimisation.', None),
        },
    },

    # ---------------- INVENTORY ----------------
    'INVENTORY': {
        'comment': 'Weekly inventory snapshot per (LOCATION_ID, SKU, YEARWEEK). 94k+ rows: 156 weeks x ~600 (location, SKU) pairs. ON_HAND_QTY is end-of-week. Use DOS_DAYS for stock-out risk; compare ON_HAND_QTY to SAFETY_STOCK_QTY for breach detection.',
        'tags': {'DATA_DOMAIN': 'INVENTORY', 'TABLE_ROLE': 'FACT', 'GRAIN': 'WEEKLY', 'DEMO_AREA': 'SC_CORE', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'LOCATION_ID':      ('Stocking node (DC/RDC). FK to LOCATIONS.', None),
            'SKU':              ('FK to PRODUCTS.', None),
            'YEARWEEK':         ('Snapshot week. FK to CALENDAR.', None),
            'ON_HAND_QTY':      ('Physical stock on hand at end of week, units.', None),
            'SAFETY_STOCK_QTY': ('Target safety stock for this (loc, sku). Threshold for stock-out risk alerts.', None),
            'ON_ORDER_QTY':     ('Open PO quantity not yet shipped.', None),
            'IN_TRANSIT_QTY':   ('Quantity shipped but not yet received.', None),
            'DOS_DAYS':         ('Days of supply = ON_HAND_QTY / weekly demand * 7. NULL if no demand baseline.', None),
        },
    },

    # ---------------- DEMAND_FORECAST ----------------
    'DEMAND_FORECAST': {
        'comment': 'Weekly statistical forecast per (LOCATION_ID, SKU, YEARWEEK). FORECAST_VERSION pins the model run; use FORECAST_QTY vs SALES_ACTUALS.QTY_SOLD for accuracy / bias.',
        'tags': {'DATA_DOMAIN': 'DEMAND', 'TABLE_ROLE': 'FACT', 'GRAIN': 'WEEKLY', 'DEMO_AREA': 'SC_CORE', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'INTERNAL'},
        'columns': {
            'LOCATION_ID':      ('Stocking/serving node.', None),
            'SKU':              ('FK to PRODUCTS.', None),
            'YEARWEEK':         ('Forecast target week.', None),
            'FORECAST_QTY':     ('Predicted units to be sold/consumed at LOCATION_ID for SKU in YEARWEEK.', None),
            'FORECAST_VERSION': ('Model version label. Currently a single "v1" version in the demo.', None),
        },
    },

    # ---------------- SALES_ACTUALS ----------------
    'SALES_ACTUALS': {
        'comment': 'Realised weekly sales per (LOCATION_ID, SKU, YEARWEEK). QTY_SOLD is min(actual demand, ON_HAND_QTY) so disruptions show up as a sold/forecast gap. OTIF_RATE is service level on the orders that did go through.',
        'tags': {'DATA_DOMAIN': 'SALES', 'TABLE_ROLE': 'FACT', 'GRAIN': 'WEEKLY', 'DEMO_AREA': 'SC_FINANCE', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'CONFIDENTIAL'},
        'columns': {
            'LOCATION_ID': ('Selling DC.', None),
            'SKU':         ('FK to PRODUCTS.', None),
            'YEARWEEK':    ('Sales week.', None),
            'QTY_SOLD':    ('Units shipped to customer in the week.', None),
            'REVENUE':     ('USD revenue = QTY_SOLD * UNIT_PRICE.', {'SENSITIVITY': 'CONFIDENTIAL'}),
            'NUM_ORDERS':  ('Approximate number of customer orders behind QTY_SOLD.', None),
            'OTIF_RATE':   ('On-Time-In-Full service-level rate, 0..1, on this (loc, sku, week).', None),
        },
    },

    # ---------------- PURCHASE_ORDERS ----------------
    'PURCHASE_ORDERS': {
        'comment': 'PO life-cycle facts. STATUS in {RECEIVED, IN_TRANSIT, DELAYED}. ORDER_YEARWEEK and DUE_YEARWEEK frame promised lead time; disruptions on the supplier push DUE_YEARWEEK out and flip STATUS to DELAYED.',
        'tags': {'DATA_DOMAIN': 'SOURCING', 'TABLE_ROLE': 'FACT', 'GRAIN': 'EVENT', 'DEMO_AREA': 'SC_RISK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'INTERNAL'},
        'columns': {
            'PO_ID':          ('Purchase order id.', None),
            'SUPPLIER_ID':    ('FK to SUPPLIERS.', None),
            'SKU':            ('FK to PRODUCTS.', None),
            'LOCATION_ID':    ('Receiving location (DC/RDC).', None),
            'ORDER_YEARWEEK': ('Week the PO was placed.', None),
            'DUE_YEARWEEK':   ('Promised receipt week.', None),
            'ORDERED_QTY':    ('Quantity ordered.', None),
            'RECEIVED_QTY':   ('Quantity actually received (= ORDERED_QTY when STATUS = RECEIVED).', None),
            'STATUS':         ('RECEIVED | IN_TRANSIT | DELAYED.', None),
            'UNIT_PRICE':     ('Negotiated unit price for this PO.', None),
        },
    },

    # ---------------- SHIPMENTS ----------------
    'SHIPMENTS': {
        'comment': 'Physical move events between LOCATIONS. Carries SKU + qty along a lane (origin->destination, mode), with planned vs actual arrival weeks, computed COST and CO2_KG. STATUS rolls up to OTD; ARRIVE_YEARWEEK - PLANNED_ARRIVE_YEARWEEK is the lateness in weeks.',
        'tags': {'DATA_DOMAIN': 'TRANSPORT', 'TABLE_ROLE': 'FACT', 'GRAIN': 'EVENT', 'DEMO_AREA': 'SC_NETWORK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'PUBLIC'},
        'columns': {
            'SHIPMENT_ID':             ('Shipment id.', None),
            'ORIGIN_LOCATION_ID':      ('Sending node.', None),
            'DESTINATION_LOCATION_ID': ('Receiving node.', None),
            'SKU':                     ('FK to PRODUCTS.', None),
            'QTY':                     ('Units shipped.', None),
            'MODE':                    ('Transport mode, may differ from the lane default during disruptions (e.g. Sea -> Air during Red Sea event).', None),
            'DEPART_YEARWEEK':         ('Week the shipment departed.', None),
            'ARRIVE_YEARWEEK':         ('Actual arrival week.', None),
            'PLANNED_ARRIVE_YEARWEEK': ('Originally planned arrival week. Lateness = ARRIVE - PLANNED.', None),
            'DISTANCE_KM':             ('Travelled distance in km.', None),
            'COST':                    ('Total transport cost in USD.', None),
            'CO2_KG':                  ('Computed kg CO2 = DISTANCE_KM/1000 * CO2_MATRIX.FACTOR * QTY * PRODUCTS.WEIGHT_KG.', None),
            'STATUS':                  ('IN_TRANSIT | DELIVERED | DELAYED.', None),
        },
    },

    # ---------------- PLANT_PRODUCT_CAPABILITY ----------------
    'PLANT_PRODUCT_CAPABILITY': {
        'comment': 'Production-side capability matrix: which PLANT can build which PRODUCT_FAMILY, at what weekly capacity, unit cost and capability rating. Battery Module is intentionally a single-plant capability (PLT_MX_GUADALAJARA) — production-side single-point-of-failure that pairs nicely with the supply-side Battery sole-source story. Inputs to the master-production-schedule MIP.',
        'tags': {'DATA_DOMAIN': 'PRODUCT', 'TABLE_ROLE': 'NETWORK_GRAPH', 'GRAIN': 'STATIC', 'DEMO_AREA': 'SC_RISK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'INTERNAL'},
        'columns': {
            'PLANT_LOCATION_ID':       ('FK to LOCATIONS.LOCATION_ID, restricted to TYPE = PLANT.', None),
            'PRODUCT_FAMILY':          ('FK to PRODUCTS.PRODUCT_FAMILY. Capability is at the family level, not per SKU.', None),
            'CAPACITY_UNITS_PER_WEEK': ('Weekly build capacity for this plant/family combo in units. Becomes the supply-side capacity constraint in MPS.', None),
            'UNIT_PRODUCTION_COST':    ('Cost (USD) to produce one unit of any SKU in this family at this plant. Differs across plants — Suzhou is the lowest-cost source for Optical/Radio; Frankfurt is the highest-cost premium source.', None),
            'CAPABILITY_RATING':       ('0..1 yield/quality rating for this plant on this family. Use as a multiplier on effective output if the model needs to consider yield.', None),
            'COMMENT':                 ('Free-text note on the capability.', None),
        },
    },

    # ---------------- DISRUPTIONS ----------------
    'DISRUPTIONS': {
        'comment': 'Named disruption events that bend the operational facts. Effects are wired in: supplier-level events delay POs, location-level events depress sales at affected DCs, the Red Sea geopolitical event re-routes Sea shipments to Air/Multimode. Use as the join key when telling disruption stories.',
        'tags': {'DATA_DOMAIN': 'RISK', 'TABLE_ROLE': 'EVENT', 'GRAIN': 'EVENT', 'DEMO_AREA': 'SC_RISK', 'OWNER': 'DEMO_TEAM', 'SENSITIVITY': 'INTERNAL'},
        'columns': {
            'DISRUPTION_ID':  ('Event id; the same logical event can produce multiple rows (one per affected location/SKU/supplier).', None),
            'LOCATION_ID':    ('Affected location, NULL if event is global or supplier-driven.', None),
            'SUPPLIER_ID':    ('Affected supplier, NULL if event is location-driven.', None),
            'SKU':            ('Affected SKU, NULL if event is location- or supplier-driven across many SKUs.', None),
            'START_YEARWEEK': ('First week of impact.', None),
            'END_YEARWEEK':   ('Last week of impact.', None),
            'TYPE':           ('weather | port_strike | geopolitical | quality | capacity.', None),
            'SEVERITY':       ('LOW | MEDIUM | HIGH.', None),
            'IMPACT_QTY':     ('Optional quantitative impact (units lost). NULL when impact is captured implicitly via downstream facts.', None),
            'DESCRIPTION':    ('Free-text scenario name (e.g. "Suzhou semiconductor shortage", "Red Sea shipping risk").', None),
        },
    },
}


# ---------------------------------------------------------------------------
# Apply metadata to Snowflake
# ---------------------------------------------------------------------------

def q(s: str) -> str:
    """Escape single quotes for SQL string literal."""
    return s.replace("'", "''")


def apply_metadata(conn):
    cur = conn.cursor()

    print(">>> Creating META schema and tags...")
    cur.execute(f"USE DATABASE {DB}")
    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {META}")
    cur.execute(f"COMMENT ON SCHEMA {DB}.{META} IS '{q(META_SCHEMA_COMMENT)}'")

    for tag, allowed in TAGS.items():
        # CREATE OR REPLACE TAG to make this idempotent
        allowed_list = ", ".join(f"'{a}'" for a in allowed)
        cur.execute(f"CREATE OR REPLACE TAG {DB}.{META}.{tag} ALLOWED_VALUES {allowed_list} COMMENT = '{q(f'Demo classification tag: {tag}')}'")

    print(">>> Setting database/schema comments...")
    cur.execute(f"COMMENT ON DATABASE {DB} IS '{q(DB_COMMENT)}'")
    cur.execute(f"COMMENT ON SCHEMA {DB}.{SCHEMA} IS '{q(SCHEMA_COMMENT)}'")

    cur.execute(f"USE SCHEMA {DB}.{SCHEMA}")

    for table, meta in TABLES.items():
        print(f">>> {table}")
        cur.execute(f"ALTER TABLE {table} SET COMMENT = '{q(meta['comment'])}'")
        # Apply table-level tags
        for tag, value in meta['tags'].items():
            cur.execute(f"ALTER TABLE {table} SET TAG {DB}.{META}.{tag} = '{value}'")
        # Column-level comments and tag overrides
        for col, (col_comment, col_tags) in meta['columns'].items():
            cur.execute(f"ALTER TABLE {table} MODIFY COLUMN {col} COMMENT '{q(col_comment)}'")
            if col_tags:
                for tag, value in col_tags.items():
                    cur.execute(f"ALTER TABLE {table} MODIFY COLUMN {col} SET TAG {DB}.{META}.{tag} = '{value}'")

    cur.close()


# ---------------------------------------------------------------------------
# Get row counts for the doc
# ---------------------------------------------------------------------------

def get_row_counts(conn):
    cur = conn.cursor()
    counts = {}
    for table in TABLES.keys():
        cur.execute(f"SELECT COUNT(*) FROM {DB}.{SCHEMA}.{table}")
        counts[table] = cur.fetchone()[0]
    cur.close()
    return counts


# ---------------------------------------------------------------------------
# Generate DATA_DICTIONARY.md
# ---------------------------------------------------------------------------

DOMAIN_GROUPS = [
    ('Time',          ['CALENDAR']),
    ('Network nodes', ['LOCATIONS', 'REGIONS', 'PRODUCTS', 'PRODUCT_FAMILIES', 'SUPPLIERS']),
    ('Reference',     ['CO2_MATRIX', 'TRANSPORT_MODES']),
    ('Network graph', ['LANES', 'BOM', 'SUPPLIER_PRODUCTS', 'PLANT_PRODUCT_CAPABILITY']),
    ('Weekly facts',  ['INVENTORY', 'DEMAND_FORECAST', 'SALES_ACTUALS']),
    ('Event facts',   ['PURCHASE_ORDERS', 'SHIPMENTS', 'DISRUPTIONS']),
]


def render_md(counts: dict) -> str:
    L = []
    L.append("# PK_SUPPLY_CHAIN — Data Dictionary")
    L.append("")
    L.append(f"_Generated from `annotate_and_doc.py`. Run that script to refresh both Snowflake metadata and this document together._")
    L.append("")
    L.append("## Overview")
    L.append("")
    L.append(DB_COMMENT)
    L.append("")
    L.append(f"- **Database**: `{DB}`")
    L.append(f"- **Schema (data)**: `{SCHEMA}` — {SCHEMA_COMMENT}")
    L.append(f"- **Schema (metadata)**: `{META}` — {META_SCHEMA_COMMENT}")
    L.append("- **Time range**: 2023-W01 → 2025-W52 (156 weeks)")
    L.append("- **Geography**: EMEA, APAC, AMER")
    L.append("- **Universe**: 5 plants, 4 RDCs, 14 DCs, 8 customer accounts, 25 tiered suppliers, 50 SKUs across 8 product families")
    L.append("")
    L.append("### Snowflake-native metadata applied")
    L.append("Every object in this database has been annotated with:")
    L.append("- `COMMENT` on database, schemas, tables and individual columns (queryable from `INFORMATION_SCHEMA` / `SHOW`).")
    L.append("- Tags in `PK_SUPPLY_CHAIN.META`:")
    for tag, allowed in TAGS.items():
        L.append(f"  - **`{tag}`** — `{', '.join(allowed)}`")
    L.append("")
    L.append("Read all comments + tags back from Snowflake with:")
    L.append("```sql")
    L.append("-- Table comments")
    L.append("SELECT TABLE_NAME, COMMENT FROM PK_SUPPLY_CHAIN.INFORMATION_SCHEMA.TABLES")
    L.append("WHERE TABLE_SCHEMA = 'PUBLIC';")
    L.append("")
    L.append("-- Column comments")
    L.append("SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, COMMENT")
    L.append("FROM PK_SUPPLY_CHAIN.INFORMATION_SCHEMA.COLUMNS")
    L.append("WHERE TABLE_SCHEMA = 'PUBLIC' ORDER BY TABLE_NAME, ORDINAL_POSITION;")
    L.append("")
    L.append("-- Tag references on objects")
    L.append("SELECT * FROM SNOWFLAKE.ACCOUNT_USAGE.TAG_REFERENCES")
    L.append("WHERE OBJECT_DATABASE = 'PK_SUPPLY_CHAIN';")
    L.append("```")
    L.append("")
    L.append("## Entity-relationship map")
    L.append("")
    L.append("```")
    L.append("                            CALENDAR (yearweek)")
    L.append("                                 |")
    L.append("                                 |  joined to every weekly fact")
    L.append("                                 v")
    L.append("  LOCATIONS  -- LANES -->  LOCATIONS")
    L.append("       |                       ^")
    L.append("       |                       |")
    L.append("       v                       |")
    L.append("  INVENTORY   DEMAND_FORECAST  SALES_ACTUALS   <-- (location_id, sku, yearweek)")
    L.append("                                  ^")
    L.append("                                  |")
    L.append("  SUPPLIERS -- SUPPLIER_PRODUCTS -- PRODUCTS  -- BOM (parent/component)")
    L.append("       |                              ^")
    L.append("       v                              |")
    L.append("  PURCHASE_ORDERS  -->  SHIPMENTS  ---+")
    L.append("       ^                  ^")
    L.append("       |                  |  CO2_MATRIX, TRANSPORT_MODES (per MODE)")
    L.append("       +--- DISRUPTIONS --+")
    L.append("```")
    L.append("")
    L.append("## Table summary")
    L.append("")
    L.append("| Table | Rows | Role | Domain | Grain | Demo area |")
    L.append("|---|---:|---|---|---|---|")
    for table, meta in TABLES.items():
        t = meta['tags']
        L.append(f"| `{table}` | {counts.get(table, '?'):,} | {t['TABLE_ROLE']} | {t['DATA_DOMAIN']} | {t['GRAIN']} | {t['DEMO_AREA']} |")
    L.append("")

    for group_name, group_tables in DOMAIN_GROUPS:
        L.append(f"## {group_name}")
        L.append("")
        for table in group_tables:
            meta = TABLES[table]
            L.append(f"### `{table}` ({counts.get(table, '?'):,} rows)")
            L.append("")
            L.append(meta['comment'])
            L.append("")
            tag_str = ', '.join(f"`{k}`={v}" for k, v in meta['tags'].items())
            L.append(f"**Tags:** {tag_str}")
            L.append("")
            L.append("| Column | Description |")
            L.append("|---|---|")
            for col, (cc, ct) in meta['columns'].items():
                tag_note = ''
                if ct:
                    tag_note = ' _(' + ', '.join(f'`{k}`={v}' for k, v in ct.items()) + ')_'
                L.append(f"| `{col}` | {cc}{tag_note} |")
            L.append("")

    L.append("## Conventions")
    L.append("")
    L.append("- **YEARWEEK** is the canonical time key everywhere weekly facts appear; format `YYYYWW`.")
    L.append("- **All currency** is USD.")
    L.append("- **All distances** are km, **weights** kg, **volumes** m³.")
    L.append("- **CO2** is computed at shipment time as `DISTANCE_KM / 1000 * CO2_MATRIX.FACTOR * QTY * PRODUCTS.WEIGHT_KG`.")
    L.append("- **DOS_DAYS** is computed against the (loc, sku) demand baseline used by the generator, not against the realised SALES_ACTUALS.")
    L.append("")
    L.append("## How disruptions are wired in")
    L.append("")
    L.append("Each row in `DISRUPTIONS` corresponds to a real perturbation in the operational facts:")
    L.append("")
    L.append("| Disruption | Window | Visible in |")
    L.append("|---|---|---|")
    L.append("| Tropical storm in Asia | 2023-W20..24 | Reduced SALES_ACTUALS at DC_JP_TOKYO, DC_KR_SEOUL |")
    L.append("| Optical module yield drop (SUP_US_OPTILINK) | 2023-W36..40 | Affected Optical SKUs |")
    L.append("| Red Sea shipping risk | 2023-W45 .. 2024-W02 | SHIPMENTS that would have used `Sea` re-routed to `Air`/`Multimode` (cost ↑, CO2 ↑) |")
    L.append("| Texas winter storm | 2024-W05..07 | Service degradation at RDC_US_DALLAS |")
    L.append("| Rotterdam port strike | 2024-W10..13 | OTIF drop at customer-serving DCs supplied via RDC_NL_ROTTERDAM |")
    L.append("| Battery defect recall | 2024-W28..32 | Battery Module SKUs flagged in DISRUPTIONS |")
    L.append("| Suzhou semiconductor shortage | 2025-W08..18 | PURCHASE_ORDERS from SUP_TW_SILICONFAB get DUE_YEARWEEK pushed out and STATUS = DELAYED |")
    L.append("")
    L.append("## Declared keys & relationships")
    L.append("")
    L.append("Every table has a declared `PRIMARY KEY`, and every reference between tables is declared as a `FOREIGN KEY` so conceptual-model and catalog tools draw the relationships without guessing. Snowflake does not enforce these (except `NOT NULL` / `UNIQUE` on hybrid tables) but they are stored in `INFORMATION_SCHEMA` and read by every introspecting tool.")
    L.append("")
    L.append("Read the structure with:")
    L.append("```sql")
    L.append("SELECT * FROM PK_SUPPLY_CHAIN.INFORMATION_SCHEMA.TABLE_CONSTRAINTS")
    L.append("WHERE CONSTRAINT_SCHEMA = 'PUBLIC' ORDER BY TABLE_NAME, CONSTRAINT_TYPE;")
    L.append("```")
    L.append("")
    L.append("Notable relationships a conceptual modeller will now see:")
    L.append("- `INVENTORY (LOCATION_ID, SKU, YEARWEEK)` -> `LOCATIONS`, `PRODUCTS`, `CALENDAR`")
    L.append("- `DEMAND_FORECAST` and `SALES_ACTUALS` share the same grain as `INVENTORY` and FK to the same three dimensions")
    L.append("- `BOM (PARENT_SKU, COMPONENT_SKU)` is a self-recursive relationship on `PRODUCTS` (two FKs)")
    L.append("- `LANES (ORIGIN, DESTINATION, MODE)` is a self-recursive relationship on `LOCATIONS` plus FK to `TRANSPORT_MODES`")
    L.append("- `SHIPMENTS` carries 7 FKs (origin, destination, sku, mode, depart/arrive/planned weeks)")
    L.append("- `DISRUPTIONS` carries 5 nullable FKs (location, supplier, sku, start, end) — null means \"event scoped above this entity\"")
    L.append("- `PRODUCTS` -> `PRODUCT_FAMILIES`; `LOCATIONS` -> `REGIONS`; `CO2_MATRIX` -> `TRANSPORT_MODES`")
    L.append("")
    L.append("## Optimisation playbook")
    L.append("")
    L.append("Each row points an optimisation question at the columns / tables that supply its inputs, and at the rows in this dataset that make the answer non-trivial.")
    L.append("")
    L.append("| # | Problem | Class | Decisions | Objective | Key inputs | Engineered \"right answer\" in this data |")
    L.append("|---|---|---|---|---|---|---|")
    L.append("| 1a | Min-cost transportation, single SKU, single week | LP (transportation) | flow per LANE | min Σ x · LANE_COST_PER_UNIT | LANES, LOCATIONS.CAPACITY_UNITS, DEMAND_FORECAST | 84+30 base lanes + 28 DC<->DC arcs give a non-trivial graph |")
    L.append("| 1b | Multi-commodity min-cost flow | LP / MCMCF | flow per (sku, lane) | min Σ x · cost | LANES.MAX_THROUGHPUT_UNITS_PER_WEEK, LOCATIONS.CAPACITY_UNITS | Plant capacities binding when 50 SKUs share PLT_DE_FRANKFURT |")
    L.append("| 1c | Cost vs CO2 Pareto routing | LP (multi-objective) | flow per lane | α·cost + (1−α)·CO2 | CO2_MATRIX.FACTOR, PRODUCTS.WEIGHT_KG, LANES | Air lanes are 38× the CO2 of Sea — frontier shifts visibly |")
    L.append("| 1d | Mode choice with reliability floor | MIP | mode per used lane | min cost s.t. reliability ≥ 0.92 | LANES, TRANSPORT_MODES.RELIABILITY_SCORE | Lane LWASTE01 (Air, London->Paris) vs LALT01 (Truck) — solver should drop LWASTE01 |")
    L.append("| 2a | Optimal sourcing split per SKU | LP / MIP (with MOQ) | qty per (supplier, sku, week) | min price + λ·risk | SUPPLIER_PRODUCTS, SUPPLIERS.RISK_SCORE | Dual-source SKUs where secondary is cheaper but riskier — non-trivial mix |")
    L.append("| 2b | Single-source remediation knapsack | 0/1 knapsack | qualify backup for SKU? | max Σ z · expected_loss_avoided s.t. Σ qual_cost ≤ B | SUPPLIER_PRODUCTS, SUPPLIERS.RISK_SCORE / QUALIFICATION_COST_USD, SALES_ACTUALS | NW00041 (Battery, sole-sourced via SUP_ZA_GAUTENGFAB risk=0.55, financial=WEAK) is the obvious top pick |")
    L.append("| 2c | Disruption-resilient sourcing | 2-stage stochastic LP | stage-1 contracts; stage-2 spot buys | min contract + E[recourse] | SUPPLIERS.DISRUPTION_PROBABILITY_ANNUAL, RECOVERY_COST_MULTIPLIER, SUPPLIER_PRODUCTS | SUP_TW_SILICONFAB (p≈0.15) hedges naturally against the modelled Suzhou shortage |")
    L.append("| 3a | Optimal safety stock per (DC, SKU) | newsvendor / chance-constrained LP | safety stock | min holding + stockout | SALES_ACTUALS (mean/std), SUPPLIER_PRODUCTS.LEAD_TIME_DAYS, LOCATIONS.HOLDING_COST_RATE, PRODUCTS.UNIT_COST/UNIT_PRICE | Real demand variance per (loc, sku) over 156 weeks; DOS distribution shows current rule-based policy is suboptimal |")
    L.append("| 3b | Lot-size with capacity & ordering cost | MIP (Wagner-Whitin / capacitated lot-sizing) | order qty per (loc, sku, week) | min holding + ordering + late | INVENTORY, SUPPLIER_PRODUCTS.MOQ / ORDERING_COST_USD, LOCATIONS.STORAGE_CAPACITY_M3, PRODUCTS.VOLUME_M3 | Volume cap binds at small DCs (Madrid, Stockholm) when SKU mix shifts |")
    L.append("| 3c | DC<->DC inventory rebalancing | LP (transshipment) | t[i, j, sku] | min Σ t · transship cost | INVENTORY snapshot, LANES (LDD% rows) | 28 new DC<->DC arcs + observable below-safety vs above-safety pairs |")
    L.append("| 4a | DC footprint (open / close) | MIP (facility location) | open[loc] ∈ {0,1} | min Σ FIXED_COST + flow cost s.t. demand | LOCATIONS.FIXED_COST_PER_WEEK, LANES, customer demand | DC_ES_MADRID (×1.7 fixed) and DC_SE_STOCKHOLM (×1.8 fixed) flagged as closure candidates |")
    L.append("| 5a | Pre-positioning before known disruption | LP | extra pre-stock per (loc, sku) | max served demand − holding | DISRUPTIONS, INVENTORY, SUPPLIER_PRODUCTS.LEAD_TIME_DAYS | 7 named disruption windows in DISRUPTIONS — Suzhou shortage 2025-W08..18 is the headline |")
    L.append("| 5b | Mode substitution under lane disruption | MIP | mode per affected shipment | min cost + λ·CO2 + μ·lateness | SHIPMENTS, DISRUPTIONS, TRANSPORT_MODES.EXPEDITE_PREMIUM_VS_SEA | Red Sea event 2023-W45..2024-W02 already re-routed Sea → Air/Multimode in SHIPMENTS |")
    L.append("| 5c | Expediting knapsack | 0/1 knapsack | expedite[po] ∈ {0,1} | max OTIF lift s.t. budget | PURCHASE_ORDERS (DELAYED), TRANSPORT_MODES.EXPEDITE_PREMIUM_VS_SEA, INVENTORY (current cover) | Multiple DELAYED POs in the latest weeks; expedite-cost ratio Air/Sea = 12× |")
    L.append("| 6  | Master production schedule with BOM | MIP | build per (plant, parent_sku, week) | max served demand − cost | PLANT_PRODUCT_CAPABILITY, BOM, SUPPLIER_PRODUCTS, DEMAND_FORECAST | Battery Module is built only at PLT_MX_GUADALAJARA — production-side bottleneck pairs with the supply-side Battery sole-source story |")
    L.append("| 7  | Capacity allocation under fairness | LP | served qty per customer | max-min fairness or weighted served | DEMAND_FORECAST, INVENTORY, SALES_ACTUALS | During disruption windows, supply at affected DCs is < demand — fairness/priority trade-off becomes binding |")
    L.append("")
    L.append("### Engineered scenarios — the \"answer keys\"")
    L.append("")
    L.append("- **Single-source remediation (2b):** `SELECT * FROM SUPPLIER_PRODUCTS WHERE SKU='NW00041'` returns one row, `SUP_ZA_GAUTENGFAB`, RISK_SCORE 0.55, FINANCIAL_HEALTH WEAK. Combined with PRODUCTS.HAZMAT_FLAG=TRUE for Battery Modules, this is the top knapsack pick.")
    L.append("- **Mode-choice optimisation (1d):** lanes `LWASTE01` (Air, London→Paris, ~344 km, $92.50/unit) and `LALT01` (Truck, same OD, $12.40/unit). The optimiser should always prefer Truck unless reliability binds.")
    L.append("- **DC closure (4a):** DC_ES_MADRID and DC_SE_STOCKHOLM have FIXED_COST_PER_WEEK uplifted (×1.7 and ×1.8) versus a baseline derived from CAPACITY_UNITS × country-cost factor. Compare `FIXED_COST_PER_WEEK / CAPACITY_UNITS` across all DCs to see them stand out.")
    L.append("- **Production-side single point of failure (6):** `SELECT * FROM PLANT_PRODUCT_CAPABILITY WHERE PRODUCT_FAMILY='Battery Module'` returns one row — only PLT_MX_GUADALAJARA can build them. Couples with the Battery-recall disruption window (2024-W28..32) for narrative.")
    L.append("- **Stochastic sourcing (2c):** `SUPPLIER_PRODUCTS WHERE SKU LIKE 'NW%'` and `SUPPLIERS.DISRUPTION_PROBABILITY_ANNUAL` together are the two-stage inputs; the highest-prob suppliers (SUP_ZA_GAUTENGFAB ≈0.27, SUP_BR_INDUSTRIAL ≈0.21) drive the recourse cost.")
    L.append("- **DC<->DC rebalancing (3c):** lane IDs starting with `LDD` (28 rows) connect intra-region DCs at Truck/Rail/Multimode rates 60–80% cheaper than the equivalent plant→DC route.")
    L.append("")
    L.append("## Tooling in this repo")
    L.append("")
    L.append("- `sf.py` — small SQL helper. Example: `./sf.py \"SELECT * FROM INVENTORY LIMIT 5\" --db PK_SUPPLY_CHAIN`")
    L.append("- `build_pk_supply_chain.py` — idempotent rebuilder for the base dataset.")
    L.append("- `extend_data.py` — adds optimisation-friendly columns / rows (idempotent).")
    L.append("- `annotate_and_doc.py` — applies Snowflake metadata (this document is generated from it).")
    L.append("")
    return "\n".join(L)


if __name__ == '__main__':
    conn = connect()
    apply_metadata(conn)
    counts = get_row_counts(conn)
    md = render_md(counts)
    out_path = '/Users/piotrkraus/rai-repos/supply_chain_demo/DATA_DICTIONARY.md'
    with open(out_path, 'w') as f:
        f.write(md)
    print(f">>> Wrote {out_path} ({len(md.splitlines())} lines)")
    conn.close()
