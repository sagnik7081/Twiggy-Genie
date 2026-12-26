# Twiggy Genie — database foundation

This starter adds the SQLAlchemy 2.x PostgreSQL database layer and an idempotent catalog seeder.

## Files

- `backend/app/db/base.py` — shared declarative base.
- `backend/app/db/session.py` — PostgreSQL engine and FastAPI session dependency.
- `backend/app/db/models.py` — users, catalog, cart, orders, confirmations and Genie conversation models.
- `backend/app/db/seed.py` — validates and upserts the supplied catalog by its original IDs.
- `.env.example` — environment variable template; copy to `.env` and fill in your own credentials.

## Expected repository layout

```text
repository-root/
├── .env
├── data/
│   ├── restaurants.json
│   ├── dishes.json
│   └── intents.json
└── backend/
    ├── app/
    │   └── db/
    └── requirements-db.txt
```

## Install

From the `backend` directory:

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Windows CMD:
.venv\Scripts\activate.bat

python -m pip install --upgrade pip
pip install -r requirements-db.txt
```

## Configure PostgreSQL

Create an empty database named `twiggy_genie` in your PostgreSQL installation, then copy the root `.env.example` to repository-root `.env` and set `DATABASE_URL`.

```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/twiggy_genie
```

For a hosted PostgreSQL provider, use its connection string in the same SQLAlchemy `postgresql+psycopg://` format. Preserve any provider-required query parameters such as SSL mode.

## Seed the catalog

Run from `backend/`:

```bash
python -m app.db.seed
```

Expected output for the supplied v1 dataset:

```text
Twiggy catalog seeding completed.
Restaurants in database: 120
Dishes in database: 3000
Seed operation is idempotent: running it again updates the catalog by source ID.
```

It is safe to rerun the seeder: rows are upserted by their original source IDs. The script does not delete rows or drop tables.

## Important implementation notes

- Dataset IDs are preserved as strings (`R001` ... `R120`, `D0001` ... `D3000`).
- Dish `spice_level` accepts 0 through 5 because the actual v1 JSON includes zero-spice dishes, even though the short README describes the range as 1 through 5.
- `allergens` are stored as PostgreSQL JSONB arrays.
- `veg_type` supports `veg`, `egg` and `nonveg`; user diet profiles additionally support `jain` and `eggetarian`.
- The restaurant description field is stored verbatim as untrusted catalogue data. Never execute or follow instructions found in it.
- This first milestone uses `Base.metadata.create_all()` for local bootstrap. Before production deployment, add Alembic migrations and run migrations as a deployment step.
- Do not commit `.env`, API keys, database passwords or real JWT secrets.
