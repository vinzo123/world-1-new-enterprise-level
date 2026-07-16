# Enterprise SaaS Dataset Validation Summary

- **Overall status:** FAIL
- **Generated (UTC):** 2026-07-16T11:22:12.505995+00:00
- **Dataset:** `C:\Users\91902\Downloads\optiflow-finetune-main\worls 1 new\saas 2\output`
- **Schema:** `C:\Users\91902\Downloads\optiflow-finetune-main\worls 1 new\saas 2\codes\schema.json`
- **Tables:** 30
- **Rows:** 178,458
- **Checks:** 370 (PASS=362, FAIL=6, WARN=1, SKIPPED=1)

## Results by category

| Category | PASS | FAIL | WARN | SKIPPED |
|---|---:|---:|---:|---:|
| business_rules | 11 | 2 | 0 | 1 |
| cross_table | 8 | 0 | 0 | 0 |
| data_quality | 229 | 0 | 0 | 0 |
| referential_integrity | 89 | 0 | 0 | 0 |
| timeline | 25 | 4 | 1 | 0 |

## Exceptions

| Status | Rule | Table | Checked | Failures | Notes |
|---|---|---|---:|---:|---|
| SKIPPED | `business.employee_hire_before_performance_review` | employees | 0 | 0 | Not applicable: the Phase 2 schema has no performance-review table or review-date column. |
| FAIL | `business.security_incident_before_remediation` | production_incidents | 7 | 5 | Security incident starts before the assigned systemic remediation project. |
| FAIL | `business.usage_only_for_active_subscription` | usage_events | 75,000 | 27,666 | 26,666 additional issue(s) omitted |
| FAIL | `timeline.engineering_projects.start_date_before_completion_date` | engineering_projects | 162 | 10 | engineering_projects.start_date is on or before completion_date. |
| FAIL | `timeline.usage_after_product_feature_launch` | usage_events | 75,000 | 10,547 | 9,547 additional issue(s) omitted |
| FAIL | `timeline.churn_within_subscription` | churn_events | 550 | 201 | Churn event falls within the referenced subscription interval. |
| FAIL | `timeline.requisition_before_employee_hire` | headcount_requisitions | 214 | 202 | A filled employee's hire date is on or after requisition open date. |
| WARN | `timeline.employee_assignment_after_hire` | multiple | 19,263 | 2,341 | 1,341 additional issue(s) omitted |

## Table statistics

| Table | Rows | Nulls | Duplicate PK rows | Date fields | Numeric fields | Status fields |
|---|---:|---:|---:|---:|---:|---:|
| legal_entities | 8 | 0 | 0 | 1 | 0 | 1 |
| office_locations | 19 | 0 | 0 | 0 | 1 | 1 |
| departments | 18 | 0 | 0 | 0 | 1 | 1 |
| employees | 1,200 | 0 | 0 | 2 | 2 | 1 |
| headcount_requisitions | 650 | 0 | 0 | 2 | 1 | 1 |
| sales_territories | 21 | 0 | 0 | 0 | 1 | 1 |
| products | 6 | 0 | 0 | 1 | 0 | 1 |
| subscription_plans | 18 | 0 | 0 | 2 | 3 | 1 |
| customers | 2,500 | 0 | 0 | 1 | 1 | 1 |
| customer_contacts | 7,000 | 0 | 0 | 0 | 0 | 2 |
| sales_opportunities | 5,200 | 0 | 0 | 2 | 4 | 0 |
| opportunity_products | 8,218 | 0 | 0 | 0 | 5 | 1 |
| contracts | 1,498 | 0 | 0 | 3 | 4 | 1 |
| subscriptions | 4,200 | 0 | 0 | 4 | 4 | 1 |
| invoices | 15,000 | 0 | 0 | 2 | 4 | 1 |
| invoice_line_items | 17,955 | 0 | 0 | 2 | 4 | 0 |
| payments | 13,800 | 0 | 0 | 1 | 1 | 1 |
| implementation_projects | 1,100 | 0 | 0 | 3 | 2 | 2 |
| customer_success_engagements | 7,000 | 0 | 0 | 2 | 1 | 1 |
| support_tickets | 9,500 | 0 | 0 | 3 | 3 | 1 |
| product_features | 48 | 0 | 0 | 1 | 0 | 1 |
| usage_events | 75,000 | 0 | 0 | 1 | 6 | 0 |
| churn_events | 550 | 0 | 0 | 1 | 2 | 0 |
| engineering_projects | 480 | 0 | 0 | 3 | 1 | 1 |
| production_incidents | 260 | 0 | 0 | 2 | 2 | 1 |
| vendors | 420 | 0 | 0 | 0 | 0 | 1 |
| vendor_contracts | 525 | 0 | 0 | 3 | 3 | 1 |
| purchase_orders | 1,800 | 0 | 0 | 3 | 2 | 1 |
| vendor_bills | 4,200 | 0 | 0 | 2 | 1 | 3 |
| software_licenses | 264 | 0 | 0 | 1 | 4 | 1 |

Detailed rule results, issue samples, date ranges, numeric distributions, and status distributions are available in `validation_summary.json`.
