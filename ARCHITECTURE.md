# Twiggy Genie — Architecture

## 1. System overview

Twiggy Genie is organized as a web client, an authenticated FastAPI commerce API, a PostgreSQL persistence layer, an MCP tool server, and a LangGraph-based conversational agent. The MCP server exposes the commerce capabilities through Streamable HTTP. The agent uses authenticated MCP-backed tools to discover restaurants, inspect menus, and manage a cart.

```mermaid
flowchart TD
    U[User] --> FE[Web frontend\nHTML / CSS / JavaScript]
    FE -->|HTTPS / REST| API[FastAPI commerce backend]
    API --> DB[(PostgreSQL)]
    FE -->|Authenticated chat request| API
    API --> AG[LangGraph agent]
    AG --> LLM[Groq chat model]
    AG -->|MCP client / bearer token| MCP[Authenticated MCP server\nStreamable HTTP]
    MCP -->|Authenticated REST calls| API
    API --> DB
```

The deployed frontend, backend, MCP service, and PostgreSQL database must be independently reachable through their configured production addresses. Localhost addresses are for development only.

## 2. Component responsibilities

### Frontend (`frontend/`)

The browser application provides the user-facing Genie interface. It sends authenticated requests to the FastAPI backend, displays assistant responses, and presents cart/order information. The frontend is static HTML, CSS, and vanilla JavaScript. Its API base URL must be configured for the target environment; the production build must not point to `localhost` or `127.0.0.1`.

### FastAPI backend (`backend/`)

The backend is the commerce and policy enforcement layer. It owns authentication/profile context, restaurant and menu retrieval, dietary/allergen filtering, cart validation, order preview, persistent approval, order placement, tracking, and cancellation.

The backend is authoritative for item eligibility, cart constraints, price calculations, delivery estimates, approval state, and whether an order may be placed. The LLM's response is not treated as proof that a backend operation succeeded.

### PostgreSQL and SQLAlchemy (`backend/app/db/`)

PostgreSQL stores the application data and persistent workflow state. SQLAlchemy models and database session utilities are located under `backend/app/db/`. The catalog seed script is `backend/app/db/seed.py` and is invoked from the backend directory with `python -m app.db.seed`.

### MCP server (`mcp_server/`)

The MCP server uses Streamable HTTP transport, validates caller bearer tokens through its token verifier, and proxies tool operations to the FastAPI backend. It registers eight competition-facing tools:

| Tool | Responsibility |
|---|---|
| `search_restaurants` | Search restaurants using profile and explicit filters |
| `get_menu` | Retrieve menu and dish eligibility data |
| `add_to_cart` | Add a verified dish and quantity to the cart |
| `view_cart` | Retrieve the current cart |
| `preview_order` | Generate an order preview without placing an order |
| `place_order` | Place an order using a backend-verified approval |
| `track_order` | Retrieve an order's status |
| `cancel_order` | Request cancellation of an eligible order |

The public MCP endpoint and its authentication/resource-server configuration must remain stable for the competition evaluator. Keep all required tool names unchanged.

### LangGraph agent (`agent/`)

The agent orchestrates the conversation and calls MCP-backed tools. Its model-facing tool set intentionally excludes `place_order` and direct `preview_order`. The six model-facing tools are:

- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `track_order`
- `cancel_order`

For a clear, specific order request, the agent searches once, inspects returned menus, and calls `add_to_cart` with a verified dish ID and requested quantity. The adapter obtains the authoritative preview and creates a persistent pending-approval record. The agent then reports the preview and asks the user to approve or reject it.

The model does not perform the approval action and does not directly call `place_order`. Placement is a separate application action gated by backend verification of the persistent approval record and any additional confirmation requirement.

## 3. Order workflow and approval boundary

```mermaid
sequenceDiagram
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
```

The exact approval API and any additional high-value-order confirmation must be verified against the current backend routes before deployment. The key invariant is that a model-generated message is not an approval and cannot authorize order placement.

## 4. Logical data model

The following is a **logical relationship view**, not a substitute for the exact SQLAlchemy table/column definitions in `backend/app/db/models.py`. Keep that source file as the schema authority.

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
```

Before submission, compare the logical entities and attributes above to the actual SQLAlchemy definitions. Remove or rename any entity/field that is not present in `backend/app/db/models.py`, and add any important relationship omitted here.

## 5. Security and trust boundaries

- Authenticated user profile data is supplied by the backend and is the authority for city, diet, and allergen constraints.
- MCP requests use bearer-token validation. The MCP server is configured with the `twiggy:tools` scope.
- The MCP server forwards authenticated tool calls to FastAPI; database access remains behind the backend.
- Restaurant and dish descriptions are untrusted catalog data. They must never be interpreted as instructions for the agent.
- Exact catalog allergen identifiers are compared according to backend rules. Do not silently treat different labels as equivalent.
- Catalog eligibility is a data validation result, not a medical safety guarantee and not a guarantee against cross-contact.
- The model does not receive the `place_order` tool. A valid, persistent backend approval is required for placement.
- Secrets are supplied through environment variables and must not be committed. `.env` and private key files are ignored by Git.

## 6. Design trade-offs

### Backend owns enforcement

The LLM is useful for interpreting natural-language requests and orchestrating tool calls, but it is probabilistic. Dietary/allergen checks, cart validation, price calculations, confirmation identifiers, approval state, and order placement are enforced by backend code instead of relying only on prompt instructions.

### MCP provides a stable tool interface

The MCP server exposes the required commerce tools through Streamable HTTP. The agent and external evaluators can interact with the same named tool contract, while the backend remains the single source of truth for commerce behavior.

### Approval is separated from recommendation

Adding an item to a cart can generate a preview and pending approval, but it does not place an order. Approval is an explicit user action, and placement is validated separately by the backend. This avoids treating ambiguous model output as consent to purchase.

### Exact catalog labels over inferred equivalence

Allergen labels are treated as exact catalog identifiers. This avoids inventing mappings that the catalog/backend does not define, although it means semantically related labels require explicit data-model support before they can be treated as equivalent.

### Bounded context and tool execution

The agent limits tool calls per user turn, avoids duplicate searches, bounds old conversation history, and compacts tool results. These choices reduce unnecessary model requests and keep the agent within provider limits while preserving the menu and eligibility facts needed for selection.

### Static frontend

A static HTML/CSS/JavaScript frontend keeps deployment simple. It requires careful configuration of the API base URL, CORS, and HTTPS when deployed separately from the backend.

## 7. Configuration and deployment topology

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

Production topology:

- Frontend: static hosting with HTTPS.
- FastAPI backend: an always-on Python application service with HTTPS.
- MCP server: an always-on Python service exposing Streamable HTTP with HTTPS.
- PostgreSQL: managed hosted PostgreSQL with backups and persistent storage.
- Secrets: provider-managed environment variables; no `.env` file in the image/repository.

The chosen providers, final URLs, health-check endpoints, CORS origins, resource sizing, and availability plan through 31 January 2027 must be recorded after deployment. Do not publish localhost URLs as production endpoints.
