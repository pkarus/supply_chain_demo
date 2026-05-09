"""Learn the PyRel paths API by running 5 simple queries against supply_chain.

Run from project root:
    .venv/bin/python rai_code/learn_paths.py

Each query follows the rai-pathfinder template:
    1. Plain-language question (in the section header)
    2. Count-first sanity check (cheap)
    3. Full materialisation (only after the count is reasonable)
    4. Cap rationale (in the comment under the section header)

Adapters (`Product.uses`, `Location.connects_via`, `Location.must_serve`) are
declared once at the top and accumulate onto the imported `supply_chain` model
because PyRel models are append-only — each `model.define()` adds rules that
persist for the lifetime of the Python process.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

# Add rai_code/manual/ to sys.path so `import supply_chain` works regardless of CWD.
sys.path.insert(0, str(Path(__file__).resolve().parent / "manual"))

from supply_chain import (  # noqa: E402
    BomEntry,
    Lane,
    Location,
    Product,
    model,
)
from relationalai.semantics.std.aggregates import count  # noqa: E402
from relationalai.semantics.std.aggregates import sum as agg_sum  # noqa: E402

pd.set_option("display.max_rows", 30)
pd.set_option("display.width", 220)
pd.set_option("display.max_colwidth", 80)


def banner(title: str) -> None:
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


# =============================================================================
# ADAPTERS — declared once, reused by every query below
# =============================================================================
banner("Adapters: Product.uses, Location.connects_via, Location.must_serve")

# (A) Product.uses — binary edge derived from BomEntry(parent, component).
#     Drop qty_per_assembly; path queries don't need it.
Product.uses = model.Relationship(f"{Product:parent} uses {Product:component}")
_comp = Product.ref()
model.where(
    BomEntry.parent == Product,
    BomEntry.component == _comp,
).define(Product.uses(Product, _comp))

# (B) Location.connects_via — 3-arity edge with Lane in the middle field,
#     so p.relationship_fields surfaces the lane that was traversed.
Location.connects_via = model.Relationship(
    f"{Location:origin} connects (via {Lane:lane}) to {Location:destination}"
)
_dest = Location.ref()
model.where(
    Lane.origin == Location,
    Lane.destination == _dest,
).define(Location.connects_via(Location, Lane, _dest))

# (C) Location.must_serve — domain pairing: every PLANT must serve every DC
#     in the same region. Drives the BY pattern in Q5.
Location.must_serve = model.Relationship(
    f"{Location:plant} must serve {Location:dc}"
)
_plant, _dc = Location.ref(), Location.ref()
model.where(
    _plant.type == "PLANT",
    _dc.type == "DC",
    _plant.region == _dc.region,
).define(Location.must_serve(_plant, _dc))

# Adapter sanity check — non-zero counts mean the rules grounded.
adapter_counts = model.select(
    count(Product.uses).alias("product_uses"),
    count(Location.connects_via).alias("location_connects_via"),
    count(Location.must_serve).alias("location_must_serve"),
).to_df()
print(adapter_counts.to_string(index=False))


# =============================================================================
# Q1 — BOM depth cardinality (no specific SKU)
# =============================================================================
# Cap rationale: BOM is a DAG by domain. 3 hops covers the typical
# finished-good → assembly → component chain in this dataset.
banner("Q1 — BOM walks of length 1..3 across all products")

q1 = model.select(
    count(p := model.path(Product.uses.repeat(1, 3)).all_paths()).alias("paths"),
    agg_sum(p, p.length).alias("hops"),
).to_df()
print(q1.to_string(index=False))


# =============================================================================
# Q2 — Multi-tier walk from a specific finished good
# =============================================================================
# Cap rationale: pick the SKU with the most direct components as the demo
# starting point. 4 levels is generous; if BOM goes deeper, count() will tell us.
banner("Q2 — BOM walks from the parent SKU with the most components, up to 4 hops")

# Discover the busiest BOM parent
parent_counts = (
    model.where(BomEntry.parent == Product)
    .select(Product.sku.alias("sku"))
    .to_df()
    .groupby("sku")
    .size()
    .sort_values(ascending=False)
)
print("Top BOM parents (parent_sku, n_direct_components):")
print(parent_counts.head(5).to_string())

if parent_counts.empty:
    print("No BOM parent SKUs found — skipping Q2.")
else:
    demo_sku = str(parent_counts.index[0])
    print(f"\nUsing parent SKU: {demo_sku}")

    src_q2 = Product.ref().filter_by(sku=demo_sku)

    q2_count = model.select(
        count(model.path(src_q2.uses.repeat(1, 4)).all_paths()).alias("paths") | 0
    ).to_df()
    print(f"Path count: {q2_count.iloc[0, 0]}")

    q2_df = (
        model.where(p := model.path(src_q2.uses.repeat(1, 4)).all_paths())
        .select(
            p.alias("path_id"),
            p.length,
            p.nodes["index"],
            Product(p.nodes).sku.alias("sku"),
        )
        .to_df()
    )
    if not q2_df.empty:
        q2_df = q2_df.sort_values(["path_id", "index"]).reset_index(drop=True)
        print(q2_df.head(30).to_string(index=False))
    else:
        print("(no paths materialised)")


# =============================================================================
# Q3 — 1-hop neighbours of a specific origin (lane-adapter smoke test)
# =============================================================================
# Cap rationale: 1 hop only — confirms the 3-arity adapter compiles and that
# `p.relationship_fields` correctly surfaces the Lane id.
banner("Q3 — Locations 1 hop from PLT_MX_GUADALAJARA")

src_q3 = Location.ref().filter_by(location_id="PLT_MX_GUADALAJARA")

q3_df = (
    model.where(p := model.path(src_q3.connects_via.repeat(1, 1)).all_paths())
    .select(
        p.nodes["index"].alias("step"),
        Location(p.nodes).location_id.alias("loc"),
        p.relationship_fields["index"].alias("hop"),
        Lane(p.relationship_fields).lane_id.alias("lane"),
    )
    .to_df()
)
if q3_df.empty:
    print("(no 1-hop neighbours found — does PLT_MX_GUADALAJARA exist as a Lane.origin?)")
else:
    print(q3_df.head(30).to_string(index=False))


# =============================================================================
# Q4 — Up-to-3-hop lane routes between two specific cities
# =============================================================================
# Cap rationale: lane network is cyclic. 3 hops captures direct + 1-stop +
# 2-stop alternatives. count() first because both endpoints are pinned.
banner("Q4 — 1..3-hop lane routes DC_GB_LONDON → DC_FR_PARIS")

# NB: with both endpoints pinned, the typed-ref + filter_by form combined with
# count() trips a PyRel 1.2.2 LQP validator bug ("Unused variable: v_agg").
# Outer-where form is exercised in PyRel's test_dst_constrained_in_outer_where
# and works around the issue.
src_q4 = Location.ref()
dst_q4 = Location.ref()

q4_count = (
    model.where(
        src_q4.location_id == "DC_GB_LONDON",
        dst_q4.location_id == "DC_FR_PARIS",
        p := model.path(src_q4, Location.connects_via.repeat(1, 3), dst_q4).all_paths(),
    )
    .select(count(p).alias("paths"))
    .to_df()
)
print(f"Path count: {q4_count.iloc[0, 0] if not q4_count.empty else 0}")

q4_df = (
    model.where(
        src_q4.location_id == "DC_GB_LONDON",
        dst_q4.location_id == "DC_FR_PARIS",
        p := model.path(src_q4, Location.connects_via.repeat(1, 3), dst_q4).all_paths(),
    )
    .select(
        p.alias("path_id"),
        p.length,
        p.nodes["index"].alias("step"),
        Location(p.nodes).location_id.alias("loc"),
        p.relationship_fields["index"].alias("hop"),
        Lane(p.relationship_fields).lane_id.alias("lane"),
    )
    .to_df()
)
if q4_df.empty:
    print("(no 1..3-hop paths London → Paris found)")
else:
    print(q4_df.sort_values(["path_id", "step"]).head(40).to_string(index=False))


# =============================================================================
# Q5 — BY pattern: plant → DC paths in the same region (≤ 3 hops)
# =============================================================================
# Cap rationale: cross-product of plants × DCs × lane sequences can blow up.
# BY filter via must_serve drops plant→DC pairs that aren't domain-valid;
# count() first to ensure the result is tractable before materialising.
banner("Q5 — physical plant→DC paths within same region (BY must_serve, ≤ 3 hops)")

# Same v_agg workaround as Q4: bind the path in outer-where, then aggregate.
src_q5, dst_q5 = Location.ref(), Location.ref()

q5_count = (
    model.where(
        p := model.path(src_q5, Location.connects_via.repeat(1, 3), dst_q5)
        .where(src_q5.must_serve(dst_q5))
        .all_paths()
    )
    .select(count(p).alias("paths"))
    .to_df()
)
print(f"Path count: {q5_count.iloc[0, 0] if not q5_count.empty else 0}")

q5_df = (
    model.where(
        p := model.path(src_q5, Location.connects_via.repeat(1, 3), dst_q5)
        .where(src_q5.must_serve(dst_q5))
        .all_paths()
    )
    .select(
        p.alias("path_id"),
        src_q5.location_id.alias("plant"),
        dst_q5.location_id.alias("dc"),
        p.length,
        p.nodes["index"].alias("step"),
        Location(p.nodes).location_id.alias("hop_loc"),
        Lane(p.relationship_fields).lane_id.alias("lane"),
    )
    .to_df()
)
if q5_df.empty:
    print("(no plant→DC paths within same region — check connects_via and must_serve)")
else:
    distinct_pairs = q5_df[["plant", "dc"]].drop_duplicates().shape[0]
    print(f"Distinct plant→DC pairs with at least one path: {distinct_pairs}")
    print(q5_df.head(40).to_string(index=False))


banner("Done.")
