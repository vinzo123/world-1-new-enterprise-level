"""Implementation, customer success, support, and usage generators."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from .base_generator import GenerationContext, OPEN_DATE, date_between, iso, money, stable_id, weighted


def generate_customer_operations(ctx: GenerationContext) -> None:
    rng = ctx.rng
    customers = ctx.rows["customers"]
    customer_by_id = {c["customer_id"]: c for c in customers}
    contacts_by_customer: dict[str, list[dict]] = defaultdict(list)
    for contact in ctx.rows["customer_contacts"]:
        contacts_by_customer[contact["customer_id"]].append(contact)
    contracts = [c for c in ctx.rows["contracts"] if date.fromisoformat(c["start_date"]) <= ctx.as_of_date]

    implementation_projects = []
    for i in range(1, ctx.profile["implementation_projects"] + 1):
        contract = contracts[(i - 1) % len(contracts)] if i <= len(contracts) else rng.choice(contracts)
        start = date.fromisoformat(contract["start_date"])
        kickoff = min(ctx.as_of_date, start + timedelta(days=rng.randint(0, 21)))
        target = kickoff + timedelta(days=rng.randint(45, 180))
        completed = target <= ctx.as_of_date and rng.random() < 0.82
        actual = target + timedelta(days=rng.randint(-10, 35)) if completed else None
        if actual and actual > ctx.as_of_date:
            actual = ctx.as_of_date
        status = "completed" if completed else weighted(rng, ["kickoff", "discovery", "configuration", "integration", "validation", "go_live", "blocked"], [6, 10, 22, 25, 18, 13, 6])
        progress = 100 if completed else {"kickoff":8, "discovery":18, "configuration":40, "integration":62, "validation":80, "go_live":92, "blocked":rng.randint(15, 80)}[status]
        risk = "on_track" if completed else weighted(rng, ["on_track", "watch", "at_risk", "blocked"], [58, 23, 14, 5])
        implementation_projects.append({
            "implementation_project_id": stable_id("IMPL", i), "customer_id": contract["customer_id"],
            "contract_id": contract["contract_id"],
            "project_manager_employee_id": stable_id("EMP", 10 + (i % max(5, min(120, ctx.profile["employees"] - 10)))),
            "project_type": weighted(rng, ["standard", "enterprise", "migration", "expansion", "remediation"], [8, 43, 25, 20, 4]),
            "project_status": status, "kickoff_date": iso(kickoff), "target_go_live_date": iso(target),
            "actual_go_live_date": iso(actual) if actual else OPEN_DATE, "completion_percentage": progress,
            "risk_status": risk, "services_revenue": money(rng.uniform(15_000, 350_000)),
            "go_live_status_reason": "completed_actual_date" if actual else "open_date_sentinel_not_live",
        })
    ctx.add("implementation_projects", implementation_projects)

    cs_engagements = []
    engagement_types = ["onboarding_checkin", "success_plan", "qbr", "executive_review", "risk_review", "adoption_review", "renewal_planning"]
    eligible_customers = [c for c in customers if contacts_by_customer[c["customer_id"]]]
    for i in range(1, ctx.profile["cs_engagements"] + 1):
        customer = eligible_customers[(i - 1) % len(eligible_customers)] if i <= len(eligible_customers) else rng.choice(eligible_customers)
        signup = date.fromisoformat(customer["signup_date"])
        scheduled = date_between(rng, signup, ctx.as_of_date + timedelta(days=90))
        if scheduled <= ctx.as_of_date:
            status = weighted(rng, ["completed", "cancelled", "no_show"], [88, 8, 4])
        else:
            status = "scheduled"
        completed = scheduled if status == "completed" else None
        cs_engagements.append({
            "engagement_id": stable_id("CSE", i), "customer_id": customer["customer_id"],
            "csm_employee_id": customer["csm_employee_id"],
            "primary_contact_id": rng.choice(contacts_by_customer[customer["customer_id"]])["contact_id"],
            "engagement_type": rng.choice(engagement_types), "scheduled_date": iso(scheduled),
            "completed_date": iso(completed) if completed else OPEN_DATE, "engagement_status": status,
            "outcome": weighted(rng, ["positive", "neutral", "risk_identified", "escalation_required", "expansion_identified"], [45, 25, 13, 5, 12]) if completed else "not_applicable",
            "next_action": rng.choice(["Share success plan", "Schedule technical workshop", "Review adoption goals", "Engage executive sponsor", "Prepare renewal proposal"]) if completed else ("Conduct scheduled engagement" if status == "scheduled" else "not_applicable"),
            "health_score_after": max(1, min(100, customer["health_score"] + rng.randint(-8, 10))) if completed and customer["health_score"] else 0,
            "completion_status_reason": "completed_actual_date" if completed else "open_date_sentinel_not_completed",
        })
    ctx.add("customer_success_engagements", cs_engagements)

    subscriptions = [s for s in ctx.rows["subscriptions"] if date.fromisoformat(s["start_date"]) <= ctx.as_of_date]
    tickets = []
    for i in range(1, ctx.profile["support_tickets"] + 1):
        subscription = rng.choice(subscriptions)
        created = date_between(rng, date.fromisoformat(subscription["start_date"]), ctx.as_of_date)
        severity = weighted(rng, ["low", "medium", "high", "urgent", "critical"], [28, 38, 23, 8, 3])
        priority = {"critical":"P1", "urgent":"P1", "high":"P2", "medium":"P3", "low":"P4"}[severity]
        response_target = {"P1":0.5, "P2":2.0, "P3":8.0, "P4":24.0}[priority]
        resolution_target = {"P1":8.0, "P2":24.0, "P3":72.0, "P4":120.0}[priority]
        first_response_hours = rng.uniform(0.1, response_target * 1.8)
        first_response = created + timedelta(days=1 if first_response_hours >= 16 else 0)
        can_close = created < ctx.as_of_date - timedelta(days=1) and rng.random() < 0.79
        close_days = max(1, round(rng.uniform(0.2, resolution_target / 8 * 1.6)))
        closed = min(ctx.as_of_date, created + timedelta(days=close_days)) if can_close else None
        breached = first_response_hours > response_target or (closed is not None and close_days * 8 > resolution_target)
        status = "closed" if closed else weighted(rng, ["new", "open", "pending_customer", "pending_engineering", "escalated", "resolved"], [5, 34, 20, 20, 9, 12])
        surveyed = closed is not None and rng.random() < 0.64
        tickets.append({
            "ticket_id": stable_id("TKT", i), "customer_id": subscription["customer_id"],
            "subscription_id": subscription["subscription_id"], "product_id": subscription["product_id"],
            "assigned_employee_id": stable_id("EMP", 9 + (i % max(5, min(180, ctx.profile["employees"] - 9)))),
            "created_date": iso(created), "first_response_date": iso(first_response),
            "closed_date": iso(closed) if closed else OPEN_DATE, "severity": severity, "priority": priority,
            "ticket_status": status,
            "category": weighted(rng, ["billing", "onboarding", "bug", "how_to", "integration", "performance", "security", "renewal"], [8, 8, 25, 17, 18, 13, 6, 5]),
            "sla_response_target_hours": response_target, "sla_resolution_target_hours": resolution_target,
            "sla_breached": breached, "csat_score": rng.randint(1, 5) if surveyed else 0,
            "closure_status_reason": "closed_actual_date" if closed else "open_date_sentinel_not_closed",
            "next_action": "not_applicable" if closed else rng.choice(["Investigate logs", "Await customer evidence", "Escalate to engineering", "Apply configuration change", "Validate workaround"]),
            "csat_status_reason": "survey_response_recorded" if surveyed else "not_surveyed_score_zero_sentinel",
        })
    ctx.add("support_tickets", tickets)

    features_by_product: dict[str, list[dict]] = defaultdict(list)
    for feature in ctx.rows["product_features"]:
        features_by_product[feature["product_id"]].append(feature)
    usage_events = []
    for i in range(1, ctx.profile["usage_events"] + 1):
        subscription = rng.choice(subscriptions)
        event_date = date_between(rng, date.fromisoformat(subscription["start_date"]), ctx.as_of_date)
        feature = rng.choice(features_by_product[subscription["product_id"]])
        seats = subscription["seats_purchased"]
        active = rng.randint(1, max(1, seats))
        events_count = active * rng.randint(3, 90)
        usage_events.append({
            "usage_event_id": stable_id("USE", i, 8), "customer_id": subscription["customer_id"],
            "subscription_id": subscription["subscription_id"], "product_id": subscription["product_id"],
            "feature_id": feature["feature_id"], "event_date": iso(event_date),
            "deployment_region": weighted(rng, ["us-east-1", "us-west-2", "eu-west-1", "eu-central-1", "ap-southeast-1", "ap-south-1", "sa-east-1"], [29, 16, 15, 10, 11, 13, 6]),
            "active_users": active, "seats_purchased_snapshot": seats,
            "events_count": events_count, "api_calls": events_count * rng.randint(0, 14),
            "storage_gb": money(rng.uniform(0.5, max(5, seats * 0.9))),
            "compute_units": money(rng.uniform(0.1, max(2, active * 2.5))),
        })
    ctx.add("usage_events", usage_events)
