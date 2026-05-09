"""Demo Questions Q1-Q10 from DEMO_QUESTIONS.md, implemented against the
manual ontology in supply_chain.py.

Run from project root:
    .venv/bin/python rai_code/manual/demo_queries.py

Importing supply_chain triggers all model.define() statements (lazy until
the first query). Each q<N>() function below answers one demo question.

Q7 (sourcing split) and Q8 (expedite knapsack) are LP / 0-1 knapsack
formulations using `relationalai.semantics.reasoners.prescriptive.Problem`.
"""
from relationalai.semantics import Float, Integer, distinct
from relationalai.semantics.reasoners.prescriptive import Problem
from relationalai.semantics.std import aggregates as aggs

# Model + concepts from the manual ontology. Try the relative import first
# so this file works when imported as part of the `rai_code.manual` package
# (e.g. by the Cortex agent); fall back to the bare import when run as a
# script directly: `.venv/bin/python rai_code/manual/demo_queries.py`.
try:
    from .supply_chain import (
        model,
        BomEntry,
        Forecast,
        InventorySnapshot,
        Location,
        PlantCapability,
        Product,
        ProductFamily,
        PurchaseOrder,
        Region,
        Sale,
        Shipment,
        Supplier,
        SupplierProduct,
        TransportMode,
        Week,
        single_sourced,
    )
except ImportError:
    from supply_chain import (
        model,
        BomEntry,
        Forecast,
        InventorySnapshot,
        Location,
        PlantCapability,
        Product,
        ProductFamily,
        PurchaseOrder,
        Region,
        Sale,
        Shipment,
        Supplier,
        SupplierProduct,
        TransportMode,
        Week,
        single_sourced,
    )


# =============================================================================
# DERIVED PROPERTIES & RELATIONSHIPS for the prescriptive solves
# (Q7 sourcing LP, Q8 expedite knapsack)
# =============================================================================

# Multi-sourced flag — Products with more than one supplier
multi_sourced = model.Relationship(f"Multi-Sourced: {Product}")

# 8-week demand surrogate per Product (sum of last 8 weeks of actual sales)
Product.demand_8wk = model.Property(f"{Product} has {Float:demand_8wk}")

# Q7 decision variable: continuous quantity per (Supplier, Product)
SupplierProduct.qty_alloc = model.Property(f"{SupplierProduct} has {Float:qty_alloc}")

# Q8 decision variable: binary 0/1 expedite per PurchaseOrder, plus cost.
# NOTE: even for binary variables, the backing Property must be Float — the
# solver returns 0.0/1.0 as Float and writing those into an Integer-typed
# Property raises TypeMismatch (Number(38,0) vs Float) at solve time.
PurchaseOrder.expedite = model.Property(f"{PurchaseOrder} has {Float:expedite}")
PurchaseOrder.expedite_cost = model.Property(f"{PurchaseOrder} has {Float:expedite_cost}")

# Multi-sourced rule: > 1 supplier per Product
model.define(multi_sourced(Product)).where(
    aggs.count(SupplierProduct).where(SupplierProduct.product == Product).per(Product) > 1
)

# 8-week demand: sum QTY_SOLD over weeks 202545–202552 per Product
model.where(
    Sale.product == Product,
    Sale.week == Week,
    Week.yearweek >= 202545,
    Week.yearweek <= 202552,
).define(Product.demand_8wk(aggs.sum(Sale.qty_sold).per(Product)))

# Expedite cost: 18% of ordered value (per the Q8 demo SQL stub)
model.define(
    PurchaseOrder.expedite_cost(
        PurchaseOrder.ordered_qty * PurchaseOrder.unit_price * 0.18
    )
)


# =============================================================================
# Q1. Where are we below safety stock right now?
# =============================================================================
def q1_safety_stock_breaches():
    """Latest-week breach pairs grouped by (region, location, family)."""
    # Find latest week
    latest_yw = int(model.select(aggs.max(Week.yearweek).alias("yw")).to_df()["yw"][0])
    return (
        model.where(
            InventorySnapshot.week == Week,
            Week.yearweek == latest_yw,
            InventorySnapshot.location == Location,
            Location.region == Region,
            InventorySnapshot.product == Product,
            Product.product_family == ProductFamily,
            InventorySnapshot.on_hand_qty < InventorySnapshot.safety_stock_qty,
        )
        .select(
            distinct(
                Region.region_code.alias("region"),
                Location.location_id.alias("location"),
                ProductFamily.family_name.alias("family"),
                aggs.count(InventorySnapshot)
                .per(Region, Location, ProductFamily)
                .alias("skus_at_risk"),
            )
        )
        .to_df()
        .sort_values("skus_at_risk", ascending=False)
    )


# =============================================================================
# Q2. Most-exposed single-source SKU
# =============================================================================
def q2_single_source_exposure():
    """Top single-source active SKUs ranked by supplier disruption probability."""
    return (
        model.where(
            single_sourced(Product),
            SupplierProduct.product == Product,
            SupplierProduct.supplier == Supplier,
            (Product.lifecycle_status == "ACTIVE") | (Product.lifecycle_status == "NPI"),
            Product.product_family == ProductFamily,
        )
        .select(
            Product.sku.alias("sku"),
            ProductFamily.family_name.alias("family"),
            Supplier.supplier_id.alias("supplier"),
            Supplier.risk_score.alias("risk"),
            Supplier.financial_health.alias("fin_health"),
            Supplier.disruption_probability_annual.alias("p_disrupt"),
            Supplier.qualification_cost_usd.alias("qual_cost_usd"),
        )
        .to_df()
        .sort_values("p_disrupt", ascending=False)
    )


# =============================================================================
# Q3. Replay the Suzhou semiconductor shortage
# =============================================================================
def q3_suzhou_replay():
    """SUP_TW_SILICONFAB POs during the shortage + APAC DOS over the window."""
    # POs from SUP_TW_SILICONFAB during weeks 202508–202518, grouped by status
    po_mix = (
        model.where(
            PurchaseOrder.supplier == Supplier,
            Supplier.supplier_id == "SUP_TW_SILICONFAB",
            PurchaseOrder.order_week == Week,
            Week.yearweek >= 202508,
            Week.yearweek <= 202518,
        )
        .select(
            distinct(
                PurchaseOrder.status.alias("status"),
                aggs.count(PurchaseOrder).per(PurchaseOrder.status).alias("pos"),
                aggs.sum(PurchaseOrder.ordered_qty).per(PurchaseOrder.status).alias("total_qty"),
            )
        )
        .to_df()
        .sort_values("pos", ascending=False)
    )

    # APAC inventory DOS by (week, location) over the surrounding window
    apac_dos = (
        model.where(
            InventorySnapshot.week == Week,
            Week.yearweek >= 202506,
            Week.yearweek <= 202522,
            InventorySnapshot.location == Location,
            Location.region == Region,
            Region.region_code == "APAC",
        )
        .select(
            distinct(
                Week.yearweek.alias("yearweek"),
                Location.location_id.alias("location"),
                aggs.avg(InventorySnapshot.dos_days)
                .per(Week, Location)
                .alias("avg_dos"),
            )
        )
        .to_df()
        .sort_values(["yearweek", "location"])
    )
    return po_mix, apac_dos


# =============================================================================
# Q4. Forecast bias by family
# =============================================================================
def q4_forecast_bias():
    """Avg forecast-vs-actual bias per family, joining Forecast ↔ Sale on (loc, sku, week)."""
    return (
        model.where(
            Forecast.location == Location,
            Sale.location == Location,
            Forecast.product == Product,
            Sale.product == Product,
            Forecast.week == Week,
            Sale.week == Week,
            Week.yearweek >= 202501,
            Sale.qty_sold > 0,
            Product.product_family == ProductFamily,
        )
        .select(
            distinct(
                ProductFamily.family_name.alias("family"),
                aggs.avg(
                    (Forecast.forecast_qty - Sale.qty_sold) / Sale.qty_sold
                )
                .per(ProductFamily)
                .alias("avg_bias"),
            )
        )
        .to_df()
        .sort_values("avg_bias", key=lambda s: s.abs(), ascending=False)
    )


# =============================================================================
# Q5. Top CO2-emitting lanes since 2025-W01
# =============================================================================
def q5_lane_co2_top():
    """Top-10 (origin, destination, mode) by total CO2 since 2025-W01."""
    origin = Location.ref()
    destination = Location.ref()
    return (
        model.where(
            Shipment.depart_week == Week,
            Week.yearweek >= 202501,
            Shipment.origin == origin,
            Shipment.destination == destination,
            Shipment.mode == TransportMode,
        )
        .select(
            distinct(
                origin.location_id.alias("origin"),
                destination.location_id.alias("destination"),
                TransportMode.mode.alias("mode"),
                aggs.sum(Shipment.co2_kg)
                .per(origin, destination, TransportMode)
                .alias("co2_kg"),
                aggs.sum(Shipment.cost)
                .per(origin, destination, TransportMode)
                .alias("cost"),
                aggs.sum(Shipment.qty)
                .per(origin, destination, TransportMode)
                .alias("qty"),
            )
        )
        .to_df()
        .sort_values("co2_kg", ascending=False)
        .head(10)
    )


# =============================================================================
# Q6. DC closure candidates
# =============================================================================
def q6_dc_closure_candidates():
    """Top-5 DCs by fixed-cost per unit-of-capacity."""
    return (
        model.where(
            Location.type == "DC",
            Location.capacity_units > 0,
        )
        .select(
            Location.location_id.alias("location"),
            Location.country.alias("country"),
            Location.capacity_units.alias("capacity"),
            Location.fixed_cost_per_week.alias("fixed_cost"),
            (
                Location.fixed_cost_per_week * 1.0 / Location.capacity_units
            ).alias("cost_per_unit_cap"),
        )
        .to_df()
        .sort_values("cost_per_unit_cap", ascending=False)
        .head(5)
    )


# =============================================================================
# Q7. Optimal sourcing split — minimum-cost LP with 70% concentration cap
# =============================================================================
def q7_sourcing_lp():
    """Minimize total sourcing cost = sum(qty_alloc * price_per_unit)
    s.t. for each multi-sourced ACTIVE Product:
        sum_s qty_alloc[s, p]  =  demand_8wk[p]               (demand satisfaction)
        qty_alloc[s, p]       <=  0.70 * demand_8wk[p]         (concentration cap)
        qty_alloc[s, p]       >=  0                            (lower bound)

    Demand surrogate: sum of QTY_SOLD over the last 8 weeks of SALES_ACTUALS.
    """
    problem = Problem(model, Float)

    problem.solve_for(
        SupplierProduct.qty_alloc,
        where=[
            SupplierProduct.product == Product,
            multi_sourced(Product),
            Product.lifecycle_status == "ACTIVE",
            Product.demand_8wk > 0,
        ],
        lower=0.0,
        type="cont",
    )

    # Demand satisfaction: sum_s qty_alloc[s, p] = demand_8wk[p]
    problem.satisfy(
        model.where(
            multi_sourced(Product),
            Product.lifecycle_status == "ACTIVE",
            Product.demand_8wk > 0,
        ).require(
            aggs.sum(SupplierProduct.qty_alloc)
            .where(SupplierProduct.product == Product)
            .per(Product)
            == Product.demand_8wk
        ),
        name=["demand", Product.sku],
    )

    # Concentration cap: qty_alloc[s, p] <= 0.7 * demand_8wk[p]
    problem.satisfy(
        model.where(
            SupplierProduct.product == Product,
            multi_sourced(Product),
            Product.lifecycle_status == "ACTIVE",
            Product.demand_8wk > 0,
        ).require(
            SupplierProduct.qty_alloc <= 0.7 * Product.demand_8wk
        ),
        name=["cap", Product.sku],
    )

    problem.minimize(
        aggs.sum(SupplierProduct.qty_alloc * SupplierProduct.price_per_unit)
    )

    problem.solve("highs")
    si = problem.solve_info()

    alloc = (
        model.where(
            SupplierProduct.product == Product,
            multi_sourced(Product),
            SupplierProduct.supplier == Supplier,
            Product.lifecycle_status == "ACTIVE",
            Product.demand_8wk > 0,
            SupplierProduct.qty_alloc > 0.001,
        )
        .select(
            Product.sku.alias("sku"),
            Supplier.supplier_id.alias("supplier"),
            SupplierProduct.qty_alloc.alias("qty"),
            SupplierProduct.price_per_unit.alias("price"),
            (SupplierProduct.qty_alloc * SupplierProduct.price_per_unit).alias("cost"),
            Product.demand_8wk.alias("demand_8wk"),
        )
        .to_df()
        .sort_values(["sku", "qty"], ascending=[True, False])
    )
    return alloc, si


# =============================================================================
# Q8. Expedite knapsack — pick delayed POs to expedite under a $100K budget
# =============================================================================
def q8_expedite_knapsack(budget: float = 100_000.0):
    """Maximize total ordered_qty expedited s.t.
        sum(expedite[po] * expedite_cost[po])  <=  budget       (budget cap)
        expedite[po] in {0, 1}                                  (binary)
    Scope: PurchaseOrders with STATUS='DELAYED' and DUE_YEARWEEK >= 202518.
    expedite_cost = 18% of ordered value (per Q8 demo SQL stub).
    """
    problem = Problem(model, Float)

    problem.solve_for(
        PurchaseOrder.expedite,
        where=[
            PurchaseOrder.status == "DELAYED",
            PurchaseOrder.due_week == Week,
            Week.yearweek >= 202518,
        ],
        lower=0,
        upper=1,
        type="bin",
    )

    # Budget: sum(cost * y) <= budget
    problem.satisfy(
        model.require(
            aggs.sum(PurchaseOrder.expedite * PurchaseOrder.expedite_cost) <= budget
        ),
        name=["budget"],
    )

    # Maximize qty expedited
    problem.maximize(
        aggs.sum(PurchaseOrder.expedite * PurchaseOrder.ordered_qty)
    )

    problem.solve("highs")
    si = problem.solve_info()

    chosen = (
        model.where(
            PurchaseOrder.expedite > 0.5,  # binary, but threshold for fp safety
            PurchaseOrder.product == Product,
            PurchaseOrder.location == Location,
        )
        .select(
            PurchaseOrder.po_id.alias("po"),
            Product.sku.alias("sku"),
            Location.location_id.alias("location"),
            PurchaseOrder.ordered_qty.alias("qty"),
            PurchaseOrder.expedite_cost.alias("cost"),
        )
        .to_df()
        .sort_values("cost", ascending=False)
    )
    return chosen, si


# =============================================================================
# Q9. BOM exposure if SUP_TW_SILICONFAB goes down
# =============================================================================
def q9_bom_exposure():
    """For each component sourced from SUP_TW_SILICONFAB, list the parent
    (finished-good) SKUs that consume it via the BOM."""
    parent = Product.ref()
    return (
        model.where(
            SupplierProduct.supplier == Supplier,
            Supplier.supplier_id == "SUP_TW_SILICONFAB",
            SupplierProduct.product == Product,  # the affected component
            BomEntry.component == Product,
            BomEntry.parent == parent,
        )
        .select(
            distinct(
                Product.sku.alias("affected_component"),
                parent.sku.alias("exposed_finished_good"),
            )
        )
        .to_df()
    )


# =============================================================================
# Q10. Inventory value by region, weekly trend
# =============================================================================
def q10_inventory_value_by_region():
    """Weekly working-capital value (on_hand × unit_cost) summed per region."""
    return (
        model.where(
            InventorySnapshot.week == Week,
            InventorySnapshot.location == Location,
            Location.region == Region,
            InventorySnapshot.product == Product,
        )
        .select(
            distinct(
                Week.yearweek.alias("yearweek"),
                Region.region_code.alias("region"),
                (
                    aggs.sum(
                        InventorySnapshot.on_hand_qty * Product.unit_cost
                    ).per(Week, Region)
                    / 1e6
                ).alias("inv_value_musd"),
            )
        )
        .to_df()
        .sort_values(["yearweek", "region"])
    )


# =============================================================================
# Driver
# =============================================================================
def main():
    print("\n=== Q1: Safety-stock breaches at latest yearweek ===")
    df = q1_safety_stock_breaches()
    total = int(df["skus_at_risk"].astype("int64").sum())
    print(f"breach groups: {len(df)}, total SKUs at risk: {total}")
    print(df.head(10).to_string(index=False))

    print("\n=== Q2: Most-exposed single-source SKU ===")
    print(q2_single_source_exposure().head(10).to_string(index=False))

    print("\n=== Q3a: SUP_TW_SILICONFAB PO mix (weeks 202508–202518) ===")
    po_mix, apac_dos = q3_suzhou_replay()
    print(po_mix.to_string(index=False))
    print("\n=== Q3b: APAC DOS over the surrounding window (head/tail samples) ===")
    print(f"rows: {len(apac_dos)}")
    print(apac_dos.head(5).to_string(index=False))
    print("...")
    print(apac_dos.tail(5).to_string(index=False))

    print("\n=== Q4: Forecast bias by family (since 202501) ===")
    print(q4_forecast_bias().to_string(index=False))

    print("\n=== Q5: Top-10 lanes by CO2 since 202501 ===")
    print(q5_lane_co2_top().to_string(index=False))

    print("\n=== Q6: DC closure candidates (top-5 by cost-per-unit-cap) ===")
    print(q6_dc_closure_candidates().to_string(index=False))

    print("\n=== Q7: Optimal sourcing split (LP, 70% concentration cap) ===")
    alloc, si7 = q7_sourcing_lp()
    print(
        f"status={si7.termination_status} "
        f"obj=${si7.objective_value:,.2f} "
        f"time={si7.solve_time_sec:.2f}s "
        f"rows={len(alloc)}"
    )
    print(alloc.head(15).to_string(index=False))

    print("\n=== Q8: Expedite knapsack (budget $100K, binary y[PO]) ===")
    chosen, si8 = q8_expedite_knapsack()
    spend = float(chosen["cost"].sum()) if len(chosen) else 0.0
    print(
        f"status={si8.termination_status} "
        f"qty_expedited={si8.objective_value:,.2f} "
        f"spend=${spend:,.2f} "
        f"chosen={len(chosen)} POs "
        f"time={si8.solve_time_sec:.2f}s"
    )
    print(chosen.to_string(index=False))

    print("\n=== Q9: BOM exposure if SUP_TW_SILICONFAB is down ===")
    print(q9_bom_exposure().to_string(index=False))

    print("\n=== Q10: Inventory value (M USD) by region, weekly ===")
    df = q10_inventory_value_by_region()
    print(f"rows: {len(df)}")
    print(df.head(6).to_string(index=False))
    print("...")
    print(df.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
