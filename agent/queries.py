"""Pre-canned demo queries exposed to the Cortex agent via QueryCatalog.

Each function is module-level, takes zero arguments, and returns a single
pandas DataFrame. The docstring becomes the description the agent sees when
choosing which query to call. The underlying logic lives in
`rai_code.manual.demo_queries`; the wrappers here exist to (a) split Q3
into two single-DataFrame queries and (b) drop solver metadata from Q7/Q8.
"""
from rai_code.manual.demo_queries import (
    q1_safety_stock_breaches,
    q2_single_source_exposure,
    q3_suzhou_replay,
    q4_forecast_bias,
    q5_lane_co2_top,
    q6_dc_closure_candidates,
    q7_sourcing_lp,
    q8_expedite_knapsack,
    q9_bom_exposure,
    q10_inventory_value_by_region,
)


def safety_stock_breaches():
    """Q1. Where are we below safety stock right now? Counts of (loc, sku)
    pairs at the latest snapshot week, grouped by region, location, and
    product family, sorted by skus_at_risk descending."""
    return q1_safety_stock_breaches()


def single_source_exposure():
    """Q2. Active and NPI SKUs that are sole-sourced, ranked by their
    supplier's annual disruption probability. Includes risk score,
    financial health, and qualification cost for picking alternates."""
    return q2_single_source_exposure()


def suzhou_po_status_mix():
    """Q3a. SUP_TW_SILICONFAB purchase-order status mix across the Suzhou
    semiconductor shortage window (yearweeks 202508-202518). Shows how POs
    distribute across DELAYED / CONFIRMED / OPEN during the disruption."""
    po_mix, _ = q3_suzhou_replay()
    return po_mix


def suzhou_apac_dos():
    """Q3b. Average days-of-supply by (yearweek, location) for APAC
    locations across the surrounding Suzhou shortage window
    (yearweeks 202506-202522). The dip identifies the impact horizon."""
    _, apac = q3_suzhou_replay()
    return apac


def forecast_bias_by_family():
    """Q4. Average forecast-vs-actual bias per product family since
    yearweek 202501. Negative bias indicates systematic under-forecasting,
    positive bias indicates over-forecasting."""
    return q4_forecast_bias()


def top_co2_lanes():
    """Q5. Top-10 (origin, destination, transport mode) lanes by total CO2
    emissions since yearweek 202501. Use to identify high-emission routes
    that are candidates for mode-shift."""
    return q5_lane_co2_top()


def dc_closure_candidates():
    """Q6. Top-5 distribution centers ranked by fixed_cost_per_week per
    unit of capacity (highest cost-per-unit-capacity first). Closure
    candidates: high fixed cost, low capacity."""
    return q6_dc_closure_candidates()


def sourcing_split_lp():
    """Q7. Optimal multi-source allocation per active multi-sourced SKU
    over the next 8 weeks, minimising total sourcing cost subject to a 70%
    per-supplier concentration cap. Solved as a continuous LP. Returns
    (sku, supplier, qty, price, cost, demand_8wk) for each non-zero
    allocation."""
    alloc, _ = q7_sourcing_lp()
    return alloc


def expedite_knapsack():
    """Q8. Which delayed purchase orders to expedite under a $100K freight
    budget. Maximises units expedited subject to budget cap; expedite cost
    is 18% of ordered value. Solved as a binary knapsack. Returns the
    chosen POs."""
    chosen, _ = q8_expedite_knapsack()
    return chosen


def bom_exposure_silicon_fab():
    """Q9. BOM exposure if SUP_TW_SILICONFAB goes down. For each component
    sourced from that supplier, lists the parent finished-good SKUs that
    consume it. Use as the input to risk-cover analysis."""
    return q9_bom_exposure()


def inventory_value_by_region():
    """Q10. Weekly working-capital inventory value per region, computed as
    sum(on_hand_qty * unit_cost) in millions of USD. Returns a 156-week
    by 3-region trend grid."""
    return q10_inventory_value_by_region()
