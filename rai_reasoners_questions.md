# Monday morning at the S&OP desk

A three-act demo over the [`supply_chain`](rai_code/manual/supply_chain.py) ontology — same data, three audiences, increasing reasoner depth. The dataset has a few stories planted: a Suzhou semiconductor shortage in weeks 2025-W08–18, a single-sourced battery module from Mexico, and an APAC→EMEA air lane bleeding CO2.

The flow:

1. **Act 1** — answer a simple question to set the scene (terminal / Python).
2. **Act 2** — pull on the thread. The same model now answers graph questions that would be a recursive-CTE nightmare in plain SQL, with the [rai-graph-analysis](https://github.com/RelationalAI/rai-agent-skills) skill writing the PyRel for you.
3. **Act 3** — open the doors. The model is exposed via Snowflake Intelligence so any analyst can ask the same questions in natural language inside Snowsight.

---

## Act 1 — "Where are we below safety stock?"

The first slide of any Monday S&OP review. One question, one number per region.

**Where you run it:** terminal or notebook against the `supply_chain` model.

```python
from rai_code.manual.supply_chain import model, Week, Location, Product, InventorySnapshot
from relationalai.semantics.std import aggregates as aggs

(model
   .where(
       InventorySnapshot.week.yearweek == 202552,
       InventorySnapshot.on_hand_qty < InventorySnapshot.safety_stock_qty,
       InventorySnapshot.location == Location,
       InventorySnapshot.product == Product,
   )
   .select(Location.region, Product.product_family, aggs.count(InventorySnapshot).alias("at_risk"))
   .to_df())
```

**What the analyst sees:** ~15–20 % of (location, sku) pairs sit below safety stock, concentrated in APAC. Three product families dominate.

**Reasoner workflow:** **R1** — a validation rule. PyRel reads almost the same as the question. This is the version your analyst runs every Monday — and is also the natural launching point for everything that follows.

---

## Act 2 — Pulling on the APAC thread

The analyst stares at the APAC cluster: *why are these particular SKUs breaching?* Three of them are Battery Modules. Battery Modules are single-sourced. The supplier is in Taiwan. Suzhou shortage is fresh in the news.

The next question almost asks itself:

> *If `SUP_TW_SILICONFAB` goes down, which of our finished goods are exposed and where?*

This is a **multi-tier BOM walk**: the supplier provides components, those components feed sub-assemblies, sub-assemblies feed finished goods, finished goods sit in inventory at locations. In SQL it's a recursive CTE you have to babysit. With the [rai-graph-analysis](https://github.com/RelationalAI/rai-agent-skills) skill loaded, it's a few lines of PyRel:

```python
from relationalai.semantics.reasoners.graph import Graph

# BOM as a directed graph: parent → component
bom_graph = Graph(model, directed=True, weighted=False, node_concept=Product)
parent, component = Product.ref(), Product.ref()
model.where(BomEntry.parent == parent, BomEntry.component == component).define(
    bom_graph.Edge.new(src=parent, dst=component))

# Components that SUP_TW_SILICONFAB provides
at_risk_components = SupplierProduct.product.where(
    SupplierProduct.supplier.supplier_id == "SUP_TW_SILICONFAB")

# Reachable() walks the BOM upward — every finished good that ultimately depends on those components
exposed = bom_graph.reachable(from_=at_risk_components)
```

Once the graph result lands on `Product`, the same model answers a second-order question — *where is that exposure currently sitting?* — by joining back to `InventorySnapshot`:

```python
(model.where(
    Product.is_exposed_to_silicon_fab,
    InventorySnapshot.product == Product,
    InventorySnapshot.dos_days < 14)
   .select(InventorySnapshot.location.region, Product.sku, InventorySnapshot.dos_days)
   .to_df())
```

**What this demonstrates:**

- The same ontology that answered Act 1 powers a graph algorithm in Act 2 — no new model, no ETL.
- The RAI skills (`rai-graph-analysis`) write the PyRel from a business framing of the question.
- Graph results flow straight back into queries against the rest of the data — supplier risk, inventory cover, location region — without leaving the model.

**Reasoner workflows demonstrated here:** **G1** (BOM reachability) and **G6** (disruption-impact chain).

---

## Act 3 — Opening the doors via Snowflake Intelligence

The modeler is happy. The S&OP analyst doesn't write PyRel. The CFO doesn't open VS Code. The point of the next step is that they don't have to.

The same model is deployed as a **Snowflake Cortex Agent**. In Snowsight → Snowflake Intelligence, anyone with the right role picks the agent and asks questions in plain English. Cortex translates the question into a PyRel query against the model and returns the answer with a chart — same answer, same data, no glue code.

### The Snowsight demo script

Run these in order — each one builds on the previous and surfaces a different reasoner family. Type them verbatim into the Snowflake Intelligence chat for the `supply_chain` agent.

| # | Ask in Snowsight | What it shows | Backed by |
|---|---|---|---|
| 1 | *"Which products are below safety stock at any of our locations this week?"* | Cortex routes to a simple aggregation — same answer Act 1 gave, but in NL. | **R1** |
| 2 | *"Which active SKUs are single-sourced and have a high-risk supplier?"* | Cortex composes a derived rule — `single_sourced` ∧ `Supplier.risk_score > 0.4`. | **R3** |
| 3 | *"If SUP_TW_SILICONFAB has a disruption, which finished goods are exposed and where do we have less than two weeks of cover?"* | The graph reachability from Act 2, reachable from the chat box. This is the moment that lands. | **G1** + **G6** |
| 4 | *"Which transport lanes are bottlenecks — would a single-edge failure split the network?"* | Bridge-edge analysis on the `Lane` graph. Sets up the CO2 / closure conversation. | **G4** |
| 5 | *"What's the cheapest sourcing split for our high-risk single-sourced SKUs that keeps no supplier above 70 % of any SKU's volume?"* | Cortex hands the question to the prescriptive reasoner — variables on `SupplierProduct`, cost objective, concentration constraint. | **P1** |

Five questions, four reasoner families, one model. The progression is the demo:

- Q1–2 — *the analyst's daily questions* (rules + selects).
- Q3–4 — *what makes RAI different from a SQL warehouse* (graph reasoning over the same model).
- Q5 — *what makes RAI different from a graph database* (optimisation in the same chat).

### What the user actually does

1. Open Snowsight in account `ajb85638`.
2. Snowflake Intelligence → pick the `supply_chain` agent.
3. Run the five questions above in order. Optional: open the "show generated query" panel after each — Cortex shows the PyRel it composed, which is the same code shape as Acts 1 and 2.

> **Setup note.** The agent has to be deployed once via the `rai-cortex-integration` skill — point it at the existing `supply_chain` Model and the agent registration is one PyRel call. After that, the agent stays available in Snowsight Intelligence; redeploy only when the underlying model schema changes.

---

## Catalog — what else this model can answer

The full reasoner landscape for the `supply_chain` model. Anything below is one Claude prompt away from a working PyRel implementation.

### Prescriptive — "What should we do?"

| # | Question | Demo Q | Notable |
|---|---|---|---|
| **P1** | Sourcing split per SKU under a per-supplier concentration cap | Q7 | Cost vs `Supplier.risk_score` — epsilon-constraint sweep |
| **P2** | Which delayed POs to expedite under a $100k freight budget | Q8 | 0/1 knapsack on `InventorySnapshot.dos_days` |
| **P3** | Close which DCs to minimise total cost (fixed + cost-to-serve) | Q6 | Facility location with `Lane` rerouting |
| **P4** | Reroute shipments to hit a CO2 cap at minimum cost increase | Q5 | Cost vs CO2 |
| **P5** | Production allocation across plants over 8 weeks | — | Multi-period; consumes through `BomEntry` |
| **P6** | Qualify which alternate suppliers under a qualification budget | Q2 ext. | Knapsack on `Supplier.qualification_cost_usd` |

### Graph — "What patterns / connectivity exist?"

| # | Question | Demo Q | Algorithm |
|---|---|---|---|
| **G1** | Multi-tier BOM exposure per component | Q9 | `reachable()` |
| **G2** | Transport lanes that are bottlenecks | Q5 ext. | `betweenness_centrality()` |
| **G3** | Which DCs are structurally most central | Q6 ext. | `eigenvector_centrality()` |
| **G4** | Bridge lanes — single-edge cuts | Q5 ext. | WCC + per-edge ablation |
| **G5** | Supplier substitution clusters | — | `louvain()` |
| **G6** | Disruption-impact reachability through BOM | Q3, Q9 | `reachable()` chain |

### Predictive — "What will happen?"

| # | Question | Demo Q | Type |
|---|---|---|---|
| **Pr1** | Forecast 8-week demand per (location, sku) | Q4 ext. | Node regression, temporal |
| **Pr2** | Predict whether a PO will deliver on time | Q3 ext. | Node classification |

### Rules — "Is this valid / what's flagged?"

| # | Question | Demo Q | Type |
|---|---|---|---|
| **R1** | Below-safety-stock flag per (location, sku, week) | Q1 | Validation |
| **R2** | Forecast bias classification by family | Q4 | Derivation |
| **R3** | High-risk single-sourced products | Q2 | Classification |
| **R4** | Disruption-window flag on `Shipment` / `PurchaseOrder` | Q3 | Derivation |

### Multi-reasoner chains

- **C1 — Predictive → Prescriptive (Q7 done right):** forecast demand (**Pr1**) → feed into the sourcing LP (**P1**).
- **C2 — Graph → Prescriptive (Q9 → Q2):** BOM reachability (**G1**/**G6**) yields exposure → knapsack on qualification cost (**P6**) picks alternates.
- **C3 — Rules → Graph:** flag below-safety-stock locations (**R1**) → `distance()` to nearest healthy DC over `Lane` → which DC closures (**P3**) hurt the weakest spots first.

### Demo question coverage

| Demo Q | Topic | Reasoner workflow(s) |
|---|---|---|
| Q1 | Below-safety-stock | **R1** |
| Q2 | Single-source supplier exposure | **R3** + **P6** (chain **C2**) |
| Q3 | Suzhou shortage replay | **R4** + **G6** |
| Q4 | Forecast bias | **R2** + **Pr1** |
| Q5 | CO2 lane swaps | **P4** + **G2** / **G4** |
| Q6 | DC closure | **P3** + **G3** |
| Q7 | Sourcing split | **P1** (chain **C1**) |
| Q8 | Expedite knapsack | **P2** |
| Q9 | BOM exposure | **G1** (chain **C2**) |
| Q10 | Inventory value trend | pure SQL / `model.select()` |
