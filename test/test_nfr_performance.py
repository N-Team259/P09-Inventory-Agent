"""NFR-04 performance and optional resource checks.

The README gives an example guard of less than 3 seconds, not an officially approved
project target. Official latency target, RAM, SCI, grid intensity, and functional unit
remain pending until the QA team provides configuration.
"""

from __future__ import annotations

import importlib.util
import time

import pytest

from tools import smart_tools


def test_twenty_consecutive_tool_calls_example_guard():
    durations = []
    for _ in range(20):
        started = time.perf_counter()
        result = smart_tools.contextual_forecast([10, 12, 14], change=1.0)
        durations.append(time.perf_counter() - started)
        assert result["status"] == "success"

    # README example only; no formally approved numeric latency target exists.
    assert max(durations) < 3.0


def test_psutil_resource_sample_is_optional():
    if importlib.util.find_spec("psutil") is None:
        pytest.skip("Pending - psutil package/configuration not yet provided")

    import psutil

    process = psutil.Process()
    memory_mib = process.memory_info().rss / (1024 * 1024)
    assert memory_mib >= 0


def test_codecarbon_sci_hook_is_optional():
    if importlib.util.find_spec("codecarbon") is None:
        pytest.skip(
            "Pending - CodeCarbon package and SCI configuration "
            "(energy, grid intensity, functional unit) not yet provided"
        )
