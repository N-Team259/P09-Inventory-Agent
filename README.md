# P09: Smart Materials and Supplies Inventory Monitoring Agent

**Team:** N-Team (AI Engineering Team)  
**Course:** Software Engineering  
**Instructor:** Dr. Mona Dawood  
**Repository:** https://github.com/N-Team259/P09-Inventory-Agent

---

## 1. Project Overview

P09 is an interactive AI-assisted inventory monitoring system designed to track materials and supplies across warehouses and laboratories. The system bridges the gap between recorded inventory balances and actual stock by proactively detecting shortages, expirations, duplicate entries, and abnormal withdrawals.

The architecture follows a human-in-the-loop governance model: the AI agent analyzes data using five specialized tools and proposes action drafts (transfers, reorder suggestions, audit alerts, disposal reports), while final approval or rejection remains strictly restricted to authorized human supervisors.

---

## 2. System Architecture and Data Strategy

The project utilizes a four-layer hybrid architecture:

1. **Web Interface (Frontend):** Adaptive role-based user interfaces built for five distinct operational and supervisory roles.
2. **Backend and Agent Layer (FastAPI):** Manages REST endpoints, role-based access control (RBAC), execution logging, and a bounded agent loop (maximum of 5 rounds per request with per-tool timeouts) connected to an online LLM API.
3. **Smart Tools Layer (Python):** Five standalone analytical modules with strict input validation and standardized interfaces for tool calling.
4. **Data Layer:** Uses a local SQLite 3 database (`synthetic data only`) alongside a Mockoon environment (`data/demo.json`) to support rapid API development and testing across 8 core tables:
   - `departments`
   - `items`
   - `batches`
   - `stock_movements`
   - `storage_locations`
   - `users`
   - `action_drafts`
   - `agent_execution_log`

All API keys and sensitive configurations are stored exclusively in a local `.env` file and excluded from version control via `.gitignore`.

---

## 3. Repository Structure

```text
P09-Inventory-Agent/
├── data/         Mockoon environment files, synthetic datasets, and SQLite database files
├── tools/        Core Python algorithms (smart_tools.py) and data adapters
├── api/          FastAPI backend server, agent orchestration loop, and LLM integration
├── frontend/     User interface screens and client-side API integration
├── tests/        Unit tests, API validation, and NFR/performance test suites
├── docs/         Project documentation, diagrams, requirements, and member reports
└── README.md     Main project documentation
```

---

## 4. Team Roles and Contributions

| Member | Role | Primary Responsibilities |
| :--- | :--- | :--- |
| **Zainab Al-Hawra Maher Muslim** | Requirements Analyst and QA | Functional/non-functional requirements (FR/NFR/CON), user stories, Use Case/ERD/Sequence diagrams, and traceability matrix. |
| **Maryam Amjad Mohsen** | Database Engineer | SQLite 3 database design and implementation, synthetic data generation, Mockoon environment setup, and data dictionary. |
| **Aya Amjad Hameed** | Smart Tools Developer | Design and implementation of the five core analytical tools with input validation and data adapters. |
| **Muhammad Jaber Farhan** | Backend Developer and Agent Integrator | FastAPI server, REST endpoints, online LLM API integration, bounded agent loop, RBAC enforcement, and execution logging. |
| **Sajad Ayed Jadow** | UI/UX Developer | Design and implementation of the adaptive web interfaces covering the five RBAC roles. |
| **Nour Al-Deen Basim Raheem** | Testing and Validation Engineer | Unit testing, system/UAT testing, verification of NFR-01 to NFR-05, response time benchmarking, and RAM/SCI measurement. |

---

## 5. Role-Based Access Control (RBAC)

The system enforces segregation of duties through a unified login interface supporting five roles:

- **Receiving Clerk:** Registers new shipments, manages item data, and views entry logs. Cannot approve drafts or dispatch stock.
- **Dispatch and Transfer Clerk:** Submits dispatch and inter-warehouse transfer requests (saved as drafts) and views read-only inventory availability.
- **Inventory Auditor:** Runs analytical queries, demand forecasting, FEFO expiry checks, and movement audits.
- **Warehouse Supervisor:** Oversees an assigned warehouse, manages warehouse staff, and holds authority to approve or reject action drafts.
- **General Manager / System Admin:** Full oversight across all warehouses, user/role management, enterprise reporting, and approval of major transfers.

---

## 6. The Five Smart Tools

1. **Smart Balancing and Internal Transfer (`smart_balancing`):** Identifies shortages and surpluses across departments against minimum limits and proposes internal transfers.
2. **Contextual Forecast and Simulation (`contextual_forecast`):** Estimates upcoming consumption based on historical monthly usage and a configurable change factor.
3. **Forensic Audit and Anomaly Detection (`detect_anomalies`):** Reviews inventory withdrawal records and flags unusually large withdrawals exceeding twice the average.
4. **FEFO and Cold Chain Guard (`arrange_fefo`):** Sorts inventory batches by earliest expiration date (First-Expired, First-Out) and issues warnings when remaining stock exceeds expected consumption before expiry.
5. **Spatial Planning and Safety (`choose_storage`):** Selects a suitable and available storage location based on cooling, safety, and hazardous-material constraints.

---

## 7. Non-Functional Requirements Summary

- **NFR-01 (Validation):** Missing or invalid inputs are rejected with clear messages identifying the field and corrective action.
- **NFR-02 (Access Control):** Strict separation between viewing/proposing and approving actions, logging approver identity, timestamp, and decision.
- **NFR-03 (Agent Reliability):** Per-tool timeout and a maximum limit of 5 agent rounds per request; failures report clear reasons without fabricating results.
- **NFR-04 (Performance):** Response-time benchmarking across 20 consecutive requests on a designated test machine.
- **NFR-05 (Traceability):** All reported figures link directly to database records or documented formulas, distinguishing estimates from recorded data.