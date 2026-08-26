# Study Planner Agent

An AI-powered agent that helps students manage their academic workload by
automatically building a personalized, deadline-aware study schedule — and
re-planning it whenever priorities change.

---

## What it does

You tell the agent what you need to study and when it is due.
The agent figures out a realistic day-by-day study plan, warns you about
deadline conflicts, and adjusts the schedule automatically when new urgent
tasks arrive.

```
Student: "I have a DBMS exam on Friday and an OS exam tomorrow."

Agent:   Saves both tasks → builds a schedule → explains the plan.

Student: "I just found out there is a surprise quiz tonight!"

Agent:   Detects the conflict → re-plans → explains what changed.
```

---

## Current Status

| Commit | Description | Status |
|--------|-------------|--------|
| Commit 1 | Define Requirements & Architecture | ✅ Done |
| Commit 2 | Initialize Project Structure | ✅ Done |
| Commit 3 | Define Tool Signatures & Contracts | 🔲 Planned |
| Commit 4 | Implement Memory Store | 🔲 Planned |
| Commit 5 | Implement Tools (add_task, build_schedule) | 🔲 Planned |
| Commit 6 | Implement Scheduling Logic | 🔲 Planned |
| Commit 7 | Integrate LLM & Agentic Loop | 🔲 Planned |
| Commit 8 | Add Adaptive Re-planning | 🔲 Planned |
| Commit 9 | Polish, Testing & Final Notebook | 🔲 Planned |

---

## Planned Major Components

```
src/
├── agent/     ← Agentic loop: observe → decide → tool call → respond
├── tools/     ← add_task() and build_schedule() implementations
├── memory/    ← Task store and schedule state management
└── config/    ← Settings, environment variable loading, constants
```

---

## Quick Start (available after Commit 3+)

```bash
# 1. Clone the repository
git clone <repo-url>
cd study-planner-agent

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment variables
cp .env.example .env
# 5. Run the agent
python main.py
```

---

## Interactive Demonstration Notebook

An interactive, self-contained demonstration notebook is available at [`notebook/agent_demo.ipynb`](notebook/agent_demo.ipynb) (or [`notebooks/agent_demo.ipynb`](notebooks/agent_demo.ipynb)).

### How to Run the Notebook:

1. **Activate the virtual environment**:
   ```bash
   source .venv/bin/activate
   ```
2. **Install Jupyter (if not already installed)**:
   ```bash
   pip install jupyter
   ```
3. **Launch the demonstration notebook**:
   ```bash
   jupyter notebook notebook/agent_demo.ipynb
   ```
4. Execute cells sequentially to observe autonomous multi-step planning, memory retrieval without prompt injection, deterministic scheduling, conflict resolution, human approval lifecycle, and auditable execution tracing.

---

## Project Documentation

| File | Purpose |
|------|---------|
| `notebook/agent_demo.ipynb` | Interactive End-to-End Agent Demonstration |
| `docs/requirements.md` | Full requirements & architecture specification |
| `README.md` | This file — project overview and status |
| `.env.example` | Template for required environment variables |

---

## Design Principles

- **Simple over complex** — two tools, one memory store, one agent loop.
- **No unnecessary frameworks** — built from scratch to understand internals.
- **Honest scheduling** — the agent surfaces conflicts rather than hiding them.
- **Explainable decisions** — every scheduling choice comes with a plain-language reason.

---

## Assignment Context

Built as part of an Agentic AI coursework assignment.

- **Tool 1:** `add_task(name, due)` — register a study task with a deadline.
- **Tool 2:** `build_schedule()` — generate a deadline-aware study schedule.
- **Memory:** Stores all tasks, deadlines, priorities, and the current schedule.
- **Agentic behaviour:** Multi-step reasoning, tool orchestration, adaptive re-planning.
