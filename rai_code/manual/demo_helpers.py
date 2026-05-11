"""Helpers for the supply-chain demo notebooks.

Sibling-importable from the notebook (works locally and in Snowflake Workspaces,
where notebooks and sibling .py files share the same stage folder).

Provides:
  - bootstrap_path():       make this dir importable when nbclient/papermill
                            run with cwd = project root.
  - setup_jupyter_compat(): disarm PyRel's running-loop guards (no-op outside
                            an event loop, harmless inside one).
  - setup_viz():            apply the demo's matplotlib rcParams.
  - COLORS / REGION_COLORS / HEALTH_COLORS: shared palettes.
"""
from __future__ import annotations

import os
import sys

__all__ = [
    "bootstrap_path",
    "setup_jupyter_compat",
    "setup_viz",
    "COLORS",
    "REGION_COLORS",
    "HEALTH_COLORS",
]


def bootstrap_path() -> str:
    """Add the directory containing this file to sys.path so siblings import.

    In Snowsight and interactive Jupyter the kernel's cwd is already the
    notebook's directory, so this is a no-op there. In nbclient/papermill the
    parent process's cwd is inherited (often the project root), so the sibling
    module wouldn't be importable without this hop.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    return here


def setup_jupyter_compat() -> None:
    """Disarm PyRel's `raise_if_running_event_loop` guard on the modules that
    use it. ipykernel (and Snowsight) always have a running asyncio loop, so
    sync APIs like `connect_sync` raise; in a notebook the loop has no other
    tasks waiting, so the call is harmless.
    """
    import relationalai.client as _ra_client
    import relationalai.services.reasoners.client as _ra_reasoners_client

    def _noop(*_a, **_k):
        return None

    _ra_client.raise_if_running_event_loop = _noop
    _ra_reasoners_client.raise_if_running_event_loop = _noop


def setup_viz() -> None:
    """Apply the demo's shared matplotlib rcParams."""
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "figure.figsize": (10, 5),
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
    })


COLORS = {
    "good": "#2ca02c",
    "warn": "#ff9800",
    "bad": "#d62728",
    "neutral": "#1f77b4",
    "info": "#9467bd",
}
REGION_COLORS = {"AMER": "#1f77b4", "EMEA": "#2ca02c", "APAC": "#d62728"}
HEALTH_COLORS = {"WEAK": "#d62728", "MODERATE": "#ff9800", "STRONG": "#2ca02c"}
