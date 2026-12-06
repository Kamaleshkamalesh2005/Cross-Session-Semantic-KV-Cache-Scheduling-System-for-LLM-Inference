# Cross-Session Semantic KV-Cache Scheduling System for LLM Inference

A full-stack research platform for studying cross-session semantic prompt matching, strict KV-cache compatibility validation, multi-tier memory scheduling (**GPU Hot / Host RAM Warm / SSD Cold**), and reproducible cache-policy benchmarking for Large Language Model (LLM) inference.

---

## 1. Project Overview

**Cross-Session Semantic KV-Cache Scheduling System for LLM Inference** integrates a dark-themed React monitoring and chat workbench with a modular Python/FastAPI backend, Sentence Transformers semantic engine (`all-MiniLM-L6-v2`), Scikit-learn clustering, SQLite metadata persistence, and local LLM inference via Ollama (`llama3.2:1b`).

The platform enables researchers to:
- Conduct multi-session LLM conversations with isolated per-session histories.
- Embed every incoming prompt into a 384-dimensional normalized vector and identify top-5 semantically similar prompts across sessions.
- Enforce strict 6-rule KV-cache compatibility validation independent of semantic similarity.
- Manage and compare **LRU**, **LFU**, and a **Proposed Utility-Based Scheduler** across **GPU (Hot)**, **RAM (Warm)**, and **SSD (Cold)** tiers.
- Run reproducible head-to-head benchmarks across 6 workload scenarios and export results to CSV.

---

## Application Screenshots

### Chat Interface, Semantic Matching & Cache Scheduling Decision
![Chat Interface and Semantic Matching](./docs/images/chat-interface.jpg)

### KV-Cache Monitoring & Tier Utilization Dashboard
![KV-Cache Monitoring Dashboard](./docs/images/cache-dashboard.jpg)

---

## 2. Problem Statement

Autoregressive LLM inference spends significant prefill compute recalculating Key-Value (KV) attention tensors for prompt prefixes. When multiple users or sessions submit recurring or semantically related queries, naive stateless inference recomputes prefixes from scratch, inflating Time-To-First-Token (TTFT) latency and wasting GPU VRAM. Conversely, blindly reusing cached KV tensors based solely on semantic similarity corrupts model outputs if model revisions, tokenizers, exact leading token prefixes, RoPE position offsets, or tensor shapes differ. Furthermore, uniform eviction policies such as LRU or LFU ignore recomputation cost, cache footprint, and shifting popularity trends across multi-tier memory hierarchies.

---

## 3. Existing System

Conventional inference serving setups suffer from three main limitations:
1. **Session Isolation Without Cross-Session Indexing:** Prompt caches are often scoped to a single session or request window, missing opportunities to inspect cross-session prompt patterns.
2. **Single-Factor Eviction Policies:** Standard **LRU** (recency-only) and **LFU** (frequency-only) policies treat small cheap prompts and large expensive prompts identically, and fail to account for bursty popularity shifts across GPU, RAM, and SSD tiers.
3. **Unverified Reuse Risks or Opaque Runtimes:** Consumer HTTP LLM servers (such as Ollama's `/api/chat` interface) manage internal runner state opaquely without exposing raw `past_key_values` tensors or providing observability into tier placement and prefix alignment.

---

## 4. Proposed System

The proposed system decouples **semantic candidate discovery** from **strict KV-cache compatibility validation** and **multi-factor utility scheduling**:
1. **Cross-Session Semantic Engine:** Converts prompts via `all-MiniLM-L6-v2`, ranks top-5 cosine matches across all sessions, and clusters related prompts with Scikit-learn `AgglomerativeClustering`.
2. **6-Rule Compatibility Gate:** Explicitly verifies model/revision, tokenizer compatibility, exact leading token prefix alignment, RoPE position/attention context, KV tensor dimensions/dtype, and active inference state before permitting reuse.
3. **Proposed Utility-Based 3-Tier Scheduler:** Scores entries using a normalized 5-parameter utility function combining **access frequency**, **exponential recency decay**, **recomputation cost**, **popularity trend**, and **cache size penalty**, placing entries across **GPU (Hot)**, **RAM (Warm)**, and **SSD (Cold)** tiers.
4. **Transparent Simulated KV Mode & Reproducible Evaluation:** Clearly separates simulated KV-cache scheduling from actual Ollama inference measurements, persisting all experiments and configurations in SQLite with CSV export.

---

## 5. Architecture

### System Architecture Diagram

```mermaid
flowchart LR
    U["User Browser (React + Vite + Tailwind + Recharts)"] -->|Axios REST + CORS| API["FastAPI Backend (Uvicorn)"]

    subgraph Backend ["FastAPI Modular Services"]
        API --> CHAT["chat_service.py"]
        API --> SEM["semantic_service.py"]
        API --> KVM["kv_cache_manager.py"]
        API --> BENCH["benchmark_service.py"]

        CHAT --> LLM["llm_service.py"]
        SEM --> EMB["embedding_service.py (all-MiniLM-L6-v2)"]
        SEM --> SIM["similarity_service.py (Cosine Top-5)"]
        SEM --> CLU["clustering_service.py (Agglomerative)"]

        KVM --> COMP["cache_compatibility.py (6-Rule Gate)"]
        KVM --> SCH["cache_scheduler.py (LRU / LFU / Proposed)"]
        KVM --> STO["cache_storage.py (GPU / RAM / SSD)"]
        KVM --> MET["cache_metrics.py"]
    end

    LLM -->|HTTP /api/chat| OLL["Local Ollama (llama3.2:1b)"]
    CHAT --> DB[("SQLite WAL Database")]
    SEM --> DB
    KVM --> DB
    BENCH --> DB
    STO -->|Cold Artifacts| SSD[("SSD Cold Cache (.kvmeta.json)")]
```

### End-to-End Request & Scheduling Workflow

```mermaid
flowchart TD
    A["Incoming User Prompt + Session ID"] --> B["Load Session History from SQLite"]
    B --> C["Generate Response via Ollama (llama3.2:1b)"]
    C --> D["Persist User & Assistant Messages in SQLite"]
    D --> E["Encode Prompt Embedding (all-MiniLM-L6-v2)"]
    E --> F["Cross-Session Cosine Search (Top 5) & Recluster"]
    F --> G{"Semantic Candidate >= Threshold?"}
    G -->|Yes| H["Run 6-Rule KV Compatibility Check"]
    G -->|No| I["Register Fresh Simulated KV Metadata Entry"]
    H -->|Exact Prefix & Config Match| J["Increment Frequency & Popularity Trend"]
    H -->|Prefix / Config Mismatch| I
    J --> K["Score All Entries (LRU / LFU / Proposed Utility)"]
    I --> K
    K --> L["Assign Tiers: GPU (Hot) -> RAM (Warm) -> SSD (Cold) -> Evict"]
    L --> M["Return Chat Reply, Semantic Matches & Scheduling Decision"]
```

---

## 6. Technologies Used

- **Frontend:** React.js 18, Vite 5, Tailwind CSS 3, Axios, React Router 6, Recharts 2, Lucide React
- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2 (`pydantic-settings`), `httpx`, NumPy, Scikit-learn, Sentence Transformers (`all-MiniLM-L6-v2`), PyTorch, `pytest`
- **Database & Storage:** SQLite (WAL mode) + local disk SSD cold-tier `.kvmeta.json` artifacts
- **LLM Runtime:** Ollama (`llama3.2:1b`)

---

## 7. Installation Instructions

```bash
git clone <repository-url>
cd CrossSession-KVCache-Scheduler
```

### Environment Configuration

Copy the example environment templates if needed (pre-configured defaults are included in `.env` files for local development):
- Root reference: `.env.example`
- Backend: `backend/.env.example` -> `backend/.env`
- Frontend: `frontend/.env.example` -> `frontend/.env`

### Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(On macOS/Linux, activate with `source .venv/bin/activate`.)*

### Frontend Setup

```powershell
cd ..\frontend
npm install
```

---

## 8. Ollama Setup

1. Install Ollama from [ollama.com](https://ollama.com).
2. Start the Ollama daemon and pull **Llama 3.2 1B**:

```powershell
ollama serve
ollama pull llama3.2:1b
```

3. Verify the model is listed:

```powershell
ollama list
```

---

## 9. How to Run Frontend

```powershell
cd CrossSession-KVCache-Scheduler\frontend
npm run dev
```

Open **`http://127.0.0.1:5173/`** in your browser.

---

## 10. How to Run Backend

```powershell
cd CrossSession-KVCache-Scheduler\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API Base URL: `http://127.0.0.1:8000`
- Interactive Swagger UI: `http://127.0.0.1:8000/docs`

### Running Tests

```powershell
cd CrossSession-KVCache-Scheduler\backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 11. API Documentation

| Category | Method | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| **Health** | `GET` | `/api/health` | Verifies FastAPI, SQLite `SELECT 1`, and live Ollama `/api/tags` reachability |
| **Chat** | `POST` | `/api/chat` | Sends session context to Ollama (`llama3.2:1b`), embeds prompt, schedules KV metadata |
| **Chat** | `GET` | `/api/chat/sessions` | Lists all SQLite sessions with message counts |
| **Chat** | `POST` | `/api/chat/sessions` | Creates a new chat session |
| **Chat** | `PATCH` | `/api/chat/sessions/{session_id}` | Renames or updates a session |
| **Chat** | `DELETE` | `/api/chat/sessions/{session_id}` | Deletes a session and cascades messages/cold artifacts |
| **Chat** | `GET` | `/api/chat/history/{session_id}` | Retrieves chronological conversation history for a session |
| **Chat** | `DELETE` | `/api/chat/history/{session_id}` | Clears messages in a session while keeping the session |
| **Chat** | `GET` | `/api/chat/metrics` | Returns aggregated real inference latencies and token counts |
| **Semantic** | `POST` | `/api/semantic/embed` | Embeds prompt (`all-MiniLM-L6-v2`), finds top-5 matches, stores & reclusters |
| **Semantic** | `POST` | `/api/semantic/search` | Searches top-K similar stored prompts across sessions without persisting |
| **Semantic** | `GET` | `/api/semantic/clusters` | Lists semantic clusters and member prompts |
| **Semantic** | `GET` | `/api/semantic/history` | Lists stored prompt embedding metadata |
| **Semantic** | `GET` / `PUT` | `/api/semantic/config` | Reads or updates configurable similarity threshold |
| **KV Cache** | `GET` | `/api/cache/overview` | Returns 3-tier (`GPU`/`RAM`/`SSD`) usage, hit rate, hardware check, and events |
| **KV Cache** | `GET` | `/api/cache/entries` | Lists stored KV-cache metadata entries |
| **KV Cache** | `GET` / `PUT` | `/api/cache/scheduler` | Reads or switches scheduler (`LRU`, `LFU`, `PROPOSED`) and utility weights |
| **KV Cache** | `POST` | `/api/cache/evict` | Evicts a specific `cache_id` or lowest-priority victim(s) |
| **KV Cache** | `POST` | `/api/cache/migrate` | Migrates an entry across tiers or runs full rebalancing |
| **KV Cache** | `POST` | `/api/cache/compatibility-check` | Executes the 6-rule KV compatibility validator |
| **Benchmarks** | `POST` | `/api/benchmarks/run` | Runs reproducible `LRU` vs `LFU` vs `PROPOSED` benchmarks |
| **Benchmarks** | `GET` | `/api/benchmarks/results` | Lists saved benchmark results and configs from SQLite |
| **Benchmarks** | `GET` | `/api/benchmarks/export` | Downloads benchmark results and configurations as CSV |
| **Benchmarks** | `DELETE` | `/api/benchmarks/results` | Clears saved benchmark history |

---

## 12. Scheduling Algorithm Explanation

### Baseline Policies
1. **LRU (Least Recently Used):** Ranks entries strictly by `last_accessed_at` timestamp; oldest entries are demoted to colder tiers or evicted first.
2. **LFU (Least Frequently Used):** Ranks entries by `access_frequency` (breaking ties by `last_accessed_at`); least frequently accessed entries are demoted or evicted first.

### Proposed Utility-Based Scheduler (`PROPOSED`)
For each active entry $i$ in the cache pool, five parameters are normalized into $[0, 1]$:

- **Normalized Frequency ($F_{\text{norm}}$):**
  $$F_{\text{norm}}(i) = \frac{\ln(1 + \text{access\_frequency}_i)}{\max_j \ln(1 + \text{access\_frequency}_j)}$$
- **Normalized Recency ($R_{\text{norm}}$):**
  $$R_{\text{norm}}(i) = e^{-\lambda \cdot \Delta t_i}$$
  where $\Delta t_i$ is elapsed idle seconds since `last_accessed_at` and $\lambda$ is the configurable decay rate (`0.005` default).
- **Normalized Recomputation Cost ($C_{\text{norm}}$):**
  $$C_{\text{norm}}(i) = \frac{\text{recomputation\_cost\_ms}_i}{\max_j \text{recomputation\_cost\_ms}_j}$$
- **Normalized Popularity Trend ($T_{\text{norm}}$):**
  Sliding-window access velocity blended via exponential moving average (EMA) in $[0, 1]$.
- **Normalized Cache Size Penalty ($S_{\text{norm}}$):**
  $$S_{\text{norm}}(i) = \frac{\text{cache\_size\_bytes}_i}{\max_j \text{cache\_size\_bytes}_j}$$

The configurable utility score is computed as:

$$U(i) = w_F \cdot F_{\text{norm}}(i) + w_R \cdot R_{\text{norm}}(i) + w_C \cdot C_{\text{norm}}(i) + w_T \cdot T_{\text{norm}}(i) - w_S \cdot S_{\text{norm}}(i)$$

Default weights: $w_F = 0.25,\ w_R = 0.25,\ w_C = 0.20,\ w_T = 0.15,\ w_S = 0.15$. Entries are sorted descending by $U(i)$ and greedily placed into **GPU (Hot)** $\rightarrow$ **RAM (Warm)** $\rightarrow$ **SSD (Cold)** $\rightarrow$ **EVICTED**.

---

## 13. Evaluation Methodology

Benchmarks are executed via `POST /api/benchmarks/run` across 6 deterministic scenarios (`repeated_identical`, `semantically_similar`, `unrelated_prompts`, `varying_lengths`, `constrained_capacities`, `skewed_frequencies`) using a fixed random `seed` so `LRU`, `LFU`, and `PROPOSED` run over identical prompt traces.

Measured metrics per run:
- **Cache hit rate (%)** and **recomputation count**
- **Average inference latency (ms)** and **cache retrieval overhead (ms)** (real wall-clock `perf_counter()` lookup + compatibility + scheduler time)
- **Throughput (req/s)**
- **Peak memory consumption (bytes)** and **eviction count**
- **Final tier distribution** (`GPU`, `RAM`, `SSD`, `EVICTED`)

Experiments are explicitly tagged as **Simulated Scheduling Experiments** (`simulated_scheduling`) or **Actual Inference Experiments** (`actual_inference` via Ollama), and exported with full configuration metadata via `GET /api/benchmarks/export`.

---

## 14. Current Implementation Limitations

1. **Simulated KV-Cache Mode (No Raw Tensor Reuse Over Ollama):** Ollama's HTTP API does not expose or accept internal PyTorch/GGUF `past_key_values` tensors. Accordingly, KV tensor footprints, tier migrations, and compatibility validations run in an explicitly labelled **`simulated_kv_management`** mode, while Ollama handles live text generation independently (`real_kv_reuse_executed = false`).
2. **Hardware Telemetry Availability:** On systems without CUDA GPU drivers exposed to PyTorch, the dashboard reports `"Hardware metrics unavailable"` instead of fabricating hardware utilization stats.
3. **Deterministic Subword Tokenization:** Without an online HuggingFace Llama tokenizer download, prefix compatibility uses a deterministic regex/CRC32 token ID mapper (`llama3.2-deterministic-subword`) so prefix alignment remains consistent offline.

---

## 15. Future Enhancements

1. Integrate an in-process PyTorch / vLLM / llama.cpp C-API inference engine that exposes actual `past_key_values` GPU tensors for end-to-end physical KV injection.
2. Load the official Llama 3.2 BPE `tokenizer.json` for exact subword token alignment.
3. Add NVML (`pynvml`) and `psutil` probes for real GPU VRAM, GPU utilization, and host RAM hardware telemetry.
4. Support asynchronous SSE token streaming in the Chat UI and multi-seed batch benchmark sweeps.
