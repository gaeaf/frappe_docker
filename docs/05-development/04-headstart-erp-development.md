---
title: HeadStart ERP Development
---

# HeadStart ERP Development

This guide explains how to contribute to and debug the custom `headstart_erp` app added to this repository.

The app is a Frappe application layered on ERPNext. ERPNext owns the core ERP records. `headstart_erp` adds APIs, custom fields, integration settings, event dispatch, and a small dashboard.

## Repository Map

| Path | Purpose |
| --- | --- |
| `apps/headstart_erp` | Custom Frappe app source. |
| `apps/headstart_erp/headstart_erp/api.py` | Whitelisted API methods for products, orders, stock, invoices, fulfillment, and marketplace extension registration. |
| `apps/headstart_erp/headstart_erp/hooks.py` | Frappe app metadata, ERPNext dependency, document events, scheduler jobs, and website route. |
| `apps/headstart_erp/headstart_erp/events.py` | ERPNext document event handlers that enqueue integration work. |
| `apps/headstart_erp/headstart_erp/integrations` | EspoCRM, Strapi, n8n, marketplace, and shared HTTP/logging helpers. |
| `apps/headstart_erp/headstart_erp/install.py` | Custom fields added to ERPNext DocTypes during install and migrate. |
| `apps/headstart_erp/headstart_erp/headstart_erp/doctype` | HeadStart DocTypes such as integration settings, integration logs, and marketplace extensions. |
| `apps/headstart_erp/headstart_erp/www/headstart.*` | Basic web dashboard at `/headstart`. |
| `images/headstart_erp/Containerfile` | Custom image build that installs Frappe, ERPNext, and `headstart_erp`. |
| `docker-compose.yml` | Tenant stack for ERP, CRM, CMS, automation, databases, queues, and routing labels. |
| `example.erp.env` | Template env file for each tenant. |
| `overrides/compose.erp-traefik-ssl.yaml` | HTTPS Traefik routing override for tenant services. |
| `services/strapi` | Strapi build context. A real Strapi project must be added here before full stack build. |

## Data Flow

### Order flow

1. External system calls `headstart_erp.api.create_order`.
2. The API creates or reuses ERPNext `Customer` and `Contact` records.
3. The API creates a draft ERPNext `Sales Order`.
4. Frappe `doc_events` call `sales_order_created`.
5. Event handlers enqueue:
   - EspoCRM Account/Contact/Opportunity sync;
   - n8n order webhook;
   - marketplace extension webhooks.
6. Calling `confirm_order` submits the Sales Order and creates draft Sales Invoice and Delivery Note records.
7. Calling `issue_invoice` submits the Sales Invoice.
8. Calling `update_fulfillment` updates and can submit the Delivery Note.

### Stock flow

1. External system calls `headstart_erp.api.update_stock`.
2. The API creates and submits an ERPNext `Stock Entry`.
3. Frappe `doc_events` call `stock_entry_submitted`.
4. Event handlers enqueue:
   - Strapi stock event publishing;
   - n8n stock webhook;
   - marketplace extension webhooks.

### CMS flow

1. `create_product` or ERPNext Desk updates an `Item`.
2. If `Item.headstart_publish_to_cms` is enabled, `item_updated` enqueues `strapi.publish_item`.
3. The Strapi integration posts item and stock summary data to the configured Strapi product endpoint.

## Local Development Options

Use one of these approaches.

### Option A: Develop against the tenant Docker stack

This is closest to production and simplest for validating Compose, Traefik labels, and external services.

Run commands from the repository root.

1. Create a tenant env file from `example.erp.env`.
2. Prepare `services/strapi` if you need the full stack to build.
3. Start Traefik and the tenant stack as described in the production setup docs.
4. Edit files in `apps/headstart_erp`.
5. Rebuild the custom image when Python, DocType, hook, or asset changes must be included in containers.

Useful commands:

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  -f overrides\compose.erp-traefik-ssl.yaml `
  build backend
```

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  -f overrides\compose.erp-traefik-ssl.yaml `
  up -d
```

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  exec backend bench --site erp.acme.example.com migrate
```

Use this option when debugging container packaging, app installation, tenant env files, or external service routing.

### Option B: Use the Frappe development container

Use this when actively changing Python code, DocTypes, hooks, Frappe UI, or tests.

Start with the standard development guide in `docs/05-development/01-development.md`, then install the custom app into your development bench.

Inside the dev container, from the bench directory:

```shell
bench get-app --branch version-16 erpnext
```

Copy or symlink the local `headstart_erp` app into the bench `apps` directory, or use `bench get-app` if the app is hosted in a separate Git repository.

Then create a site and install apps:

```shell
bench new-site --db-root-password 123 --admin-password admin --mariadb-user-host-login-scope=% development.localhost
bench --site development.localhost install-app erpnext
bench --site development.localhost install-app headstart_erp
bench --site development.localhost set-config developer_mode 1
bench --site development.localhost clear-cache
```

Start Frappe:

```shell
bench start
```

Open `http://development.localhost:8000` and log in as `Administrator` with password `admin`.

## Development Workflow

### After changing Python code

For most Python-only changes in a dev bench, restart the relevant process:

- web process for API/controller changes;
- worker process for queued integration jobs;
- scheduler process for scheduled jobs.

In the tenant Docker stack, rebuild/restart containers when code is baked into the image.

### After changing hooks

Run:

```shell
bench --site development.localhost migrate
bench --site development.localhost clear-cache
```

Then restart web and worker processes.

### After changing DocType JSON

Run:

```shell
bench --site development.localhost migrate
bench --site development.localhost clear-cache
```

Export fixtures or DocType JSON from developer mode before committing.

### After changing custom fields in `install.py`

Run:

```shell
bench --site development.localhost migrate
```

The app's `after_migrate` hook calls `create_headstart_custom_fields`, so custom field changes should be applied on migrate.

### After changing web assets or dashboard files

Run:

```shell
bench build --app headstart_erp
bench --site development.localhost clear-cache
```

## API Testing

### Authentication

Frappe API requests should use token auth:

```text
Authorization: token <api_key>:<api_secret>
```

Create an API key and secret from the Frappe user form.

### Health check

```powershell
Invoke-RestMethod `
  -Method Get `
  -Uri "https://erp.acme.example.com/api/method/headstart_erp.api.health" `
  -Headers @{ Authorization = "token <api_key>:<api_secret>" }
```

### Product creation

```powershell
$body = @{
  sku = "SKU-001"
  item_name = "Starter Product"
  standard_rate = 500
  publish_to_cms = 1
  marketplace_enabled = 1
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "https://erp.acme.example.com/api/method/headstart_erp.api.create_product" `
  -ContentType "application/json" `
  -Headers @{ Authorization = "token <api_key>:<api_secret>" } `
  -Body $body
```

### Order creation

```powershell
$body = @{
  customer = @{
    customer_name = "Ada Lovelace"
    email = "ada@example.com"
    phone = "+63 900 000 0000"
  }
  items = @(
    @{
      sku = "SKU-001"
      quantity = 2
    }
  )
  channel = "API"
  external_order_id = "WEB-10001"
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Method Post `
  -Uri "https://erp.acme.example.com/api/method/headstart_erp.api.create_order" `
  -ContentType "application/json" `
  -Headers @{ Authorization = "token <api_key>:<api_secret>" } `
  -Body $body
```

### Confirm, invoice, and fulfill

```powershell
$body = @{ sales_order = "SAL-ORD-2026-00001" } | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "https://erp.acme.example.com/api/method/headstart_erp.api.confirm_order" `
  -ContentType "application/json" `
  -Headers @{ Authorization = "token <api_key>:<api_secret>" } `
  -Body $body
```

```powershell
$body = @{ sales_order = "SAL-ORD-2026-00001" } | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "https://erp.acme.example.com/api/method/headstart_erp.api.issue_invoice" `
  -ContentType "application/json" `
  -Headers @{ Authorization = "token <api_key>:<api_secret>" } `
  -Body $body
```

```powershell
$body = @{
  sales_order = "SAL-ORD-2026-00001"
  fulfillment_status = "Shipped"
  carrier = "DHL"
  tracking_number = "TRACK123"
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "https://erp.acme.example.com/api/method/headstart_erp.api.update_fulfillment" `
  -ContentType "application/json" `
  -Headers @{ Authorization = "token <api_key>:<api_secret>" } `
  -Body $body
```

## Debugging

### Container status

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  -f overrides\compose.erp-traefik-ssl.yaml `
  ps
```

### Logs

Backend logs:

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  logs --tail=200 backend
```

Worker logs:

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  logs --tail=200 queue-short queue-long scheduler
```

Traefik routing logs:

```powershell
docker compose --env-file tenants\acme.env `
  -p erp-proxy `
  -f overrides\compose.traefik.yaml `
  -f overrides\compose.traefik-ssl.yaml `
  logs --tail=200 traefik
```

External service logs:

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  logs --tail=200 espocrm strapi n8n
```

### Frappe console

```powershell
docker compose --env-file tenants\acme.env `
  -p tenant_acme `
  -f docker-compose.yml `
  exec backend bench --site erp.acme.example.com console
```

Useful console checks:

```python
frappe.get_installed_apps()
frappe.db.count("Sales Order")
frappe.db.count("ERP Integration Log", {"status": "Failed"})
frappe.get_single("ERP Integration Settings").as_dict()
```

### Check queued jobs

Integration work is enqueued through Frappe workers. If external calls do not happen, check:

- `queue-short` is running;
- `scheduler` is running;
- Redis services are healthy;
- `ERP Integration Log` has rows;
- worker logs show exceptions.

### Check integration logs

In Frappe Desk, open `ERP Integration Log`.

A failed row should include:

- integration name;
- event name;
- reference DocType/name;
- request URL;
- request payload;
- response status/body when available;
- error message.

### Debug a single integration manually

In Frappe console:

```python
from headstart_erp.integrations import espocrm, strapi, n8n
espocrm.sync_sales_order("SAL-ORD-2026-00001")
strapi.publish_item("SKU-001")
n8n.trigger("sales_order.created", {"name": "SAL-ORD-2026-00001"}, "Sales Order", "SAL-ORD-2026-00001")
```

### Common failures

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Strapi image build fails with missing `package.json` | No Strapi project has been scaffolded. | Add a real Strapi project to `services/strapi`. |
| ERP API says Company/Warehouse/UOM missing | ERPNext setup wizard or master data is incomplete. | Complete ERPNext setup and create required masters. |
| API works but no external webhooks fire | Integration settings are disabled or worker is not running. | Enable settings, set URLs/tokens, and check worker logs. |
| EspoCRM returns unauthorized | Missing or invalid API key. | Create a valid EspoCRM API key and update `ERP Integration Settings`. |
| Strapi returns 403 | Token lacks content type permissions. | Update the Strapi Content API token permissions. |
| Traefik returns 404 | DNS, network, or label mismatch. | Confirm hostname env vars, `TENANT_SLUG`, network `traefik-public`, and Traefik logs. |
| HTTPS certificate does not issue | DNS is not public or ports 80/443 are blocked. | Fix DNS/firewall and check Traefik ACME logs. |

## Testing Recommendations

Minimum test coverage to add before relying on the MVP:

- API unit tests for `create_product`, `create_order`, `confirm_order`, `update_stock`, `issue_invoice`, and `update_fulfillment`;
- integration payload tests for EspoCRM, Strapi, n8n, and marketplace webhooks;
- event tests confirming ERPNext DocType hooks enqueue expected jobs;
- idempotency tests for `external_order_id` and product SKU updates;
- permission tests for whitelisted methods;
- Compose config validation in CI.

Run the existing repository tests with:

```powershell
pytest
```

Run Compose validation with:

```powershell
docker compose --env-file example.erp.env `
  -f docker-compose.yml `
  -f overrides\compose.erp-traefik-ssl.yaml `
  config --quiet
```

## Contribution Checklist

Before opening a pull request:

- update or add docs for user-facing behavior;
- keep secrets out of committed env files;
- run Compose config validation;
- run relevant tests;
- test Frappe migration after DocType/custom-field changes;
- verify worker jobs for integration changes;
- check `ERP Integration Log` for success and failure paths;
- avoid breaking upstream `frappe_docker` conventions unless the change is specific to the HeadStart stack.

## Safe Areas For First Contributions

Good first improvements:

- add Strapi schema documentation or generated content type files;
- add n8n workflow export examples with sanitized URLs/secrets;
- add fixtures or setup scripts for ERPNext master data;
- add automated tests for `headstart_erp.api`;
- improve retry logic to preserve request headers safely;
- expand marketplace extension payload examples;
- add health checks for app services.
