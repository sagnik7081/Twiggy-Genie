<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:FF6B35,50:F7931E,100:F7B32B&height=230&section=header&text=Twiggy%20Genie&fontSize=68&fontColor=ffffff&fontAlignY=36&desc=Your%20AI-powered%20food-ordering%20assistant&descSize=20&descAlignY=58&animation=fadeIn" alt="Twiggy Genie" width="100%" />

<img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/People/Genie.png" alt="Genie" width="110" />

<br />

<a href="https://twiggy-genie-azuk.onrender.com">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=22&duration=2800&pause=900&color=FF6B35&center=true&vCenter=true&width=720&height=45&lines=Order+food+through+natural+language;Discover+restaurants+and+explore+menus;Dietary+and+allergen-aware+recommendations;You+approve+every+order+%E2%80%94+always" alt="Typing animation" />
</a>

<br />

**Order food through natural language. Discover restaurants, explore menus, and manage food orders with an AI-powered assistant.**

<br />

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Try%20it%20now-FF6B35?style=for-the-badge&logo=render&logoColor=white)](https://twiggy-genie-azuk.onrender.com)
[![API Docs](https://img.shields.io/badge/API%20Docs-Swagger-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)](https://twiggy-genie-azuk.onrender.com/docs)
[![MCP Endpoint](https://img.shields.io/badge/MCP-Streamable%20HTTP-6C47FF?style=for-the-badge)](https://twiggy-genie-azuk.onrender.com/mcp/)

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-F55036?style=flat-square)
![MCP](https://img.shields.io/badge/MCP-9%20tools-6C47FF?style=flat-square)

<br />

[🚀 Live app](#-live-application) •
[✨ Features](#-features) •
[🧠 Architecture](#-agent-and-mcp-architecture) •
[🛠️ Setup](#️-local-development-setup) •
[📡 API](#-backend-api-endpoints) •
[🧪 Testing](#-evaluation-and-automated-testing) •
[☁️ Deployment](#️-production-deployment)

</div>

---

## 👋 Overview

Twiggy Genie is a conversational food-ordering application. Users can discover restaurants, inspect menus, and get recommendations filtered against their authenticated dietary profile and catalog allergen labels.

The application combines a web frontend, a FastAPI commerce backend, PostgreSQL, an authenticated Streamable HTTP MCP server, and a LangGraph agent powered by Groq. For a clear order request, the agent verifies menu items, updates the cart, and presents a backend-generated preview for explicit user approval.

> [!IMPORTANT]
> **The AI model cannot approve or place an order.** Every order requires explicit user approval, and the backend verifies the approval before creating the order.

<details>
<summary><b>📑 Table of contents</b></summary>

- [🚀 Live application](#-live-application)
- [📊 Project status](#-project-status)
- [✨ Features](#-features)
- [🛒 Cart quantity behavior](#-cart-quantity-behavior)
- [🧠 Agent and MCP architecture](#-agent-and-mcp-architecture)
- [🧰 Technology stack](#-technology-stack)
- [📁 Repository structure](#-repository-structure)
- [🛠️ Local development setup](#️-local-development-setup)
- [🎮 Demo access](#-demo-access)
- [📡 Backend API endpoints](#-backend-api-endpoints)
- [🧪 Evaluation and automated testing](#-evaluation-and-automated-testing)
- [☁️ Production deployment](#️-production-deployment)
- [🤖 AI usage log](#-ai-usage-log)
- [👤 Author](#-author)

</details>

---

## 🚀 Live application

| Component | URL |
|---|---|
| 🌐 Web application and backend | https://twiggy-genie-azuk.onrender.com |
| 📘 Swagger / OpenAPI documentation | https://twiggy-genie-azuk.onrender.com/docs |
| 🔌 MCP Streamable HTTP endpoint | https://twiggy-genie-azuk.onrender.com/mcp/ |
| 💚 Health check | https://twiggy-genie-azuk.onrender.com/health |
| 🐙 GitHub repository | https://github.com/sagnik7081/Twiggy-Genie |

The frontend, FastAPI backend, agent integration, and MCP endpoint are hosted by a Render web service. PostgreSQL is hosted separately on Neon. The MCP endpoint path includes its trailing slash.

> [!WARNING]
> The Render Free service may spin down after inactivity. The first request afterward can take 50 seconds or longer. Check service availability before a live demonstration.

---

## 📊 Project status

| Component | Status |
|---|---|
| Web frontend (`frontend/`) | Deployed and served by the application service |
| FastAPI commerce API (`backend/`) | Deployed on Render |
| PostgreSQL persistence | Hosted on Neon |
| Authenticated MCP server (`mcp_server/`) | Streamable HTTP endpoint deployed |
| LangGraph agent (`agent/`) | Implemented and evaluated locally with Groq |
| Restaurant and dish catalog (`data/`) | Seed data included |
| Order preview and approval workflow | Implemented; backend verifies approval before placement |
| Exact natural-language cart quantity updates | Implemented in the update; validate the updated local and deployed flow before describing it as production-tested |
| Automated tests and intent evaluation | Available; see [Evaluation and automated testing](#-evaluation-and-automated-testing) |

The public application and authenticated MCP endpoint are deployed on Render. The competition requirement is to keep them available through **January 31, 2027**.

---

## ✨ Features

Twiggy Genie combines an AI conversational experience with direct application controls. Not every operation needs to be performed by the AI.

### 🤖 AI-assisted discovery and ordering

| Capability | Example request |
|---|---|
| 🔎 Restaurant discovery | “Find vegetarian restaurants in Bengaluru.” |
| ⭐ Restaurant filtering | “Show me restaurants with good ratings.” |
| 📖 Menu exploration | “What dishes are available at Sweet Corner 85?” |
| 🍽️ Dish recommendations | “Recommend something light for dinner.” |
| 🥗 Dietary filtering | “Find vegetarian food options.” |
| 🥜 Allergen-aware discovery | “Find dishes without peanuts.” |
| 💰 Budget-based discovery | “Recommend dishes under ₹500.” |
| ⏱️ Delivery-time filtering | “Find food that can arrive within 30 minutes.” |
| 🛒 Cart updates | “Add one Idli Sambar Combo to my cart.” |
| 🔢 Exact quantity changes | “Change the quantity of Idli Sambar (Combo) to 1.” |
| 👀 Cart review | “What is currently in my cart?” |
| 📦 Order tracking | “Track my latest order.” |
| ❌ Cancellation request | “Cancel my order.” |

For ordering requests, the agent verifies the restaurant and menu item before changing the cart. It uses identifiers returned by the backend rather than inventing dish IDs.

### 🖱️ Direct user controls

| Operation | How the user performs it |
|---|---|
| Increase or decrease item quantity | Use the cart’s `+` and `−` buttons |
| Set a quantity precisely | Request a supported exact quantity in chat, or use the cart controls |
| Remove a dish | Use Remove in the cart |
| Review an order preview | Use the preview shown in the application |
| Approve and place an order | Use the explicit approval and placement actions |
| View previous orders | Open Order history |
| Inspect order details | Select View details |
| Refresh delivery status | Select Refresh status |

The AI handles discovery, recommendations, and verified cart updates. The interface keeps review, approval, and order placement under direct user control.

### 🔄 Ordering and approval flow

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Agent as Genie (LangGraph agent)
    participant Backend as Commerce backend
    participant UI as Application interface

    User->>Agent: Ask to find food or change the cart
    Agent->>Backend: Search restaurants, menus, or current cart
    Backend-->>Agent: Return verified catalog and cart data
    Agent->>Backend: Apply a verified cart change
    Backend-->>UI: Return a fresh preview and pending approval
    User->>UI: Review and explicitly approve the order
    User->>UI: Choose Place order
    UI->>Backend: Submit the approval ID
    Backend-->>UI: Verify approval and create the order
```

1. The user asks Genie to find food or update the cart.
2. The agent retrieves the relevant restaurant, menu, or cart data from the backend.
3. The backend applies dietary, allergen, availability, and cart rules using its authoritative data.
4. After a successful cart change, the application obtains a fresh order preview and records pending approval.
5. The user reviews the preview and explicitly approves it in the interface.
6. The user chooses to place the order.
7. The backend verifies approval and creates the order.

### 🛡️ Dietary and allergen safety

Dietary and allergen eligibility is enforced by the backend using the authenticated profile and catalog data. Allergen labels are exact identifiers; different labels must not be assumed equivalent.

> [!CAUTION]
> Catalog eligibility is not a medical guarantee. It cannot confirm ingredient accuracy, kitchen handling practices, or the absence of cross-contact. Users with allergies should confirm preparation details directly with the restaurant.

---

## 🛒 Cart quantity behavior

Twiggy Genie supports distinct operations for adding items and setting an exact quantity:

- **Add or increment:** `add_to_cart` adds units to a cart line. For an existing-cart request, the agent retrieves the current cart and uses the verified dish ID from the matching line.
- **Set an exact quantity:** `set_cart_item_quantity` replaces a cart line’s quantity; it does not increment it. Supported quantities are from **1 to 99**. Use Remove to delete a cart item.
- **Match safely:** Before an exact quantity change, the agent retrieves the current cart and uniquely matches the requested dish. If the item is missing, the match is ambiguous, or a named restaurant does not match, it asks for clarification and leaves the cart unchanged.
- **Refresh approval:** A successful natural-language cart change obtains a fresh order preview and pending approval. It never places the order.

The web cart’s `+` and `−` controls remain available for direct adjustments.

### Confirmation ID and approval lifecycle

The backend generates `confirmation_id` when `/api/orders/preview` validates the current cart. It is not hardcoded, invented by the language model, or accepted from a natural-language response.

The backend stores the confirmation with the cart ID, cart version, immutable cart snapshot, total, expiry, and single-use state. After a successful cart change, the agent adapter passes the confirmation ID to `/api/orders/approvals` to create a persistent approval record associated with the authenticated user and conversation.

The user approves the preview in the interface. `/api/orders/place` receives the `approval_id`; before creating an order, the backend rechecks ownership, expiry, approval state, snapshot integrity, and the current cart. High-value orders may also require the additional approval recorded through the dedicated additional-approval endpoint.

---

## 🧠 Agent and MCP architecture

The MCP server connects the LangGraph agent to authenticated commerce operations.

```mermaid
flowchart LR
    U([👤 User]) --> FE[🌐 Web frontend<br/>HTML · CSS · JavaScript]
    FE --> API[⚙️ FastAPI commerce backend]
    FE --> AG[🧞 LangGraph agent]
    AG <--> LLM[⚡ Groq LLM]
    AG -->|Bearer token| MCP[🔌 MCP server<br/>Streamable HTTP]
    MCP --> API
    API --> DB[(🐘 PostgreSQL<br/>Neon)]
```

### 🔧 MCP tools

The authenticated MCP server registers nine tools:

| # | Tool | Exposed directly to the model |
|---|---|:---:|
| 1 | `search_restaurants` | ✅ |
| 2 | `get_menu` | ✅ |
| 3 | `add_to_cart` | ✅ |
| 4 | `view_cart` | ✅ |
| 5 | `set_cart_item_quantity` | ✅ |
| 6 | `preview_order` | 🔒 No |
| 7 | `place_order` | 🔒 No |
| 8 | `track_order` | ✅ |
| 9 | `cancel_order` | ✅ |

The model receives seven tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `set_cart_item_quantity`, `track_order`, and `cancel_order`. `preview_order` and `place_order` are not exposed directly to the model.

The `add_to_cart` and `set_cart_item_quantity` adapters obtain an authoritative fresh preview and register a persistent pending-approval record after a successful cart change. The backend—not the model—controls order approval and placement.

---

## 🧰 Technology stack

| Layer | Technologies |
|---|---|
| 🎨 Frontend | HTML, CSS, vanilla JavaScript |
| ⚙️ Backend | Python 3.11, FastAPI |
| 🗄️ Database | PostgreSQL, SQLAlchemy, Psycopg |
| 🧠 Agent orchestration | LangGraph, LangChain |
| ⚡ Runtime language model | Groq; model configured through `GROQ_MODEL` |
| 🧪 Evaluated model configuration | `qwen/qwen3.8-27b` |
| 🔌 Tool integration | MCP, Streamable HTTP |
| 🔐 Authentication | JWT bearer-token authentication |
| ✅ Testing | Pytest and an intent evaluation runner |
| ☁️ Deployment | Render |
| 🐘 Hosted database | Neon PostgreSQL |

---

## 📁 Repository structure

```text
Twiggy-Genie/
├── agent/                 # LangGraph agent, LLM configuration, MCP adapters, approvals
├── backend/               # FastAPI routes, database models, services, and tests
│   ├── app/
│   │   ├── api/
│   │   ├── db/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   └── tests/
├── data/                  # Restaurant, dish, and intent datasets
├── evaluation/            # Intent evaluation and regression runners
├── frontend/              # Browser UI: HTML, CSS, and JavaScript
├── mcp/                   # MCP-related dependency manifest
├── mcp_server/            # Authenticated MCP server and nine tool definitions
├── requirements.txt
├── .env.example           # Environment-variable template; placeholders only
├── DB_SETUP.md            # Local PostgreSQL setup notes
├── ARCHITECTURE.md        # System architecture and design decisions
└── README.md
```

---

## 🛠️ Local development setup

### Prerequisites

- Python 3.11.x
- PostgreSQL
- Git
- A Groq API key for live agent interactions

### 1. Clone the repository and create an environment

```bash
git clone https://github.com/sagnik7081/Twiggy-Genie.git
cd Twiggy-Genie
python -m venv venv
```

Activate the virtual environment on Windows CMD:

```cmd
venv\Scripts\activate
```

On macOS or Linux:

```bash
source venv/bin/activate
```

### 2. Install dependencies

From the repository root:

```bash
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the template.

Windows CMD:

```cmd
copy .env.example .env
```

macOS or Linux:

```bash
cp .env.example .env
```

Configure local values for the variables used by the services:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `JWT_SECRET_KEY` | Secret used to sign and verify application tokens |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime |
| `ORDER_SIMULATOR_STEP_SECONDS` | Order-status simulator progression interval |
| `GROQ_API_KEY` | Private Groq API key |
| `GROQ_MODEL` | Groq model identifier; evaluated configuration: `qwen/qwen3.8-27b` |
| `BACKEND_API_URL` | Backend base URL used by the MCP service |
| `MCP_SERVER_URL` | MCP server’s externally reachable resource URL |
| `MCP_HOST` | MCP bind host; commonly `0.0.0.0` in a container |
| `MCP_PORT` | MCP listening port |

The service defaults are defined in the corresponding configuration modules. Keep `.env` out of Git and do not put real credentials in `.env.example`.

> [!WARNING]
> Never commit `.env`, database passwords, API keys, or production secrets.

### 4. Create and seed PostgreSQL

Follow [`DB_SETUP.md`](DB_SETUP.md) to create the local database and configure its user. Set `DATABASE_URL` before starting the backend.

Run the catalog seeder from the backend directory:

```bash
cd backend
python -m app.db.seed
cd ..
```

The seeder is designed to be idempotent.

### 5. Start the FastAPI backend

From the repository root:

```bash
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

| What | Local URL |
|---|---|
| Application and API base URL | `http://127.0.0.1:8000` |
| Swagger / OpenAPI documentation | `http://127.0.0.1:8000/docs` |
| Health check | `http://127.0.0.1:8000/health` |
| MCP Streamable HTTP endpoint | `http://127.0.0.1:8000/mcp/` |

### 6. Start the MCP server when running it separately

For standalone MCP-server development, open a second terminal at the repository root, activate the virtual environment, and run:

```bash
python -m mcp_server.server
```

The MCP bind host, port, backend URL, and public resource URL come from the MCP configuration and environment. The deployed service integrates the MCP endpoint with the application service.

### 7. Start the frontend separately when needed

Serve `frontend/` using VS Code Live Server or another static-file server. Configure its API base URL to point to the running FastAPI backend. For local development, this is normally `http://127.0.0.1:8000`.

Before deployment, confirm the frontend’s actual API-base-URL setting in `frontend/js/app.js`; do not assume a localhost URL will work on the public site.

---

## 🎮 Demo access

Open the live application at https://twiggy-genie-azuk.onrender.com and choose **Try Demo** on the landing page.

The demonstrated test profile used:

| Setting | Value |
|---|---|
| 📍 City | Bengaluru |
| 🥗 Diet | Vegetarian |
| 🥜 Allergen restriction | Peanut |

The demo can be used to explore restaurants, inspect menus, try AI-assisted cart changes, and exercise the approval workflow.

The evaluation flow obtains a fresh profile-bound token through `POST /api/eval/token`. Never publish personal credentials, production secrets, database passwords, or API keys in this file.

---

## 📡 Backend API endpoints

The routes used by the application and evaluation flow include:

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/eval/token` | Evaluation token and profile bootstrap |
| `GET` | `/api/auth/me` | Read the authenticated user profile |
| `GET` | `/api/restaurants` | Search and filter restaurants |
| `GET` | `/api/restaurants/{restaurant_id}/menu` | Retrieve a restaurant menu |
| `GET` | `/api/cart` | Retrieve the current cart |
| `POST` | `/api/cart/items` | Add a dish or increment its quantity |
| `PATCH` | `/api/cart/items/{dish_id}` | Set an exact cart-item quantity (1–99) |
| `DELETE` | `/api/cart/items/{dish_id}` | Remove a cart item |
| `POST` | `/api/orders/preview` | Generate a backend-validated order preview |
| `POST` | `/api/orders/approvals` | Register persistent approval for a preview |
| `POST` | `/api/orders/approvals/{approval_id}/primary` | Record the primary approval or rejection |
| `POST` | `/api/orders/approvals/{approval_id}/additional` | Record additional approval when required |
| `POST` | `/api/orders/place` | Place an order after backend-verified approval |
| `GET` | `/api/orders/{order_id}` | Retrieve order status |
| `POST` | `/api/orders/{order_id}/cancel` | Request order cancellation |

User-specific commerce operations require authentication. Verify the complete route list against the deployed OpenAPI document before submitting; the table lists routes exercised in the current application and evaluation flow.

---

## 🧪 Evaluation and automated testing

Run the backend test suite from the repository root:

```bash
python -m pytest backend/tests -v
```

Run targeted intent scenarios:

```bash
python evaluation/run_intent_evaluation.py --intent-ids 29,36 --delay 60
```

Run the full intent suite when API quota and time permit:

```bash
python evaluation/run_intent_evaluation.py --delay 60
```

The evaluation runner writes JSON and CSV results under `evaluation/results/`. Generated result files are intentionally excluded from the public repository.

The authenticated MCP cart integration test can be run with:

```bash
python -m mcp_server.test_cart_mcp
```

Run it with the local API and MCP server configured against the same test database. It exercises changing a cart line from quantity 2 to 1.

### Coverage and verification notes

The existing tests and evaluation scenarios cover restaurant search, dietary and allergen restrictions, Jain eligibility checks, dish selection and order routing, existing-cart dish-ID resolution, missing or ambiguous cart matches, MCP error handling, and cart update failures.

The earlier recorded backend regression suite passed 22 tests, and the deployed flow for adding another unit to an existing cart was manually verified. **That recorded run predates the exact-quantity enhancement.** Run the updated tests and integration check before treating exact natural-language quantity changes as verified locally or in production.

The deployed regression test for adding an item to an existing cart previously changed the Idli Sambar Combo quantity from one to two, changing the order total from ₹272 to ₹544. This is a historical verification of the increment flow, not a verification of the newer exact-quantity flow.

> [!NOTE]
> Test results describe only the scenarios actually run; they do not guarantee behavior for every request or competition hidden test.

---

## ☁️ Production deployment

### Hosting configuration

| Component | Hosting |
|---|---|
| Frontend and FastAPI backend | Render Web Service |
| MCP endpoint | Integrated into the deployed application service |
| PostgreSQL database | Neon |
| Runtime language model | Groq |

### Render configuration

Build command:

```bash
pip install -r requirements.txt
```

Start command:

```bash
cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Health-check endpoint:

```text
/health
```

Set production environment variables in Render’s service settings. Do not commit credentials. Keep the deployed MCP endpoint at `/mcp/`, including its trailing slash.

### Production checklist

- [x] Public GitHub repository created.
- [x] Hosted PostgreSQL configured on Neon.
- [x] FastAPI service and frontend deployed on Render.
- [x] Authenticated MCP Streamable HTTP endpoint deployed.
- [x] Nine MCP tool definitions configured in the server source.
- [x] Live application, Swagger UI, and health endpoint published.
- [x] Restaurant discovery, AI cart additions, order preview, approval, placement, and order history previously tested in production.
- [X] Confirm `.env`, API keys, private keys, database credentials, and local database files are absent from the repository and its Git history.
- [X] Deploy the exact-quantity MCP/agent enhancement and verify the live MCP tool list.
- [x] Run updated regression tests and verify a cart quantity changes from 2 to 1 through chat.
- [x] Confirm hosting availability through **January 31, 2027**.

> [!IMPORTANT]
> Competition requirements call for the public application and MCP endpoint to remain available through **January 31, 2027**. Monitor hosting availability and account for Free-instance spin-down behavior.

---

## 🤖 AI usage log

- **Groq (runtime):** Language-model provider for the LangGraph conversational agent. The evaluated configuration used `qwen/qwen3.8-27b`; the model can be changed through `GROQ_MODEL`.
- **LangGraph and LangChain:** Agent orchestration, tool registration, and conversation workflow.
- **MCP:** Authenticated integration between the agent and commerce backend.
- **ChatGPT (development assistance):** Used for planning, debugging, implementation reviews, prompt and tool-workflow refinement, evaluation interpretation, and documentation. The project owner integrated the changes and ran the application and tests.
- **Human verification:** The project owner is responsible for running tests and independently checking deployed behavior and competition requirements.

---

## 👤 Author

<div align="center">

<img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Food/Steaming%20Bowl.png" alt="" width="60" />

### Sagnik Ghosh

[![GitHub](https://img.shields.io/badge/GitHub-sagnik7081-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/sagnik7081)

If you find Twiggy Genie useful, consider giving the repository a ⭐

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:F7B32B,50:F7931E,100:FF6B35&height=120&section=footer" alt="" width="100%" />

</div>
