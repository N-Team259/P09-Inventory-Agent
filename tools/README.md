# Smart Tools (`tools/`)

This folder contains the core algorithmic logic and data adapters for the inventory agent.

## What goes here
- **`smart_tools.py`:** The 5 core tools (`smart_balancing`, `contextual_forecast`, `detect_anomalies`, `arrange_fefo`, `choose_storage`) with input validation and docstrings for LLM tool calling.
- **Data Adapters:** Functions that fetch and map data from the Mockoon endpoints (`data/`) into the format expected by each tool.

**Owner:** Aya