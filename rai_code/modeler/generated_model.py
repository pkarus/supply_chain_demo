"""PyRel model: Supply Chain _2"""
from relationalai.semantics import Model, Bool, Date, Float, Integer, String

model = Model("Supply Chain _2")

# ── Source Tables ────────────────────────────────────────────────
class Sources:
    class pk_supply_chain:
        class public:
            bom = model.Table("PK_SUPPLY_CHAIN.PUBLIC.BOM")
            calendar = model.Table("PK_SUPPLY_CHAIN.PUBLIC.CALENDAR")
            co2_matrix = model.Table("PK_SUPPLY_CHAIN.PUBLIC.CO2_MATRIX")
            demand_forecast = model.Table("PK_SUPPLY_CHAIN.PUBLIC.DEMAND_FORECAST")
            disruptions = model.Table("PK_SUPPLY_CHAIN.PUBLIC.DISRUPTIONS")
            inventory = model.Table("PK_SUPPLY_CHAIN.PUBLIC.INVENTORY")
            lanes = model.Table("PK_SUPPLY_CHAIN.PUBLIC.LANES")
            locations = model.Table("PK_SUPPLY_CHAIN.PUBLIC.LOCATIONS")
            plant_product_capability = model.Table("PK_SUPPLY_CHAIN.PUBLIC.PLANT_PRODUCT_CAPABILITY")
            product_families = model.Table("PK_SUPPLY_CHAIN.PUBLIC.PRODUCT_FAMILIES")
            products = model.Table("PK_SUPPLY_CHAIN.PUBLIC.PRODUCTS")
            purchase_orders = model.Table("PK_SUPPLY_CHAIN.PUBLIC.PURCHASE_ORDERS")
            regions = model.Table("PK_SUPPLY_CHAIN.PUBLIC.REGIONS")
            sales_actuals = model.Table("PK_SUPPLY_CHAIN.PUBLIC.SALES_ACTUALS")
            shipments = model.Table("PK_SUPPLY_CHAIN.PUBLIC.SHIPMENTS")
            supplier_products = model.Table("PK_SUPPLY_CHAIN.PUBLIC.SUPPLIER_PRODUCTS")
            suppliers = model.Table("PK_SUPPLY_CHAIN.PUBLIC.SUPPLIERS")
            transport_modes = model.Table("PK_SUPPLY_CHAIN.PUBLIC.TRANSPORT_MODES")

# ── Concepts ─────────────────────────────────────────────────────
Product = model.Concept("Product", identify_by={"sku": String})
model.define(Product.new(sku=Sources.pk_supply_chain.public.products.sku))

ProductFamily = model.Concept("ProductFamily", identify_by={"family_name": String})
model.define(ProductFamily.new(family_name=Sources.pk_supply_chain.public.product_families.family_name))

Location = model.Concept("Location", identify_by={"location_id": String})
model.define(Location.new(location_id=Sources.pk_supply_chain.public.locations.location_id))

Region = model.Concept("Region", identify_by={"region_code": String})
model.define(Region.new(region_code=Sources.pk_supply_chain.public.regions.region_code))

Supplier = model.Concept("Supplier", identify_by={"supplier_id": String})
model.define(Supplier.new(supplier_id=Sources.pk_supply_chain.public.suppliers.supplier_id))

TransportLane = model.Concept("TransportLane", identify_by={"lane_id": String})
model.define(TransportLane.new(lane_id=Sources.pk_supply_chain.public.lanes.lane_id))

TransportMode = model.Concept("TransportMode", identify_by={"mode": String})
model.define(TransportMode.new(mode=Sources.pk_supply_chain.public.transport_modes.mode))

Shipment = model.Concept("Shipment", identify_by={"shipment_id": String})
model.define(Shipment.new(shipment_id=Sources.pk_supply_chain.public.shipments.shipment_id))

PurchaseOrder = model.Concept("PurchaseOrder", identify_by={"po_id": String})
model.define(PurchaseOrder.new(po_id=Sources.pk_supply_chain.public.purchase_orders.po_id))

InventoryPosition = model.Concept("InventoryPosition", identify_by={"location_id": String, "sku": String, "yearweek": Integer})
model.define(InventoryPosition.new(location_id=Sources.pk_supply_chain.public.inventory.location_id, sku=Sources.pk_supply_chain.public.inventory.sku, yearweek=Sources.pk_supply_chain.public.inventory.yearweek))

SalesActuals = model.Concept("SalesActuals", identify_by={"location_id": String, "sku": String, "yearweek": Integer})
model.define(SalesActuals.new(location_id=Sources.pk_supply_chain.public.sales_actuals.location_id, sku=Sources.pk_supply_chain.public.sales_actuals.sku, yearweek=Sources.pk_supply_chain.public.sales_actuals.yearweek))

DemandForecast = model.Concept("DemandForecast", identify_by={"location_id": String, "sku": String, "yearweek": Integer, "forecast_version": String})
model.define(DemandForecast.new(location_id=Sources.pk_supply_chain.public.demand_forecast.location_id, sku=Sources.pk_supply_chain.public.demand_forecast.sku, yearweek=Sources.pk_supply_chain.public.demand_forecast.yearweek, forecast_version=Sources.pk_supply_chain.public.demand_forecast.forecast_version))

BillOfMaterials = model.Concept("BillOfMaterials", identify_by={"parent_sku": String, "component_sku": String})
model.define(BillOfMaterials.new(parent_sku=Sources.pk_supply_chain.public.bom.parent_sku, component_sku=Sources.pk_supply_chain.public.bom.component_sku))

SupplierProductSourcing = model.Concept("SupplierProductSourcing", identify_by={"supplier_id": String, "sku": String})
model.define(SupplierProductSourcing.new(supplier_id=Sources.pk_supply_chain.public.supplier_products.supplier_id, sku=Sources.pk_supply_chain.public.supplier_products.sku))

PlantProductionCapability = model.Concept("PlantProductionCapability", identify_by={"plant_location_id": String, "product_family": String})
model.define(PlantProductionCapability.new(plant_location_id=Sources.pk_supply_chain.public.plant_product_capability.plant_location_id, product_family=Sources.pk_supply_chain.public.plant_product_capability.product_family))

DisruptionEvent = model.Concept("DisruptionEvent", identify_by={"disruption_id": String})
model.define(DisruptionEvent.new(disruption_id=Sources.pk_supply_chain.public.disruptions.disruption_id))

CalendarWeek = model.Concept("CalendarWeek", identify_by={"yearweek": Integer})
model.define(CalendarWeek.new(yearweek=Sources.pk_supply_chain.public.calendar.yearweek))

CO2EmissionFactor = model.Concept("CO2EmissionFactor", identify_by={"mode": String, "unit": String})
model.define(CO2EmissionFactor.new(mode=Sources.pk_supply_chain.public.co2_matrix.mode, unit=Sources.pk_supply_chain.public.co2_matrix.unit))


# ── Properties & Relationships ───────────────────────────────────
Product.belongs_to_product_family = model.Relationship(f"{Product} belongs to {ProductFamily}", short_name="product_belongs_to_product_family")
Product.bill_of_materials_relates_parent_product_to_component_product = model.Relationship(f"{Product} contains {Product}", short_name="bill_of_materials_relates_parent_product_to_component_product")
Product.core_attributes = model.Relationship(f"{Product} has {String:product_name}, {String:category}, {String:product_family}", short_name="product_core_attributes")
model.define(Product.filter_by(sku=Sources.pk_supply_chain.public.products.sku).belongs_to_product_family(ProductFamily.filter_by(family_name=Sources.pk_supply_chain.public.products.product_family)))
model.define(Product.filter_by(sku=Sources.pk_supply_chain.public.bom.parent_sku).bill_of_materials_relates_parent_product_to_component_product(Product.filter_by(sku=Sources.pk_supply_chain.public.bom.component_sku), Sources.pk_supply_chain.public.bom.qty_per_assembly))
model.define(Product.filter_by(sku=Sources.pk_supply_chain.public.products.sku).core_attributes(Sources.pk_supply_chain.public.products.product_name, Sources.pk_supply_chain.public.products.category, Sources.pk_supply_chain.public.products.product_family, Sources.pk_supply_chain.public.products.unit_cost, Sources.pk_supply_chain.public.products.unit_price, Sources.pk_supply_chain.public.products.weight_kg, Sources.pk_supply_chain.public.products.volume_m3, Sources.pk_supply_chain.public.products.hazmat_flag, Sources.pk_supply_chain.public.products.lifecycle_status))

ProductFamily.descriptive_attributes = model.Relationship(f"{ProductFamily} has {String:category} and {String:typical_tier}", short_name="product_family_descriptive_attributes")
model.define(ProductFamily.filter_by(family_name=Sources.pk_supply_chain.public.product_families.family_name).descriptive_attributes(Sources.pk_supply_chain.public.product_families.category, Sources.pk_supply_chain.public.product_families.typical_tier, Sources.pk_supply_chain.public.product_families.description))

Location.plant_production_capability_links_location_to_product_family = model.Relationship(f"{Location} produces {ProductFamily}", short_name="plant_production_capability_links_location_to_product_family")
Location.belongs_to_region = model.Relationship(f"{Location} belongs to {Region}", short_name="location_belongs_to_region")
Location.descriptive_and_operational_attributes = model.Relationship(f"{Location} has {String:name} {String:type} in {String:country}", short_name="location_descriptive_and_operational_attributes")
model.define(Location.filter_by(location_id=Sources.pk_supply_chain.public.plant_product_capability.plant_location_id).plant_production_capability_links_location_to_product_family(ProductFamily.filter_by(family_name=Sources.pk_supply_chain.public.plant_product_capability.product_family), Sources.pk_supply_chain.public.plant_product_capability.capacity_units_per_week, Sources.pk_supply_chain.public.plant_product_capability.unit_production_cost, Sources.pk_supply_chain.public.plant_product_capability.capability_rating))
model.define(Location.filter_by(location_id=Sources.pk_supply_chain.public.locations.location_id).belongs_to_region(Region.filter_by(region_code=Sources.pk_supply_chain.public.locations.region)))
model.define(Location.filter_by(location_id=Sources.pk_supply_chain.public.locations.location_id).descriptive_and_operational_attributes(Sources.pk_supply_chain.public.locations.name, Sources.pk_supply_chain.public.locations.type, Sources.pk_supply_chain.public.locations.country, Sources.pk_supply_chain.public.locations.city, Sources.pk_supply_chain.public.locations.lat, Sources.pk_supply_chain.public.locations.lng, Sources.pk_supply_chain.public.locations.capacity_units, Sources.pk_supply_chain.public.locations.holding_cost_rate, Sources.pk_supply_chain.public.locations.fixed_cost_per_week, Sources.pk_supply_chain.public.locations.storage_capacity_m3))

Region.descriptive_attributes = model.Relationship(f"{Region} has {String:region_name} and {String:description}", short_name="region_descriptive_attributes")
model.define(Region.filter_by(region_code=Sources.pk_supply_chain.public.regions.region_code).descriptive_attributes(Sources.pk_supply_chain.public.regions.region_name, Sources.pk_supply_chain.public.regions.description))

Supplier.product_sourcing = model.Relationship(f"{Supplier} sources {Product}", short_name="supplier_product_sourcing")
Supplier.identity_and_risk_profile = model.Relationship(f"{Supplier} has {String:name} in {String:country}", short_name="supplier_identity_and_risk_profile")
model.define(Supplier.filter_by(supplier_id=Sources.pk_supply_chain.public.supplier_products.supplier_id).product_sourcing(Product.filter_by(sku=Sources.pk_supply_chain.public.supplier_products.sku), Sources.pk_supply_chain.public.supplier_products.lead_time_days, Sources.pk_supply_chain.public.supplier_products.moq, Sources.pk_supply_chain.public.supplier_products.price_per_unit, Sources.pk_supply_chain.public.supplier_products.is_primary, Sources.pk_supply_chain.public.supplier_products.ordering_cost_usd))
model.define(Supplier.filter_by(supplier_id=Sources.pk_supply_chain.public.suppliers.supplier_id).identity_and_risk_profile(Sources.pk_supply_chain.public.suppliers.name, Sources.pk_supply_chain.public.suppliers.country, Sources.pk_supply_chain.public.suppliers.tier, Sources.pk_supply_chain.public.suppliers.risk_score, Sources.pk_supply_chain.public.suppliers.payment_terms_days, Sources.pk_supply_chain.public.suppliers.on_time_rate, Sources.pk_supply_chain.public.suppliers.quality_rating, Sources.pk_supply_chain.public.suppliers.financial_health, Sources.pk_supply_chain.public.suppliers.disruption_probability_annual, Sources.pk_supply_chain.public.suppliers.recovery_cost_multiplier, Sources.pk_supply_chain.public.suppliers.qualification_cost_usd))

TransportLane.connects_origin_and_destination_locations = model.Relationship(f"{TransportLane} runs from {Location} to {Location}", short_name="transport_lane_connects_origin_and_destination_locations")
TransportLane.traversed_by_transport_mode = model.Relationship(f"{TransportLane} traversed by {TransportMode}", short_name="transport_lane_traversed_by_transport_mode")
TransportLane.operational_attributes = model.Relationship(f"{TransportLane} has operational metrics {Float:distance_km} {Float:transit_time_days} {Float:lane_cost_per_unit}", short_name="transport_lane_operational_attributes")
model.define(TransportLane.filter_by(lane_id=Sources.pk_supply_chain.public.lanes.lane_id).connects_origin_and_destination_locations(Location.filter_by(location_id=Sources.pk_supply_chain.public.lanes.origin_location_id), Location.filter_by(location_id=Sources.pk_supply_chain.public.lanes.origin_location_id)))
model.define(TransportLane.filter_by(lane_id=Sources.pk_supply_chain.public.lanes.lane_id).traversed_by_transport_mode(TransportMode.filter_by(mode=Sources.pk_supply_chain.public.lanes.mode)))
model.define(TransportLane.filter_by(lane_id=Sources.pk_supply_chain.public.lanes.lane_id).operational_attributes(Sources.pk_supply_chain.public.lanes.distance_km, Sources.pk_supply_chain.public.lanes.transit_time_days, Sources.pk_supply_chain.public.lanes.lane_cost_per_unit, Sources.pk_supply_chain.public.lanes.max_throughput_units_per_week))

TransportMode.co2_emission_factor_keyed_by_transport_mode = model.Relationship(f"{TransportMode} has {CO2EmissionFactor}", short_name="co2_emission_factor_keyed_by_transport_mode")
TransportMode.operational_attributes = model.Relationship(f"{TransportMode} has {Float:avg_speed_kmh}, {Float:cost_per_km_per_unit}, {Float:reliability_score}", short_name="transport_mode_operational_attributes")
model.define(TransportMode.filter_by(mode=Sources.pk_supply_chain.public.transport_modes.mode).operational_attributes(Sources.pk_supply_chain.public.transport_modes.avg_speed_kmh, Sources.pk_supply_chain.public.transport_modes.cost_per_km_per_unit, Sources.pk_supply_chain.public.transport_modes.reliability_score, Sources.pk_supply_chain.public.transport_modes.expedite_premium_vs_sea))

Shipment.traverses_transport_lane = model.Relationship(f"{Shipment} traverses {String:origin_location_id}", short_name="shipment_traverses_transport_lane")
Shipment.carries_product = model.Relationship(f"{Shipment} carries {Product}", short_name="shipment_carries_product")
Shipment.uses_transport_mode = model.Relationship(f"{Shipment} uses {TransportMode}", short_name="shipment_uses_transport_mode")
Shipment.departs_and_arrives_in_calendar_week = model.Relationship(f"{Shipment} departs in {CalendarWeek} arrives in {CalendarWeek}", short_name="shipment_departs_and_arrives_in_calendar_week")
Shipment.originates_from_and_is_destined_for_location = model.Relationship(f"{Shipment} moves from {Location} to {Location}", short_name="shipment_originates_from_and_is_destined_for_location")
Shipment.movement_and_cost_attributes = model.Relationship(f"{Shipment} has {Float:qty} units over {Float:distance_km} km", short_name="shipment_movement_and_cost_attributes")
model.define(Shipment.filter_by(shipment_id=Sources.pk_supply_chain.public.shipments.shipment_id).traverses_transport_lane(Sources.pk_supply_chain.public.shipments.origin_location_id, Sources.pk_supply_chain.public.shipments.destination_location_id, Sources.pk_supply_chain.public.shipments.mode))
model.define(Shipment.filter_by(shipment_id=Sources.pk_supply_chain.public.shipments.shipment_id).carries_product(Product.filter_by(sku=Sources.pk_supply_chain.public.shipments.sku)))
model.define(Shipment.filter_by(shipment_id=Sources.pk_supply_chain.public.shipments.shipment_id).uses_transport_mode(TransportMode.filter_by(mode=Sources.pk_supply_chain.public.shipments.mode)))
model.define(Shipment.filter_by(shipment_id=Sources.pk_supply_chain.public.shipments.shipment_id).departs_and_arrives_in_calendar_week(CalendarWeek.filter_by(yearweek=Sources.pk_supply_chain.public.shipments.depart_yearweek), CalendarWeek.filter_by(yearweek=Sources.pk_supply_chain.public.shipments.depart_yearweek), CalendarWeek.filter_by(yearweek=Sources.pk_supply_chain.public.shipments.depart_yearweek)))
model.define(Shipment.filter_by(shipment_id=Sources.pk_supply_chain.public.shipments.shipment_id).originates_from_and_is_destined_for_location(Location.filter_by(location_id=Sources.pk_supply_chain.public.shipments.origin_location_id), Location.filter_by(location_id=Sources.pk_supply_chain.public.shipments.origin_location_id)))
model.define(Shipment.filter_by(shipment_id=Sources.pk_supply_chain.public.shipments.shipment_id).movement_and_cost_attributes(Sources.pk_supply_chain.public.shipments.qty, Sources.pk_supply_chain.public.shipments.distance_km, Sources.pk_supply_chain.public.shipments.cost, Sources.pk_supply_chain.public.shipments.co2_kg, Sources.pk_supply_chain.public.shipments.status))

PurchaseOrder.placed_with_supplier = model.Relationship(f"{PurchaseOrder} placed with {Supplier}", short_name="purchase_order_placed_with_supplier")
PurchaseOrder.covers_product = model.Relationship(f"{PurchaseOrder} covers {Product}", short_name="purchase_order_covers_product")
PurchaseOrder.destined_for_location = model.Relationship(f"{PurchaseOrder} destined for {Location}", short_name="purchase_order_destined_for_location")
PurchaseOrder.ordered_and_due_in_calendar_week = model.Relationship(f"{PurchaseOrder} ordered in {CalendarWeek} due in {CalendarWeek}", short_name="purchase_order_ordered_and_due_in_calendar_week")
PurchaseOrder.quantity_and_pricing_attributes = model.Relationship(f"{PurchaseOrder} has {Float:ordered_qty} ordered and {Float:received_qty} received", short_name="purchase_order_quantity_and_pricing_attributes")
model.define(PurchaseOrder.filter_by(po_id=Sources.pk_supply_chain.public.purchase_orders.po_id).placed_with_supplier(Supplier.filter_by(supplier_id=Sources.pk_supply_chain.public.purchase_orders.supplier_id)))
model.define(PurchaseOrder.filter_by(po_id=Sources.pk_supply_chain.public.purchase_orders.po_id).covers_product(Product.filter_by(sku=Sources.pk_supply_chain.public.purchase_orders.sku)))
model.define(PurchaseOrder.filter_by(po_id=Sources.pk_supply_chain.public.purchase_orders.po_id).destined_for_location(Location.filter_by(location_id=Sources.pk_supply_chain.public.purchase_orders.location_id)))
model.define(PurchaseOrder.filter_by(po_id=Sources.pk_supply_chain.public.purchase_orders.po_id).ordered_and_due_in_calendar_week(CalendarWeek.filter_by(yearweek=Sources.pk_supply_chain.public.purchase_orders.order_yearweek), CalendarWeek.filter_by(yearweek=Sources.pk_supply_chain.public.purchase_orders.order_yearweek)))
model.define(PurchaseOrder.filter_by(po_id=Sources.pk_supply_chain.public.purchase_orders.po_id).quantity_and_pricing_attributes(Sources.pk_supply_chain.public.purchase_orders.ordered_qty, Sources.pk_supply_chain.public.purchase_orders.received_qty, Sources.pk_supply_chain.public.purchase_orders.status, Sources.pk_supply_chain.public.purchase_orders.unit_price))

InventoryPosition.held_at_location = model.Relationship(f"{InventoryPosition} held at {Location}", short_name="inventory_position_held_at_location")
InventoryPosition.tracks_product = model.Relationship(f"{InventoryPosition} tracks {Product}", short_name="inventory_position_tracks_product")
InventoryPosition.snapshotted_in_calendar_week = model.Relationship(f"{InventoryPosition} has inventory in {CalendarWeek}", short_name="inventory_position_snapshotted_in_calendar_week")
InventoryPosition.quantity_attributes = model.Relationship(f"{InventoryPosition} has {Float:on_hand_qty} on hand", short_name="inventory_position_quantity_attributes")
model.define(InventoryPosition.filter_by(location_id=Sources.pk_supply_chain.public.inventory.location_id, sku=Sources.pk_supply_chain.public.inventory.sku, yearweek=Sources.pk_supply_chain.public.inventory.yearweek).quantity_attributes(Sources.pk_supply_chain.public.inventory.on_hand_qty, Sources.pk_supply_chain.public.inventory.safety_stock_qty, Sources.pk_supply_chain.public.inventory.on_order_qty, Sources.pk_supply_chain.public.inventory.in_transit_qty, Sources.pk_supply_chain.public.inventory.dos_days))

SalesActuals.recorded_at_location = model.Relationship(f"{SalesActuals} recorded at {Location}", short_name="sales_actuals_recorded_at_location")
SalesActuals.for_product = model.Relationship(f"{SalesActuals} has sales actuals for {Product}", short_name="sales_actuals_for_product")
SalesActuals.occur_in_calendar_week = model.Relationship(f"{SalesActuals} occurs in {CalendarWeek}", short_name="sales_actuals_occur_in_calendar_week")
SalesActuals.performance_attributes = model.Relationship(f"{SalesActuals} has {Float:qty_sold} sold, {Float:revenue} revenue", short_name="sales_actuals_performance_attributes")
model.define(SalesActuals.filter_by(location_id=Sources.pk_supply_chain.public.sales_actuals.location_id, sku=Sources.pk_supply_chain.public.sales_actuals.sku, yearweek=Sources.pk_supply_chain.public.sales_actuals.yearweek).performance_attributes(Sources.pk_supply_chain.public.sales_actuals.qty_sold, Sources.pk_supply_chain.public.sales_actuals.revenue, Sources.pk_supply_chain.public.sales_actuals.num_orders, Sources.pk_supply_chain.public.sales_actuals.otif_rate))

DemandForecast.planned_for_location = model.Relationship(f"{DemandForecast} planned for {Location}", short_name="demand_forecast_planned_for_location")
DemandForecast.covers_product = model.Relationship(f"{DemandForecast} covers {Product}", short_name="demand_forecast_covers_product")
DemandForecast.projected_in_calendar_week = model.Relationship(f"{DemandForecast} has forecast in {CalendarWeek}", short_name="demand_forecast_projected_in_calendar_week")
DemandForecast.quantity_attributes = model.Property(f"{DemandForecast} has {Float:forecast_qty}", short_name="demand_forecast_quantity_attributes")
model.define(DemandForecast.filter_by(location_id=Sources.pk_supply_chain.public.demand_forecast.location_id, sku=Sources.pk_supply_chain.public.demand_forecast.sku, yearweek=Sources.pk_supply_chain.public.demand_forecast.yearweek, forecast_version=Sources.pk_supply_chain.public.demand_forecast.forecast_version).quantity_attributes(Sources.pk_supply_chain.public.demand_forecast.forecast_qty))

PlantProductionCapability.commentary = model.Property(f"{PlantProductionCapability} has comment {String:comment}", short_name="plant_production_capability_commentary")
model.define(PlantProductionCapability.filter_by(plant_location_id=Sources.pk_supply_chain.public.plant_product_capability.plant_location_id, product_family=Sources.pk_supply_chain.public.plant_product_capability.product_family).commentary(Sources.pk_supply_chain.public.plant_product_capability.comment))

DisruptionEvent.affects_location = model.Relationship(f"{DisruptionEvent} affects {Location}", short_name="disruption_event_affects_location")
DisruptionEvent.affects_supplier = model.Relationship(f"{DisruptionEvent} affects {Supplier}", short_name="disruption_event_affects_supplier")
DisruptionEvent.impacts_product = model.Relationship(f"{DisruptionEvent} impacts {Product}", short_name="disruption_event_impacts_product")
DisruptionEvent.spans_calendar_weeks = model.Relationship(f"{DisruptionEvent} spans from {CalendarWeek} to {CalendarWeek}", short_name="disruption_event_spans_calendar_weeks")
DisruptionEvent.descriptive_and_impact_attributes = model.Relationship(f"{DisruptionEvent} has {String:type} severity {String:severity} impacting {Float:impact_qty}", short_name="disruption_event_descriptive_and_impact_attributes")
model.define(DisruptionEvent.filter_by(disruption_id=Sources.pk_supply_chain.public.disruptions.disruption_id).affects_location(Location.filter_by(location_id=Sources.pk_supply_chain.public.disruptions.location_id)))
model.define(DisruptionEvent.filter_by(disruption_id=Sources.pk_supply_chain.public.disruptions.disruption_id).affects_supplier(Supplier.filter_by(supplier_id=Sources.pk_supply_chain.public.disruptions.supplier_id)))
model.define(DisruptionEvent.filter_by(disruption_id=Sources.pk_supply_chain.public.disruptions.disruption_id).impacts_product(Product.filter_by(sku=Sources.pk_supply_chain.public.disruptions.sku)))
model.define(DisruptionEvent.filter_by(disruption_id=Sources.pk_supply_chain.public.disruptions.disruption_id).spans_calendar_weeks(CalendarWeek.filter_by(yearweek=Sources.pk_supply_chain.public.disruptions.start_yearweek), CalendarWeek.filter_by(yearweek=Sources.pk_supply_chain.public.disruptions.start_yearweek)))
model.define(DisruptionEvent.filter_by(disruption_id=Sources.pk_supply_chain.public.disruptions.disruption_id).descriptive_and_impact_attributes(Sources.pk_supply_chain.public.disruptions.type, Sources.pk_supply_chain.public.disruptions.severity, Sources.pk_supply_chain.public.disruptions.impact_qty, Sources.pk_supply_chain.public.disruptions.description))

CalendarWeek.time_attributes = model.Relationship(f"{CalendarWeek} has {Integer:year} {Integer:quarter} {Integer:month}", short_name="calendar_week_time_attributes")
model.define(CalendarWeek.filter_by(yearweek=Sources.pk_supply_chain.public.calendar.yearweek).time_attributes(Sources.pk_supply_chain.public.calendar.year, Sources.pk_supply_chain.public.calendar.quarter, Sources.pk_supply_chain.public.calendar.month, Sources.pk_supply_chain.public.calendar.week_of_year, Sources.pk_supply_chain.public.calendar.week_start_date, Sources.pk_supply_chain.public.calendar.yearmonth, Sources.pk_supply_chain.public.calendar.yearquarter, Sources.pk_supply_chain.public.calendar.is_holiday_week))

