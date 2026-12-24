# FinSwarm — Multi-Agent Fraud Investigation System (`agents/`)

LangGraph-based multi-agent orchestration for financial fraud investigation on the **S-FFSD** dataset, backed by PostgreSQL and the isolated `gnn_service` Docker container (`RGTAN`).

---

## 1. Current Architecture & Implemented Agents

```text
START -> initialize -> supervisor -> [ Parallel Specialists ] -> critic -> finalize / unresolved -> END
                                          ▲                         │
                                          └──── bounded retry ──────┘ (max MAX_CYCLES)
```

### Implemented & Wired Nodes (`agents/src/nodes/`)
* **Group A — Investigation Management:**
  * `initialize_investigation` (`nodes/initialize.py`) — Creates the `investigations` row and logs `investigation_created` in `audit_events`.
  * `supervisor` (`nodes/supervisor.py`) — Plans which specialists to run, enforces `compliance`, checks `gnn_service` health, and manages the bounded retry loop.
* **Group B — Financial Intelligence (wired in parallel):**
  * `graph_investigator` (`nodes/graph_investigator.py`) — Fetches 1-hop neighbor transactions from PostgreSQL, calls `gnn_service` (`POST /predictions` with server-side feature engineering), updates `investigations.gnn_score`, and writes to `agent_findings`.
  * `behavioral_analyst` (`nodes/behavioral_analyst.py`) — Computes sender baseline stats (`AVG`, `STDDEV`, `MAX`, `z_score`, recent velocity, novelty flags) via PostgreSQL and writes to `agent_findings`.
  * `historical_investigator` (`nodes/historical_investigator.py`) — Searches `historical_cases` joined with `transactions` for similar past cases (`confirmed_fraud`, `legitimate`, `false_positive`) and writes to `agent_findings`.
* **Group C — Verification & Policy:**
  * `compliance` (`nodes/compliance.py`) — Deterministic banking rules (`R001`–`R004`) writing to `agent_findings`.
  * `critic` (`nodes/critic.py`) — Verifies all specialist findings in PostgreSQL, checks for missing evidence or contradictions, and decides `validated` vs. `reinvestigate`.
* **Group E — Finalization & Audit:**
  * `finalize` / `unresolved` (`nodes/finalize.py`) & `tools/audit.py` — Updates `investigations.status` (`completed` / `pending` / `failed`) and logs every event chronologically in `audit_events`.

### Provider-Agnostic LLM (`agents/src/utils/llm.py`)
Uses LangChain's `init_chat_model(model=..., model_provider=...)` so every teammate can use their preferred provider via `agents/.env`:
* **Ollama (local GPU):** `LLM_PROVIDER=ollama`, `LLM_MODEL=granite4.2:3b` (or `qwen3:latest`)
* **Groq (cloud):** `LLM_PROVIDER=groq`, `LLM_MODEL=openai/gpt-oss-20b`, `LLM_API_KEY=...` *(legacy `GROQ_API_KEY` + `GROQ_MODEL` still work as fallback)*

---

## 2. Quick Start

1. Copy `agents/.env.example` to `agents/.env` and configure `DATABASE_URL`, `GNN_SERVICE_URL`, `LLM_PROVIDER`, and `LLM_MODEL`.
2. Ensure PostgreSQL (`docker compose up -d db`) and `gnn_service` (`docker run -d --name gnn_service -p 8000:8000 gnn_service`) are running.
3. Run an investigation:
   ```bash
   python agents/src/agent.py 110
   ```
4. Isolated test suite:
   ```bash
   docker compose -f agents/compose.test.yml up --build --exit-code-from tests
   docker compose -f agents/compose.test.yml down
   ```

---

## 3. Handoff — What Is Remaining for Marouua

1. **Anomaly Detection Agent (Group B — Assigned to Amine):**
   * Amine is handling `anomaly_detection` (`scikit-learn` `IsolationForest`, saving findings via `tools/findings.py`, and wiring into `routing.py`, `workflow.py`, and `agent.py`).
2. **Financial Impact Agent (Group E — Deterministic):**
   * Implement deterministic SQL/Python exposure calculation (total exposed amount, affected accounts, related flows — no LLM estimates).
3. **Report Agent (Group D):**
   * Synthesize all verified `agent_findings`, `contradictions`, and `financial_impact` into a structured row in PostgreSQL `final_reports`, and update `investigations.risk_level` + `completed_at`.
4. **Critic Checks for New Specialists (Optional Enhancement):**
   * Extend `tools/critic.py` if you want deterministic cross-checks for `behavioral_analyst` and `historical_investigator` (similar to `compliance_issues`).
5. **Backend & Frontend Integration:**
   * Connect `backend/` FastAPI endpoints (`POST /investigate`, `GET /investigations/{id}`, `GET /investigations/{id}/report`, `GET /investigations/{id}/audit`) to `from agent import graph` and wire them to the `frontend/` Command Center.
   * Add `gnn_service` to root `docker-compose.yml` (on a non-conflicting port, e.g. `8001:8000`, since `backend` uses `8000:8000`).
6. **Update Unit Tests:**
   * Update `agents/compose.test.yml` / test suite to include `behavioral_analyst` and `historical_investigator` in `build_graph(...)`.
