<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:FF6B35,50:F7931E,100:F7B32B&height=230&section=header&text=Twiggy%20Genie&fontSize=68&fontColor=ffffff&fontAlignY=36&desc=Your%20AI-powered%20food-ordering%20assistant&descSize=20&descAlignY=58&animation=fadeIn" alt="Twiggy Genie" width="100%" />

<img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/People/Genie.png" alt="Genie" width="110" />

<br />

<a href="https://twiggy-genie-azuk.onrender.com">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=22&duration=2800&pause=900&color=FF6B35&center=true&vCenter=true&width=720&height=45&lines=Order+food+through+natural+language;Discover+restaurants+and+explore+menus;Dietary+and+allergen-aware+recommendations;You+approve+every+order+%E2%80%94+always" alt="Typing animation" />
</a>

<br />

**Order food through natural language. Discover restaurants, explore menus, and manage your food orders with an AI-powered assistant.**

<br />

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Try%20it%20now-FF6B35?style=for-the-badge&logo=render&logoColor=white)](https://twiggy-genie-azuk.onrender.com)
[![API Docs](https://img.shields.io/badge/API%20Docs-Swagger-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)](https://twiggy-genie-azuk.onrender.com/docs)
[![MCP Endpoint](https://img.shields.io/badge/MCP-Streamable%20HTTP-6C47FF?style=for-the-badge)](https://twiggy-genie-azuk.onrender.com/mcp/)

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-F55036?style=flat-square)
![MCP](https://img.shields.io/badge/MCP-8%20tools-6C47FF?style=flat-square)
![Tests](https://img.shields.io/badge/tests-22%20passed-2EA44F?style=flat-square&logo=pytest&logoColor=white)
![Status](https://img.shields.io/badge/status-deployed-2EA44F?style=flat-square)

<br />

[🚀 Live app](#-live-application) •
[✨ Features](#-what-can-twiggy-genie-do) •
[🧠 Architecture](#-agent-and-mcp-architecture) •
[🛠️ Setup](#️-local-development-setup) •
[📡 API](#-backend-api-endpoints) •
[🧪 Testing](#-evaluation-and-automated-testing) •
[☁️ Deployment](#️-production-deployment)

</div>

---

## <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Hand%20gestures/Waving%20Hand.png" alt="" width="28" /> Overview

Twiggy Genie is a conversational food-ordering application that lets users interact with restaurants and menus through an AI assistant.

The application combines a web frontend, FastAPI commerce backend, PostgreSQL database, authenticated Streamable HTTP MCP server, and a LangGraph agent powered by Groq.

Users can discover restaurants, receive menu recommendations based on their authenticated dietary profile, add dishes to their cart using natural language, and complete checkout through an explicit user-approval workflow.

> [!IMPORTANT]
> **The AI model cannot independently approve or place an order.** Every order requires explicit, backend-verified user approval.

<details>
<summary><b>📑 Table of contents</b></summary>

- [🚀 Live application](#-live-application)
- [📊 Project status](#-project-status)
- [✨ What can Twiggy Genie do?](#-what-can-twiggy-genie-do)
- [⭐ Key features](#-key-features)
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
| 🌐 Web application | https://twiggy-genie-azuk.onrender.com |
| ⚙️ Backend API | https://twiggy-genie-azuk.onrender.com |
| 📘 Swagger / OpenAPI documentation | https://twiggy-genie-azuk.onrender.com/docs |
| 🔌 MCP Streamable HTTP endpoint | https://twiggy-genie-azuk.onrender.com/mcp/ |
| 🐙 GitHub repository | https://github.com/sagnik7081/Twiggy-Genie |

**Deployment architecture:** The frontend, FastAPI backend, and MCP server are hosted through a single Render web service. PostgreSQL persistence is provided by a hosted Neon database.

> [!WARNING]
> **Hosting note:** The application currently uses Render's Free instance, which can spin down after inactivity. The first request after inactivity may take 50 seconds or longer to respond. Verify service availability before competition demonstrations.

---

## 📊 Project status

| Component | Status |
|---|---|
| Web frontend | ✅ Implemented and deployed |
| FastAPI commerce API | ✅ Implemented and deployed |
| PostgreSQL persistence | ✅ Hosted database configured |
| Authenticated MCP server | ✅ Implemented and deployed |
| LangGraph AI agent | ✅ Implemented and deployed |
| Restaurant and dish catalog | ✅ Seed data included |
| Order approval workflow | ✅ Implemented and tested |
| Order tracking and history | ✅ Implemented and tested |
| Automated tests | ✅ 22 tests passed in the latest recorded test run |
| Live application testing | ✅ Core ordering workflow manually verified |

---

## ✨ What can Twiggy Genie do?

Twiggy Genie combines an AI-driven conversational experience with conventional application controls. Not every operation needs to be performed by the AI.

### <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Smilies/Robot.png" alt="" width="26" /> 1. What the AI agent can do

The LangGraph agent understands natural-language food requests and uses authenticated MCP tools to interact with the commerce backend.

| Capability | Example user request |
|---|---|
| 🔎 Restaurant discovery | "Find vegetarian restaurants in Bengaluru." |
| ⭐ Restaurant filtering | "Show me restaurants with good ratings." |
| 📖 Menu exploration | "What dishes are available at Sweet Corner 85?" |
| 🍽️ Dish recommendations | "Recommend something light for dinner." |
| 🥗 Dietary filtering | "Find vegetarian food options." |
| 🥜 Allergen-aware discovery | "Find dishes without peanuts." |
| 💰 Budget-based discovery | "Recommend dishes under ₹500." |
| ⏱️ Delivery-time filtering | "Find food that can arrive within 30 minutes." |
| 🛒 Add items to cart | "Add one Idli Sambar Combo to my cart." |
| ➕ Add another existing item | "Add one more Idli Sambar Combo from the same restaurant." |
| 👀 View cart | "What is currently in my cart?" |
| 📦 Track orders | "Track my latest order." |
| ❌ Request cancellation | "Cancel my order." |

For ordering requests, the agent verifies the restaurant and menu item before attempting to add it. It uses the actual dish ID returned by the backend rather than inventing identifiers.

When a user asks to add another copy of an item already in the cart, the agent retrieves the current cart and uses the verified dish ID.

### <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Objects/Shopping%20Cart.png" alt="" width="26" /> 2. What the user controls through the interface

Certain operations are intentionally kept under direct user control.

| Operation | How the user performs it |
|---|---|
| Increase item quantity | Click the `+` button in the cart |
| Decrease item quantity | Click the `−` button in the cart |
| Remove a dish | Click Remove |
| Review the cart | Inspect the cart panel |
| Generate or refresh an order preview | Click Preview order |
| Approve an order | Use the explicit approval action |
| Place an order | Use the Place order action after approval |
| View previous orders | Open Order history |
| Inspect order details | Click View details |
| Refresh delivery status | Click Refresh status |

<details>
<summary><b>🤔 Why are these operations handled separately?</b></summary>

<br />

The AI agent is primarily responsible for understanding requests, discovering food, recommending dishes, and performing verified cart additions.

The frontend provides direct controls for precise cart adjustments and checkout. This avoids introducing unnecessary AI tool calls for simple actions that are already easier to perform through the interface.

For example, if a cart contains two Idli Sambar Combos and the user wants only one, the user can simply click `−` once.

</details>

### 🔄 3. How AI ordering and checkout work

The ordering workflow separates AI-assisted actions from explicit user approval.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Genie as Genie (LangGraph agent)
    participant Backend as Commerce backend
    participant UI as Application interface

    User->>Genie: Ask to find food or add a specific dish
    Genie->>Backend: Search restaurants and retrieve relevant menus
    Backend-->>Genie: Dietary, allergen, and availability checks applied
    Genie->>Backend: Add the verified dish to the cart
    Backend-->>UI: Authoritative order preview, pending approval recorded
    User->>UI: Review the order and explicitly approve it
    User->>UI: Complete order placement
    UI->>Backend: Place order
    Backend-->>UI: Approval verified, order created
```

1. The user asks Genie to find food or add a specific dish.
2. The agent searches restaurants and retrieves relevant menus.
3. Dietary, allergen, and availability restrictions are checked.
4. The agent adds the verified dish to the cart.
5. The application generates an authoritative order preview and records pending approval.
6. The user reviews the order and explicitly approves it through the interface.
7. The user completes order placement through the application.
8. The backend verifies the approval and creates the order.

The AI model cannot independently approve or place an order.

### 🔢 4. Cart quantity behaviour

Twiggy Genie supports two distinct operations:

- **Add another item:** The agent can add one or more additional units to an existing cart line through natural language.
- **Set an exact quantity:** The user uses the `+` and `−` controls to reach the desired quantity.

The application also supports removing a cart item entirely.

---

## ⭐ Key features

- 📍 Restaurant discovery based on the authenticated user's city.
- 📖 Menu inspection using verified restaurant identifiers.
- 🥗 Dietary filtering for supported diet profiles.
- 🥜 Catalog-based allergen eligibility checks.
- 🏷️ Exact catalog allergen identifiers instead of assumed allergen equivalences.
- 💰 Dish-level price and delivery-time filtering.
- 🤖 AI-powered cart additions using verified menu item IDs.
- 🧩 Existing-cart item matching through an authoritative cart lookup.
- ➕ Direct cart quantity controls.
- 🧾 Backend-generated order previews.
- 💾 Persistent approval records.
- ✅ Explicit user approval before order placement.
- 📦 Order tracking and cancellation workflows.
- 🕘 Order history and delivery-status updates.
- 🔐 Authenticated MCP access using bearer-token verification.

### 🛡️ Dietary and allergen safety

Dietary and allergen eligibility is enforced by the backend using the authenticated profile and catalog data.

Allergen labels are treated as exact identifiers. Different labels must not be assumed equivalent.

> [!CAUTION]
> Catalog eligibility does not guarantee ingredient accuracy, kitchen handling practices, or the absence of cross-contact. Users with allergies should confirm preparation details directly with the restaurant.

---

## 🧠 Agent and MCP architecture

The application uses the Model Context Protocol (MCP) to connect the LangGraph agent with authenticated commerce operations.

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

### 🔧 MCP server tools

The MCP server registers eight tools:

| # | Tool | Exposed to the LangGraph model |
|---|---|:---:|
| 1 | `search_restaurants` | ✅ |
| 2 | `get_menu` | ✅ |
| 3 | `add_to_cart` | ✅ |
| 4 | `view_cart` | ✅ |
| 5 | `preview_order` | 🔒 |
| 6 | `place_order` | 🔒 |
| 7 | `track_order` | ✅ |
| 8 | `cancel_order` | ✅ |

### 🎯 Model-facing tools

Only six tools are exposed directly to the LangGraph model:

- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `track_order`
- `cancel_order`

`preview_order` and `place_order` are not exposed directly to the LLM.

After a successful AI cart addition, the agent adapter obtains the authoritative order preview and registers a persistent pending-approval record.

Order placement remains a separate application action requiring backend-verified approval. This protects against accidental or unauthorized order placement.

### 🧩 Existing-cart item resolution

For requests such as:

> "Add one more Idli Sambar Combo from Sweet Corner 85 to my existing cart."

The workflow is:

1. Detect an existing-cart addition request.
2. Retrieve the authenticated user's current cart.
3. Match the requested dish against the existing cart items.
4. Verify the restaurant when specified.
5. Retrieve the actual `dish_id` from the matching cart item.
6. Add the requested additional quantity.
7. Generate a fresh order preview and pending approval.

The workflow does not invent dish IDs or guess when a matching item is missing or ambiguous.

---

## 🧰 Technology stack

| Layer | Technologies |
|---|---|
| 🎨 Frontend | HTML, CSS, Vanilla JavaScript |
| ⚙️ Backend | Python, FastAPI |
| 🗄️ Database | PostgreSQL, SQLAlchemy, Psycopg |
| 🧠 Agent orchestration | LangGraph, LangChain |
| ⚡ Runtime LLM provider | Groq |
| 🧪 Evaluated model configuration | `qwen/qwen3.8-27b` |
| 🔌 Tool integration | MCP, Streamable HTTP |
| 🔐 Authentication | JWT bearer-token authentication |
| ✅ Testing | Pytest, intent evaluation runner |
| ☁️ Deployment | Render |
| 🐘 Hosted database | Neon PostgreSQL |

The Groq model is configurable through `GROQ_MODEL`.

---

## 📁 Repository structure

```text
Twiggy-Genie/
│
├── agent/
│   ├── graph.py
│   ├── tools.py
│   ├── order_routing.py
│   ├── llm.py
│   └── mcp_client.py
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── db/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   │
│   └── tests/
│
├── data/
│   └── Restaurant and dish seed data
│
├── evaluation/
│   ├── Intent evaluation scripts
│   └── Results directory
│
├── frontend/
│   ├── HTML files
│   ├── CSS files
│   └── JavaScript files
│
├── mcp/
│   └── requirements-mcp.txt
│
├── mcp_server/
│   ├── server.py
│   ├── tools.py
│   ├── auth.py
│   └── backend_client.py
│
├── requirements.txt
├── .env.example
├── DB_SETUP.md
├── ARCHITECTURE.md
└── README.md
```

---

## 🛠️ Local development setup

### 📋 Prerequisites

- Python 3.11.x
- PostgreSQL
- Git
- Groq API key for live agent interactions

### 1️⃣ Clone the repository

```bash
git clone https://github.com/sagnik7081/Twiggy-Genie.git
cd Twiggy-Genie
```

Create and activate a virtual environment:

```bash
python -m venv venv
```

Windows CMD:

```cmd
venv\Scripts\activate
```

macOS/Linux:

```bash
source venv/bin/activate
```

### 2️⃣ Install dependencies

From the repository root:

```bash
python -m pip install -r requirements.txt
```

### 3️⃣ Configure environment variables

Copy the environment template:

Windows CMD:

```cmd
copy .env.example .env
```

Configure the variables used by the application:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `JWT_SECRET_KEY` | Secret used for signing and verifying application tokens |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime |
| `GROQ_API_KEY` | Groq API key |
| `GROQ_MODEL` | Model identifier |
| `BACKEND_API_URL` | Backend base URL used by the MCP service |
| `MCP_SERVER_URL` | MCP resource URL |
| `MCP_HOST` | MCP bind host |
| `MCP_PORT` | MCP listening port |
| `ORDER_SIMULATOR_STEP_SECONDS` | Order-status simulator progression interval |

Use local values during development and separate production values in the deployment environment.

> [!WARNING]
> Never commit `.env`, database passwords, API keys, or production secrets.

### 4️⃣ Set up PostgreSQL

Follow `DB_SETUP.md` to create and configure the local database.

Configure `DATABASE_URL` before starting the application.

Run the catalog seeder:

```bash
cd backend
python -m app.db.seed
```

Return to the project root:

```bash
cd ..
```

The seeder is designed to be idempotent.

### 5️⃣ Start the application

From the repository root, start FastAPI:

```bash
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

| What | Local URL |
|---|---|
| Application and API base URL | `http://127.0.0.1:8000` |
| Swagger documentation | `http://127.0.0.1:8000/docs` |
| MCP Streamable HTTP endpoint | `http://127.0.0.1:8000/mcp/` |

For standalone MCP-server development, the server entry point is:

```bash
python -m mcp_server.server
```

Use the service configuration appropriate to the local development setup.

---

## 🎮 Demo access

Open the live application:

👉 https://twiggy-genie-azuk.onrender.com

Use **Try Demo** on the landing page to access the demo experience.

The demonstrated test profile used:

| Setting | Value |
|---|---|
| 📍 City | Bengaluru |
| 🥗 Diet | Vegetarian |
| 🥜 Allergen restriction | Peanut |

The demo can be used to explore restaurants, inspect menus, test AI cart additions, and exercise the approval workflow.

Do not place personal credentials or production secrets in this README.

---

## 📡 Backend API endpoints

The following endpoints support the application's commerce workflow.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/eval/token` | Evaluation token/profile bootstrap |
| `GET` | `/api/auth/me` | Retrieve authenticated profile |
| `GET` | `/api/restaurants` | Search and filter restaurants |
| `GET` | `/api/restaurants/{restaurant_id}/menu` | Retrieve a restaurant menu |
| `GET` | `/api/cart` | Retrieve the current cart |
| `POST` | `/api/cart/items` | Add a dish or increment its quantity |
| `PATCH` | `/api/cart/items/{dish_id}` | Set an exact cart-item quantity |
| `DELETE` | `/api/cart/items/{dish_id}` | Remove a dish from the cart |
| `POST` | `/api/orders/preview` | Generate an order preview |
| `POST` | `/api/orders/approvals` | Register persistent approval |
| `POST` | `/api/orders/place` | Place an approved order |
| `GET` | `/api/orders/{order_id}` | Retrieve order status |
| `POST` | `/api/orders/{order_id}/cancel` | Request order cancellation |

🔐 All user-specific commerce operations require authentication.

---

## 🧪 Evaluation and automated testing

Run the backend test suite from the project root:

```bash
python -m pytest backend/tests -v
```

The latest recorded local test run passed **22 tests**.

The test coverage includes:

- Restaurant search and filtering.
- Dietary and allergen restrictions.
- Jain eligibility checks.
- Dish selection and order routing.
- Existing-cart dish-ID resolution.
- Rejection of missing or ambiguous cart matches.
- MCP error handling.
- Prevention of preview generation after a failed cart update.

### 🎯 Intent evaluation

Run targeted scenarios:

```bash
python evaluation/run_intent_evaluation.py --intent-ids 29,36 --delay 60
```

Run the full intent suite when API quota and time permit:

```bash
python evaluation/run_intent_evaluation.py --delay 60
```

Detailed JSON and CSV results are written under `evaluation/results/`.

Generated result files are intentionally excluded from the public repository.

### 📝 Recorded live verification

The deployed application was manually tested on December 27, 2026.

The following scenarios were successfully verified:

1. Restaurant discovery using city, vegetarian, budget, and peanut-exclusion preferences.
2. Inspection of restaurant menus and catalog eligibility.
3. Adding the first dish to the cart through natural language.
4. Adding another unit of an existing cart item through natural language, using the actual catalog dish ID.
5. Generating a refreshed order preview.
6. Explicit approval and order placement through the application interface.
7. Order history retrieval and delivery-status display.

The deployed regression test for adding another item to an existing cart successfully changed the Idli Sambar Combo quantity from one to two, updating the order total from ₹272 to ₹544.

An exact quantity-change request through natural language was also tested. The agent identified the current cart contents but did not directly modify the quantity; the user can perform that operation using the cart's `+` and `−` controls.

> [!NOTE]
> These results represent the scenarios actually verified and are not a guarantee against every possible failure or competition hidden test.

---

## ☁️ Production deployment

### 🏗️ Hosting configuration

| Component | Hosting |
|---|---|
| Frontend and FastAPI backend | Render Web Service |
| MCP endpoint | Integrated into the deployed application service |
| PostgreSQL database | Neon |
| Runtime LLM | Groq |

### ⚙️ Render configuration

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

Configure all production environment variables in Render's service settings rather than committing them to Git.

The deployed MCP endpoint must retain its `/mcp/` path, including the trailing slash.

### ✅ Production checklist

- [x] Public GitHub repository created.
- [x] Hosted PostgreSQL configured and catalog seeded.
- [x] FastAPI service deployed with HTTPS.
- [x] Frontend deployed.
- [x] Authenticated MCP endpoint deployed.
- [x] Eight MCP tools registered.
- [x] Demo application accessed successfully.
- [x] Restaurant discovery tested in production.
- [x] AI cart additions tested in production.
- [x] Existing-cart natural-language addition tested in production.
- [x] Order preview and approval flow tested.
- [x] Order placement tested.
- [x] Order history and delivery-status display tested.
- [x] Automated backend regression suite passed.
- [x] Reconfirm public-service availability and competition submission requirements before the final submission.

> [!IMPORTANT]
> The competition requires the public application and MCP endpoint to remain available through **January 31, 2027**. Monitor the hosting configuration and account for Free-instance spin-down behaviour.

---

## 🤖 AI usage log

- **Groq:** Runtime language-model provider for the LangGraph conversational agent. The evaluated configuration used `qwen/qwen3.8-27b`.
- **LangGraph and LangChain:** Agent orchestration, tool registration, and conversation workflow.
- **MCP:** Authenticated integration between the conversational agent and commerce backend.
- **ChatGPT:** Development assistance for project planning, debugging, implementation reviews, prompt refinement, regression testing, and documentation.
- **Human verification:** The project owner integrated the changes, ran the application, executed automated tests, and manually verified the deployed ordering workflow.

---

## 👤 Author

<div align="center">

<img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Food/Steaming%20Bowl.png" alt="" width="60" />

### Sagnik Ghosh

[![GitHub](https://img.shields.io/badge/GitHub-sagnik7081-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/sagnik7081)

If you find Twiggy Genie useful, consider giving the repository a ⭐

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:F7B32B,50:F7931E,100:FF6B35&height=120&section=footer" alt="" width="100%" />

</div>
