# PK_SUPPLY_CHAIN — Data Dictionary

_Generated from `annotate_and_doc.py`. Run that script to refresh both Snowflake metadata and this document together._

## Overview

Notional supply-chain demo dataset. Models a fictional telecom-equipment supply chain across plants, regional DCs, DCs, customers and tiered suppliers, with 156 weeks of weekly inventory, demand forecast, sales, POs, shipments, and named disruption events. No real-company data. Modelled after a generic ontology pattern (calendar, network edges, CO2 matrix, weekly inventory snapshots).

- **Database**: `PK_SUPPLY_CHAIN`
- **Schema (data)**: `PUBLIC` — Public, demo-ready supply-chain dataset. All tables joinable on LOCATION_ID / SKU / SUPPLIER_ID / YEARWEEK.
- **Schema (metadata)**: `META` — Holds tag definitions used to classify supply-chain demo objects (DATA_DOMAIN, TABLE_ROLE, GRAIN, DEMO_AREA, OWNER, SENSITIVITY).
- **Time range**: 2023-W01 → 2025-W52 (156 weeks)
- **Geography**: EMEA, APAC, AMER
- **Universe**: 5 plants, 4 RDCs, 14 DCs, 8 customer accounts, 25 tiered suppliers, 50 SKUs across 8 product families

### Snowflake-native metadata applied
Every object in this database has been annotated with:
- `COMMENT` on database, schemas, tables and individual columns (queryable from `INFORMATION_SCHEMA` / `SHOW`).
- Tags in `PK_SUPPLY_CHAIN.META`:
  - **`DATA_DOMAIN`** — `INVENTORY, DEMAND, SALES, SOURCING, NETWORK, TRANSPORT, RISK, TIME, PRODUCT, LOCATION`
  - **`TABLE_ROLE`** — `DIMENSION, FACT, REFERENCE, NETWORK_GRAPH, EVENT`
  - **`GRAIN`** — `WEEKLY, EVENT, STATIC`
  - **`DEMO_AREA`** — `SC_CORE, SC_RISK, SC_NETWORK, SC_SUSTAINABILITY, SC_FINANCE`
  - **`OWNER`** — `DEMO_TEAM`
  - **`SENSITIVITY`** — `PUBLIC, INTERNAL, CONFIDENTIAL`

Read all comments + tags back from Snowflake with:
```sql
-- Table comments
SELECT TABLE_NAME, COMMENT FROM PK_SUPPLY_CHAIN.INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = 'PUBLIC';

-- Column comments
SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, COMMENT
FROM PK_SUPPLY_CHAIN.INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'PUBLIC' ORDER BY TABLE_NAME, ORDINAL_POSITION;

-- Tag references on objects
SELECT * FROM SNOWFLAKE.ACCOUNT_USAGE.TAG_REFERENCES
WHERE OBJECT_DATABASE = 'PK_SUPPLY_CHAIN';
```

## Entity-relationship map

```
                            CALENDAR (yearweek)
                                 |
                                 |  joined to every weekly fact
                                 v
  LOCATIONS  -- LANES -->  LOCATIONS
       |                       ^
       |                       |
       v                       |
  INVENTORY   DEMAND_FORECAST  SALES_ACTUALS   <-- (location_id, sku, yearweek)
                                  ^
                                  |
  SUPPLIERS -- SUPPLIER_PRODUCTS -- PRODUCTS  -- BOM (parent/component)
       |                              ^
       v                              |
  PURCHASE_ORDERS  -->  SHIPMENTS  ---+
       ^                  ^
       |                  |  CO2_MATRIX, TRANSPORT_MODES (per MODE)
       +--- DISRUPTIONS --+
```

## Table summary

| Table | Rows | Role | Domain | Grain | Demo area |
|---|---:|---|---|---|---|
| `CALENDAR` | 156 | DIMENSION | TIME | WEEKLY | SC_CORE |
| `PRODUCT_FAMILIES` | 8 | DIMENSION | PRODUCT | STATIC | SC_CORE |
| `REGIONS` | 3 | DIMENSION | LOCATION | STATIC | SC_NETWORK |
| `LOCATIONS` | 31 | DIMENSION | LOCATION | STATIC | SC_NETWORK |
| `PRODUCTS` | 50 | DIMENSION | PRODUCT | STATIC | SC_CORE |
| `SUPPLIERS` | 25 | DIMENSION | SOURCING | STATIC | SC_RISK |
| `CO2_MATRIX` | 6 | REFERENCE | TRANSPORT | STATIC | SC_SUSTAINABILITY |
| `TRANSPORT_MODES` | 6 | REFERENCE | TRANSPORT | STATIC | SC_NETWORK |
| `LANES` | 114 | NETWORK_GRAPH | NETWORK | STATIC | SC_NETWORK |
| `BOM` | 78 | NETWORK_GRAPH | PRODUCT | STATIC | SC_RISK |
| `SUPPLIER_PRODUCTS` | 75 | NETWORK_GRAPH | SOURCING | STATIC | SC_RISK |
| `INVENTORY` | 94,224 | FACT | INVENTORY | WEEKLY | SC_CORE |
| `DEMAND_FORECAST` | 94,224 | FACT | DEMAND | WEEKLY | SC_CORE |
| `SALES_ACTUALS` | 94,224 | FACT | SALES | WEEKLY | SC_FINANCE |
| `PURCHASE_ORDERS` | 9,360 | FACT | SOURCING | EVENT | SC_RISK |
| `SHIPMENTS` | 5,901 | FACT | TRANSPORT | EVENT | SC_NETWORK |
| `PLANT_PRODUCT_CAPABILITY` | 17 | NETWORK_GRAPH | PRODUCT | STATIC | SC_RISK |
| `DISRUPTIONS` | 16 | EVENT | RISK | EVENT | SC_RISK |

## Time

### `CALENDAR` (156 rows)

Weekly time dimension covering 2023-W01..2025-W52. Use YEARWEEK as the canonical join key for all weekly facts (INVENTORY, DEMAND_FORECAST, SALES_ACTUALS, PURCHASE_ORDERS, SHIPMENTS).

**Tags:** `DATA_DOMAIN`=TIME, `TABLE_ROLE`=DIMENSION, `GRAIN`=WEEKLY, `DEMO_AREA`=SC_CORE, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `YEARWEEK` | Composite week key in YYYYWW form (e.g. 202405 = 2024 week 5). Primary join key for all weekly facts. |
| `YEAR` | 4-digit calendar year. |
| `QUARTER` | Calendar quarter, 1-4. |
| `MONTH` | Calendar month, 1-12. |
| `WEEK_OF_YEAR` | Week number within the year, 1-52. |
| `WEEK_START_DATE` | Date of the Monday that starts this week. |
| `YEARMONTH` | Roll-up label "YYYYMmm" (e.g. 2024M07). Useful for monthly aggregation. |
| `YEARQUARTER` | Roll-up label "YYYYQq" (e.g. 2024Q3). |
| `IS_HOLIDAY_WEEK` | TRUE when the week contains a major holiday window (W01, W26, W52). Demo flag, not exhaustive. |

## Network nodes

### `LOCATIONS` (31 rows)

Master list of nodes in the supply-chain network. TYPE distinguishes manufacturing PLANTs, regional DCs (RDC), distribution centres (DC), CUSTOMERs and SUPPLIER_SITEs. Joins to inventory/sales facts via LOCATION_ID, and to LANES as origin or destination. HOLDING_COST_RATE and FIXED_COST_PER_WEEK enable inventory-policy and facility-location optimisation.

**Tags:** `DATA_DOMAIN`=LOCATION, `TABLE_ROLE`=DIMENSION, `GRAIN`=STATIC, `DEMO_AREA`=SC_NETWORK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `LOCATION_ID` | Stable code with TYPE_COUNTRY_CITY pattern (e.g. DC_DE_FRANKFURT, RDC_NL_ROTTERDAM). Primary key. |
| `NAME` | Human-readable site name. Notional, no real company. |
| `TYPE` | PLANT | RDC | DC | CUSTOMER | SUPPLIER_SITE. Drives flow direction in the network. |
| `COUNTRY` | ISO-style country name. Use for country-level roll-ups. |
| `REGION` | EMEA | APAC | AMER. Coarsest geographic grouping used in the demo. |
| `CITY` | City of the site. |
| `LAT` | Latitude in decimal degrees, used to compute great-circle lane distances. |
| `LNG` | Longitude in decimal degrees. |
| `CAPACITY_UNITS` | Approximate weekly throughput capacity in units. NULL for CUSTOMER nodes. |
| `HOLDING_COST_RATE` | Annual carrying-cost rate as a fraction of inventory value (e.g. 0.22 = 22% per year). Drives ON_HAND_QTY * UNIT_COST * HOLDING_COST_RATE * (weeks/52) holding cost in safety-stock and lot-size optimisation. |
| `FIXED_COST_PER_WEEK` | Fixed weekly operating cost (USD) for plants/RDCs/DCs. Used as the open/close cost in DC-footprint MIPs. NULL for CUSTOMER nodes. Two EMEA DCs (Madrid, Stockholm) carry deliberately high fixed cost vs throughput as closure candidates. |
| `STORAGE_CAPACITY_M3` | Physical storage capacity in cubic metres. Combine with PRODUCTS.VOLUME_M3 for volumetric capacity constraints in lot-size MIPs. |

### `REGIONS` (3 rows)

Reference dimension for the three operational regions used by LOCATIONS. Makes Region a first-class entity so the conceptual model has an explicit Location -> Region edge.

**Tags:** `DATA_DOMAIN`=LOCATION, `TABLE_ROLE`=DIMENSION, `GRAIN`=STATIC, `DEMO_AREA`=SC_NETWORK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `REGION_CODE` | Primary key. EMEA | APAC | AMER. Joins to LOCATIONS.REGION. |
| `REGION_NAME` | Long-form region name. |
| `DESCRIPTION` | Free-text region description. |

### `PRODUCTS` (50 rows)

Material master for finished goods and components. SKU is the join key to all fact tables. PRODUCT_FAMILY is the natural roll-up; CATEGORY groups families into Radio Access / Transport / Power & Cooling / Cabling.

**Tags:** `DATA_DOMAIN`=PRODUCT, `TABLE_ROLE`=DIMENSION, `GRAIN`=STATIC, `DEMO_AREA`=SC_CORE, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `SKU` | Stock keeping unit, NW##### pattern. Primary key. |
| `PRODUCT_NAME` | Family + variant letter, e.g. "Radio Unit C". |
| `PRODUCT_FAMILY` | Engineering family: Radio Unit, Baseband Unit, Antenna, Microwave Link, Optical Module, Power Supply Unit, Battery Module, Cable Assembly. |
| `CATEGORY` | Higher-level grouping over families: Radio Access, Transport, Power & Cooling, Cabling. |
| `UNIT_COST` | Standard cost per unit in USD. Use to compute inventory value (ON_HAND_QTY * UNIT_COST) and COGS. |
| `UNIT_PRICE` | Standard list price per unit in USD. Drives revenue in SALES_ACTUALS. |
| `WEIGHT_KG` | Per-unit weight in kg. Used to compute shipment CO2 (CO2_KG = distance/1000 * factor * qty * weight). |
| `VOLUME_M3` | Per-unit volume in cubic metres. |
| `HAZMAT_FLAG` | TRUE for Battery Module SKUs; affects feasible transport modes in real-world routing. |
| `LIFECYCLE_STATUS` | ACTIVE | NPI (new product introduction) | EOL (end-of-life). Filter ACTIVE for current demand demos; flag EOL with cover for write-off questions. |

### `PRODUCT_FAMILIES` (8 rows)

Reference dimension for the eight product families used by PRODUCTS and PLANT_PRODUCT_CAPABILITY. Exists so a conceptual modeller can draw an explicit Product -> Product Family edge instead of inferring it from a string column.

**Tags:** `DATA_DOMAIN`=PRODUCT, `TABLE_ROLE`=DIMENSION, `GRAIN`=STATIC, `DEMO_AREA`=SC_CORE, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `FAMILY_NAME` | Primary key. Matches PRODUCTS.PRODUCT_FAMILY exactly. Eight values: Radio Unit, Baseband Unit, Antenna, Microwave Link, Optical Module, Power Supply Unit, Battery Module, Cable Assembly. |
| `CATEGORY` | Higher-level grouping (Radio Access, Transport, Power & Cooling, Cabling). |
| `TYPICAL_TIER` | Finished Good | Sub-assembly | Component. Hint about where in the bill of materials this family typically sits. |
| `DESCRIPTION` | Free-text definition of the family for catalog tooling. |

### `SUPPLIERS` (25 rows)

Vendor master. TIER is sourcing tier (1=primary direct, 2/3=upstream). RISK_SCORE, ON_TIME_RATE, QUALITY_RATING and FINANCIAL_HEALTH together define a composite supplier-risk profile used by the SC_RISK demo questions. DISRUPTION_PROBABILITY_ANNUAL, RECOVERY_COST_MULTIPLIER and QUALIFICATION_COST_USD are the inputs to stochastic-sourcing and single-source-remediation optimisation models.

**Tags:** `DATA_DOMAIN`=SOURCING, `TABLE_ROLE`=DIMENSION, `GRAIN`=STATIC, `DEMO_AREA`=SC_RISK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=INTERNAL

| Column | Description |
|---|---|
| `SUPPLIER_ID` | SUP_<COUNTRY>_<TAG> pattern. Primary key, FK from SUPPLIER_PRODUCTS, PURCHASE_ORDERS, DISRUPTIONS. |
| `NAME` | Notional vendor name. |
| `COUNTRY` | Country of the supplier headquarters / primary site. |
| `TIER` | 1 = direct supplier of finished components; 2/3 = upstream. |
| `RISK_SCORE` | 0..1 composite risk score; higher = riskier (geo, financial, single-source factors). _(`SENSITIVITY`=INTERNAL)_ |
| `PAYMENT_TERMS_DAYS` | Net payment terms in days, e.g. 30/45/60. |
| `ON_TIME_RATE` | Historical on-time delivery rate, 0..1. |
| `QUALITY_RATING` | Vendor quality scorecard, 0..5. |
| `FINANCIAL_HEALTH` | STRONG | NEUTRAL | WEAK. Demo proxy for credit risk. _(`SENSITIVITY`=CONFIDENTIAL)_ |
| `DISRUPTION_PROBABILITY_ANNUAL` | Annual probability that the supplier suffers a material disruption, 0..0.45. Derived from RISK_SCORE + financial health. Use as scenario probability in two-stage stochastic-sourcing models. _(`SENSITIVITY`=INTERNAL)_ |
| `RECOVERY_COST_MULTIPLIER` | During a disruption, spot-buy unit price = PRICE_PER_UNIT * RECOVERY_COST_MULTIPLIER. Scales with risk (~1.2 for STRONG suppliers, ~1.7 for HIGH risk). |
| `QUALIFICATION_COST_USD` | One-time cost (USD) to qualify a backup of this supplier. Used as the per-supplier cost in single-source-remediation knapsacks. |

## Reference

### `CO2_MATRIX` (6 rows)

CO2 emission factors per transport mode. FACTOR is kg CO2 per (distance_km/1000) per unit-of-weight; multiply by distance/1000 * shipment weight to estimate CO2_KG. Same shape as the original ontology table for compatibility.

**Tags:** `DATA_DOMAIN`=TRANSPORT, `TABLE_ROLE`=REFERENCE, `GRAIN`=STATIC, `DEMO_AREA`=SC_SUSTAINABILITY, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `MODE` | Transport mode label (Truck, Sea, Air, Rail, Multimode, Courier). Joins to SHIPMENTS.MODE and TRANSPORT_MODES.MODE. |
| `UNIT` | Unit basis for FACTOR; constant "distance_km/1000" in the demo. |
| `FACTOR` | CO2 factor (kg CO2 per unit-distance-per-weight). Air ~0.65 vs Sea ~0.017 illustrates the cost/CO2 trade-off. |

### `TRANSPORT_MODES` (6 rows)

Operational characteristics of each transport mode: typical speed, variable cost per km per unit, and a 0..1 reliability score. Pair with CO2_MATRIX to do cost / CO2 / speed trade-offs. EXPEDITE_PREMIUM_VS_SEA gives the cost ratio used in expediting-knapsack and disruption-recourse models.

**Tags:** `DATA_DOMAIN`=TRANSPORT, `TABLE_ROLE`=REFERENCE, `GRAIN`=STATIC, `DEMO_AREA`=SC_NETWORK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `MODE` | Transport mode label, joins to CO2_MATRIX, LANES.MODE, SHIPMENTS.MODE. |
| `AVG_SPEED_KMH` | Average door-to-door speed in km/h. Used to compute transit time = distance/speed. |
| `COST_PER_KM_PER_UNIT` | Variable cost per km per unit shipped, USD. |
| `RELIABILITY_SCORE` | 0..1, higher = more reliable. Useful for risk-weighted lane scoring. |
| `EXPEDITE_PREMIUM_VS_SEA` | Cost premium relative to Sea (Sea=1.0, Truck=3.0, Air=12.0, Courier=8.0). Use to estimate expedite cost = base_cost * EXPEDITE_PREMIUM_VS_SEA in knapsack-style expediting decisions. |

## Network graph

### `LANES` (114 rows)

Directed network edges between LOCATIONS — the supply chain graph. Each lane has a fixed mode, distance, transit time, per-unit cost and weekly throughput cap. PLANT->RDC->DC->CUSTOMER is the typical flow plus intra-region DC<->DC arcs (LANE_ID prefix LDD) for transshipment problems. A deliberately wasteful Air lane (LWASTE01) pairs with a Truck alternative (LALT01) to make the mode-choice optimisation concrete.

**Tags:** `DATA_DOMAIN`=NETWORK, `TABLE_ROLE`=NETWORK_GRAPH, `GRAIN`=STATIC, `DEMO_AREA`=SC_NETWORK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `LANE_ID` | Synthetic lane key. Prefixes: L = standard plant/RDC/DC/customer arcs, LDD = DC<->DC, LWASTE/LALT = pedagogical mode-choice example. |
| `ORIGIN_LOCATION_ID` | Source LOCATIONS.LOCATION_ID. |
| `DESTINATION_LOCATION_ID` | Destination LOCATIONS.LOCATION_ID. |
| `MODE` | Single transport mode for the lane (joins TRANSPORT_MODES, CO2_MATRIX). |
| `DISTANCE_KM` | Great-circle (haversine) distance between origin and destination in km. |
| `TRANSIT_TIME_DAYS` | Planned end-to-end transit time in days, including handling buffer. |
| `LANE_COST_PER_UNIT` | Average cost per unit shipped on this lane in USD. |
| `MAX_THROUGHPUT_UNITS_PER_WEEK` | Weekly capacity of the lane in units. Becomes the binding constraint in capacitated min-cost-flow models. Scales with the smaller endpoint capacity and mode (Air ~6%, Sea ~30%). |

### `BOM` (78 rows)

Bill of materials. Parent SKUs (Radio Unit, Baseband Unit, Microwave Link) consume component SKUs (Optical Module, PSU, Battery, Cable, Antenna). Use to do BOM explosions, e.g. "if supplier X is down, which finished goods are exposed?"

**Tags:** `DATA_DOMAIN`=PRODUCT, `TABLE_ROLE`=NETWORK_GRAPH, `GRAIN`=STATIC, `DEMO_AREA`=SC_RISK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `PARENT_SKU` | Finished/sub-assembly SKU. |
| `COMPONENT_SKU` | Component SKU consumed by PARENT_SKU. |
| `QTY_PER_ASSEMBLY` | Quantity of COMPONENT_SKU required to build one PARENT_SKU. |

### `SUPPLIER_PRODUCTS` (75 rows)

Sourcing relationships. Each SKU has one IS_PRIMARY=TRUE row and may have a secondary supplier. Use to find single-source SKUs (the most common SC_RISK question). One Battery Module SKU (NW00041) is deliberately sole-sourced via SUP_ZA_GAUTENGFAB (HIGH risk, WEAK financial health) so the remediation knapsack has an obvious top-pick.

**Tags:** `DATA_DOMAIN`=SOURCING, `TABLE_ROLE`=NETWORK_GRAPH, `GRAIN`=STATIC, `DEMO_AREA`=SC_RISK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=INTERNAL

| Column | Description |
|---|---|
| `SUPPLIER_ID` | FK to SUPPLIERS.SUPPLIER_ID. |
| `SKU` | FK to PRODUCTS.SKU. |
| `LEAD_TIME_DAYS` | Quoted manufacturing + transit lead time in days from this supplier. |
| `MOQ` | Minimum order quantity. |
| `PRICE_PER_UNIT` | Negotiated price from this supplier in USD. |
| `IS_PRIMARY` | TRUE for the default supplier of this SKU. SKUs with no FALSE row are single-sourced. |
| `ORDERING_COST_USD` | Fixed cost per PO placed with this supplier (setup, paperwork, QA). Drives the trade-off between large/infrequent and small/frequent batches in lot-size optimisation. |

### `PLANT_PRODUCT_CAPABILITY` (17 rows)

Production-side capability matrix: which PLANT can build which PRODUCT_FAMILY, at what weekly capacity, unit cost and capability rating. Battery Module is intentionally a single-plant capability (PLT_MX_GUADALAJARA) — production-side single-point-of-failure that pairs nicely with the supply-side Battery sole-source story. Inputs to the master-production-schedule MIP.

**Tags:** `DATA_DOMAIN`=PRODUCT, `TABLE_ROLE`=NETWORK_GRAPH, `GRAIN`=STATIC, `DEMO_AREA`=SC_RISK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=INTERNAL

| Column | Description |
|---|---|
| `PLANT_LOCATION_ID` | FK to LOCATIONS.LOCATION_ID, restricted to TYPE = PLANT. |
| `PRODUCT_FAMILY` | FK to PRODUCTS.PRODUCT_FAMILY. Capability is at the family level, not per SKU. |
| `CAPACITY_UNITS_PER_WEEK` | Weekly build capacity for this plant/family combo in units. Becomes the supply-side capacity constraint in MPS. |
| `UNIT_PRODUCTION_COST` | Cost (USD) to produce one unit of any SKU in this family at this plant. Differs across plants — Suzhou is the lowest-cost source for Optical/Radio; Frankfurt is the highest-cost premium source. |
| `CAPABILITY_RATING` | 0..1 yield/quality rating for this plant on this family. Use as a multiplier on effective output if the model needs to consider yield. |
| `COMMENT` | Free-text note on the capability. |

## Weekly facts

### `INVENTORY` (94,224 rows)

Weekly inventory snapshot per (LOCATION_ID, SKU, YEARWEEK). 94k+ rows: 156 weeks x ~600 (location, SKU) pairs. ON_HAND_QTY is end-of-week. Use DOS_DAYS for stock-out risk; compare ON_HAND_QTY to SAFETY_STOCK_QTY for breach detection.

**Tags:** `DATA_DOMAIN`=INVENTORY, `TABLE_ROLE`=FACT, `GRAIN`=WEEKLY, `DEMO_AREA`=SC_CORE, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `LOCATION_ID` | Stocking node (DC/RDC). FK to LOCATIONS. |
| `SKU` | FK to PRODUCTS. |
| `YEARWEEK` | Snapshot week. FK to CALENDAR. |
| `ON_HAND_QTY` | Physical stock on hand at end of week, units. |
| `SAFETY_STOCK_QTY` | Target safety stock for this (loc, sku). Threshold for stock-out risk alerts. |
| `ON_ORDER_QTY` | Open PO quantity not yet shipped. |
| `IN_TRANSIT_QTY` | Quantity shipped but not yet received. |
| `DOS_DAYS` | Days of supply = ON_HAND_QTY / weekly demand * 7. NULL if no demand baseline. |

### `DEMAND_FORECAST` (94,224 rows)

Weekly statistical forecast per (LOCATION_ID, SKU, YEARWEEK). FORECAST_VERSION pins the model run; use FORECAST_QTY vs SALES_ACTUALS.QTY_SOLD for accuracy / bias.

**Tags:** `DATA_DOMAIN`=DEMAND, `TABLE_ROLE`=FACT, `GRAIN`=WEEKLY, `DEMO_AREA`=SC_CORE, `OWNER`=DEMO_TEAM, `SENSITIVITY`=INTERNAL

| Column | Description |
|---|---|
| `LOCATION_ID` | Stocking/serving node. |
| `SKU` | FK to PRODUCTS. |
| `YEARWEEK` | Forecast target week. |
| `FORECAST_QTY` | Predicted units to be sold/consumed at LOCATION_ID for SKU in YEARWEEK. |
| `FORECAST_VERSION` | Model version label. Currently a single "v1" version in the demo. |

### `SALES_ACTUALS` (94,224 rows)

Realised weekly sales per (LOCATION_ID, SKU, YEARWEEK). QTY_SOLD is min(actual demand, ON_HAND_QTY) so disruptions show up as a sold/forecast gap. OTIF_RATE is service level on the orders that did go through.

**Tags:** `DATA_DOMAIN`=SALES, `TABLE_ROLE`=FACT, `GRAIN`=WEEKLY, `DEMO_AREA`=SC_FINANCE, `OWNER`=DEMO_TEAM, `SENSITIVITY`=CONFIDENTIAL

| Column | Description |
|---|---|
| `LOCATION_ID` | Selling DC. |
| `SKU` | FK to PRODUCTS. |
| `YEARWEEK` | Sales week. |
| `QTY_SOLD` | Units shipped to customer in the week. |
| `REVENUE` | USD revenue = QTY_SOLD * UNIT_PRICE. _(`SENSITIVITY`=CONFIDENTIAL)_ |
| `NUM_ORDERS` | Approximate number of customer orders behind QTY_SOLD. |
| `OTIF_RATE` | On-Time-In-Full service-level rate, 0..1, on this (loc, sku, week). |

## Event facts

### `PURCHASE_ORDERS` (9,360 rows)

PO life-cycle facts. STATUS in {RECEIVED, IN_TRANSIT, DELAYED}. ORDER_YEARWEEK and DUE_YEARWEEK frame promised lead time; disruptions on the supplier push DUE_YEARWEEK out and flip STATUS to DELAYED.

**Tags:** `DATA_DOMAIN`=SOURCING, `TABLE_ROLE`=FACT, `GRAIN`=EVENT, `DEMO_AREA`=SC_RISK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=INTERNAL

| Column | Description |
|---|---|
| `PO_ID` | Purchase order id. |
| `SUPPLIER_ID` | FK to SUPPLIERS. |
| `SKU` | FK to PRODUCTS. |
| `LOCATION_ID` | Receiving location (DC/RDC). |
| `ORDER_YEARWEEK` | Week the PO was placed. |
| `DUE_YEARWEEK` | Promised receipt week. |
| `ORDERED_QTY` | Quantity ordered. |
| `RECEIVED_QTY` | Quantity actually received (= ORDERED_QTY when STATUS = RECEIVED). |
| `STATUS` | RECEIVED | IN_TRANSIT | DELAYED. |
| `UNIT_PRICE` | Negotiated unit price for this PO. |

### `SHIPMENTS` (5,901 rows)

Physical move events between LOCATIONS. Carries SKU + qty along a lane (origin->destination, mode), with planned vs actual arrival weeks, computed COST and CO2_KG. STATUS rolls up to OTD; ARRIVE_YEARWEEK - PLANNED_ARRIVE_YEARWEEK is the lateness in weeks.

**Tags:** `DATA_DOMAIN`=TRANSPORT, `TABLE_ROLE`=FACT, `GRAIN`=EVENT, `DEMO_AREA`=SC_NETWORK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=PUBLIC

| Column | Description |
|---|---|
| `SHIPMENT_ID` | Shipment id. |
| `ORIGIN_LOCATION_ID` | Sending node. |
| `DESTINATION_LOCATION_ID` | Receiving node. |
| `SKU` | FK to PRODUCTS. |
| `QTY` | Units shipped. |
| `MODE` | Transport mode, may differ from the lane default during disruptions (e.g. Sea -> Air during Red Sea event). |
| `DEPART_YEARWEEK` | Week the shipment departed. |
| `ARRIVE_YEARWEEK` | Actual arrival week. |
| `PLANNED_ARRIVE_YEARWEEK` | Originally planned arrival week. Lateness = ARRIVE - PLANNED. |
| `DISTANCE_KM` | Travelled distance in km. |
| `COST` | Total transport cost in USD. |
| `CO2_KG` | Computed kg CO2 = DISTANCE_KM/1000 * CO2_MATRIX.FACTOR * QTY * PRODUCTS.WEIGHT_KG. |
| `STATUS` | IN_TRANSIT | DELIVERED | DELAYED. |

### `DISRUPTIONS` (16 rows)

Named disruption events that bend the operational facts. Effects are wired in: supplier-level events delay POs, location-level events depress sales at affected DCs, the Red Sea geopolitical event re-routes Sea shipments to Air/Multimode. Use as the join key when telling disruption stories.

**Tags:** `DATA_DOMAIN`=RISK, `TABLE_ROLE`=EVENT, `GRAIN`=EVENT, `DEMO_AREA`=SC_RISK, `OWNER`=DEMO_TEAM, `SENSITIVITY`=INTERNAL

| Column | Description |
|---|---|
| `DISRUPTION_ID` | Event id; the same logical event can produce multiple rows (one per affected location/SKU/supplier). |
| `LOCATION_ID` | Affected location, NULL if event is global or supplier-driven. |
| `SUPPLIER_ID` | Affected supplier, NULL if event is location-driven. |
| `SKU` | Affected SKU, NULL if event is location- or supplier-driven across many SKUs. |
| `START_YEARWEEK` | First week of impact. |
| `END_YEARWEEK` | Last week of impact. |
| `TYPE` | weather | port_strike | geopolitical | quality | capacity. |
| `SEVERITY` | LOW | MEDIUM | HIGH. |
| `IMPACT_QTY` | Optional quantitative impact (units lost). NULL when impact is captured implicitly via downstream facts. |
| `DESCRIPTION` | Free-text scenario name (e.g. "Suzhou semiconductor shortage", "Red Sea shipping risk"). |

## Conventions

- **YEARWEEK** is the canonical time key everywhere weekly facts appear; format `YYYYWW`.
- **All currency** is USD.
- **All distances** are km, **weights** kg, **volumes** m³.
- **CO2** is computed at shipment time as `DISTANCE_KM / 1000 * CO2_MATRIX.FACTOR * QTY * PRODUCTS.WEIGHT_KG`.
- **DOS_DAYS** is computed against the (loc, sku) demand baseline used by the generator, not against the realised SALES_ACTUALS.

## How disruptions are wired in

Each row in `DISRUPTIONS` corresponds to a real perturbation in the operational facts:

| Disruption | Window | Visible in |
|---|---|---|
| Tropical storm in Asia | 2023-W20..24 | Reduced SALES_ACTUALS at DC_JP_TOKYO, DC_KR_SEOUL |
| Optical module yield drop (SUP_US_OPTILINK) | 2023-W36..40 | Affected Optical SKUs |
| Red Sea shipping risk | 2023-W45 .. 2024-W02 | SHIPMENTS that would have used `Sea` re-routed to `Air`/`Multimode` (cost ↑, CO2 ↑) |
| Texas winter storm | 2024-W05..07 | Service degradation at RDC_US_DALLAS |
| Rotterdam port strike | 2024-W10..13 | OTIF drop at customer-serving DCs supplied via RDC_NL_ROTTERDAM |
| Battery defect recall | 2024-W28..32 | Battery Module SKUs flagged in DISRUPTIONS |
| Suzhou semiconductor shortage | 2025-W08..18 | PURCHASE_ORDERS from SUP_TW_SILICONFAB get DUE_YEARWEEK pushed out and STATUS = DELAYED |

## Declared keys & relationships

Every table has a declared `PRIMARY KEY`, and every reference between tables is declared as a `FOREIGN KEY` so conceptual-model and catalog tools draw the relationships without guessing. Snowflake does not enforce these (except `NOT NULL` / `UNIQUE` on hybrid tables) but they are stored in `INFORMATION_SCHEMA` and read by every introspecting tool.

Read the structure with:
```sql
SELECT * FROM PK_SUPPLY_CHAIN.INFORMATION_SCHEMA.TABLE_CONSTRAINTS
WHERE CONSTRAINT_SCHEMA = 'PUBLIC' ORDER BY TABLE_NAME, CONSTRAINT_TYPE;
```

Notable relationships a conceptual modeller will now see:
- `INVENTORY (LOCATION_ID, SKU, YEARWEEK)` -> `LOCATIONS`, `PRODUCTS`, `CALENDAR`
- `DEMAND_FORECAST` and `SALES_ACTUALS` share the same grain as `INVENTORY` and FK to the same three dimensions
- `BOM (PARENT_SKU, COMPONENT_SKU)` is a self-recursive relationship on `PRODUCTS` (two FKs)
- `LANES (ORIGIN, DESTINATION, MODE)` is a self-recursive relationship on `LOCATIONS` plus FK to `TRANSPORT_MODES`
- `SHIPMENTS` carries 7 FKs (origin, destination, sku, mode, depart/arrive/planned weeks)
- `DISRUPTIONS` carries 5 nullable FKs (location, supplier, sku, start, end) — null means "event scoped above this entity"
- `PRODUCTS` -> `PRODUCT_FAMILIES`; `LOCATIONS` -> `REGIONS`; `CO2_MATRIX` -> `TRANSPORT_MODES`

## Optimisation playbook

Each row points an optimisation question at the columns / tables that supply its inputs, and at the rows in this dataset that make the answer non-trivial.

| # | Problem | Class | Decisions | Objective | Key inputs | Engineered "right answer" in this data |
|---|---|---|---|---|---|---|
| 1a | Min-cost transportation, single SKU, single week | LP (transportation) | flow per LANE | min Σ x · LANE_COST_PER_UNIT | LANES, LOCATIONS.CAPACITY_UNITS, DEMAND_FORECAST | 84+30 base lanes + 28 DC<->DC arcs give a non-trivial graph |
| 1b | Multi-commodity min-cost flow | LP / MCMCF | flow per (sku, lane) | min Σ x · cost | LANES.MAX_THROUGHPUT_UNITS_PER_WEEK, LOCATIONS.CAPACITY_UNITS | Plant capacities binding when 50 SKUs share PLT_DE_FRANKFURT |
| 1c | Cost vs CO2 Pareto routing | LP (multi-objective) | flow per lane | α·cost + (1−α)·CO2 | CO2_MATRIX.FACTOR, PRODUCTS.WEIGHT_KG, LANES | Air lanes are 38× the CO2 of Sea — frontier shifts visibly |
| 1d | Mode choice with reliability floor | MIP | mode per used lane | min cost s.t. reliability ≥ 0.92 | LANES, TRANSPORT_MODES.RELIABILITY_SCORE | Lane LWASTE01 (Air, London->Paris) vs LALT01 (Truck) — solver should drop LWASTE01 |
| 2a | Optimal sourcing split per SKU | LP / MIP (with MOQ) | qty per (supplier, sku, week) | min price + λ·risk | SUPPLIER_PRODUCTS, SUPPLIERS.RISK_SCORE | Dual-source SKUs where secondary is cheaper but riskier — non-trivial mix |
| 2b | Single-source remediation knapsack | 0/1 knapsack | qualify backup for SKU? | max Σ z · expected_loss_avoided s.t. Σ qual_cost ≤ B | SUPPLIER_PRODUCTS, SUPPLIERS.RISK_SCORE / QUALIFICATION_COST_USD, SALES_ACTUALS | NW00041 (Battery, sole-sourced via SUP_ZA_GAUTENGFAB risk=0.55, financial=WEAK) is the obvious top pick |
| 2c | Disruption-resilient sourcing | 2-stage stochastic LP | stage-1 contracts; stage-2 spot buys | min contract + E[recourse] | SUPPLIERS.DISRUPTION_PROBABILITY_ANNUAL, RECOVERY_COST_MULTIPLIER, SUPPLIER_PRODUCTS | SUP_TW_SILICONFAB (p≈0.15) hedges naturally against the modelled Suzhou shortage |
| 3a | Optimal safety stock per (DC, SKU) | newsvendor / chance-constrained LP | safety stock | min holding + stockout | SALES_ACTUALS (mean/std), SUPPLIER_PRODUCTS.LEAD_TIME_DAYS, LOCATIONS.HOLDING_COST_RATE, PRODUCTS.UNIT_COST/UNIT_PRICE | Real demand variance per (loc, sku) over 156 weeks; DOS distribution shows current rule-based policy is suboptimal |
| 3b | Lot-size with capacity & ordering cost | MIP (Wagner-Whitin / capacitated lot-sizing) | order qty per (loc, sku, week) | min holding + ordering + late | INVENTORY, SUPPLIER_PRODUCTS.MOQ / ORDERING_COST_USD, LOCATIONS.STORAGE_CAPACITY_M3, PRODUCTS.VOLUME_M3 | Volume cap binds at small DCs (Madrid, Stockholm) when SKU mix shifts |
| 3c | DC<->DC inventory rebalancing | LP (transshipment) | t[i, j, sku] | min Σ t · transship cost | INVENTORY snapshot, LANES (LDD% rows) | 28 new DC<->DC arcs + observable below-safety vs above-safety pairs |
| 4a | DC footprint (open / close) | MIP (facility location) | open[loc] ∈ {0,1} | min Σ FIXED_COST + flow cost s.t. demand | LOCATIONS.FIXED_COST_PER_WEEK, LANES, customer demand | DC_ES_MADRID (×1.7 fixed) and DC_SE_STOCKHOLM (×1.8 fixed) flagged as closure candidates |
| 5a | Pre-positioning before known disruption | LP | extra pre-stock per (loc, sku) | max served demand − holding | DISRUPTIONS, INVENTORY, SUPPLIER_PRODUCTS.LEAD_TIME_DAYS | 7 named disruption windows in DISRUPTIONS — Suzhou shortage 2025-W08..18 is the headline |
| 5b | Mode substitution under lane disruption | MIP | mode per affected shipment | min cost + λ·CO2 + μ·lateness | SHIPMENTS, DISRUPTIONS, TRANSPORT_MODES.EXPEDITE_PREMIUM_VS_SEA | Red Sea event 2023-W45..2024-W02 already re-routed Sea → Air/Multimode in SHIPMENTS |
| 5c | Expediting knapsack | 0/1 knapsack | expedite[po] ∈ {0,1} | max OTIF lift s.t. budget | PURCHASE_ORDERS (DELAYED), TRANSPORT_MODES.EXPEDITE_PREMIUM_VS_SEA, INVENTORY (current cover) | Multiple DELAYED POs in the latest weeks; expedite-cost ratio Air/Sea = 12× |
| 6  | Master production schedule with BOM | MIP | build per (plant, parent_sku, week) | max served demand − cost | PLANT_PRODUCT_CAPABILITY, BOM, SUPPLIER_PRODUCTS, DEMAND_FORECAST | Battery Module is built only at PLT_MX_GUADALAJARA — production-side bottleneck pairs with the supply-side Battery sole-source story |
| 7  | Capacity allocation under fairness | LP | served qty per customer | max-min fairness or weighted served | DEMAND_FORECAST, INVENTORY, SALES_ACTUALS | During disruption windows, supply at affected DCs is < demand — fairness/priority trade-off becomes binding |

### Engineered scenarios — the "answer keys"

- **Single-source remediation (2b):** `SELECT * FROM SUPPLIER_PRODUCTS WHERE SKU='NW00041'` returns one row, `SUP_ZA_GAUTENGFAB`, RISK_SCORE 0.55, FINANCIAL_HEALTH WEAK. Combined with PRODUCTS.HAZMAT_FLAG=TRUE for Battery Modules, this is the top knapsack pick.
- **Mode-choice optimisation (1d):** lanes `LWASTE01` (Air, London→Paris, ~344 km, $92.50/unit) and `LALT01` (Truck, same OD, $12.40/unit). The optimiser should always prefer Truck unless reliability binds.
- **DC closure (4a):** DC_ES_MADRID and DC_SE_STOCKHOLM have FIXED_COST_PER_WEEK uplifted (×1.7 and ×1.8) versus a baseline derived from CAPACITY_UNITS × country-cost factor. Compare `FIXED_COST_PER_WEEK / CAPACITY_UNITS` across all DCs to see them stand out.
- **Production-side single point of failure (6):** `SELECT * FROM PLANT_PRODUCT_CAPABILITY WHERE PRODUCT_FAMILY='Battery Module'` returns one row — only PLT_MX_GUADALAJARA can build them. Couples with the Battery-recall disruption window (2024-W28..32) for narrative.
- **Stochastic sourcing (2c):** `SUPPLIER_PRODUCTS WHERE SKU LIKE 'NW%'` and `SUPPLIERS.DISRUPTION_PROBABILITY_ANNUAL` together are the two-stage inputs; the highest-prob suppliers (SUP_ZA_GAUTENGFAB ≈0.27, SUP_BR_INDUSTRIAL ≈0.21) drive the recourse cost.
- **DC<->DC rebalancing (3c):** lane IDs starting with `LDD` (28 rows) connect intra-region DCs at Truck/Rail/Multimode rates 60–80% cheaper than the equivalent plant→DC route.

## Tooling in this repo

- `sf.py` — small SQL helper. Example: `./sf.py "SELECT * FROM INVENTORY LIMIT 5" --db PK_SUPPLY_CHAIN`
- `build_pk_supply_chain.py` — idempotent rebuilder for the base dataset.
- `extend_data.py` — adds optimisation-friendly columns / rows (idempotent).
- `annotate_and_doc.py` — applies Snowflake metadata (this document is generated from it).
