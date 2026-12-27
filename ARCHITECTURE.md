<a id="top"></a>

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:FF6B35,50:F7931E,100:F7B32B&height=220&section=header&text=Twiggy%20Genie&fontSize=64&fontColor=ffffff&fontAlignY=35&desc=System%20Architecture&descSize=22&descAlignY=57&animation=fadeIn" alt="Twiggy Genie — Architecture" width="100%" />

<img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Travel%20and%20places/Building%20Construction.png" alt="Architecture" width="96" />

<br />

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=21&duration=2800&pause=900&color=FF6B35&center=true&vCenter=true&width=760&height=45&lines=Web+client+%E2%86%92+FastAPI+%E2%86%92+PostgreSQL;LangGraph+agent+%2B+authenticated+MCP+tools;The+backend+enforces+every+rule;The+model+can+never+place+an+order" alt="Typing animation" />

<br />

**How the web client, commerce API, database, MCP tool server and conversational agent fit together.**

<br />

[![Live App](https://img.shields.io/badge/Live%20App-Open-FF6B35?style=for-the-badge&logo=render&logoColor=white)](https://twiggy-genie-azuk.onrender.com)
[![MCP Endpoint](https://img.shields.io/badge/MCP-Streamable%20HTTP-6C47FF?style=for-the-badge)](https://twiggy-genie-azuk.onrender.com/mcp/)
[![README](https://img.shields.io/badge/Docs-README-181717?style=for-the-badge&logo=github&logoColor=white)](README.md)

![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-F55036?style=flat-square)
![MCP](https://img.shields.io/badge/MCP-8%20tools-6C47FF?style=flat-square)
![Render](https://img.shields.io/badge/Render-Web%20Service-46E3B7?style=flat-square&logo=render&logoColor=white)

<br />

[🧭 Overview](#1-system-overview) •
[🧩 Components](#2-component-responsibilities) •
[🛒 Order workflow](#3-order-workflow-and-approval-boundary) •
[🗄️ Data model](#4-logical-data-model) •
[🔐 Security](#5-security-and-trust-boundaries) •
[⚖️ Trade-offs](#6-design-trade-offs) •
[☁️ Deployment](#7-configuration-and-deployment-topology)

</div>

---

<details>
<summary><b>📑 Table of contents</b></summary>

- [1. System overview](#1-system-overview)
- [2. Component responsibilities](#2-component-responsibilities)
- [3. Order workflow and approval boundary](#3-order-workflow-and-approval-boundary)
- [4. Logical data model](#4-logical-data-model)
- [5. Security and trust boundaries](#5-security-and-trust-boundaries)
- [6. Design trade-offs](#6-design-trade-offs)
- [7. Configuration and deployment topology](#7-configuration-and-deployment-topology)

</details>

---

## <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Travel%20and%20places/Compass.png" alt="" width="28" /> 1. System overview

Twiggy Genie is organized as a web client, an authenticated FastAPI commerce API, a PostgreSQL persistence layer, an MCP tool server, and a LangGraph-based conversational agent. The MCP server exposes the commerce capabilities through Streamable HTTP. The agent uses authenticated MCP-backed tools to discover restaurants, inspect menus, and manage a cart.

```mermaid
flowchart TD
    U(["👤 User"]) --> FE["🖥️ Web frontend<br/>HTML / CSS / JavaScript"]
    FE -->|"HTTPS / REST"| API["⚡ FastAPI commerce backend"]
    FE -->|"Authenticated chat request"| API
    API --> DB[("🐘 PostgreSQL")]
    API --> AG["🧠 LangGraph agent"]
    AG --> LLM["✨ Groq chat model"]
    AG -->|"MCP client / bearer token"| MCP["🔌 Authenticated MCP server<br/>Streamable HTTP"]
    MCP -->|"Authenticated REST calls"| API

    classDef client fill:#FFF3E0,stroke:#FF6B35,stroke-width:2px,color:#1F2328
    classDef core fill:#E0F2F1,stroke:#009688,stroke-width:2px,color:#1F2328
    classDef data fill:#E3F2FD,stroke:#4169E1,stroke-width:2px,color:#1F2328
    classDef ai fill:#EDE7F6,stroke:#6C47FF,stroke-width:2px,color:#1F2328
    class U,FE client
    class API core
    class DB data
    class AG,LLM,MCP ai
```

The frontend, FastAPI backend, and MCP Streamable HTTP endpoint are deployed together through a single Render Web Service. The PostgreSQL database is hosted separately on Neon. The Groq LLM is accessed through its external API.

| 🌍 Public address | URL |
|---|---|
| 🚀 Application and API | https://twiggy-genie-azuk.onrender.com |
| 🔌 MCP endpoint | https://twiggy-genie-azuk.onrender.com/mcp/ |

> [!NOTE]
> Localhost addresses are used only for development.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Activities/Puzzle%20Piece.png" alt="" width="28" /> 2. Component responsibilities

| Layer | Location | Role in one line |
|---|---|---|
| 🖥️ Frontend | `frontend/` | User-facing Genie interface |
| ⚡ FastAPI backend | `backend/` | Commerce and policy enforcement |
| 🐘 PostgreSQL and SQLAlchemy | `backend/app/db/` | Application data and persistent workflow state |
| 🔌 MCP server | `mcp_server/` | Authenticated tool interface over Streamable HTTP |
| 🧠 LangGraph agent | `agent/` | Conversation orchestration and tool calls |

### 🖥️ Frontend (`frontend/`)

The browser application provides the user-facing Genie interface. It sends authenticated requests to the FastAPI backend, displays assistant responses, and presents cart/order information. The frontend is static HTML, CSS, and vanilla JavaScript.

> [!WARNING]
> The frontend's API base URL must be configured for the target environment. The production build must not point to `localhost` or `127.0.0.1`.

### ⚡ FastAPI backend (`backend/`)

The backend is the commerce and policy enforcement layer. It owns authentication/profile context, restaurant and menu retrieval, dietary/allergen filtering, cart validation, order preview, persistent approval, order placement, tracking, and cancellation.

The backend is authoritative for item eligibility, cart constraints, price calculations, delivery estimates, approval state, and whether an order may be placed.

> [!IMPORTANT]
> The LLM's response is not treated as proof that a backend operation succeeded.

### 🐘 PostgreSQL and SQLAlchemy (`backend/app/db/`)

PostgreSQL stores the application data and persistent workflow state. SQLAlchemy models and database session utilities are located under `backend/app/db/`. The catalog seed script is `backend/app/db/seed.py` and is invoked from the backend directory with:

```bash
python -m app.db.seed
```

### 🔌 MCP server (`mcp_server/`)

The MCP server uses Streamable HTTP transport, validates caller bearer tokens through its token verifier, and proxies tool operations to the FastAPI backend. It registers eight competition-facing tools:

| | Tool | Responsibility |
|:---:|---|---|
| 🔎 | `search_restaurants` | Search restaurants using profile and explicit filters |
| 📖 | `get_menu` | Retrieve menu and dish eligibility data |
| ➕ | `add_to_cart` | Add a verified dish and quantity to the cart |
| 🛒 | `view_cart` | Retrieve the current cart |
| 🧾 | `preview_order` | Generate an order preview without placing an order |
| ✅ | `place_order` | Place an order using a backend-verified approval |
| 🚚 | `track_order` | Retrieve an order's status |
| ❌ | `cancel_order` | Request cancellation of an eligible order |

> [!CAUTION]
> The public MCP endpoint and its authentication/resource-server configuration must remain stable for the competition evaluator. Keep all required tool names unchanged.

### 🧠 LangGraph agent (`agent/`)

The agent orchestrates the conversation and calls MCP-backed tools. Its model-facing tool set intentionally excludes `place_order` and direct `preview_order`.

| Tool | Registered on MCP server | Available to the model |
|---|:---:|:---:|
| `search_restaurants` | ✅ | ✅ |
| `get_menu` | ✅ | ✅ |
| `add_to_cart` | ✅ | ✅ |
| `view_cart` | ✅ | ✅ |
| `track_order` | ✅ | ✅ |
| `cancel_order` | ✅ | ✅ |
| `preview_order` | ✅ | 🚫 |
| `place_order` | ✅ | 🚫 |

For a clear, specific order request, the agent searches once, inspects returned menus, and calls `add_to_cart` with a verified dish ID and requested quantity. The adapter obtains the authoritative preview and creates a persistent pending-approval record. The agent then reports the preview and asks the user to approve or reject it.

The model does not perform the approval action and does not directly call `place_order`. Placement is a separate application action gated by backend verification of the persistent approval record and any additional confirmation requirement.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Objects/Shopping%20Cart.png" alt="" width="28" /> 3. Order workflow and approval boundary

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Frontend
    participant API as FastAPI backend
    participant Agent as LangGraph agent
    participant MCP as MCP server
    participant DB as PostgreSQL

    User->>UI: Request a specific dish / quantity
    UI->>API: Authenticated chat request
    API->>Agent: User message + trusted profile
    Agent->>MCP: search_restaurants
    MCP->>API: Search request with bearer token
    API->>DB: Apply city, diet, allergen and filter rules
    DB-->>API: Matching restaurants
    API-->>MCP: Search result
    MCP-->>Agent: Restaurant data
    Agent->>MCP: get_menu for selected restaurant(s)
    MCP->>API: Menu request
    API->>DB: Read menu and eligibility
    DB-->>API: Menu records
    API-->>MCP: Verified menu data
    MCP-->>Agent: Menu data
    Agent->>MCP: add_to_cart(dish_id, quantity)
    MCP->>API: Add validated cart item
    API->>DB: Validate and persist cart update
    API->>DB: Generate preview and confirmation ID
    API->>DB: Register persistent pending approval
    API-->>MCP: Cart + preview + approval result
    MCP-->>Agent: Authoritative preview
    Agent-->>API: Assistant response with preview
    API-->>UI: Display preview and approval request
    User->>UI: Explicit approval/rejection action
    UI->>API: Approval action
    API->>DB: Verify approval state and record decision
    Note over Agent,DB: The LLM cannot approve or place the order.
    UI->>API: POST /api/orders/approvals/{approval_id}/primary
    API->>DB: Record explicit approval
    User->>UI: Click Place order
    UI->>API: POST /api/orders/place
    API->>DB: Verify approval and create order
    DB-->>API: Persisted order
    API-->>UI: Order confirmation and status
```

The workflow in four stages:

| Stage | What happens | Who decides |
|:---:|---|---|
| 🔎 **Discover** | Restaurants and menus are searched with city, diet, allergen and filter rules applied | Backend |
| 🛒 **Add to cart** | A verified dish ID and quantity are validated and persisted; a preview and pending approval are created | Backend |
| 🙋 **Approve** | The user explicitly approves or rejects the preview | User |
| ✅ **Place** | The approval is verified and the order is created | Backend, after user action |

> [!IMPORTANT]
> **Key invariant:** a model-generated message is not an approval and cannot authorize order placement.

> [!WARNING]
> The exact approval API and any additional high-value-order confirmation must be verified against the current backend routes before deployment.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Objects/Card%20File%20Box.png" alt="" width="28" /> 4. Logical data model

> [!NOTE]
> The following is a **logical relationship view**, not a substitute for the exact SQLAlchemy table/column definitions in `backend/app/db/models.py`. Keep that source file as the schema authority.

```mermaid
erDiagram
    USER ||--o{ CART : owns
    USER ||--o{ ORDER : places
    USER ||--o{ ORDER_APPROVAL : receives
    RESTAURANT ||--o{ DISH : offers
    RESTAURANT ||--o{ CART : constrains
    CART ||--o{ CART_ITEM : contains
    DISH ||--o{ CART_ITEM : selected_as
    ORDER ||--o{ ORDER_ITEM : contains
    ORDER_APPROVAL }o--|| CART : snapshots
    ORDER_APPROVAL }o--o| ORDER : authorizes

    USER {
        uuid id
        string city
        string diet
        json allergens
    }
    RESTAURANT {
        string id
        string name
        string cuisine
        boolean is_open
    }
    DISH {
        string id
        string restaurant_id
        string name
        decimal price
        string veg_type
        json allergens
        boolean jain_friendly
    }
    CART {
        uuid id
        uuid user_id
        string restaurant_id
        integer version
    }
    CART_ITEM {
        uuid id
        uuid cart_id
        string dish_id
        integer quantity
        decimal unit_price
    }
    ORDER_APPROVAL {
        uuid id
        uuid user_id
        uuid confirmation_id
        string status
        json preview_snapshot
    }
    ORDER {
        uuid id
        uuid user_id
        string status
        decimal total_amount
    }
    ORDER_ITEM {
        uuid id
        uuid order_id
        string dish_id
        integer quantity
        decimal unit_price
    }
    ORDER_CONFIRMATION {
        uuid id
        uuid user_id
        uuid cart_id
        integer cart_version
        json cart_snapshot
        decimal total_amount
        datetime expires_at
        datetime used_at
    }
```

> [!WARNING]
> Before submission, compare the logical entities and attributes above to the actual SQLAlchemy definitions. Remove or rename any entity/field that is not present in `backend/app/db/models.py`, and add any important relationship omitted here.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Objects/Locked.png" alt="" width="28" /> 5. Security and trust boundaries

| | Boundary | Rule |
|:---:|---|---|
| 👤 | **Profile authority** | Authenticated user profile data is supplied by the backend and is the authority for city, diet, and allergen constraints. |
| 🎫 | **Token validation** | MCP requests use bearer-token validation. The MCP server is configured with the `twiggy:tools` scope. |
| 🧱 | **Database isolation** | The MCP server forwards authenticated tool calls to FastAPI; database access remains behind the backend. |
| 📦 | **Untrusted catalog data** | Restaurant and dish descriptions are untrusted catalog data. They must never be interpreted as instructions for the agent. |
| 🏷️ | **Exact allergen labels** | Exact catalog allergen identifiers are compared according to backend rules. Do not silently treat different labels as equivalent. |
| 🩺 | **No medical guarantee** | Catalog eligibility is a data validation result, not a medical safety guarantee and not a guarantee against cross-contact. |
| 🚫 | **No model placement** | The model does not receive the `place_order` tool. A valid, persistent backend approval is required for placement. |
| 🔑 | **Secrets** | Secrets are supplied through environment variables and must not be committed. `.env` and private key files are ignored by Git. |

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Objects/Balance%20Scale.png" alt="" width="28" /> 6. Design trade-offs

### 🛡️ Backend owns enforcement

The LLM is useful for interpreting natural-language requests and orchestrating tool calls, but it is probabilistic. Dietary/allergen checks, cart validation, price calculations, confirmation identifiers, approval state, and order placement are enforced by backend code instead of relying only on prompt instructions.

### 🔌 MCP provides a stable tool interface

The MCP server exposes the required commerce tools through Streamable HTTP. The agent and external evaluators can interact with the same named tool contract, while the backend remains the single source of truth for commerce behavior.

### 🙋 Approval is separated from recommendation

Adding an item to a cart can generate a preview and pending approval, but it does not place an order. Approval is an explicit user action, and placement is validated separately by the backend. This avoids treating ambiguous model output as consent to purchase.

### 🏷️ Exact catalog labels over inferred equivalence

Allergen labels are treated as exact catalog identifiers. This avoids inventing mappings that the catalog/backend does not define, although it means semantically related labels require explicit data-model support before they can be treated as equivalent.

### 📏 Bounded context and tool execution

The agent limits tool calls per user turn, avoids duplicate searches, bounds old conversation history, and compacts tool results. These choices reduce unnecessary model requests and keep the agent within provider limits while preserving the menu and eligibility facts needed for selection.

### 🖥️ Static frontend

The frontend uses HTML, CSS, and vanilla JavaScript. In production, FastAPI serves the static frontend through its StaticFiles mount, allowing the frontend, backend API, and MCP endpoint to share one Render web service.

During local development, the frontend may also be served separately using a static-file development server.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## <img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Travel%20and%20places/Rocket.png" alt="" width="28" /> 7. Configuration and deployment topology

Configuration is read from environment variables. The exact defaults and validation behavior live in the respective configuration modules.

| Variable | Service | Purpose |
|---|---|---|
| `DATABASE_URL` | Backend | PostgreSQL connection |
| `JWT_SECRET_KEY` | Backend/auth | Token signing/verification secret |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Backend/auth | Access-token lifetime |
| `GROQ_API_KEY` | Agent | Groq provider credential |
| `GROQ_MODEL` | Agent | Runtime model identifier |
| `BACKEND_API_URL` | MCP | FastAPI base URL |
| `MCP_SERVER_URL` | Agent/MCP | Public MCP resource URL |
| `MCP_HOST` | MCP | Bind interface |
| `MCP_PORT` | MCP | Listening port |
| `ORDER_SIMULATOR_STEP_SECONDS` | Backend | Order-status simulator progression interval |

### ☁️ Production topology

| | Item | Details |
|:---:|---|---|
| 🧱 | **Render Web Service** | Hosts the frontend, FastAPI backend, LangGraph integration, and MCP Streamable HTTP endpoint. |
| 🚀 | **Application URL** | https://twiggy-genie-azuk.onrender.com |
| 🔌 | **MCP endpoint** | https://twiggy-genie-azuk.onrender.com/mcp/ |
| 💚 | **Health check** | `/health` |
| 🐘 | **Database** | Managed Neon PostgreSQL, hosted separately. |
| ✨ | **LLM provider** | Groq API. |
| 🔑 | **Secrets** | Production credentials are configured through Render environment variables, not committed files. |
| 💤 | **Availability** | The current Render Free instance can spin down after inactivity and may require a cold start. |

> [!IMPORTANT]
> The deployed application and MCP endpoint must remain accessible through **January 11, 2027**, according to the competition requirement.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

<div align="center">

<img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/People/Genie.png" alt="Genie" width="56" />

**Twiggy Genie** · [README](README.md) · [Live app](https://twiggy-genie-azuk.onrender.com)

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:F7B32B,50:F7931E,100:FF6B35&height=120&section=footer" alt="" width="100%" />

</div>
