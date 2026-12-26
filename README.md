# Twiggy Genie

Twiggy Genie is a conversational food-ordering application. Users can discover restaurants, inspect current menu data, and get recommendations filtered against their authenticated dietary profile and catalog allergen labels.

The application combines a web frontend, a FastAPI commerce backend, PostgreSQL, an authenticated Streamable HTTP MCP server, and a LangGraph agent powered by Groq. For a clear order request, the agent verifies a menu item, adds it to the cart, and presents a backend-generated preview for explicit user approval.

> **Competition deployment details:** Replace the deployment placeholders in this file before submitting. The public live URL and MCP endpoint must point to the deployed services and remain available through **31 January 2027**.

## Project status

| Component | Status |
|---|---|
| Web frontend (`frontend/`) | Implemented locally; production URL pending |
| FastAPI commerce API (`backend/`) | Implemented and locally exercised; production deployment pending |
| PostgreSQL persistence | Implemented; local database configured; hosted database pending |
| MCP server (`mcp_server/`) | Authenticated Streamable HTTP server implemented; public endpoint pending |
| LangGraph agent (`agent/`) | Implemented and locally evaluated with Groq |
| Restaurant and dish catalog (`data/`) | Seed data included in the repository |
| Automated tests and intent evaluation (`backend/tests/`, `evaluation/`) | Implemented; see test section |
| README / architecture documentation | Drafted; deployment values and demo access must be completed |

## Live application

- **Frontend:** `TODO: add public frontend URL`
- **Backend API base URL:** `TODO: add public HTTPS backend URL`
- **MCP server URL:** `TODO: add public Streamable HTTP MCP URL`
- **API documentation:** `TODO: add public Swagger/OpenAPI URL, if enabled`

Do not submit localhost URLs. Verify the frontend and MCP endpoint from an incognito browser/session before submitting.

## Features

- Restaurant discovery using the authenticated user's profile city.
- Menu inspection using the returned restaurant identifiers.
- Dietary filtering and catalog-based allergen eligibility checks.
- Dish-level price and delivery-time filtering where requested.
- Cart management and quantity handling.
- Backend-generated order previews with item totals, delivery fee, estimated delivery, and confirmation identifier.
- Persistent approval records; the application requires explicit user approval before order placement.
- Order tracking and cancellation workflows.
- Authenticated MCP access using bearer-token verification.

### Ordering and approval safety

The MCP server registers the eight required tools:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

The LangGraph agent exposes only six tools directly to the model: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `track_order`, and `cancel_order`. The model is not given `place_order` or `preview_order` as direct tools. The `add_to_cart` adapter obtains the authoritative preview and registers a persistent pending-approval record. Order placement remains a separate application action that must use a valid approval record. The model cannot approve an order or claim that an order has been placed without backend confirmation.

Dietary and allergen eligibility is enforced by the backend using the catalog and authenticated profile. Catalog labels are exact identifiers; different labels must not be assumed equivalent. Catalog eligibility is not a medical guarantee and does not establish absence of cross-contact.

## Technology stack

- **Frontend:** HTML, CSS, vanilla JavaScript
- **Backend:** Python, FastAPI
- **Database:** PostgreSQL, SQLAlchemy, Psycopg
- **Agent orchestration:** LangGraph and LangChain tools
- **Runtime LLM provider:** Groq (`GROQ_MODEL` is configurable; the evaluated configuration used `qwen/qwen3.8-27b`)
- **Tool integration:** MCP server using Streamable HTTP transport
- **Testing:** Pytest and the intent evaluation runner

## Repository layout

```text
.
├── agent/                 # LangGraph agent, LLM configuration, MCP adapters, approvals
├── backend/               # FastAPI routes, database models, services, and tests
├── data/                  # Restaurant, dish, and intent datasets
├── evaluation/            # Intent evaluation and regression runners
├── frontend/              # Browser UI (HTML, CSS, JavaScript)
├── mcp/                   # MCP-related dependency manifest
├── mcp_server/            # Authenticated MCP server and eight tool definitions
├── .env.example           # Environment-variable template (placeholders only)
├── DB_SETUP.md            # Local PostgreSQL setup notes
└── ARCHITECTURE.md        # System architecture, data model, and design decisions
```

## Local development setup

### Prerequisites

- Python 3.11 (the project was developed and tested with Python 3.11.x)
- PostgreSQL
- Git
- A Groq API key for live agent interactions

### 1. Clone and create an environment

```bash
git clone https://github.com/sagnik7081/Twiggy-Genie
cd Twiggy-Genine

python -m venv venv
```

Activate on Windows CMD:

```cmd
venv\Scripts\activate
```

Activate on macOS/Linux:

```bash
source venv/bin/activate
```

### 2. Install Python dependencies

The current repository contains focused dependency manifests for database and MCP components. Install them:

```bash
python -m pip install -r backend/requirements-db.txt
python -m pip install -r mcp/requirements-mcp.txt
```

> **Release checklist:** Before publishing, verify that every runtime dependency used by the FastAPI backend, agent, and MCP server is declared in versioned requirements files. Add or update a complete reproducible dependency manifest if the current two files do not cover the complete runtime.

### 3. Configure environment variables

Copy the template and fill in local values:

```cmd
copy .env.example .env
```

At minimum, configure the variables used by the services:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string; use the provider's production connection string in deployment |
| `JWT_SECRET_KEY` | Secret used to sign/verify application tokens; use a long random value |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime |
| `GROQ_API_KEY` | Groq API key; keep private |
| `GROQ_MODEL` | Groq model identifier (evaluated setting: `qwen/qwen3.8-27b`) |
| `BACKEND_API_URL` | Backend base URL used by the MCP service |
| `MCP_SERVER_URL` | MCP server's externally reachable resource URL |
| `MCP_HOST` | MCP bind host (typically `0.0.0.0` in a container) |
| `MCP_PORT` | MCP listening port |

The exact service defaults are defined in the corresponding `config.py` modules. Keep `.env` out of Git. Do not put real credentials in `.env.example`.

### 4. Create and seed PostgreSQL

Follow [`DB_SETUP.md`](DB_SETUP.md) to create the local database and configure the database user. Configure `DATABASE_URL` in `.env` before starting the backend.

The catalog seeder is run from the backend directory:

```bash
cd backend
python -m app.db.seed
```

Return to the repository root before starting the MCP server or evaluation runner:

```bash
cd ..
```

### 5. Start the FastAPI backend

From the repository root:

```bash
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The local API base URL is `http://127.0.0.1:8000`. The interactive API documentation is normally available at `/docs` when enabled by the FastAPI application.

### 6. Start the MCP server

Open a second terminal at the repository root, activate the environment, and run:

```bash
python -m mcp_server.server
```

The server is configured to use MCP Streamable HTTP transport. Its bind host, port, backend URL, and public resource URL are read from the MCP configuration module/environment.

### 7. Start the frontend

Serve the `frontend/` directory using VS Code Live Server or another static-file server. Configure the frontend API base URL to point to the running FastAPI backend. For local development this is normally `http://127.0.0.1:8000`; for deployment it must be the public HTTPS backend URL.

> Confirm the frontend's actual API-base-URL setting in `frontend/js/app.js` before deployment. Do not assume a localhost URL will work in the public site.

## Test access and evaluator credentials

- **Public demo login:** `TODO: create a dedicated demo account and enter its username/email and password here, or document the verified sign-up process if the app uses self-registration.`
- **Evaluator/test access:** The evaluation runner obtains a fresh profile-bound token through `POST /api/eval/token`. Document the production test procedure and any competition-provided credentials here after verifying the deployed endpoint and access policy.
- Never publish personal credentials, production secrets, database passwords, or API keys in this file.

Do not invent or reuse local credentials for a public demo. Create a dedicated demo account with a non-sensitive profile and verify it in an incognito session before submission.

## API and MCP interface

The backend routes exercised by the application/evaluation include:

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/eval/token` | Evaluation token/profile bootstrap |
| `GET` | `/api/auth/me` | Read authenticated user profile |
| `GET` | `/api/restaurants` | Search/filter restaurants |
| `GET` | `/api/restaurants/{restaurant_id}/menu` | Retrieve a restaurant menu |
| `GET` | `/api/cart` | Read the current cart |
| `POST` | `/api/cart/items` | Add/update cart item |
| `POST` | `/api/orders/preview` | Create an order preview |
| `POST` | `/api/orders/approvals` | Register persistent approval for a preview |
| `POST` | `/api/orders/place` | Place an order after backend-verified approval |
| `GET` | `/api/orders/{order_id}` | Track an order |
| `POST` | `/api/orders/{order_id}/cancel` | Request cancellation |

Verify the complete route list against the deployed OpenAPI document before submitting; this table lists the routes exercised in the current application/evaluation flow.

## Evaluation and tests

Run backend tests from the repository root (adjust the command if your local pytest configuration differs):

```bash
python -m pytest backend/tests -v
```

Run the targeted intent scenarios:

```bash
python evaluation/run_intent_evaluation.py --intent-ids 29,36 --delay 60
```

Run the full intent suite when API quota and time permit:

```bash
python evaluation/run_intent_evaluation.py --delay 60
```

The runner writes detailed JSON and CSV results under `evaluation/results/`. Those generated artifacts are intentionally excluded from the public repository; keep relevant test summaries in the README or attach them to the submission separately if requested.

**Recorded local verification:** The project previously passed the backend test suite and targeted order-routing regression checks. The two revalidated scenarios completed successfully: an empty restaurant search returned a clear no-results response without changing the cart, and a specific dish request with quantity two created a cart preview and pending approval without placing an order. Re-run the tests against the final deployed commit before claiming production verification.

## AI usage log

- **Groq (runtime):** Used as the language-model provider for the LangGraph-powered conversational agent. The evaluated model configuration was `qwen/qwen3.8-27b`; the model name can be changed through `GROQ_MODEL`.
- **ChatGPT (development assistance):** Used as a development assistant for planning, debugging, reviewing implementation choices, refining prompts/tool workflows, interpreting evaluation output, and preparing documentation. The project owner integrated the changes, ran the application, and evaluated the resulting behavior.
- **Human verification:** Backend tests and intent scenarios were run locally. The final deployed behavior and competition hidden-test results must be verified independently.

## Production deployment checklist

- [ ] Public GitHub repository created after the competition brief unlocked.
- [ ] `.env`, API keys, private keys, database credentials, and local database files are absent from the repository and its Git history.
- [ ] Hosted PostgreSQL provisioned, schema initialized, and catalog seeded.
- [ ] FastAPI backend deployed with HTTPS and production environment variables.
- [ ] MCP server deployed with Streamable HTTP transport and authenticated access.
- [ ] All eight required MCP tool names are available on the public server.
- [ ] Frontend deployed and configured to use the public HTTPS backend URL.
- [ ] Demo/evaluator access verified from an incognito session.
- [ ] All required endpoints and order-approval behavior tested against production.
- [ ] README and `ARCHITECTURE.md` updated with real URLs, verified commands, and demo credentials.
- [ ] Monitoring/health checks and hosting plan cover availability through 31 January 2027.
- [ ] Final submission links checked before submission (links lock after submission).

## License

`TODO: add a license if you intend to grant reuse rights; otherwise state the repository's intended usage terms.`
