"""Product, plan, and feature catalog generators."""

from __future__ import annotations

from datetime import date, timedelta

from .base_generator import GenerationContext, OPEN_DATE, iso, money, stable_id


PRODUCT_SPECS = [
    ("CloudPilot Control", "Cloud Operations", "multi_tenant_cloud", "restricted", "2015-03-02"),
    ("CloudPilot FinOps", "Cloud Operations", "multi_tenant_cloud", "confidential", "2017-09-18"),
    ("CloudPilot Observability", "Reliability", "multi_tenant_cloud", "restricted", "2019-04-08"),
    ("CloudPilot Security", "Security", "multi_tenant_cloud", "regulated", "2020-11-16"),
    ("CloudPilot DataOps", "Data Platform", "hybrid", "restricted", "2022-05-23"),
    ("CloudPilot AI Studio", "AI Platform", "multi_tenant_cloud", "regulated", "2024-02-12"),
]


FEATURE_NAMES = [
    "Executive Dashboard", "Policy Automation", "Role-Based Access", "Workflow Builder",
    "API Gateway", "Data Export", "Custom Alerts", "Audit Trail",
    "Forecasting", "Anomaly Detection", "Budget Controls", "Cost Allocation",
    "Service Map", "Distributed Tracing", "Log Analytics", "SLO Management",
    "Threat Detection", "Compliance Center", "Secrets Scanner", "Access Review",
    "Pipeline Orchestration", "Data Quality", "Lineage Explorer", "Schema Registry",
    "Model Registry", "Prompt Management", "Evaluation Studio", "Guardrails",
    "Private Connectivity", "Enterprise SSO", "SCIM Provisioning", "Data Residency",
    "Advanced Reporting", "Mobile Approval", "Partner Portal", "Sandbox Environments",
    "Bulk Administration", "Usage Metering", "Webhook Manager", "Integration Hub",
    "Capacity Planner", "Change Intelligence", "Incident Timeline", "Runbook Automation",
    "Risk Scoring", "Evidence Collection", "Encryption Manager", "Session Controls",
]


def generate_catalog(ctx: GenerationContext) -> None:
    rng = ctx.rng
    products = []
    for i, (name, family, deployment, classification, launch) in enumerate(PRODUCT_SPECS, 1):
        products.append({
            "product_id": stable_id("PROD", i, 3),
            "product_name": name,
            "product_family": family,
            "product_owner_employee_id": stable_id("EMP", 11 + (i - 1) % 5),
            "launch_date": launch,
            "lifecycle_status": "active",
            "deployment_model": deployment,
            "data_classification": classification,
        })
    ctx.add("products", products)

    plan_tiers = [
        ("Business", 2500, 45, 25, "standard", False),
        ("Enterprise", 9000, 58, 100, "premium", False),
        ("Enterprise Plus", 22000, 72, 250, "strategic", False),
    ]
    plans = []
    plan_number = 0
    for product_index, product in enumerate(products, 1):
        for tier_index, (tier, platform_fee, seat_price, included, support, self_serve) in enumerate(plan_tiers, 1):
            plan_number += 1
            multiplier = 0.85 + product_index * 0.09
            plans.append({
                "plan_id": stable_id("PLAN", plan_number, 3),
                "product_id": product["product_id"],
                "plan_name": f"{product['product_name']} {tier}",
                "plan_version": "2026.1",
                "monthly_platform_fee": money(platform_fee * multiplier),
                "price_per_seat_monthly": money(seat_price * multiplier),
                "included_seats": included,
                "support_tier": support,
                "is_self_serve": self_serve,
                "effective_start_date": "2026-01-01",
                "effective_end_date": OPEN_DATE,
                "plan_status": "active",
            })
    ctx.add("subscription_plans", plans)

    features = []
    feature_number = 0
    for product_index, product in enumerate(products, 1):
        for local_index in range(8):
            feature_number += 1
            feature_name = FEATURE_NAMES[(product_index - 1) * 8 + local_index]
            launch = date.fromisoformat(product["launch_date"]) + timedelta(days=120 * (local_index + 1))
            launch = min(launch, ctx.as_of_date - timedelta(days=30))
            features.append({
                "feature_id": stable_id("FEAT", feature_number, 4),
                "product_id": product["product_id"],
                "feature_owner_employee_id": stable_id("EMP", 11 + (feature_number % 5)),
                "feature_name": feature_name,
                "module": ["Core", "Administration", "Analytics", "Automation"][local_index % 4],
                "launch_date": iso(launch),
                "lifecycle_status": rng.choices(["active", "beta", "deprecated"], weights=[88, 9, 3], k=1)[0],
                "is_revenue_critical": local_index in {0, 1, 4, 7},
                "entitlement_tier": ["Business", "Business", "Enterprise", "Enterprise", "Business", "Enterprise", "Enterprise Plus", "Enterprise Plus"][local_index],
            })
    ctx.add("product_features", features)
