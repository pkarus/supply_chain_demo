"""Deploy the supply_chain manual ontology as a Snowflake Intelligence agent.

Run from project root:

    .venv/bin/python -m agent.deploy deploy
    .venv/bin/python -m agent.deploy update
    .venv/bin/python -m agent.deploy status
    .venv/bin/python -m agent.deploy chat "Which products are below safety stock?"
    .venv/bin/python -m agent.deploy teardown

The agent is registered in SNOWFLAKE_INTELLIGENCE.AGENTS so it appears in
Snowsight's Snowflake Intelligence picker immediately. Stored procedures
and the dependency stage live in PK_SUPPLY_CHAIN.RAI_AGENT.
"""
import argparse

from snowflake import snowpark

from relationalai.agent.cortex import (
    CortexAgentManager,
    DeploymentConfig,
    QueryCatalog,
    SourceCodeVerbalizer,
    ToolRegistry,
    discover_imports,
)
from relationalai.config import SnowflakeConnection, create_config

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
AGENT_NAME = "supply_chain"
DATABASE = "PK_SUPPLY_CHAIN"
SCHEMA = "RAI_AGENT"
AGENT_SCHEMA = None  # agent lives in `{DATABASE}.{SCHEMA}` (PK_SUPPLY_CHAIN.RAI_AGENT)
WAREHOUSE = "RAI_XS"


def _agent_location() -> str:
    return AGENT_SCHEMA or f"{DATABASE}.{SCHEMA}"


def _build_manager() -> CortexAgentManager:
    session: snowpark.Session = create_config().get_session(SnowflakeConnection)
    # Ensure the deployment schema exists; deploy fails with "use schema" otherwise.
    session.sql(f"CREATE SCHEMA IF NOT EXISTS {DATABASE}.{SCHEMA}").collect()
    return CortexAgentManager(
        session=session,
        config=DeploymentConfig(
            agent_name=AGENT_NAME,
            database=DATABASE,
            schema=SCHEMA,
            agent_schema=AGENT_SCHEMA,
            warehouse=WAREHOUSE,
            allow_preview=True,  # required for QueryCatalog (PREVIEW)
        ),
    )


# ---------------------------------------------------------------------------
# init_tools - executed inside each sproc invocation. Imports must happen
# inside the function so they resolve from the packaged sproc code.
# ---------------------------------------------------------------------------
def init_tools():
    from rai_code.manual import demo_queries, supply_chain

    from . import queries

    return ToolRegistry().add(
        model=supply_chain.model,
        description=(
            "PK_SUPPLY_CHAIN supply-chain ontology. Concepts: Region, "
            "ProductFamily, Week, Location, Product, Supplier, "
            "TransportMode, Lane, SupplierProduct, BomEntry, "
            "PlantCapability, InventorySnapshot, Sale, Forecast, "
            "Shipment, PurchaseOrder, Disruption. Includes derived "
            "single_sourced(Product) and multi_sourced(Product) flags, "
            "and a per-Product 8-week demand surrogate. The QueryCatalog "
            "answers the ten canonical demo questions (safety-stock "
            "breaches, single-source exposure, Suzhou shortage replay, "
            "forecast bias, CO2 lane analysis, DC closure candidates, "
            "sourcing-split LP, expedite knapsack, BOM exposure, "
            "inventory value trend)."
        ),
        verbalizer=SourceCodeVerbalizer(
            supply_chain.model, supply_chain, demo_queries
        ),
        queries=QueryCatalog(
            queries.safety_stock_breaches,
            queries.single_source_exposure,
            queries.suzhou_po_status_mix,
            queries.suzhou_apac_dos,
            queries.forecast_bias_by_family,
            queries.top_co2_lanes,
            queries.dc_closure_candidates,
            queries.sourcing_split_lp,
            queries.expedite_knapsack,
            queries.bom_exposure_silicon_fab,
            queries.inventory_value_by_region,
        ),
    )


# ---------------------------------------------------------------------------
# CLI commands
# ---------------------------------------------------------------------------
def cmd_deploy(manager: CortexAgentManager) -> None:
    print(
        f"Deploying sprocs to {DATABASE}.{SCHEMA} "
        f"and agent {AGENT_NAME} to {_agent_location()} ..."
    )
    manager.deploy(
        init_tools=init_tools,
        imports=discover_imports(),
        extra_packages=["httpx"],
    )
    print(manager.status())


def cmd_update(manager: CortexAgentManager) -> None:
    print(f"Updating stored procedures for {AGENT_NAME} ...")
    manager.update(
        init_tools=init_tools,
        imports=discover_imports(),
        extra_packages=["httpx"],
    )
    print(manager.status())


def cmd_status(manager: CortexAgentManager) -> None:
    print(manager.status())


def cmd_chat(manager: CortexAgentManager, message: str) -> None:
    chat = manager.chat()
    response = chat.send(message)
    print(response.full_text())


def cmd_teardown(manager: CortexAgentManager) -> None:
    print(
        f"Tearing down agent {AGENT_NAME} from {_agent_location()} "
        f"and sprocs from {DATABASE}.{SCHEMA} ..."
    )
    print("WARNING: this permanently deletes SI conversation history.")
    manager.cleanup()
    print(manager.status())


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Manage the supply_chain Cortex agent lifecycle."
    )
    sub = parser.add_subparsers(dest="command")
    sub.required = True

    sub.add_parser("deploy", help="Create schema, stage, sprocs, and agent")
    sub.add_parser("update", help="Update sprocs without re-registering the agent")
    sub.add_parser("status", help="Print deployment status")

    chat_p = sub.add_parser("chat", help="Send a message to the deployed agent")
    chat_p.add_argument("message", help="Message to send")

    sub.add_parser("teardown", help="Remove all agent resources")

    args = parser.parse_args()
    manager = _build_manager()

    commands = {
        "deploy": lambda: cmd_deploy(manager),
        "update": lambda: cmd_update(manager),
        "status": lambda: cmd_status(manager),
        "chat": lambda: cmd_chat(manager, args.message),
        "teardown": lambda: cmd_teardown(manager),
    }
    commands[args.command]()


if __name__ == "__main__":
    main()
