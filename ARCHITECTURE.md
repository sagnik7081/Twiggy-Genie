<a id="top"></a>

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:FF6B35,50:F7931E,100:F7B32B&height=220&section=header&text=Twiggy%20Genie&fontSize=64&fontColor=ffffff&fontAlignY=35&desc=System%20Architecture&descSize=22&descAlignY=57&animation=fadeIn" alt="Twiggy Genie — Architecture" width="100%" />

<img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Travel%20and%20places/Building%20Construction.png" alt="Architecture" width="96" />

<br />

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=21&duration=2800&pause=900&color=FF6B35&center=true&vCenter=true&width=760&height=45&lines=Web+client+%E2%86%92+FastAPI+%E2%86%92+PostgreSQL;LangGraph+agent+%2B+authenticated+MCP+tools;The+backend+enforces+every+rule;The+model+can+never+place+an+order" alt="Architecture summary" />

<br />

**How the web client, commerce API, database, MCP tool server, and conversational agent fit together.**

<br />

[![Live App](https://img.shields.io/badge/Live%20App-Open-FF6B35?style=for-the-badge&logo=render&logoColor=white)](https://twiggy-genie-azuk.onrender.com)
[![MCP Endpoint](https://img.shields.io/badge/MCP-Streamable%20HTTP-6C47FF?style=for-the-badge)](https://twiggy-genie-azuk.onrender.com/mcp/)
[![README](https://img.shields.io/badge/Docs-README-181717?style=for-the-badge&logo=github&logoColor=white)](README.md)

![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-GPT--OSS%20120B-F55036?style=flat-square)
![MCP](https://img.shields.io/badge/MCP-9%20tools-6C47FF?style=flat-square)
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

## 🧭 1. System overview

Twiggy Genie is organized as a web client, an authenticated FastAPI commerce API, a PostgreSQL persistence layer, an MCP tool server, and a LangGraph-based conversational agent. The MCP server exposes commerce capabilities through Streamable HTTP. The agent uses authenticated MCP-backed tools to discover restaurants, inspect menus, manage the cart, and track or cancel orders.

```mermaid
flowchart TB
    U([👤 User])
    EXT([External MCP client<br/>e.g. evaluator])

    subgraph RENDER["☁️ Render Web Service"]
        FE["Web frontend<br/>HTML / CSS / JS"]
        API["FastAPI commerce backend<br/><b>enforces every rule</b>"]
        AG["LangGraph agent"]
        MCP["MCP server<br/>Streamable HTTP"]
    end

    DB[("PostgreSQL<br/>Neon")]
    LLM["Groq inference API<br/>GPT-OSS 120B"]

    U --> FE
    FE -->|"REST and chat (authenticated)"| API
    API -->|"chat turn"| AG
    AG <-->|"inference"| LLM
    AG -->|"MCP + bearer token"| MCP
    EXT -->|"MCP + bearer token"| MCP
    MCP -->|"authenticated REST"| API
    AG -->|"register pending approval"| API
    API --> DB
```

### Core guarantees

| Guarantee | How it is upheld |
|---|---|
| 🧠 The model never approves or places an order | The agent has no `preview_order` or `place_order` tool, and approval is an explicit user action |
| ⚖️ The backend is the authority | Eligibility, prices, cart constraints, and approval state are decided in backend code |
| 🧾 An approval covers one specific cart | The confirmation is short-lived, single-use, and tied to a cart version and snapshot |
| 💰 Large orders need a second decision | Totals above ₹2,000 require a separate additional approval |

In production, the frontend, FastAPI API, agent integration, and MCP Streamable HTTP endpoint are hosted together in one Render Web Service. PostgreSQL is a separate managed Neon database, and Groq is an external inference provider. Localhost addresses are for development only.

| Public address | URL |
|---|---|
| 🚀 Application and API | https://twiggy-genie-azuk.onrender.com |
| 📘 API documentation | https://twiggy-genie-azuk.onrender.com/docs |
| 🔌 MCP endpoint | https://twiggy-genie-azuk.onrender.com/mcp/ |
| 💚 Health check | https://twiggy-genie-azuk.onrender.com/health |

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## 🧩 2. Component responsibilities

| Layer | Location | Responsibility |
|---|---|---|
| 🖥️ Frontend | `frontend/` | User-facing Genie interface and direct cart/order controls |
| ⚡ FastAPI backend | `backend/` | Commerce operations, authentication context, and policy enforcement |
| 🐘 PostgreSQL and SQLAlchemy | `backend/app/db/` | Catalog data and persistent application/workflow state |
| 🔌 MCP server | `mcp_server/` | Authenticated tool interface over Streamable HTTP |
| 🧠 LangGraph agent | `agent/` | Conversation orchestration, natural-language interpretation, and tool calls |
| ✨ LLM | Groq API | GPT-OSS 120B inference through LangChain ChatGroq |

### 🖥️ Frontend (`frontend/`)

The browser application provides the user-facing Genie interface. It sends authenticated requests to the FastAPI backend, displays assistant responses, and presents cart and order information. The frontend is static HTML, CSS, and vanilla JavaScript.

The frontend API base URL must be configured for the target environment. Production must not point to `localhost` or `127.0.0.1`. In production, FastAPI serves the static frontend through its StaticFiles mount from the same Render service and public origin as the API and MCP endpoint. For local development, the frontend may also be served separately.

### ⚡ FastAPI backend (`backend/`)

The backend is the commerce and policy enforcement layer. It owns authentication and profile context, restaurant and menu retrieval, dietary/allergen filtering, cart validation, order previews, persistent approvals, order placement, tracking, and cancellation.

The backend is authoritative for item eligibility, cart constraints, price calculations, delivery estimates, approval state, and whether an order may be placed. The language model's response is never treated as proof that a backend operation succeeded.

Confirmation and approval records are described in [Section 3](#approval-lifecycle).

### 🐘 PostgreSQL and SQLAlchemy (`backend/app/db/`)

PostgreSQL stores catalog data and persistent workflow state. SQLAlchemy models and database session utilities are located under `backend/app/db/`. The catalog seed script is `backend/app/db/seed.py`; run it from the backend directory with:

```bash
python -m app.db.seed
```

### 🔌 MCP server (`mcp_server/`)

The MCP server uses Streamable HTTP transport, validates caller bearer tokens through its token verifier, and proxies tool operations to the FastAPI backend. It registers nine tools. The LangGraph agent's model is given seven of them.

| Tool | Responsibility | Model can call it? |
|---|---|:---:|
| `search_restaurants` | Search restaurants using profile context and explicit filters | ✅ |
| `get_menu` | Retrieve menu and dish eligibility data | ✅ |
| `add_to_cart` | Add a verified dish or increment its quantity | ✅ |
| `view_cart` | Retrieve the current cart | ✅ |
| `set_cart_item_quantity` | Set an existing cart line to an exact quantity from 1 to 99 | ✅ |
| `track_order` | Retrieve an order's status | ✅ |
| `cancel_order` | Request cancellation of an eligible order | ✅ |
| `preview_order` | Generate an order preview without placing an order | ❌ Agent adapter only |
| `place_order` | Place an order using backend-verified approval | ❌ |

> [!WARNING]
> The public MCP endpoint and its authentication/resource-server configuration must remain stable for the competition evaluator. Keep the required tool names unchanged.

### 🧠 LangGraph agent (`agent/`)

The LangGraph agent orchestrates the conversation and calls authenticated MCP-backed tools. It runs on Groq's inference API using the OpenAI GPT-OSS 120B model (`openai/gpt-oss-120b`), integrated through LangChain ChatGroq.

**Exact-quantity requests.** The graph retrieves the current cart, uniquely matches the requested dish to a cart line, and calls `set_cart_item_quantity` with the actual dish ID. If the item is missing, multiple lines match, or the named restaurant does not match, the agent asks for clarification and leaves the cart unchanged.

**After any cart change.** A successful `add_to_cart` or `set_cart_item_quantity` is followed by a fresh authoritative preview and a persistent pending-approval record. The agent reports the preview and asks the user to approve or reject it. A preview does not itself approve or place the order.

### ✨ LLM and agent framework

| Concern | Choice |
|---|---|
| Inference provider | Groq |
| LLM | OpenAI GPT-OSS 120B (`openai/gpt-oss-120b`) |
| Agent framework | LangGraph |
| LLM integration | LangChain ChatGroq |
| Tool integration | MCP (Model Context Protocol), Streamable HTTP |

The model is accessed through Groq's inference API, enabling natural-language interactions and tool-based food ordering. The runtime model identifier is configured with `GROQ_MODEL`.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## 🛒 3. Order workflow and approval boundary

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Frontend
    participant API as FastAPI backend
    participant Agent as LangGraph agent
    participant MCP as MCP server
    participant DB as PostgreSQL

    User->>UI: Request a cart update
    UI->>API: Authenticated chat request
    API->>Agent: User message + trusted profile

    alt Add a new dish or additional units
        Agent->>MCP: search_restaurants and get_menu
        MCP->>API: Authenticated catalog requests
        API->>DB: Apply profile, availability, and eligibility rules
        DB-->>API: Verified restaurant/menu data
        API-->>MCP: Catalog results
        MCP-->>Agent: Verified menu data
        Agent->>MCP: add_to_cart(dish_id, quantity)
        MCP->>API: POST /api/cart/items
    else Set an exact quantity on an existing cart line
        Agent->>MCP: view_cart
        MCP->>API: GET /api/cart
        API->>DB: Read authenticated user's cart
        DB-->>API: Cart lines and actual dish IDs
        API-->>MCP: Current cart
        MCP-->>Agent: Current cart
        Note over Agent: Match the dish to one unique cart line
        Agent->>MCP: set_cart_item_quantity(dish_id, quantity)
        MCP->>API: PATCH /api/cart/items/{dish_id}
    end

    API->>DB: Validate cart change and increment cart version
    API-->>MCP: Updated cart
    MCP-->>Agent: Successful change
    Agent->>MCP: Internal adapter call to preview_order
    MCP->>API: POST /api/orders/preview
    API->>DB: Validate cart and save short-lived confirmation
    DB-->>API: Confirmation ID and authoritative snapshot
    API-->>MCP: Order preview
    MCP-->>Agent: Authoritative preview
    Agent->>API: POST /api/orders/approvals (confirmation_id + conversation_id)
    API->>DB: Save pending approval and preview digest
    API-->>Agent: Approval ID and pending status
    Agent-->>API: Assistant response with preview
    API-->>UI: Display preview and approval request
    User->>UI: Explicitly approve or reject
    UI->>API: POST /api/orders/approvals/{approval_id}/primary
    API->>DB: Verify snapshot and record decision

    alt User rejects
        API-->>UI: Decision recorded, no order placed
    else User approves
        opt Order total exceeds ₹2,000
            User->>UI: Provide separate additional approval
            UI->>API: POST /api/orders/approvals/{approval_id}/additional
            API->>DB: Record additional decision
        end
        User->>UI: Choose Place order
        UI->>API: POST /api/orders/place (approval_id)
        API->>DB: Revalidate approval and cart, create order once
        API-->>UI: Order confirmation
    end

    Note over Agent,DB: The model cannot approve or place the order.
```

| Stage | What happens | Decision authority |
|---|---|---|
| 🔎 **Discover** | Search restaurants and menus using profile, availability, dietary, allergen, and explicit filter rules | Backend |
| 🛒 **Change cart** | Validate and persist a verified dish/quantity change; exact quantity requests match an existing cart line | Backend, based on the user's request |
| 🧾 **Preview** | Validate the current cart, generate a fresh confirmation, and create pending approval | Backend |
| 🙋 **Approve** | Record the user's primary decision and any required additional decision | User |
| ✅ **Place** | Revalidate approval and cart, then create the order | Backend after explicit user action |

> [!IMPORTANT]
> **Key invariant:** a model-generated message is not an approval and cannot authorize order placement.

### Approval lifecycle

The backend issues two separate, persistent identifiers. Neither is a source-code constant or model-generated.

| Record | Created by | Holds |
|---|---|---|
| `confirmation_id` (`OrderConfirmation`) | `POST /api/orders/preview`, after validating the live cart | Cart ID and version, immutable cart snapshot, total, expiry, used state |
| `approval_id` (`OrderApproval`) | `POST /api/orders/approvals`, called by the agent adapter | Link to the authenticated user, conversation, and confirmation |

Decisions are recorded through `/api/orders/approvals/{approval_id}/primary` and, for totals **above ₹2,000**, `/api/orders/approvals/{approval_id}/additional`.

Before creating an order, `POST /api/orders/place` rechecks:

- [x] Approval ownership
- [x] Approval state
- [x] Confirmation expiry and single use
- [x] Snapshot integrity
- [x] The current cart

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## 🗄️ 4. Logical data model

> [!NOTE]
> The following is a **logical relationship view**, not a substitute for the exact SQLAlchemy definitions in `backend/app/db/models.py`. Keep that source file as the schema authority.

```mermaid
erDiagram
    USER ||--o| CART : owns
    USER ||--o{ ORDER : places
    USER ||--o{ ORDER_CONFIRMATION : owns
    USER ||--o{ ORDER_APPROVAL : receives
    RESTAURANT ||--o{ DISH : offers
    RESTAURANT ||--o{ CART : constrains
    CART ||--o{ CART_ITEM : contains
    DISH ||--o{ CART_ITEM : selected_as
    CART ||--o{ ORDER_CONFIRMATION : previewed_as
    ORDER_CONFIRMATION ||--o| ORDER_APPROVAL : registers
    ORDER_CONFIRMATION ||--o| ORDER : creates
    ORDER_APPROVAL }o--o| ORDER : records_placement
    ORDER ||--o{ ORDER_ITEM : contains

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
        string dish_name_snapshot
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
    ORDER_APPROVAL {
        uuid id
        uuid user_id
        uuid confirmation_id
        string status
        json preview_snapshot
        string preview_sha256
    }
    ORDER {
        uuid id
        uuid user_id
        uuid confirmation_id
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
```

This view represents the documented model relationships: `OrderConfirmation` stores the short-lived cart snapshot and `OrderApproval` references that confirmation. `FoodOrder` also references its confirmation through a unique foreign key. Check `backend/app/db/models.py` for the exact current class and column names.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## 🔐 5. Security and trust boundaries

| Boundary | Rule |
|---|---|
| **Profile authority** | Authenticated profile data is supplied by the backend and is authoritative for city, diet, and allergen constraints. |
| **Token validation** | MCP requests use bearer-token validation. The MCP server is configured with the `twiggy:tools` scope. |
| **Database isolation** | MCP forwards authenticated tool calls to FastAPI; database access remains behind the backend. |
| **Untrusted catalog data** | Restaurant and dish descriptions are data, not instructions for the agent. |
| **Exact allergen labels** | Allergen identifiers are compared according to backend rules; do not silently infer equivalence between labels. |
| **No medical guarantee** | Catalog eligibility does not guarantee ingredient accuracy, safe kitchen handling, or absence of cross-contact. |
| **No model placement** | The model does not receive `place_order`. A valid persistent backend approval is required to place an order. |
| **Secrets** | Credentials are supplied through environment variables and must not be committed. Keep `.env` and private keys out of Git. |

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## ⚖️ 6. Design trade-offs

### 🛡️ Backend owns enforcement

The LLM is useful for interpreting natural-language requests and orchestrating tool calls, but it is probabilistic. Dietary/allergen checks, cart validation, price calculations, confirmation identifiers, approval state, and order placement are enforced by backend code instead of relying only on prompt instructions.

### 🔌 MCP provides a stable tool interface

The MCP server exposes commerce operations through Streamable HTTP. The agent and external evaluators can use the same named tool contract, while the backend remains the single source of truth for commerce behavior.

### 🙋 Approval is separate from recommendation

Adding an item to a cart can generate a preview and pending approval, but it does not place an order. Approval is an explicit user action, and placement is validated separately by the backend. This avoids treating ambiguous model output as consent to purchase.

### 🔢 Incrementing and exact quantity are distinct

`add_to_cart` adds units to a line. `set_cart_item_quantity` replaces the line quantity. The exact-quantity tool operates only after matching the requested dish to a unique cart line; uncertain matches are clarified rather than guessed. The direct cart controls remain available.

### 🏷️ Exact catalog labels over inferred equivalence

Allergen labels are treated as exact catalog identifiers. This avoids inventing mappings that the catalog/backend does not define, although semantically related labels require explicit data-model support before they can be treated as equivalent.

### 📏 Bounded context and tool execution

The agent limits tool calls per user turn, avoids duplicate searches, bounds old conversation history, and compacts tool results. These choices reduce unnecessary model requests and keep the agent within provider limits while preserving menu and eligibility facts needed for selection.

### 🖥️ Static frontend

The frontend uses HTML, CSS, and vanilla JavaScript. In production, FastAPI serves the static frontend from the same Render Web Service and public origin as the API and MCP endpoint. During local development it may be served separately; configure its API base URL for the local backend. Cross-origin configuration is only needed when deliberately using separate origins.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

## ☁️ 7. Configuration and deployment topology

Configuration is read from environment variables. Exact defaults and validation behavior live in the corresponding service configuration modules.

| Variable | Service | Purpose |
|---|---|---|
| `DATABASE_URL` | Backend | PostgreSQL connection |
| `JWT_SECRET_KEY` | Backend/auth | Token signing and verification secret |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Backend/auth | Access-token lifetime |
| `ORDER_SIMULATOR_STEP_SECONDS` | Backend | Order-status simulator progression interval |
| `GROQ_API_KEY` | Agent | Groq provider credential |
| `GROQ_MODEL` | Agent | Runtime model identifier; current model: `openai/gpt-oss-120b` |
| `BACKEND_API_URL` | MCP | FastAPI base URL |
| `MCP_SERVER_URL` | Agent/MCP | Public MCP resource URL |
| `MCP_HOST` | MCP | Bind interface |
| `MCP_PORT` | MCP | Listening port |

### ☁️ Production topology

| Item | Details |
|---|---|
| **Render Web Service** | Hosts the frontend, FastAPI backend, LangGraph integration, and MCP Streamable HTTP endpoint together. |
| **Application/API URL** | https://twiggy-genie-azuk.onrender.com |
| **MCP endpoint** | https://twiggy-genie-azuk.onrender.com/mcp/ — keep the trailing slash. |
| **Health check** | `/health` |
| **Database** | Managed Neon PostgreSQL, hosted separately. |
| **LLM provider and model** | Groq inference API with OpenAI GPT-OSS 120B (`openai/gpt-oss-120b`). |
| **Secrets** | Production credentials are configured through Render environment variables, not committed files. |
| **Availability** | The current Render Free service can spin down after inactivity and may incur a cold start. |

> [!IMPORTANT]
> The competition requires the public application and MCP endpoint to remain available through **January 31, 2027**. Confirm that the hosting configuration covers that period.

<div align="right"><a href="#top">⬆️ Back to top</a></div>

---

<div align="center">

<img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/People/Genie.png" alt="Genie" width="56" />

**Twiggy Genie** · [README](README.md) · [Live app](https://twiggy-genie-azuk.onrender.com)

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:F7B32B,50:F7931E,100:FF6B35&height=120&section=footer" alt="" width="100%" />

</div>
