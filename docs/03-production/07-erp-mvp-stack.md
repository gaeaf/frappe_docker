---
title: ERP MVP Stack
---

# ERP MVP Stack

This stack builds an ERP web service on Frappe **with ERPNext installed**.
ERPNext supplies the mature ERP DocTypes. The local `headstart_erp` app adds
integration glue, marketplace extension records, public helper APIs, and a base
operator UI.

## Architecture

| Concern | Technology | Role |
| --- | --- | --- |
| ERP framework | Frappe | Sites, users, permissions, REST API, background jobs, scheduler, Desk UI. |
| ERP data model | ERPNext | Customers, contacts, addresses, items, sales orders, stock entries, sales invoices, delivery notes. |
| HeadStart app | `headstart_erp` | Integrations, marketplace extensions, helper APIs, custom fields, dashboard UI. |
| CRM | EspoCRM | CRM system for accounts, contacts, and opportunities. |
| CMS | Strapi | Content and catalog publishing target. |
| Automation | n8n | Workflow automation through webhooks. |
| Routing | Traefik | Public DNS routing and HTTPS. |

## What Changed From The Custom-DocType Version

The app no longer defines separate ERP DocTypes like `ERP Sales Order`,
`ERP Product`, or `ERP Invoice`.

Instead it uses:

| ERPNext DocType | MVP purpose |
| --- | --- |
| `Customer` | Customer master record. |
| `Contact` | Customer email and phone details. |
| `Address` | Billing and shipping addresses when needed. |
| `Item` | Product/SKU catalog. |
| `Sales Order` | Order capture and confirmation. |
| `Stock Entry` | Stock receipt, issue, transfer, and adjustment. |
| `Sales Invoice` | Invoice creation and submission. |
| `Delivery Note` | Fulfillment and shipment flow. |

`headstart_erp` keeps only HeadStart-specific DocTypes:

| DocType | Purpose |
| --- | --- |
| `ERP Integration Settings` | EspoCRM, Strapi, and n8n configuration. |
| `ERP Integration Log` | Request/response/error audit trail. |
| `ERP Marketplace Extension` | Webhook-based extension registry. |

The app also creates custom fields on ERPNext DocTypes during install/migrate,
for example EspoCRM IDs on `Customer`, Strapi publishing flags on `Item`, and
external order metadata on `Sales Order`.

## Tenant Model

Run one Compose project per tenant:

- `tenant_acme` for tenant `acme`;
- `tenant_globex` for tenant `globex`.

Each tenant gets its own Frappe/ERPNext site, MariaDB data, Redis queue data,
EspoCRM data, Strapi data, and n8n data. All tenants can share one Traefik proxy
through the external `traefik-public` Docker network.

`FRAPPE_SITE_NAME` should normally match `ERP_HOSTNAME`, for example
`erp.acme.example.com`.

## Start Traefik

Traefik runs once per server.

```powershell
docker run --rm httpd:2.4-alpine htpasswd -nbB admin "your-dashboard-password"
```

Put the hash after `admin:` into `HASHED_PASSWORD`, then start Traefik:

```powershell
docker compose --env-file tenants\acme.env `
  -p erp-proxy `
  -f overrides\compose.traefik.yaml `
  -f overrides\compose.traefik-ssl.yaml `
  up -d
```

## Prepare A Tenant

```powershell
New-Item -ItemType Directory -Force tenants
Copy-Item example.erp.env tenants\acme.env
```

Edit `tenants/acme.env` and replace every placeholder secret.

Important values:

| Variable | Meaning |
| --- | --- |
| `COMPOSE_PROJECT_NAME` | Unique Docker Compose project, for example `tenant_acme`. |
| `TENANT_SLUG` | Short router-safe tenant name, for example `acme`. |
| `FRAPPE_BRANCH` | Frappe branch used in the custom image. |
| `ERPNEXT_BRANCH` | ERPNext branch used in the custom image. |
| `FRAPPE_SITE_NAME` | Tenant Frappe site, usually same as `ERP_HOSTNAME`. |
| `FRAPPE_ADMIN_PASSWORD` | Initial Frappe Administrator password. |
| `N8N_ENCRYPTION_KEY` | Stable n8n credential encryption key. |

Generate strong secrets:

```powershell
[Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Maximum 256 }))
```

## Prepare Strapi

Strapi must have a real project source in `services/strapi` before the stack can
build.

```powershell
npx create-strapi@latest strapi-tmp
Copy-Item strapi-tmp\* services\strapi -Recurse -Force
Remove-Item strapi-tmp -Recurse -Force
```

Use npm because the provided Dockerfile uses npm commands.

## Start A Tenant

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  -f overrides\compose.erp-traefik-ssl.yaml `
  up -d --build
```

On first start:

1. The Frappe image is built with ERPNext and `headstart_erp`.
2. MariaDB and Redis start.
3. The Frappe site is created.
4. ERPNext is installed.
5. `headstart_erp` is installed after ERPNext.
6. EspoCRM, Strapi, and n8n start with tenant-scoped databases.
7. Traefik routes public hostnames.

## Base UI

The app provides two starting points:

| UI | Route |
| --- | --- |
| Frappe Desk workspace | `/app/headstart-erp` |
| Web dashboard | `/headstart` |

The workspace links to ERPNext records such as Customers, Items, Sales Orders,
Sales Invoices, Delivery Notes, Stock Entries, Warehouses, Integration Settings,
Integration Logs, and Marketplace Extensions.

The web dashboard gives quick counts and direct links into the same operational
areas.

## ERP Setup

After first login at `https://<ERP_HOSTNAME>`, complete the ERPNext setup wizard.
At minimum, configure:

- Company;
- default currency;
- fiscal year;
- warehouses;
- item groups;
- customer groups;
- territories;
- UOMs.

The HeadStart API uses ERPNext defaults for company, warehouse, item group,
customer group, territory, and stock UOM where possible.

## Configure Integrations

Open `ERP Integration Settings` in Frappe Desk and set:

- EspoCRM base URL and API key;
- Strapi base URL and Content API token;
- n8n production webhook URLs;
- optional n8n shared webhook secret.

Integration attempts are stored in `ERP Integration Log`.

## API Methods

Frappe exposes whitelisted methods at:

```text
https://<ERP_HOSTNAME>/api/method/<python.dotted.path>
```

Use Frappe token authentication:

```text
Authorization: token <api_key>:<api_secret>
```

### Health

```text
GET /api/method/headstart_erp.api.health
```

### Dashboard Summary

```text
GET /api/method/headstart_erp.api.get_dashboard_summary
```

### Create Product

Creates or updates an ERPNext `Item`.

```text
POST /api/method/headstart_erp.api.create_product
```

```json
{
  "sku": "SKU-001",
  "item_name": "Starter Product",
  "standard_rate": 500,
  "publish_to_cms": 1,
  "marketplace_enabled": 1
}
```

### Create Order

Creates an ERPNext `Customer`, `Contact`, and draft `Sales Order`.

```text
POST /api/method/headstart_erp.api.create_order
```

```json
{
  "customer": {
    "customer_name": "Ada Lovelace",
    "email": "ada@example.com",
    "phone": "+63 900 000 0000"
  },
  "items": [
    {
      "sku": "SKU-001",
      "quantity": 2
    }
  ],
  "channel": "Storefront",
  "external_order_id": "WEB-10001"
}
```

### Confirm Order

Submits the ERPNext `Sales Order`, creates a draft `Sales Invoice`, and creates a
draft `Delivery Note`.

```text
POST /api/method/headstart_erp.api.confirm_order
```

```json
{
  "sales_order": "SAL-ORD-2026-00001"
}
```

### Update Stock

Creates and submits an ERPNext `Stock Entry`.

```text
POST /api/method/headstart_erp.api.update_stock
```

```json
{
  "sku": "SKU-001",
  "movement_type": "Receipt",
  "quantity": 10,
  "warehouse": "Stores - ACME"
}
```

Supported movement types:

- `Receipt`;
- `Issue`;
- `Transfer`;
- `Adjustment`.

### Issue Invoice

Submits a `Sales Invoice`.

```text
POST /api/method/headstart_erp.api.issue_invoice
```

```json
{
  "sales_order": "SAL-ORD-2026-00001"
}
```

### Update Fulfillment

Updates and optionally submits a `Delivery Note`.

```text
POST /api/method/headstart_erp.api.update_fulfillment
```

```json
{
  "sales_order": "SAL-ORD-2026-00001",
  "fulfillment_status": "Shipped",
  "carrier": "DHL",
  "tracking_number": "TRACK123"
}
```

### Register Marketplace Extension

Creates or updates a HeadStart marketplace extension webhook.

```text
POST /api/method/headstart_erp.api.register_marketplace_extension
```

```json
{
  "extension": {
    "extension_name": "Vendor Shipping Rates",
    "extension_type": "Shipping",
    "provider": "Internal Marketplace Team",
    "endpoint_url": "https://example.com/marketplace/shipping-webhook",
    "subscribed_events": "sales_order.submitted,fulfillment.updated"
  }
}
```

## Automation Events

The app listens to ERPNext DocTypes and emits integration events:

| Event | ERPNext trigger |
| --- | --- |
| `item.updated` | `Item` update |
| `sales_order.created` | `Sales Order` insert |
| `sales_order.updated` | `Sales Order` update |
| `sales_order.submitted` | `Sales Order` submit |
| `stock.updated` | `Stock Entry` submit |
| `invoice.created` | `Sales Invoice` insert |
| `invoice.updated` | `Sales Invoice` update |
| `invoice.submitted` | `Sales Invoice` submit |
| `fulfillment.created` | `Delivery Note` insert |
| `fulfillment.updated` | `Delivery Note` update |
| `fulfillment.submitted` | `Delivery Note` submit |

These events can notify n8n and marketplace extension webhooks. Item and stock
events can also publish to Strapi.

## CRM Flow

When a Sales Order is created or submitted, the app syncs:

1. ERPNext `Customer` to EspoCRM Account;
2. ERPNext `Contact` to EspoCRM Contact;
3. ERPNext `Sales Order` to EspoCRM Opportunity.

Remote IDs are stored in HeadStart custom fields on ERPNext records.

## CMS Flow

When `Item.headstart_publish_to_cms` is enabled, item updates are posted to the
configured Strapi product endpoint. Submitted stock entries can post stock events
to the configured Strapi stock endpoint.

## Backups

Back up each tenant separately.

```powershell
docker compose --env-file tenants\acme.env -p tenant_acme -f docker-compose.yml exec backend bench --site erp.acme.example.com backup --with-files
```

Protect these Docker volumes:

- `tenant_acme_frappe-db-data`;
- `tenant_acme_frappe-sites`;
- `tenant_acme_frappe-logs`;
- `tenant_acme_espocrm-db-data`;
- `tenant_acme_espocrm-data`;
- `tenant_acme_strapi-db-data`;
- `tenant_acme_strapi-uploads`;
- `tenant_acme_n8n-db-data`;
- `tenant_acme_n8n-data`.
