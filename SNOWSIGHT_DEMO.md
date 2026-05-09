# Snowsight demo — `supply_chain` agent

Three questions, three reasoner families, one model. Copy-paste each into the Snowflake Intelligence chat with the `supply_chain` agent selected (PK_SUPPLY_CHAIN.RAI_AGENT.SUPPLY_CHAIN).

The arc: surface a risk → trace it through the supply graph → solve for the cheapest mitigation.

---

## 1. Simple — *"Where's the obvious exposure?"*

> Which active SKUs are single-sourced and have a high-risk supplier?

**Reasoner.** Rules / aggregation. Catalog query: `single_source_exposure`.

**What to look for.** `NW00041` (Battery Module, NPI lifecycle) sole-sourced via `SUP_ZA_GAUTENGFAB` — risk_score 0.55, financial_health WEAK, annual disruption probability 0.275. Three of the top five are Battery Modules.

**Talk track.** *"That's the obvious one. But the dataset has another supplier story buried a level deeper — let's pull on it."*

---

## 2. Graph — *"How deep does that go?"*

> If SUP_TW_SILICONFAB has a disruption, which finished goods are exposed through the BOM?

**Reasoner.** Graph reachability. Catalog query: `bom_exposure_silicon_fab` (component → parent walk). Behind the scenes this is what would otherwise be a recursive CTE.

**What to look for.** Components `NW00031` and `NW00045` propagate up to roughly nine finished-good SKUs (NW00002, NW00005, NW00008, NW00009, NW00010, NW00016, NW00025, NW00027, NW00029). None of these would have shown up in step 1 — single-sourcing risk doesn't surface multi-tier exposure.

**Talk track.** *"That's a recursive walk through the BOM. Same model that answered the safety-stock question — no separate graph database, no ETL."*

---

## 3. Prescriptive — *"What should we actually do?"*

> What's the cheapest sourcing split for our active multi-sourced SKUs that keeps no supplier above 70 % of any SKU's volume?

**Reasoner.** Optimisation (continuous LP via HiGHS). Catalog query: `sourcing_split_lp`.

**What to look for.** Per-SKU allocation across suppliers — usually a 70 / 30 split with the 70 % going to the cheapest supplier and the 30 % keeping a qualified backup alive. The query returns `(sku, supplier, qty, price, cost, demand_8wk)` rows; the total cost is the LP objective.

**Talk track.** *"Same chat, same agent, same ontology — but now it's solving an LP under a real procurement constraint. This is what makes RAI different from a graph database: optimisation lives in the model."*

---

## Why this lands

- Q1 is what the analyst already runs every Monday — sets the scene.
- Q2 is what would be a recursive-CTE nightmare in plain SQL — RAI's graph reasoner does it with `reachable()`.
- Q3 is what a SQL warehouse can't do at all — RAI's prescriptive reasoner formulates and solves the LP from the same model.

To inspect the PyRel the agent ran, expand the **"Show generated query"** panel under each answer in Snowsight. Every query maps back to a function in [agent/queries.py](agent/queries.py), which thinly wraps [rai_code/manual/demo_queries.py](rai_code/manual/demo_queries.py).
