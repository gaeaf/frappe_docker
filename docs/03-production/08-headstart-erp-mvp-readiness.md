---
title: HeadStart ERP MVP Readiness
---

# HeadStart ERP MVP Readiness

This page audits the current `headstart_erp` implementation against the original MVP request.

## Summary

The latest commit is a strong MVP scaffold, not a complete production product.

It includes:

- a tenant-aware Compose stack for Frappe/ERPNext, EspoCRM, Strapi, n8n, MariaDB, PostgreSQL, Redis, and Traefik routing;
- a custom Frappe app named `headstart_erp`;
- ERPNext-backed APIs for products, orders, stock updates, invoices, and fulfillment;
- outbound integration hooks for EspoCRM, Strapi, n8n, and marketplace webhooks;
- integration settings, integration logs, marketplace extension records, and a small dashboard.

It still needs:

- a real Strapi project and content types;
- actual n8n workflows;
- EspoCRM API key setup and optional custom CRM fields/workflows;
- ERPNext setup wizard and operational masters;
- production hardening, tests, monitoring, and backup verification;
- a real storefront, marketplace UI, payment flow, and extension lifecycle if those are required beyond API/webhook MVP behavior.

## MVP Feature Matrix

| MVP feature | Current status | Evidence | What is still needed |
| --- | --- | --- | --- |
| CRM module through EspoCRM | Partially in place | Compose services `espocrm`, `espocrm-db`, `espocrm-daemon`, and `espocrm-websocket`; Frappe sync code in `headstart_erp/integrations/espocrm.py`. | Create EspoCRM API user/key, configure `ERP Integration Settings`, confirm Account/Contact/Opportunity field mapping, add inbound sync if CRM-owned data must update ERPNext. |
| CMS module through Strapi | Infrastructure only | Compose services `strapi` and `strapi-db`; publishing code in `headstart_erp/integrations/strapi.py`. | Scaffold a Strapi project in `services/strapi`, create `product` and `stock-event` content types, create a Content API token, configure endpoints/settings. |
| E-commerce order | In place as ERPNext API | `create_product` and `create_order` create ERPNext `Item`, `Customer`, `Contact`, and draft `Sales Order`. | Complete ERPNext setup and master data; add storefront/cart/payment if customer-facing commerce is required. |
| Stock update | In place as ERPNext API | `update_stock` creates and submits ERPNext `Stock Entry`. | Create warehouses and item valuation defaults; test receipt, issue, transfer, and adjustment per tenant. |
| Invoice | In place as ERPNext API | `create_invoice` creates draft `Sales Invoice`; `issue_invoice` submits it. | Configure company accounts, taxes, receivables, payment terms, and invoice naming. |
| Order fulfillment | In place as ERPNext API | `create_fulfillment` creates draft `Delivery Note`; `update_fulfillment` can mark shipped/delivered and submit. | Configure warehouses, shipping fields, and carrier/tracking conventions. Consider adding warehouse to order item payloads. |
| Initial workflow automations | Partially in place | Frappe `doc_events` enqueue n8n webhooks, marketplace webhooks, Strapi publishing, and EspoCRM sync. | Build and activate actual n8n workflows, configure webhook URLs, and define retry/error handling expectations. |
| Marketplace extending ERP | MVP webhook registry in place | `ERP Marketplace Extension` DocType and `register_marketplace_extension` API notify extension endpoints. | Build marketplace UI/discovery, extension install/approval flow, versioning, billing, permissions, and per-extension isolation if needed. |
| Traefik routing | In place | `docker-compose.yml` contains Traefik labels; `overrides/compose.erp-traefik-ssl.yaml` adds HTTPS routers. | Start shared Traefik before tenant stacks; configure DNS records and Let's Encrypt email/password. |
| Multi-tenancy by tenant DNS and databases | In place as one Compose project per tenant | `example.erp.env` has tenant-specific `COMPOSE_PROJECT_NAME`, `TENANT_SLUG`, hostnames, and volumes. | Create one env file per tenant, run one stack per tenant, and back up each tenant's volumes independently. |

## Important Boundaries

### This is not yet a storefront

The e-commerce MVP is currently an ERP API and ERPNext operational flow. It does not yet include:

- product browsing pages;
- cart and checkout UI;
- payment gateway integration;
- customer self-service account area;
- order tracking portal.

You can enable commerce ingestion now through the Frappe API, then add a storefront later using Strapi, a separate frontend, or Frappe web pages.

### Strapi is not runnable until a project exists

`services/strapi` currently contains only a Dockerfile and README. The tenant stack will fail during the Strapi image build until `services/strapi/package.json` and a real Strapi source tree exist.

Minimum Strapi tasks:

1. Scaffold or copy a Strapi project into `services/strapi`.
2. Create a collection type named `product` with fields matching the ERP payload:
   - `sku`;
   - `name`;
   - `description`;
   - `price`;
   - `stockUom`;
   - `actualQty`;
   - `projectedQty`;
   - `marketplaceEnabled`;
   - `marketplaceCategory`.
3. Create a collection type named `stock-event` with fields for stock entry metadata and item rows.
4. Create a Strapi Content API token with create/update permissions for those content types.
5. In Frappe Desk, open `ERP Integration Settings` and set:
   - `Enable Strapi Sync`;
   - `Strapi Base URL`;
   - `Strapi API Token`;
   - `Product Content Endpoint`;
   - `Stock Event Endpoint`.

### n8n workflows are not included

The app can call n8n webhooks, but it does not ship workflow JSON exports.

Minimum n8n tasks:

1. Open the tenant n8n URL.
2. Create production webhook triggers for:
   - order events;
   - stock events;
   - invoice events;
   - fulfillment events.
3. Copy each production webhook URL into `ERP Integration Settings`.
4. Optionally set `n8n_webhook_secret` and validate `X-HeadStart-ERP-Secret` inside each workflow.
5. Add workflow actions such as email notifications, Slack alerts, CRM enrichment, stock alerts, or third-party fulfillment calls.

### EspoCRM requires API credentials

The app posts ERPNext Customers and Sales Orders into EspoCRM as Accounts, Contacts, and Opportunities.

Minimum EspoCRM tasks:

1. Log in to EspoCRM as the tenant admin.
2. Create an API user or API key with permission to create Accounts, Contacts, and Opportunities.
3. In Frappe Desk, open `ERP Integration Settings` and set:
   - `Enable EspoCRM Sync`;
   - `EspoCRM Base URL`;
   - `EspoCRM API Key`.
4. Create a test order in ERPNext and check `ERP Integration Log` for `EspoCRM` success or failure rows.

### ERPNext setup is required before API use

The HeadStart APIs call ERPNext DocTypes and defaults. Before using them, complete the ERPNext setup wizard and create at least:

- Company;
- default currency;
- fiscal year;
- Item Group;
- UOM;
- Customer Group;
- Territory;
- Warehouse;
- income, receivable, expense, and stock accounts required by ERPNext;
- tax and payment settings if invoices will be submitted.

If these are missing, the API methods will throw validation errors such as missing Company, Warehouse, Item Group, Customer Group, Territory, or UOM.

## Initial Production Setup Checklist

Run all commands from the repository root.

### 1. Prepare tenant environment

```powershell
New-Item -ItemType Directory -Force tenants
Copy-Item example.erp.env tenants\acme.env
```

Edit `tenants\acme.env` and replace every placeholder secret. Use unique values for each tenant:

- `COMPOSE_PROJECT_NAME`;
- `TENANT_SLUG`;
- `TENANT_DOMAIN`;
- `ERP_HOSTNAME`;
- `CRM_HOSTNAME`;
- `CRM_WS_HOSTNAME`;
- `CMS_HOSTNAME`;
- `N8N_HOSTNAME`;
- database passwords;
- Frappe admin password;
- Strapi secrets;
- n8n encryption key.

### 2. Create DNS records

Create DNS `A` or `CNAME` records for every tenant hostname:

- `erp.<tenant-domain>`;
- `crm.<tenant-domain>`;
- `crm-ws.<tenant-domain>`;
- `cms.<tenant-domain>`;
- `automation.<tenant-domain>`;
- Traefik dashboard hostname.

All records should point to the Docker host running Traefik.

### 3. Start shared Traefik

```powershell
docker run --rm httpd:2.4-alpine htpasswd -nbB admin "replace-with-dashboard-password"
```

Put the generated hash into `HASHED_PASSWORD` in the tenant env file, then start the proxy:

```powershell
docker compose --env-file tenants\acme.env `
  -p erp-proxy `
  -f overrides\compose.traefik.yaml `
  -f overrides\compose.traefik-ssl.yaml `
  up -d
```

### 4. Prepare Strapi before tenant build

Scaffold or copy a Strapi project into `services\strapi`. The Dockerfile expects `package.json` in that directory.

Example using a temporary scaffold outside the final build path:

```powershell
npx create-strapi@latest strapi-tmp
Copy-Item strapi-tmp\* services\strapi -Recurse -Force
Remove-Item strapi-tmp -Recurse -Force
```

Then add the content types listed above.

### 5. Start the tenant stack

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  -f overrides\compose.erp-traefik-ssl.yaml `
  up -d --build
```

### 6. Finish application setup

1. Open the tenant ERP URL.
2. Log in as `Administrator` using `FRAPPE_ADMIN_PASSWORD`.
3. Complete the ERPNext setup wizard.
4. Open `ERP Integration Settings`.
5. Configure EspoCRM, Strapi, and n8n credentials and endpoints.
6. Create one product using `headstart_erp.api.create_product` or ERPNext Desk.
7. Create a test order using `headstart_erp.api.create_order`.
8. Confirm the order, issue the invoice, and update fulfillment.
9. Review `ERP Integration Log` for all external calls.

## Multi-Tenant Operating Model

Use one Compose project per tenant. For example:

| Tenant | Env file | Compose project | ERP hostname |
| --- | --- | --- | --- |
| ACME | `tenants\acme.env` | `tenant_acme` | `erp.acme.example.com` |
| Globex | `tenants\globex.env` | `tenant_globex` | `erp.globex.example.com` |

This gives each tenant its own Docker volumes for:

- Frappe site files and logs;
- Frappe MariaDB;
- Redis queue data;
- EspoCRM MariaDB and app files;
- Strapi PostgreSQL and uploads;
- n8n PostgreSQL and credentials.

Tenant isolation depends on unique `COMPOSE_PROJECT_NAME`, unique `TENANT_SLUG`, unique public hostnames, and separate env files.

## Known Implementation Gaps To Prioritize

### High priority

- **Strapi source missing**: add a real Strapi app and content types.
- **n8n workflow exports missing**: create example workflows and commit sanitized exports.
- **Retry auth gap**: `jobs.retry_failed_integration_logs` retries failed requests without original headers, so secured endpoints may still fail.
- **No tests**: add tests for API methods, doc events, and integration payload generation.
- **No local sample data**: add a bootstrap guide or fixtures for Company, Warehouse, UOM, Item Group, Customer Group, and Territory.

### Medium priority

- **`fail_hard` is not enforced**: the setting exists, but integration calls are queued after commit, so integration failures do not block ERP transactions.
- **Marketplace is webhook-only**: there is no extension discovery, install approval, UI, billing, or sandboxing yet.
- **Limited CRM mapping**: only Account, Contact, and Opportunity sync are implemented.
- **No inbound integration**: EspoCRM, Strapi, and n8n do not update ERPNext unless you build workflows/API calls.
- **Fulfillment payload is minimal**: consider accepting warehouse, carrier, shipping service, package, and tracking details at order creation time.

### Production hardening

- Pin image versions instead of using `latest` for EspoCRM and n8n.
- Add health checks for Frappe, EspoCRM, Strapi, and n8n app services.
- Add backup and restore drills per tenant.
- Add centralized logs and metrics.
- Add rate limiting and stronger authentication around public APIs.
- Store real secrets outside committed env files.
- Review permissions for whitelisted Frappe methods before exposing them publicly.

## Quick Validation Commands

Render Compose configuration:

```powershell
docker compose --env-file example.erp.env `
  -f docker-compose.yml `
  -f overrides\compose.erp-traefik-ssl.yaml `
  config --quiet
```

Check tenant service status:

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  -f overrides\compose.erp-traefik-ssl.yaml `
  ps
```

Check Frappe app installation:

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  exec backend bench --site erp.acme.example.com list-apps
```

Check integration logs from Frappe console:

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  exec backend bench --site erp.acme.example.com console
```

Inside the console:

```python
frappe.get_all("ERP Integration Log", fields=["name", "integration", "event_name", "status", "error"], limit=20)
```
