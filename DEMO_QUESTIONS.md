# PK_SUPPLY_CHAIN — 10 demo questions

Ten questions you can ask of `PK_SUPPLY_CHAIN.PUBLIC` and demonstrably answer from the data. Each entry has a plain-English question, why it matters, the tables involved, a starter SQL stub, and the kind of answer to expect (including the engineered "right answer" where one was planted in the data).

---

## 1. Where are we below safety stock right now?

**Why it matters.** The first slide of any S&OP review — service-level risk visible at a glance.

**Tables.** `INVENTORY`, `LOCATIONS`, `PRODUCTS`.

```sql
WITH latest AS (SELECT MAX(YEARWEEK) yw FROM INVENTORY)
SELECT l.REGION, l.LOCATION_ID, p.PRODUCT_FAMILY, COUNT(*) skus_at_risk
FROM INVENTORY i
JOIN LOCATIONS l ON l.LOCATION_ID = i.LOCATION_ID
JOIN PRODUCTS  p ON p.SKU         = i.SKU
WHERE i.YEARWEEK = (SELECT yw FROM latest)
  AND i.ON_HAND_QTY < i.SAFETY_STOCK_QTY
GROUP BY 1, 2, 3 ORDER BY skus_at_risk DESC;
```

**Expected answer.** A ranked list of (region, DC, family) tuples with a count. ~15-20% of (loc, sku) pairs sit below safety stock at any week.

---

## 2. Which active SKU is most exposed to supplier disruption?

**Why it matters.** Single-sourcing through a high-risk supplier is the kind of exposure that breaks fill rate the moment a port closes.

**Tables.** `SUPPLIER_PRODUCTS`, `SUPPLIERS`, `PRODUCTS`.

```sql
SELECT p.SKU, p.PRODUCT_FAMILY, sp.SUPPLIER_ID,
       s.RISK_SCORE, s.FINANCIAL_HEALTH,
       s.DISRUPTION_PROBABILITY_ANNUAL, s.QUALIFICATION_COST_USD
FROM SUPPLIER_PRODUCTS sp
JOIN PRODUCTS  p ON p.SKU         = sp.SKU
JOIN SUPPLIERS s ON s.SUPPLIER_ID = sp.SUPPLIER_ID
WHERE p.LIFECYCLE_STATUS != 'EOL'
  AND sp.SKU IN (SELECT SKU FROM SUPPLIER_PRODUCTS GROUP BY SKU HAVING COUNT(*) = 1)
ORDER BY s.DISRUPTION_PROBABILITY_ANNUAL DESC;
```

**Expected answer.** `NW00041` (Battery Module, NPI) sole-sourced via `SUP_ZA_GAUTENGFAB` (risk 0.55, financial WEAK, p(disrupt)=0.275/yr) tops the list. Qualification cost ≈ $72k → obvious knapsack pick.

---

## 3. Replay the Suzhou semiconductor shortage — what did it cost us?

**Why it matters.** Disruption story-telling. The dataset has the event wired into POs, shipments, and inventory.

**Tables.** `DISRUPTIONS`, `PURCHASE_ORDERS`, `SHIPMENTS`, `INVENTORY`, `SALES_ACTUALS`.

```sql
-- POs from SUP_TW_SILICONFAB during the shortage window
SELECT STATUS, COUNT(*) pos, SUM(ORDERED_QTY) qty
FROM PURCHASE_ORDERS
WHERE SUPPLIER_ID = 'SUP_TW_SILICONFAB'
  AND ORDER_YEARWEEK BETWEEN 202508 AND 202518
GROUP BY STATUS;

-- Inventory drop at APAC DCs of dependent SKUs over the window
SELECT i.YEARWEEK, l.LOCATION_ID, AVG(i.DOS_DAYS) avg_dos
FROM INVENTORY i JOIN LOCATIONS l USING (LOCATION_ID)
WHERE l.REGION = 'APAC' AND i.YEARWEEK BETWEEN 202506 AND 202522
GROUP BY 1, 2 ORDER BY 1, 2;
```

**Expected answer.** PO mix shifts to `STATUS = DELAYED` over weeks 2025-W08..18; APAC DOS dips through W14-16. Pair with `SALES_ACTUALS` for revenue impact.

---

## 4. Where are we systematically over- or under-forecasting?

**Why it matters.** Bias is more actionable than MAPE — once you know the direction, you fix the model.

**Tables.** `DEMAND_FORECAST`, `SALES_ACTUALS`, `PRODUCTS`.

```sql
SELECT p.PRODUCT_FAMILY,
       ROUND(AVG((f.FORECAST_QTY - s.QTY_SOLD) / NULLIF(s.QTY_SOLD, 0)), 3) avg_bias,
       ROUND(AVG(ABS(f.FORECAST_QTY - s.QTY_SOLD) / NULLIF(s.QTY_SOLD, 0)), 3) mape
FROM DEMAND_FORECAST f
JOIN SALES_ACTUALS s
  ON s.LOCATION_ID = f.LOCATION_ID AND s.SKU = f.SKU AND s.YEARWEEK = f.YEARWEEK
JOIN PRODUCTS p ON p.SKU = f.SKU
WHERE f.YEARWEEK >= 202501
GROUP BY 1 ORDER BY ABS(avg_bias) DESC;
```

**Expected answer.** A bias and MAPE per product family. Where actuals were truncated by stock-outs (during disruption windows), you'll see negative bias — a teachable artifact.

---

## 5. Which lanes blow our CO2 budget, and what's the cheapest swap?

**Why it matters.** Sustainability targets without a quant view of the trade-off are wishful thinking.

**Tables.** `SHIPMENTS`, `LANES`, `CO2_MATRIX`, `TRANSPORT_MODES`.

```sql
WITH lane_co2 AS (
  SELECT s.ORIGIN_LOCATION_ID o, s.DESTINATION_LOCATION_ID d, s.MODE,
         SUM(s.CO2_KG) co2, SUM(s.COST) cost, SUM(s.QTY) qty
  FROM SHIPMENTS s WHERE s.DEPART_YEARWEEK >= 202501
  GROUP BY 1,2,3
)
SELECT * FROM lane_co2 ORDER BY co2 DESC LIMIT 10;
```

**Expected answer.** APAC→EMEA Air lanes dominate CO2. Lane `LWASTE01` (Air London↔Paris) is the obvious swap: pair `LALT01` (Truck) gives the same OD at $12.40 vs $92.50 per unit and ~95% less CO2.

---

## 6. Should we close any DCs?

**Why it matters.** Footprint optimisation is the highest-leverage decision in the data — fixed cost vs cost-to-serve.

**Tables.** `LOCATIONS`, `LANES`, `INVENTORY`, `SALES_ACTUALS`.

```sql
SELECT LOCATION_ID, COUNTRY, CAPACITY_UNITS,
       FIXED_COST_PER_WEEK,
       ROUND(FIXED_COST_PER_WEEK * 1.0 / CAPACITY_UNITS, 4) cost_per_unit_cap
FROM LOCATIONS WHERE TYPE = 'DC'
ORDER BY cost_per_unit_cap DESC LIMIT 5;
```

**Expected answer.** `DC_SE_STOCKHOLM` ($0.054/unit) and `DC_ES_MADRID` ($0.039/unit) lead by ~2× the next DC — closure candidates. Demand naturally picks up on EMEA neighbours via the new DC↔DC `LDD%` lanes plus the existing RDC route.

---

## 7. What's the optimal sourcing split per SKU for the next 8 weeks?

**Why it matters.** Cost vs risk vs supplier concentration — the bread-and-butter procurement question.

**Tables.** `SUPPLIER_PRODUCTS`, `SUPPLIERS`, `DEMAND_FORECAST`, `PRODUCTS`.

```sql
SELECT p.PRODUCT_FAMILY, sp.SKU,
       MAX(CASE WHEN sp.IS_PRIMARY THEN sp.SUPPLIER_ID END) primary_sup,
       MAX(CASE WHEN sp.IS_PRIMARY THEN sp.PRICE_PER_UNIT END) prim_price,
       MIN(CASE WHEN NOT sp.IS_PRIMARY THEN sp.PRICE_PER_UNIT END) sec_price,
       MAX(s_p.RISK_SCORE) prim_risk,
       MIN(s_s.RISK_SCORE) sec_risk
FROM SUPPLIER_PRODUCTS sp
JOIN PRODUCTS  p   ON p.SKU = sp.SKU
LEFT JOIN SUPPLIERS s_p ON s_p.SUPPLIER_ID = sp.SUPPLIER_ID AND sp.IS_PRIMARY
LEFT JOIN SUPPLIERS s_s ON s_s.SUPPLIER_ID = sp.SUPPLIER_ID AND NOT sp.IS_PRIMARY
WHERE p.LIFECYCLE_STATUS = 'ACTIVE'
GROUP BY 1, 2 HAVING sec_price IS NOT NULL
ORDER BY (prim_price - sec_price) DESC;
```

**Expected answer.** A list of dual-source SKUs where the secondary is cheaper than the primary but riskier — the LP's job is to find the split that hits cost minimum subject to a risk cap (e.g., no supplier > 70% of any SKU's volume).

---

## 8. Which delayed POs should we expedite next week with a $100k freight budget?

**Why it matters.** Classic 0/1 knapsack with a clear, business-readable answer.

**Tables.** `PURCHASE_ORDERS`, `INVENTORY`, `PRODUCTS`, `TRANSPORT_MODES`, `SHIPMENTS`.

```sql
WITH delayed AS (
  SELECT po.PO_ID, po.SKU, po.LOCATION_ID, po.DUE_YEARWEEK, po.ORDERED_QTY, po.UNIT_PRICE
  FROM PURCHASE_ORDERS po
  WHERE po.STATUS = 'DELAYED' AND po.DUE_YEARWEEK >= 202518
),
cover AS (
  SELECT i.LOCATION_ID, i.SKU, i.DOS_DAYS
  FROM INVENTORY i WHERE i.YEARWEEK = (SELECT MAX(YEARWEEK) FROM INVENTORY)
)
SELECT d.PO_ID, d.SKU, d.LOCATION_ID, d.ORDERED_QTY,
       c.DOS_DAYS,
       d.ORDERED_QTY * d.UNIT_PRICE * 0.18 estimated_expedite_cost  -- 18% of value as freight upgrade
FROM delayed d JOIN cover c USING (LOCATION_ID, SKU)
ORDER BY c.DOS_DAYS ASC;  -- least cover first = highest OTIF lift
```

**Expected answer.** A ranked list of POs by current days-of-cover ascending. Greedy fill under the $100k cap is the knapsack heuristic; a real solver gets a few % more lift. Expedite cost ratio = 12× (Air vs Sea) per `TRANSPORT_MODES.EXPEDITE_PREMIUM_VS_SEA`.

---

## 9. If `SUP_TW_SILICONFAB` goes down, which finished goods are exposed and where?

**Why it matters.** BOM explosion through the supply graph — the classic graph-database demo.

**Tables.** `SUPPLIER_PRODUCTS`, `BOM`, `INVENTORY`, `LOCATIONS`.

```sql
WITH affected_components AS (
  SELECT SKU FROM SUPPLIER_PRODUCTS
  WHERE SUPPLIER_ID = 'SUP_TW_SILICONFAB'
),
exposed_finished AS (
  SELECT DISTINCT b.PARENT_SKU
  FROM BOM b WHERE b.COMPONENT_SKU IN (SELECT SKU FROM affected_components)
)
SELECT i.LOCATION_ID, i.SKU, i.ON_HAND_QTY, i.DOS_DAYS
FROM INVENTORY i
WHERE i.YEARWEEK = (SELECT MAX(YEARWEEK) FROM INVENTORY)
  AND i.SKU IN (SELECT PARENT_SKU FROM exposed_finished)
  AND i.DOS_DAYS < 14
ORDER BY i.DOS_DAYS ASC;
```

**Expected answer.** A list of (DC, finished SKU, days of cover) where cover is < 2 weeks. This is also where the *production-side* single-plant story lands — Battery Module SKUs are exposed at any DC without coverage because only `PLT_MX_GUADALAJARA` builds them.

---

## 10. What's our inventory value by region, and how has it trended?

**Why it matters.** CFO question — working capital sitting on shelves.

**Tables.** `INVENTORY`, `LOCATIONS`, `PRODUCTS`.

```sql
SELECT i.YEARWEEK, l.REGION,
       ROUND(SUM(i.ON_HAND_QTY * p.UNIT_COST) / 1e6, 2) inventory_value_musd
FROM INVENTORY i
JOIN LOCATIONS l USING (LOCATION_ID)
JOIN PRODUCTS  p USING (SKU)
GROUP BY 1, 2 ORDER BY 1, 2;
```

**Expected answer.** A 156-week × 3-region grid. EMEA carries the most value (densest DC footprint); APAC dips during the Suzhou shortage window as inbound stalls; AMER inflates around the battery recall as buffer stock sits unsold.

---

## How to run

Either of these works:

```bash
# Quick CLI: any of the SQL stubs above, copy/paste:
./sf.py "<paste SQL here>" --db PK_SUPPLY_CHAIN

# Or open the dataset in Snowsight and use these queries verbatim.
```

All metadata is on the database itself — `INFORMATION_SCHEMA.TABLES.COMMENT` / `.COLUMNS.COMMENT` and the tags in `PK_SUPPLY_CHAIN.META` describe everything you need to phrase additional questions.
