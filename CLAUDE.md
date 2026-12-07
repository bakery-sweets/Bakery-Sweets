# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

The Sweets: a bakery ordering system. Customers order ahead and pick up in store; there is no delivery. It has a React website (storefront plus admin portal), a FastAPI backend, a FastAPI WebSocket server and MariaDB. Docs, UI text, error messages and code comments are in Vietnamese, so keep new user-facing strings in Vietnamese. Recent commit messages use English conventional commits (`feat(orders): ...`, `fix(...)`).

This is a university course project, graded against the instructor's requirements listed in [docs/ON-TAP-VAN-DAP.md](docs/ON-TAP-VAN-DAP.md) §1. Several design choices follow directly from that list, so check it before simplifying any of them: the 3-layer backend, the advanced order search with AND / OR / comparison operators, master-detail forms (orders and import receipts), and statistics by quarter, month and year, by product, customer and staff, plus top 5–10 products per quarter.

## Commands

**Full stack (Docker).** This is the normal way to run the project:
```bash
cp .env.example .env            # DB_ROOT_PASSWORD, DB_PASSWORD, SECRET_KEY, INTERNAL_API_KEY are required
docker compose up --build
```
Ports: web 3000 (admin at `/admin/login`), web API 5000 (`/docs`), realtime `ws://localhost:8001/ws`, MariaDB 3308. In Docker the Python services mount their source and run `uvicorn --reload`. The web frontend is built into static Nginx, so frontend changes need a rebuild.

**Seed data.** The `db_seed` service runs [database/seed.sh](database/seed.sh). It hashes `createTable.sql` + `data.sql` + `data_recent.sql`. If the hash changed, the next `docker compose up` **drops every table**, including tables no longer in `createTable.sql`, **and reloads the DB**. Editing any of those three files therefore wipes local data. To keep data, set `SEED_AUTO_RESET=false`. To force a reload: `docker compose run --rm -e SEED_FORCE=true db_seed`. Do not run `docker compose down -v` without asking.

To regenerate the 2023-to-now sales data: `python database/generate_recent_data.py --start 2023-01-01` (on Windows set `PYTHONIOENCODING=utf-8` first, or the final summary print fails). Its `NEXT_*_ID` constants must match the last IDs used in `data.sql`.

Demo accounts (password `123`): admin `0900000000` / `admin@thesweets.com`, customers `0912345678` and `0987654321`.

**A Python server outside Docker** (`web/backend`, `realtime`):
```bash
pip install -r requirements.txt
pip install -e ../../common       # ../common for realtime
cp .env.example .env              # same SECRET_KEY / INTERNAL_API_KEY in both servers
uvicorn main:app --reload --port 5000   # 8001 for realtime
```

**Web frontend** (`web/frontend`): `npm run dev` (port 3000, proxies `/api` to 5000), `npm run build`, `npm run lint` (oxlint). `VITE_API_URL` and `VITE_WS_URL` are baked in at build time.

**Tests.** There is no automated test suite. Verify changes through Swagger (`/docs`) and the manual end-to-end scenarios in [docs/KICH-BAN-KIEM-THU.md](docs/KICH-BAN-KIEM-THU.md). Scenarios marked "ĐÃ BIẾT LỆCH" record known deviations: report them, but do not fix them unless asked.

## Architecture

```
Web React ──HTTP──▶ web_backend (/api/admin, /api/client) ──▶ MariaDB
    │                    │ POST /internal/events                ▲
    └──WebSocket──▶ realtime (/ws) ─────────────────────────────┘
```

- **`common/thesweets_common`** is a pip package imported by both Python servers (in Docker through `PYTHONPATH=/common` plus compose `additional_contexts`). It holds every ORM model (`models/`), `pricing.py` (`PriceBook` for product-promotion prices, `release_single_use_voucher`) and `order_code.py`. Never declare models inside a server.
- **Layering inside the backend** (enforced by convention):
  - `app/api/` routers only parse requests, apply auth dependencies and call a service. No `db.query` or `db.commit` here.
  - `app/services/` holds all logic and DB access. Services do not import FastAPI. They raise errors from `app/core/exceptions.py` (`BadRequestError`, `NotFoundError`, `OutOfStockError`, …, some with a `code` such as `OUT_OF_STOCK` or `ACCOUNT_EXISTS`), and `app/api/errors.py` maps those to HTTP status codes.
  - Responses use the `ResponseBase` envelope `{success, message, data}` from `app/schemas/common.py`.
- **Auth.** JWTs (HS256, `sub` = phone, `role`) are signed with `SECRET_KEY`, which `realtime` shares so the same token opens the WebSocket. `users.phone` is the primary key. The dependencies in `app/api/deps.py` re-read the user on every request, so a locked account is blocked immediately: `get_current_user`, `get_current_customer`, `get_current_staff` (admin or staff, used for order management only), `get_current_admin`, `get_optional_current_user`. Front-end route guards (`src/admin/access.js` `NAV_ITEMS`, `AdminRoute.jsx`) are cosmetic only.
- **Realtime.** After `db.commit()`, services call `RealtimeService.to_user / to_staff / broadcast / kick_user`. That sends a fire-and-forget `POST /internal/events` (header `X-Internal-Key`) on a background thread, so a realtime outage never fails a business operation. `realtime/app/services/connection_manager.py` routes events by target (`user` / `staff` / `all`). Pages subscribe with `useRealtimeEvent("event", handler)` (`src/realtime/`). To find who emits or receives an event: `grep -rn "stock_updated" web realtime`.
- **Guest ("hidden") accounts.** Guest checkout and counter orders for unknown phone numbers create a `User` with the email `<phone>@guest.thesweets` (see `app/core/guest_account.py` and `customer_account_service.py`). If that person later registers with the same phone number, the account is converted and keeps its orders. `0000000000` is the shared walk-in customer profile.

### Order and stock invariants

Keep these when you touch checkout, cancellation, import receipts or vouchers:
- Lock `product_sizes` rows with `.with_for_update()` **in sorted (product_id, size_id) order** to prevent overselling and deadlocks. Single-use vouchers are also locked.
- Order creation is one transaction with a single final `db.commit()`. Use `db.flush()` to get IDs before that.
- The server always recomputes prices (`PriceBook`) and discounts (`resolve_voucher(..., lock=True)`). Never trust totals sent by the client. `/promotions/apply` is a preview only.
- `order_detail` stores `price` and `original_price` at purchase time. Price and stock live on `product_sizes`, per size.
- Products are soft-deleted (`status = Discontinued`). `order_detail` foreign keys are `ON DELETE RESTRICT`.
- Status flow (`ALLOWED_TRANSITIONS` in `services/admin/order_service.py`): `Pending → Processing → Ready → Completed`, with `Cancelled` reachable from any non-final state. Cancelling restocks and releases single-use vouchers.

### Order search, reports and exports

- **Order list.** The admin order list is a single endpoint, `POST /api/admin/orders/query` (tab, page, `keyword`, `filters`). `filters` (`AdminOrderFilters` in `schemas/admin/order.py`) holds the fields of the advanced filter panel: date range, payment methods, payment statuses, order code, product name and a total-cost range:
  - On the frontend, `toFilterBody` in `web/frontend/src/admin/components/orderFilters.js` builds it from the filter UI; date presets are turned into `date_from` / `date_to` there.
  - On the backend, `build_where` in `services/admin/order_search_service.py` returns a list of conditions that `page()` ANDs together. A multi-select inside one section is `IN (...)`, i.e. OR.
  - In the quick-search `keyword`, comma-separated values are combined with OR.
  - The AND/OR UI has changed several times, so change the frontend and backend together.
- **Statistics.** These live in `services/admin/report_service.py` (reports, `top_products_by_quarter`) and `stats_service.py` (dashboard).
- **Exports.** `services/export/` produces PDFs with reportlab and Excel files with openpyxl. PDFs must use the Be Vietnam Pro fonts registered in `pdf_service.py` (bundled in `export/assets/fonts`); otherwise Vietnamese text does not render.

### Schema changes

1. Edit `database/createTable.sql` and add `database/migrations/NNN_*.sql` for existing databases (applied by hand with `docker exec -i thesweets_db sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" thesweets_db' < database/migrations/NNN_*.sql`).
2. Add the model in `common/thesweets_common/models/` and export it from `models/__init__.py`.
3. If seed rows are affected, update `data.sql` and the generator `database/generate_recent_data.py`, then regenerate `data_recent.sql`. Do not hand-edit the generated file.

To remove a table, write a `DROP TABLE IF EXISTS` migration (see `007_drop_notifications.sql`) and delete the model.

`Base.metadata.create_all` at startup only creates missing tables. It never alters existing ones. There is no Alembic.

### Web frontend (`web/frontend/src`)

- `client/` is the storefront and `admin/` is the back office; routes are in `App.jsx`. All HTTP goes through `api/client/index.js` or `api/admin/index.js`, never through raw axios in pages.
- `api/axiosClient.js` picks the token by URL: `/admin...` uses `adminAuthStore`, everything else uses `authStore`. These are two separate Zustand sessions in localStorage. It unwraps `response.data` and logs out on 401.
- `store/cartStore.js` keeps the guest cart in localStorage and the logged-in cart on the server. `syncAfterLogin` pushes the guest cart up after login.
- Sample product images live in `public/assets/Img/`. `utils/format.js` `imageUrl` maps the DB paths `/uploads/<Category>/...` there; newly uploaded images are served by the backend at `/uploads`.
- Admin lists (orders, import receipts, accounts) are paginated on the server: the `admin/hooks/useServerList.js` hook on the front end, and `web/backend/app/services/pagination.py` on the back end (`page_window`, `like_pattern`/`fold_d` for accent-insensitive search; the DB collation ignores accents but treats `đ` and `d` as different letters).

## Reference docs

- [docs/LUONG-XU-LY-CHUC-NANG.md](docs/LUONG-XU-LY-CHUC-NANG.md): maps each feature to its endpoint, router and service, lists realtime events, and has a step-by-step checklist for adding a feature.
- [docs/TONG-QUAN-DU-AN.md](docs/TONG-QUAN-DU-AN.md): detailed walkthrough of every flow (checkout, vouchers, POS, reports) and known limitations.
- [docs/ON-TAP-VAN-DAP.md](docs/ON-TAP-VAN-DAP.md): oral-defense prep. It maps each grading requirement to the code that satisfies it.
