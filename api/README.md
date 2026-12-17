# API & Agent Layer (`api/`)

This folder contains the backend server and LLM agent orchestration.

## What goes here
- **FastAPI Server:** Exposes REST endpoints connecting the frontend UI to the mock data and smart tools.
- **AI Agent Integration:** Handles tool-calling logic so the agent can invoke the functions in `tools/` and log executions to `Agent_execution_log`.

**Owner:** Mohamed