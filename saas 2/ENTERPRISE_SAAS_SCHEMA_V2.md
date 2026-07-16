# Enterprise SaaS Schema v2

## Phase 1 scope

This folder contains only the Phase 1 logical schema design. It contains no synthetic data, generators, validators, or validation reports.

The canonical machine-readable deliverable is [`codes/schema.json`](codes/schema.json). It keeps the SaaS v1 schema container and all 15 v1 tables and primary keys, then adds enterprise-scale columns and tables.

## Design goals

- Model a multinational, multi-product B2B SaaS company with thousands of customers and a large employee base.
- Preserve v1 business domains: company structure, HR, revenue, sales, customer success, support, product usage, finance, procurement, vendors, and internal software.
- Add a table only when an enterprise workflow has its own lifecycle, grain, or many-to-many relationship that cannot be represented faithfully in v1.
- Use string identifiers and the v1 logical data types (`string`, `date`, `integer`, `decimal`, and `boolean`) for pipeline compatibility.
- Keep every v1 table and primary key stable. Existing columns remain present; v2 additions are additive.
- Declare every key and relationship explicitly and provide a business description for every table and column.

## Table inventory

| Domain | Table | Change | Business purpose |
| --- | --- | --- | --- |
| Corporate | legal_entities | New | Employing, contracting, statutory, currency, and tax entity master |
| Corporate | office_locations | New | Physical/virtual locations, entity ownership, regions, and capacity |
| Corporate | departments | Enhanced | Organization hierarchy, cost centers, budgets, and ownership |
| HR | employees | Enhanced | Global workforce, hierarchy, compensation, entity, location, and quota master |
| HR | headcount_requisitions | New | Pre-hire approval, workforce planning, recruiting, and time-to-fill |
| Sales | sales_territories | New | Hierarchical coverage, quotas, and stable account/pipeline assignment |
| Product | products | New | Multi-product portfolio dimension above plans and features |
| Product | subscription_plans | Enhanced | Product-specific versioned packaging, pricing, and entitlements |
| Customer | customers | Enhanced | Account hierarchy, territory, firmographics, ownership, and health |
| Customer | customer_contacts | New | Buying committees, signatories, champions, admins, and sponsors |
| Sales | sales_opportunities | Enhanced | Enterprise stages, deal types, forecast, TCV, and next actions |
| Sales | opportunity_products | New | Multi-product deal lines, quantities, terms, pricing, and discounts |
| Legal/Revenue | contracts | New | Signed terms, contracting entity, term, TCV, billing, and renewal |
| Revenue | subscriptions | Enhanced | Product-level entitlements governed by contracts |
| Finance | invoices | Enhanced | Contract billing, tax, AR balance, disputes, and primary subscription compatibility |
| Finance | invoice_line_items | New | Multi-product, usage, service, credit, and tax billing detail |
| Finance | payments | Enhanced | Partial payments, currency, processor reference, failures, and reversals |
| Services | implementation_projects | New | Enterprise onboarding, migration, delivery risk, and time-to-value |
| Customer Success | customer_success_engagements | New | Success plans, QBRs, executive reviews, risk, adoption, and renewal work |
| Support | support_tickets | Enhanced | Product/subscription context, P1-P4 priority, response clocks, and SLAs |
| Product | product_features | Enhanced | Product ownership, entitlement tier, and feature lifecycle |
| Product | usage_events | Enhanced | Product, region, storage, compute, adoption, and metered usage |
| Customer Success | churn_events | Enhanced | Product-level ARR/MRR loss, non-renewal, competition, and save outcome |
| Engineering | engineering_projects | New | Roadmap delivery, reliability, security, compliance, and technical debt |
| Engineering | production_incidents | New | Shared production impact, incident command, root cause, and remediation |
| Procurement | vendors | Enhanced | Vendor ownership, risk, privacy, security review, and lifecycle |
| Procurement | vendor_contracts | New | Supplier terms, entity ownership, committed spend, and renewals |
| Procurement | purchase_orders | New | Pre-spend approval, commitment, budget control, and bill matching |
| Procurement | vendor_bills | Enhanced | PO-matched AP, approvals, exceptions, currency, and disputes |
| Procurement | software_licenses | Enhanced | Contracted internal SaaS inventory, utilization, SSO, spend, and renewal |

## Why each new table is necessary

| New table | Justification |
| --- | --- |
| legal_entities | Departments cannot identify the employer, statutory owner, contracting party, functional currency, or tax registration for a multinational company. |
| office_locations | An employee free-text location cannot model entity ownership, location lifecycle, region, or workforce capacity. |
| headcount_requisitions | Employee records begin at hire; enterprise HR needs the proposed and approved position before a person exists. |
| sales_territories | Direct employee ownership cannot preserve hierarchical coverage, quota, and history as sellers and managers change. |
| products | V1 assumes one implicit product; plans, features, subscriptions, pipeline, and usage require a shared portfolio entity. |
| customer_contacts | Account rows cannot represent buying committees, signatories, champions, administrators, procurement, or executive sponsors. |
| opportunity_products | A single opportunity revenue amount cannot represent multiple products, plans, quantities, discounts, and terms. |
| contracts | A subscription is a service/revenue state, not a negotiated legal agreement with signatures, term, TCV, payment terms, and renewal notice. |
| invoice_line_items | A single invoice total cannot represent multiple subscriptions, usage, services, credits, taxes, and product-level revenue. |
| implementation_projects | Subscription dates and support tickets cannot model multi-stage onboarding, migration, integration, delivery risk, or go-live. |
| customer_success_engagements | Support tickets are reactive; enterprise CS needs proactive, scheduled, outcome-based success and renewal touchpoints. |
| engineering_projects | Feature metadata does not model staffed engineering work, schedules, capacity, reliability, or technical debt. |
| production_incidents | Individual tickets cannot represent a shared outage, service impact, incident command, root cause, or systemic remediation. |
| vendor_contracts | Bills are transactions and do not capture supplier commitments, negotiated terms, contracting entity, reviews, or renewals. |
| purchase_orders | Bills occur after spend; enterprise procurement requires an approved commitment and approval chain before supplier invoicing. |

Each justification is also stored on its table as `new_table_justification` in the canonical JSON.

## Updated entity relationships

```mermaid
erDiagram
    LEGAL_ENTITIES ||--o{ OFFICE_LOCATIONS : operates
    LEGAL_ENTITIES ||--o{ EMPLOYEES : employs
    DEPARTMENTS ||--o{ EMPLOYEES : contains
    OFFICE_LOCATIONS ||--o{ EMPLOYEES : hosts
    DEPARTMENTS ||--o{ HEADCOUNT_REQUISITIONS : requests
    HEADCOUNT_REQUISITIONS o|--o| EMPLOYEES : fills

    SALES_TERRITORIES ||--o{ CUSTOMERS : covers
    CUSTOMERS ||--o{ CUSTOMER_CONTACTS : has
    CUSTOMERS ||--o{ SALES_OPPORTUNITIES : develops
    SALES_OPPORTUNITIES ||--o{ OPPORTUNITY_PRODUCTS : proposes
    PRODUCTS ||--o{ OPPORTUNITY_PRODUCTS : quoted_as
    SALES_OPPORTUNITIES ||--o| CONTRACTS : produces

    PRODUCTS ||--o{ SUBSCRIPTION_PLANS : packaged_as
    CUSTOMERS ||--o{ CONTRACTS : signs
    CONTRACTS ||--o{ SUBSCRIPTIONS : governs
    PRODUCTS ||--o{ SUBSCRIPTIONS : entitles
    SUBSCRIPTION_PLANS ||--o{ SUBSCRIPTIONS : prices
    CONTRACTS ||--o{ INVOICES : billed_under
    INVOICES ||--|{ INVOICE_LINE_ITEMS : contains
    INVOICES ||--o{ PAYMENTS : settled_by

    CUSTOMERS ||--o{ IMPLEMENTATION_PROJECTS : implements
    CUSTOMERS ||--o{ CUSTOMER_SUCCESS_ENGAGEMENTS : engages
    CUSTOMERS ||--o{ SUPPORT_TICKETS : opens
    PRODUCTS ||--o{ PRODUCT_FEATURES : contains
    PRODUCT_FEATURES ||--o{ USAGE_EVENTS : measured_by
    SUBSCRIPTIONS ||--o{ CHURN_EVENTS : loses_revenue_through

    PRODUCTS ||--o{ ENGINEERING_PROJECTS : improved_by
    PRODUCTS ||--o{ PRODUCTION_INCIDENTS : affected_by
    ENGINEERING_PROJECTS o|--o{ PRODUCTION_INCIDENTS : remediates

    VENDORS ||--o{ VENDOR_CONTRACTS : signs
    VENDOR_CONTRACTS ||--o{ PURCHASE_ORDERS : governs
    PURCHASE_ORDERS ||--o{ VENDOR_BILLS : matched_to
    VENDOR_CONTRACTS ||--o{ SOFTWARE_LICENSES : licenses
```

## Compatibility and no-blank behavior

The JSON continues to expose a `tables` array with the same table metadata fields used by v1. All v1 primary keys, table names, and columns remain. New required enterprise columns mean a v2-aware generator must populate them, but a reader that ignores unknown fields can still consume the schema container.

The v1 no-blank policy is retained:

- Empty and whitespace-only flat-file cells are prohibited.
- Conditional text uses `not_applicable`.
- Open-ended dates use `2099-12-31`.
- Unavailable survey/health scores use `0` where documented.
- Conditional fields include status-reason columns where their lifecycle meaning is not self-evident.
- Foreign-key values must always resolve; a generator must never place a free-text sentinel in an FK unless a documented system/root parent record exists.

## Canonical business rules

The complete rule list is stored in `business_rules` in `codes/schema.json`. It includes hierarchy acyclicity, cross-table customer/product consistency, contract and opportunity reconciliation, ARR/MRR rules, invoice and payment reconciliation, usage entitlement checks, churn sign rules, SLA chronology, procure-to-pay matching, license utilization limits, referential integrity, and sentinel handling.

