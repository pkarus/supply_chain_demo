"""Supply Chain Demo — manually-built ontology over PK_SUPPLY_CHAIN.PUBLIC.

Full coverage of all 17 source tables. Concepts:
    Reference: Region, ProductFamily
    Master:    Location, Product, Supplier, TransportMode, Week
    Junctions: SupplierProduct, BomEntry, PlantCapability,
               InventorySnapshot, Sale, Forecast
    Network:   Lane
    Events:    Shipment, PurchaseOrder, Disruption
    Derived:   single_sourced(Product)

Run from project root:
    .venv/bin/python rai_code/manual/supply_chain.py
"""
from relationalai.semantics import Date, Float, Integer, Model, String, inspect
from relationalai.semantics.std import aggregates as aggs


# Engine sizing — biggest RAI supports on AWS.
# Logic accepts HIGHMEM_X64_L; Prescriptive caps at HIGHMEM_X64_M (no L on either cloud).
# Named so the engines persist between runs and stay warm — same engines back the
# Snowsight notebook AND the deployed Cortex agent.
_LOGIC_NAME, _LOGIC_SIZE = "supply_chain_logic_l", "HIGHMEM_X64_L"
_PRESC_NAME, _PRESC_SIZE = "supply_chain_prescriptive_m", "HIGHMEM_X64_M"


def _build_config():
    """Auto-discover config (active Snowpark session inside Snowflake, or the
    snow CLI's connections.toml locally), then pin reasoners to the biggest
    named engines."""
    try:
        from snowflake.snowpark.context import get_active_session  # type: ignore
        get_active_session()
        from relationalai.config import ConfigFromActiveSession
        cfg = ConfigFromActiveSession()
    except Exception:
        from relationalai.config import create_config
        cfg = create_config()
    cfg.reasoners.logic.name = _LOGIC_NAME
    cfg.reasoners.logic.size = _LOGIC_SIZE
    cfg.reasoners.prescriptive.name = _PRESC_NAME
    cfg.reasoners.prescriptive.size = _PRESC_SIZE
    return cfg


model = Model("supply_chain", config=_build_config())

# =============================================================================
# CONCEPTS
# =============================================================================
# --- time
Week = model.Concept("Week", identify_by={"yearweek": Integer})

# --- reference dimensions
Region = model.Concept("Region", identify_by={"region_code": String})
ProductFamily = model.Concept("ProductFamily", identify_by={"family_name": String})

# --- masters
Location = model.Concept("Location", identify_by={"location_id": String})
Product = model.Concept("Product", identify_by={"sku": String})
Supplier = model.Concept("Supplier", identify_by={"supplier_id": String})
TransportMode = model.Concept("TransportMode", identify_by={"mode": String})

# --- network
Lane = model.Concept("Lane", identify_by={"lane_id": String})

# --- junctions
SupplierProduct = model.Concept(
    "SupplierProduct",
    identify_by={"supplier": Supplier, "product": Product},
)
BomEntry = model.Concept(
    "BomEntry",
    identify_by={"parent": Product, "component": Product},
)
PlantCapability = model.Concept(
    "PlantCapability",
    identify_by={"plant": Location, "product_family": ProductFamily},
)
InventorySnapshot = model.Concept(
    "InventorySnapshot",
    identify_by={"location": Location, "product": Product, "week": Week},
)
Sale = model.Concept(
    "Sale",
    identify_by={"location": Location, "product": Product, "week": Week},
)
Forecast = model.Concept(
    "Forecast",
    identify_by={
        "location": Location,
        "product": Product,
        "week": Week,
        "version": String,
    },
)

# --- events
Shipment = model.Concept("Shipment", identify_by={"shipment_id": String})
PurchaseOrder = model.Concept("PurchaseOrder", identify_by={"po_id": String})
Disruption = model.Concept("Disruption", identify_by={"disruption_id": String})

# =============================================================================
# PROPERTIES & RELATIONSHIPS
# =============================================================================

# --- Region
Region.region_name = model.Property(f"{Region} called {String:region_name}")
Region.description = model.Property(f"{Region} has {String:description}")

# --- ProductFamily
ProductFamily.category = model.Property(f"{ProductFamily} of {String:category}")
ProductFamily.typical_tier = model.Property(f"{ProductFamily} has {String:typical_tier}")
ProductFamily.description = model.Property(f"{ProductFamily} has {String:description}")

# --- Week
Week.year = model.Property(f"{Week} has {Integer:year}")
Week.quarter = model.Property(f"{Week} has {Integer:quarter}")
Week.month = model.Property(f"{Week} has {Integer:month}")
Week.week_of_year = model.Property(f"{Week} has {Integer:week_of_year}")
Week.week_start_date = model.Property(f"{Week} starts on {Date:week_start_date}")
Week.yearmonth = model.Property(f"{Week} in {String:yearmonth}")
Week.yearquarter = model.Property(f"{Week} in {String:yearquarter}")
Week.is_holiday = model.Relationship(f"{Week} is holiday week", short_name="week_is_holiday")  # unary

# --- Location
Location.name = model.Property(f"{Location} has {String:name}")
Location.type = model.Property(f"{Location} has {String:type}")
Location.country = model.Property(f"{Location} located in {String:country}")
Location.region = model.Property(f"{Location} in {Region:region}")
Location.city = model.Property(f"{Location} in {String:city}")
Location.lat = model.Property(f"{Location} at {Float:lat}")
Location.lng = model.Property(f"{Location} at {Float:lng}")
Location.capacity_units = model.Property(f"{Location} has {Integer:capacity_units}")
Location.holding_cost_rate = model.Property(f"{Location} has {Float:holding_cost_rate}")
Location.fixed_cost_per_week = model.Property(f"{Location} has {Float:fixed_cost_per_week}")
Location.storage_capacity_m3 = model.Property(f"{Location} has {Float:storage_capacity_m3}")

# --- Product
Product.product_name = model.Property(f"{Product} called {String:product_name}")
Product.product_family = model.Property(f"{Product} in {ProductFamily:product_family}")
Product.category = model.Property(f"{Product} of {String:category}")
Product.unit_cost = model.Property(f"{Product} has {Float:unit_cost}")
Product.unit_price = model.Property(f"{Product} has {Float:unit_price}")
Product.weight_kg = model.Property(f"{Product} weighs {Float:weight_kg}")
Product.volume_m3 = model.Property(f"{Product} has {Float:volume_m3}")
Product.lifecycle_status = model.Property(f"{Product} has {String:lifecycle_status}")
Product.is_hazmat = model.Relationship(f"{Product} is hazmat", short_name="product_is_hazmat")  # unary

# --- Supplier
Supplier.name = model.Property(f"{Supplier} called {String:name}")
Supplier.country = model.Property(f"{Supplier} located in {String:country}")
Supplier.tier = model.Property(f"{Supplier} in {Integer:tier}")
Supplier.risk_score = model.Property(f"{Supplier} has {Float:risk_score}")
Supplier.payment_terms_days = model.Property(f"{Supplier} has {Integer:payment_terms_days}")
Supplier.on_time_rate = model.Property(f"{Supplier} has {Float:on_time_rate}")
Supplier.quality_rating = model.Property(f"{Supplier} has {Float:quality_rating}")
Supplier.financial_health = model.Property(f"{Supplier} has {String:financial_health}")
Supplier.disruption_probability_annual = model.Property(
    f"{Supplier} has {Float:disruption_probability_annual}"
)
Supplier.recovery_cost_multiplier = model.Property(f"{Supplier} has {Float:recovery_cost_multiplier}")
Supplier.qualification_cost_usd = model.Property(f"{Supplier} has {Float:qualification_cost_usd}")

# --- TransportMode (CO2 fields are joined in from CO2_MATRIX in load step)
TransportMode.avg_speed_kmh = model.Property(f"{TransportMode} has {Float:avg_speed_kmh}")
TransportMode.cost_per_km_per_unit = model.Property(f"{TransportMode} has {Float:cost_per_km_per_unit}")
TransportMode.reliability_score = model.Property(f"{TransportMode} has {Float:reliability_score}")
TransportMode.expedite_premium_vs_sea = model.Property(
    f"{TransportMode} has {Float:expedite_premium_vs_sea}"
)
TransportMode.co2_factor = model.Property(f"{TransportMode} has {Float:co2_factor}")
TransportMode.co2_unit = model.Property(f"{TransportMode} has {String:co2_unit}")

# --- Lane (same-type-slot: origin / destination roles distinguished by field name)
Lane.origin = model.Property(f"{Lane} from {Location:origin}")
Lane.destination = model.Property(f"{Lane} to {Location:destination}")
Lane.mode = model.Property(f"{Lane} via {TransportMode:mode}")
Lane.distance_km = model.Property(f"{Lane} has {Float:distance_km}")
Lane.transit_time_days = model.Property(f"{Lane} has {Float:transit_time_days}")
Lane.lane_cost_per_unit = model.Property(f"{Lane} has {Float:lane_cost_per_unit}")
Lane.max_throughput_units_per_week = model.Property(
    f"{Lane} has {Float:max_throughput_units_per_week}"
)

# --- SupplierProduct
SupplierProduct.lead_time_days = model.Property(f"{SupplierProduct} has {Integer:lead_time_days}")
SupplierProduct.moq = model.Property(f"{SupplierProduct} has {Integer:moq}")
SupplierProduct.price_per_unit = model.Property(f"{SupplierProduct} has {Float:price_per_unit}")
SupplierProduct.ordering_cost_usd = model.Property(f"{SupplierProduct} has {Float:ordering_cost_usd}")
SupplierProduct.is_primary = model.Relationship(f"{SupplierProduct} is primary", short_name="supplier_product_is_primary")  # unary

# --- BomEntry (parent product → component product)
BomEntry.qty_per_assembly = model.Property(f"{BomEntry} has {Float:qty_per_assembly}")

# --- PlantCapability
PlantCapability.capacity_units_per_week = model.Property(
    f"{PlantCapability} has {Float:capacity_units_per_week}"
)
PlantCapability.unit_production_cost = model.Property(
    f"{PlantCapability} has {Float:unit_production_cost}"
)
PlantCapability.capability_rating = model.Property(f"{PlantCapability} has {Float:capability_rating}")
PlantCapability.comment = model.Property(f"{PlantCapability} has {String:comment}")

# --- InventorySnapshot
InventorySnapshot.on_hand_qty = model.Property(f"{InventorySnapshot} has {Float:on_hand_qty}")
InventorySnapshot.safety_stock_qty = model.Property(
    f"{InventorySnapshot} has {Float:safety_stock_qty}"
)
InventorySnapshot.on_order_qty = model.Property(f"{InventorySnapshot} has {Float:on_order_qty}")
InventorySnapshot.in_transit_qty = model.Property(f"{InventorySnapshot} has {Float:in_transit_qty}")
InventorySnapshot.dos_days = model.Property(f"{InventorySnapshot} has {Float:dos_days}")

# --- Sale
Sale.qty_sold = model.Property(f"{Sale} has {Float:qty_sold}")
Sale.revenue = model.Property(f"{Sale} has {Float:revenue}")
Sale.num_orders = model.Property(f"{Sale} has {Integer:num_orders}")
Sale.otif_rate = model.Property(f"{Sale} has {Float:otif_rate}")

# --- Forecast
Forecast.forecast_qty = model.Property(f"{Forecast} has {Float:forecast_qty}")

# --- Shipment (FKs distinguished by role; product, mode bound by FK)
Shipment.origin = model.Property(f"{Shipment} from {Location:origin}")
Shipment.destination = model.Property(f"{Shipment} to {Location:destination}")
Shipment.product = model.Property(f"{Shipment} carries {Product:product}")
Shipment.mode = model.Property(f"{Shipment} via {TransportMode:mode}")
Shipment.depart_week = model.Property(f"{Shipment} departs in {Week:depart_week}")
Shipment.arrive_week = model.Property(f"{Shipment} arrives in {Week:arrive_week}")
Shipment.planned_arrive_week = model.Property(
    f"{Shipment} planned-arrive in {Week:planned_arrive_week}"
)
Shipment.qty = model.Property(f"{Shipment} has {Float:qty}")
Shipment.distance_km = model.Property(f"{Shipment} has {Float:distance_km}")
Shipment.cost = model.Property(f"{Shipment} has {Float:cost}")
Shipment.co2_kg = model.Property(f"{Shipment} has {Float:co2_kg}")
Shipment.status = model.Property(f"{Shipment} has {String:status}")

# --- PurchaseOrder
PurchaseOrder.supplier = model.Property(f"{PurchaseOrder} placed with {Supplier:supplier}")
PurchaseOrder.product = model.Property(f"{PurchaseOrder} for {Product:product}")
PurchaseOrder.location = model.Property(f"{PurchaseOrder} delivered to {Location:location}")
PurchaseOrder.order_week = model.Property(f"{PurchaseOrder} ordered in {Week:order_week}")
PurchaseOrder.due_week = model.Property(f"{PurchaseOrder} due in {Week:due_week}")
PurchaseOrder.ordered_qty = model.Property(f"{PurchaseOrder} has {Float:ordered_qty}")
PurchaseOrder.received_qty = model.Property(f"{PurchaseOrder} has {Float:received_qty}")
PurchaseOrder.unit_price = model.Property(f"{PurchaseOrder} has {Float:unit_price}")
PurchaseOrder.status = model.Property(f"{PurchaseOrder} has {String:status}")

# --- Disruption (FKs and impact_qty are nullable — bound separately)
Disruption.location = model.Property(f"{Disruption} affects {Location:location}")
Disruption.supplier = model.Property(f"{Disruption} affects {Supplier:supplier}")
Disruption.product = model.Property(f"{Disruption} affects {Product:product}")
Disruption.start_week = model.Property(f"{Disruption} starts in {Week:start_week}")
Disruption.end_week = model.Property(f"{Disruption} ends in {Week:end_week}")
Disruption.type = model.Property(f"{Disruption} has {String:type}")
Disruption.severity = model.Property(f"{Disruption} has {String:severity}")
Disruption.impact_qty = model.Property(f"{Disruption} has {Float:impact_qty}")
Disruption.description = model.Property(f"{Disruption} has {String:description}")

# --- derived
single_sourced = model.Relationship(f"Single Sourced: {Product}", short_name="single_sourced")
multi_sourced = model.Relationship(f"Multi-Sourced: {Product}", short_name="multi_sourced")

# --- 8-week demand surrogate (Q7 scope)
Product.demand_8wk = model.Property(f"{Product} has {Float:demand_8wk}")

# --- Q7 decision variable: continuous qty per (Supplier, Product)
SupplierProduct.qty_alloc = model.Property(f"{SupplierProduct} has {Float:qty_alloc}")

# --- Q8 decision variable + cost. The backing Property MUST be Float
# (the solver returns 0.0/1.0 even for binary; writing into an Integer-typed
# Property raises TypeMismatch).
PurchaseOrder.expedite = model.Property(f"{PurchaseOrder} has {Float:expedite}")
PurchaseOrder.expedite_cost = model.Property(f"{PurchaseOrder} has {Float:expedite_cost}")

# =============================================================================
# SOURCE TABLES
# =============================================================================
DB = "PK_SUPPLY_CHAIN.PUBLIC"


class Sources:
    locations = model.Table(f"{DB}.LOCATIONS")
    products = model.Table(f"{DB}.PRODUCTS")
    suppliers = model.Table(f"{DB}.SUPPLIERS")
    supplier_products = model.Table(f"{DB}.SUPPLIER_PRODUCTS")
    calendar = model.Table(f"{DB}.CALENDAR")
    transport_modes = model.Table(f"{DB}.TRANSPORT_MODES")
    co2_matrix = model.Table(f"{DB}.CO2_MATRIX")
    lanes = model.Table(f"{DB}.LANES")
    inventory = model.Table(f"{DB}.INVENTORY")
    sales_actuals = model.Table(f"{DB}.SALES_ACTUALS")
    demand_forecast = model.Table(f"{DB}.DEMAND_FORECAST")
    purchase_orders = model.Table(f"{DB}.PURCHASE_ORDERS")
    shipments = model.Table(f"{DB}.SHIPMENTS")
    bom = model.Table(f"{DB}.BOM")
    plant_product_capability = model.Table(f"{DB}.PLANT_PRODUCT_CAPABILITY")
    disruptions = model.Table(f"{DB}.DISRUPTIONS")
    regions = model.Table(f"{DB}.REGIONS")
    product_families = model.Table(f"{DB}.PRODUCT_FAMILIES")

# =============================================================================
# LOAD: Region
# =============================================================================
model.define(
    r := Region.new(region_code=Sources.regions.REGION_CODE),
    r.region_name(Sources.regions.REGION_NAME),
    r.description(Sources.regions.DESCRIPTION),
)

# =============================================================================
# LOAD: ProductFamily
# =============================================================================
model.define(
    f := ProductFamily.new(family_name=Sources.product_families.FAMILY_NAME),
    f.category(Sources.product_families.CATEGORY),
    f.typical_tier(Sources.product_families.TYPICAL_TIER),
    f.description(Sources.product_families.DESCRIPTION),
)

# =============================================================================
# LOAD: Week (calendar)
# =============================================================================
model.define(
    w := Week.new(yearweek=Sources.calendar.YEARWEEK),
    w.year(Sources.calendar.YEAR),
    w.quarter(Sources.calendar.QUARTER),
    w.month(Sources.calendar.MONTH),
    w.week_of_year(Sources.calendar.WEEK_OF_YEAR),
    w.week_start_date(Sources.calendar.WEEK_START_DATE),
    w.yearmonth(Sources.calendar.YEARMONTH),
    w.yearquarter(Sources.calendar.YEARQUARTER),
)
model.where(
    Week.filter_by(yearweek=Sources.calendar.YEARWEEK),
    Sources.calendar.IS_HOLIDAY_WEEK == True,  # noqa: E712
).define(Week.is_holiday())

# =============================================================================
# LOAD: Location
# =============================================================================
model.define(
    loc := Location.new(location_id=Sources.locations.LOCATION_ID),
    loc.name(Sources.locations.NAME),
    loc.type(Sources.locations.TYPE),
    loc.country(Sources.locations.COUNTRY),
    loc.region(Region.filter_by(region_code=Sources.locations.REGION)),
    loc.city(Sources.locations.CITY),
    loc.lat(Sources.locations.LAT),
    loc.lng(Sources.locations.LNG),
    loc.capacity_units(Sources.locations.CAPACITY_UNITS),
    loc.holding_cost_rate(Sources.locations.HOLDING_COST_RATE),
    loc.fixed_cost_per_week(Sources.locations.FIXED_COST_PER_WEEK),
    loc.storage_capacity_m3(Sources.locations.STORAGE_CAPACITY_M3),
)

# =============================================================================
# LOAD: Product
# =============================================================================
model.define(
    p := Product.new(sku=Sources.products.SKU),
    p.product_name(Sources.products.PRODUCT_NAME),
    p.product_family(ProductFamily.filter_by(family_name=Sources.products.PRODUCT_FAMILY)),
    p.category(Sources.products.CATEGORY),
    p.unit_cost(Sources.products.UNIT_COST),
    p.unit_price(Sources.products.UNIT_PRICE),
    p.weight_kg(Sources.products.WEIGHT_KG),
    p.volume_m3(Sources.products.VOLUME_M3),
    p.lifecycle_status(Sources.products.LIFECYCLE_STATUS),
)
model.where(
    Product.filter_by(sku=Sources.products.SKU),
    Sources.products.HAZMAT_FLAG == True,  # noqa: E712
).define(Product.is_hazmat())

# =============================================================================
# LOAD: Supplier
# =============================================================================
model.define(
    s := Supplier.new(supplier_id=Sources.suppliers.SUPPLIER_ID),
    s.name(Sources.suppliers.NAME),
    s.country(Sources.suppliers.COUNTRY),
    s.tier(Sources.suppliers.TIER),
    s.risk_score(Sources.suppliers.RISK_SCORE),
    s.payment_terms_days(Sources.suppliers.PAYMENT_TERMS_DAYS),
    s.on_time_rate(Sources.suppliers.ON_TIME_RATE),
    s.quality_rating(Sources.suppliers.QUALITY_RATING),
    s.financial_health(Sources.suppliers.FINANCIAL_HEALTH),
    s.disruption_probability_annual(Sources.suppliers.DISRUPTION_PROBABILITY_ANNUAL),
    s.recovery_cost_multiplier(Sources.suppliers.RECOVERY_COST_MULTIPLIER),
    s.qualification_cost_usd(Sources.suppliers.QUALIFICATION_COST_USD),
)

# =============================================================================
# LOAD: TransportMode (base props from TRANSPORT_MODES, CO2 from CO2_MATRIX by mode)
# =============================================================================
model.define(
    tm := TransportMode.new(mode=Sources.transport_modes.MODE),
    tm.avg_speed_kmh(Sources.transport_modes.AVG_SPEED_KMH),
    tm.cost_per_km_per_unit(Sources.transport_modes.COST_PER_KM_PER_UNIT),
    tm.reliability_score(Sources.transport_modes.RELIABILITY_SCORE),
    tm.expedite_premium_vs_sea(Sources.transport_modes.EXPEDITE_PREMIUM_VS_SEA),
)
model.define(TransportMode.filter_by(mode=Sources.co2_matrix.MODE).co2_factor(Sources.co2_matrix.FACTOR))
model.define(TransportMode.filter_by(mode=Sources.co2_matrix.MODE).co2_unit(Sources.co2_matrix.UNIT))

# =============================================================================
# LOAD: SupplierProduct (junction)
# =============================================================================
model.define(
    spx := SupplierProduct.new(
        supplier=Supplier.filter_by(supplier_id=Sources.supplier_products.SUPPLIER_ID),
        product=Product.filter_by(sku=Sources.supplier_products.SKU),
    ),
    spx.lead_time_days(Sources.supplier_products.LEAD_TIME_DAYS),
    spx.moq(Sources.supplier_products.MOQ),
    spx.price_per_unit(Sources.supplier_products.PRICE_PER_UNIT),
    spx.ordering_cost_usd(Sources.supplier_products.ORDERING_COST_USD),
)
model.where(
    SupplierProduct.filter_by(
        supplier=Supplier.filter_by(supplier_id=Sources.supplier_products.SUPPLIER_ID),
        product=Product.filter_by(sku=Sources.supplier_products.SKU),
    ),
    Sources.supplier_products.IS_PRIMARY == True,  # noqa: E712
).define(SupplierProduct.is_primary())

# =============================================================================
# LOAD: Lane (network edges)
# =============================================================================
model.define(
    lane := Lane.new(lane_id=Sources.lanes.LANE_ID),
    lane.origin(Location.filter_by(location_id=Sources.lanes.ORIGIN_LOCATION_ID)),
    lane.destination(Location.filter_by(location_id=Sources.lanes.DESTINATION_LOCATION_ID)),
    lane.mode(TransportMode.filter_by(mode=Sources.lanes.MODE)),
    lane.distance_km(Sources.lanes.DISTANCE_KM),
    lane.transit_time_days(Sources.lanes.TRANSIT_TIME_DAYS),
    lane.lane_cost_per_unit(Sources.lanes.LANE_COST_PER_UNIT),
    lane.max_throughput_units_per_week(Sources.lanes.MAX_THROUGHPUT_UNITS_PER_WEEK),
)

# =============================================================================
# LOAD: BomEntry (parent → component, both Products)
# Self-referential identity: use Product.ref() for the second slot or bare
# Product symbols unify into one variable and the join collapses to 0 rows.
# =============================================================================
_component = Product.ref()
model.where(
    Product.sku == Sources.bom.PARENT_SKU,
    _component.sku == Sources.bom.COMPONENT_SKU,
).define(
    bom := BomEntry.new(parent=Product, component=_component),
    bom.qty_per_assembly(Sources.bom.QTY_PER_ASSEMBLY),
)

# =============================================================================
# LOAD: PlantCapability (plant Location, product family String)
# =============================================================================
model.define(
    pc := PlantCapability.new(
        plant=Location.filter_by(location_id=Sources.plant_product_capability.PLANT_LOCATION_ID),
        product_family=ProductFamily.filter_by(family_name=Sources.plant_product_capability.PRODUCT_FAMILY),
    ),
    pc.capacity_units_per_week(Sources.plant_product_capability.CAPACITY_UNITS_PER_WEEK),
    pc.unit_production_cost(Sources.plant_product_capability.UNIT_PRODUCTION_COST),
    pc.capability_rating(Sources.plant_product_capability.CAPABILITY_RATING),
    pc.comment(Sources.plant_product_capability.COMMENT),
)

# =============================================================================
# LOAD: InventorySnapshot (loc, sku, week)
# =============================================================================
model.define(
    inv := InventorySnapshot.new(
        location=Location.filter_by(location_id=Sources.inventory.LOCATION_ID),
        product=Product.filter_by(sku=Sources.inventory.SKU),
        week=Week.filter_by(yearweek=Sources.inventory.YEARWEEK),
    ),
    inv.on_hand_qty(Sources.inventory.ON_HAND_QTY),
    inv.safety_stock_qty(Sources.inventory.SAFETY_STOCK_QTY),
    inv.on_order_qty(Sources.inventory.ON_ORDER_QTY),
    inv.in_transit_qty(Sources.inventory.IN_TRANSIT_QTY),
    inv.dos_days(Sources.inventory.DOS_DAYS),
)

# =============================================================================
# LOAD: Sale (loc, sku, week)
# =============================================================================
model.define(
    sale := Sale.new(
        location=Location.filter_by(location_id=Sources.sales_actuals.LOCATION_ID),
        product=Product.filter_by(sku=Sources.sales_actuals.SKU),
        week=Week.filter_by(yearweek=Sources.sales_actuals.YEARWEEK),
    ),
    sale.qty_sold(Sources.sales_actuals.QTY_SOLD),
    sale.revenue(Sources.sales_actuals.REVENUE),
    sale.num_orders(Sources.sales_actuals.NUM_ORDERS),
    sale.otif_rate(Sources.sales_actuals.OTIF_RATE),
)

# =============================================================================
# LOAD: Forecast (loc, sku, week, version)
# =============================================================================
model.define(
    fc := Forecast.new(
        location=Location.filter_by(location_id=Sources.demand_forecast.LOCATION_ID),
        product=Product.filter_by(sku=Sources.demand_forecast.SKU),
        week=Week.filter_by(yearweek=Sources.demand_forecast.YEARWEEK),
        version=Sources.demand_forecast.FORECAST_VERSION,
    ),
    fc.forecast_qty(Sources.demand_forecast.FORECAST_QTY),
)

# =============================================================================
# LOAD: PurchaseOrder
# =============================================================================
model.define(
    po := PurchaseOrder.new(po_id=Sources.purchase_orders.PO_ID),
    po.supplier(Supplier.filter_by(supplier_id=Sources.purchase_orders.SUPPLIER_ID)),
    po.product(Product.filter_by(sku=Sources.purchase_orders.SKU)),
    po.location(Location.filter_by(location_id=Sources.purchase_orders.LOCATION_ID)),
    po.order_week(Week.filter_by(yearweek=Sources.purchase_orders.ORDER_YEARWEEK)),
    po.due_week(Week.filter_by(yearweek=Sources.purchase_orders.DUE_YEARWEEK)),
    po.ordered_qty(Sources.purchase_orders.ORDERED_QTY),
    po.received_qty(Sources.purchase_orders.RECEIVED_QTY),
    po.unit_price(Sources.purchase_orders.UNIT_PRICE),
    po.status(Sources.purchase_orders.STATUS),
)

# =============================================================================
# LOAD: Shipment
# =============================================================================
model.define(
    sh := Shipment.new(shipment_id=Sources.shipments.SHIPMENT_ID),
    sh.origin(Location.filter_by(location_id=Sources.shipments.ORIGIN_LOCATION_ID)),
    sh.destination(Location.filter_by(location_id=Sources.shipments.DESTINATION_LOCATION_ID)),
    sh.product(Product.filter_by(sku=Sources.shipments.SKU)),
    sh.mode(TransportMode.filter_by(mode=Sources.shipments.MODE)),
    sh.depart_week(Week.filter_by(yearweek=Sources.shipments.DEPART_YEARWEEK)),
    sh.arrive_week(Week.filter_by(yearweek=Sources.shipments.ARRIVE_YEARWEEK)),
    sh.planned_arrive_week(Week.filter_by(yearweek=Sources.shipments.PLANNED_ARRIVE_YEARWEEK)),
    sh.qty(Sources.shipments.QTY),
    sh.distance_km(Sources.shipments.DISTANCE_KM),
    sh.cost(Sources.shipments.COST),
    sh.co2_kg(Sources.shipments.CO2_KG),
    sh.status(Sources.shipments.STATUS),
)

# =============================================================================
# LOAD: Disruption (nullable FKs/metric bound separately so NULLs don't drop rows)
# =============================================================================
model.define(
    d := Disruption.new(disruption_id=Sources.disruptions.DISRUPTION_ID),
    d.start_week(Week.filter_by(yearweek=Sources.disruptions.START_YEARWEEK)),
    d.end_week(Week.filter_by(yearweek=Sources.disruptions.END_YEARWEEK)),
    d.type(Sources.disruptions.TYPE),
    d.severity(Sources.disruptions.SEVERITY),
    d.description(Sources.disruptions.DESCRIPTION),
)
model.define(
    Disruption.filter_by(disruption_id=Sources.disruptions.DISRUPTION_ID).location(
        Location.filter_by(location_id=Sources.disruptions.LOCATION_ID)
    )
)
model.define(
    Disruption.filter_by(disruption_id=Sources.disruptions.DISRUPTION_ID).supplier(
        Supplier.filter_by(supplier_id=Sources.disruptions.SUPPLIER_ID)
    )
)
model.define(
    Disruption.filter_by(disruption_id=Sources.disruptions.DISRUPTION_ID).product(
        Product.filter_by(sku=Sources.disruptions.SKU)
    )
)
model.define(
    Disruption.filter_by(disruption_id=Sources.disruptions.DISRUPTION_ID).impact_qty(
        Sources.disruptions.IMPACT_QTY
    )
)

# =============================================================================
# DERIVED RULES
# =============================================================================
model.define(single_sourced(Product)).where(
    aggs.count(SupplierProduct).where(SupplierProduct.product == Product).per(Product) == 1
)

model.define(multi_sourced(Product)).where(
    aggs.count(SupplierProduct).where(SupplierProduct.product == Product).per(Product) > 1
)

# 8-week demand surrogate (sum of latest QTY_SOLD)
model.where(
    Sale.product == Product,
    Sale.week == Week,
    Week.yearweek >= 202545,
    Week.yearweek <= 202552,
).define(Product.demand_8wk(aggs.sum(Sale.qty_sold).per(Product)))

# Expedite cost = 18% of ordered value (Q8 budget driver)
model.define(
    PurchaseOrder.expedite_cost(
        PurchaseOrder.ordered_qty * PurchaseOrder.unit_price * 0.18
    )
)


# =============================================================================
# VALIDATION
# =============================================================================
def main():
    print("=== counts per concept ===")
    concepts = [
        ("Region", Region),
        ("ProductFamily", ProductFamily),
        ("Week", Week),
        ("Location", Location),
        ("Product", Product),
        ("Supplier", Supplier),
        ("TransportMode", TransportMode),
        ("Lane", Lane),
        ("SupplierProduct", SupplierProduct),
        ("BomEntry", BomEntry),
        ("PlantCapability", PlantCapability),
        ("InventorySnapshot", InventorySnapshot),
        ("Sale", Sale),
        ("Forecast", Forecast),
        ("Shipment", Shipment),
        ("PurchaseOrder", PurchaseOrder),
        ("Disruption", Disruption),
    ]
    for name, c in concepts:
        df = model.select(aggs.count(c).alias(name)).to_df()
        print(df.to_string(index=False))

    print("\n=== Q2 (regression): top single-source SKU exposure ===")
    q2 = (
        model.where(
            single_sourced(Product),
            SupplierProduct.product == Product,
            SupplierProduct.supplier == Supplier,
            (Product.lifecycle_status == "ACTIVE") | (Product.lifecycle_status == "NPI"),
        )
        .select(
            Product.sku.alias("sku"),
            Product.product_family.family_name.alias("family"),
            Supplier.supplier_id.alias("supplier"),
            Supplier.disruption_probability_annual.alias("p_disrupt"),
            Supplier.financial_health.alias("fin_health"),
        )
        .to_df()
        .sort_values("p_disrupt", ascending=False)
        .head(5)
    )
    print(q2.to_string(index=False))

    print("\n=== Q5 (lite): total CO2 (kg) by transport mode ===")
    q5 = (
        model.where(Shipment.mode == TransportMode)
        .select(
            TransportMode.mode.alias("mode"),
            aggs.sum(Shipment.co2_kg).per(TransportMode).alias("total_co2_kg"),
        )
        .to_df()
        .sort_values("total_co2_kg", ascending=False)
    )
    print(q5.to_string(index=False))

    print("\n=== Q1 (lite): safety-stock breaches at YEARWEEK 202552 ===")
    q1 = (
        model.where(
            InventorySnapshot.week == Week,
            Week.yearweek == 202552,
            InventorySnapshot.location == Location,
            InventorySnapshot.product == Product,
            InventorySnapshot.on_hand_qty < InventorySnapshot.safety_stock_qty,
        )
        .select(
            Location.location_id.alias("loc"),
            Product.sku.alias("sku"),
            InventorySnapshot.on_hand_qty.alias("on_hand"),
            InventorySnapshot.safety_stock_qty.alias("safety"),
            InventorySnapshot.dos_days.alias("dos"),
        )
        .to_df()
        .sort_values("dos")
    )
    print(f"Breach count: {len(q1)}")
    print(q1.head(5).to_string(index=False))

    print("\n=== Q9 (lite): finished goods exposed if SUP_TW_SILICONFAB is down ===")
    q9 = (
        model.where(
            SupplierProduct.supplier == Supplier,
            Supplier.supplier_id == "SUP_TW_SILICONFAB",
            SupplierProduct.product == Product,
            BomEntry.component == Product,
        )
        .select(
            Product.sku.alias("affected_component"),
            BomEntry.parent.sku.alias("exposed_finished_good"),
        )
        .to_df()
        .drop_duplicates()
    )
    print(q9.to_string(index=False))

    print("\n=== schema summary ===")
    schema = inspect.schema(model)
    print(f"Tables: {len(schema.tables)} sources registered")
    print(f"Concepts: {len(concepts)} (declared in this script)")


if __name__ == "__main__":
    main()
