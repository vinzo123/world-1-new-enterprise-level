"""Engineering initiative and production incident generators."""

from __future__ import annotations

from datetime import date, timedelta

from .base_generator import GenerationContext, OPEN_DATE, date_between, iso, money, stable_id, weighted


def generate_engineering(ctx: GenerationContext) -> None:
    rng = ctx.rng
    products = ctx.rows["products"]
    projects = []
    for i in range(1, ctx.profile["engineering_projects"] + 1):
        product = rng.choice(products)
        status = weighted(rng, ["proposed", "planned", "in_progress", "blocked", "completed", "cancelled"], [7, 16, 34, 6, 34, 3])
        start = date_between(rng, date(2023, 1, 1), ctx.as_of_date + timedelta(days=90))
        target = start + timedelta(days=rng.randint(45, 360))
        completed = status == "completed"
        completion = min(ctx.as_of_date, target + timedelta(days=rng.randint(-25, 45))) if completed else None
        projects.append({
            "engineering_project_id": stable_id("ENG", i), "product_id": product["product_id"],
            "owning_department_id": stable_id("DEP", rng.choice([12, 13, 14, 15]), 3),
            "project_owner_employee_id": stable_id("EMP", 12 + (i % max(5, min(300, ctx.profile["employees"] - 12)))),
            "project_name": f"{product['product_name']} {rng.choice(['Scalability', 'Enterprise Controls', 'Regional Expansion', 'Reliability', 'Security Hardening', 'Data Migration', 'Automation'])} {i:04d}",
            "project_type": weighted(rng, ["feature", "platform", "reliability", "security", "compliance", "migration", "technical_debt"], [30, 18, 16, 12, 7, 7, 10]),
            "priority": weighted(rng, ["critical", "high", "medium", "low"], [8, 32, 45, 15]),
            "project_status": status, "start_date": iso(start), "target_release_date": iso(target),
            "completion_date": iso(completion) if completion else OPEN_DATE,
            "estimated_engineer_months": money(rng.uniform(2, 95)),
            "completion_status_reason": "completed_actual_date" if completion else "open_date_sentinel_not_completed",
        })
    ctx.add("engineering_projects", projects)

    incidents = []
    for i in range(1, ctx.profile["production_incidents"] + 1):
        product = rng.choice(products)
        started = date_between(rng, date(2023, 1, 1), ctx.as_of_date)
        status = weighted(rng, ["investigating", "identified", "monitoring", "resolved", "postmortem_complete"], [3, 4, 5, 40, 48])
        resolved = status in {"resolved", "postmortem_complete"}
        resolved_date = min(ctx.as_of_date, started + timedelta(days=rng.randint(0, 5))) if resolved else None
        has_remediation = rng.random() < 0.72
        remediation = rng.choice(projects) if has_remediation else projects[0]
        severity = weighted(rng, ["SEV1", "SEV2", "SEV3", "SEV4"], [4, 17, 43, 36])
        affected = {"SEV1":rng.randint(500, 2500), "SEV2":rng.randint(100, 900), "SEV3":rng.randint(10, 250), "SEV4":rng.randint(1, 40)}[severity]
        incidents.append({
            "incident_id": stable_id("INC", i), "product_id": product["product_id"],
            "incident_commander_employee_id": stable_id("EMP", 14 + (i % max(5, min(180, ctx.profile["employees"] - 14)))),
            "remediation_project_id": remediation["engineering_project_id"],
            "incident_title": f"{product['product_name']} {rng.choice(['latency degradation', 'authentication errors', 'regional service disruption', 'delayed event processing', 'API error rate increase', 'control-plane instability'])}",
            "severity": severity, "incident_status": status, "started_date": iso(started),
            "resolved_date": iso(resolved_date) if resolved_date else OPEN_DATE,
            "affected_customer_count": affected,
            "downtime_minutes": rng.randint(5, 240) if severity in {"SEV1", "SEV2"} else rng.randint(0, 35),
            "root_cause_category": weighted(rng, ["code", "infrastructure", "dependency", "configuration", "capacity", "security", "human_error", "unknown"], [27, 21, 14, 13, 9, 4, 8, 4]),
            "resolution_status_reason": "resolved_actual_date" if resolved_date else "open_date_sentinel_unresolved",
            "remediation_status_reason": "systemic_remediation_project_assigned" if has_remediation else "no_remediation_first_project_placeholder",
        })
    ctx.add("production_incidents", incidents)
