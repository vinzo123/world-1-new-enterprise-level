"""Territory, account, contact, opportunity, deal-line, and contract generators."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from .base_generator import GenerationContext, OPEN_DATE, date_between, iso, money, stable_id, weighted


COMPANY_PREFIXES = [
    "Apex", "Atlas", "Aurora", "Beacon", "BluePeak", "Cedar", "Cirrus", "Cobalt",
    "Compass", "Crescent", "Delta", "Evergreen", "Frontier", "Granite", "Harbor",
    "Helix", "Horizon", "Keystone", "Lighthouse", "Meridian", "Nexus", "Northstar",
    "Nova", "Oakridge", "Orion", "Pinnacle", "Quantum", "Redwood", "Riverview",
    "Silverline", "Summit", "Terra", "Trident", "Vertex", "Westbridge", "Zenith",
]
COMPANY_SUFFIXES = ["Analytics", "Bank", "Capital", "Energy", "Foods", "Health", "Holdings", "Industries", "Labs", "Logistics", "Media", "Networks", "Pharma", "Retail", "Robotics", "Services", "Systems", "Technologies", "Telecom", "Works"]
INDUSTRIES = ["Financial Services", "Healthcare", "Retail", "Manufacturing", "Technology", "Media", "Telecommunications", "Energy", "Transportation", "Professional Services", "Public Sector", "Education"]
REGION_COUNTRIES = {
    "NA": ["United States", "Canada", "Mexico"],
    "EMEA": ["United Kingdom", "Germany", "France", "Netherlands", "Sweden", "Spain", "United Arab Emirates"],
    "APAC": ["India", "Singapore", "Australia", "Japan", "South Korea", "New Zealand"],
    "LATAM": ["Brazil", "Argentina", "Chile", "Colombia"],
}


def generate_sales(ctx: GenerationContext) -> None:
    rng = ctx.rng
    # Global roots plus segment-specific regional territories.
    territories = [{
        "territory_id": "TERR001", "territory_name": "Global", "parent_territory_id": "TERR001",
        "region": "Global", "segment": "Global", "territory_owner_employee_id": "EMP000006",
        "annual_arr_quota": 82_000_000.0, "territory_status": "active",
        "parent_territory_status_reason": "root_self_reference",
    }]
    territory_number = 1
    for region in ["NA", "EMEA", "APAC", "LATAM"]:
        territory_number += 1
        regional_id = stable_id("TERR", territory_number, 3)
        territories.append({
            "territory_id": regional_id, "territory_name": region,
            "parent_territory_id": "TERR001", "region": region, "segment": "Global",
            "territory_owner_employee_id": stable_id("EMP", 6 + territory_number),
            "annual_arr_quota": money(rng.uniform(10_000_000, 30_000_000)),
            "territory_status": "active", "parent_territory_status_reason": "parent_assigned",
        })
        for segment in ["Commercial", "Mid-Market", "Enterprise", "Strategic"]:
            territory_number += 1
            territories.append({
                "territory_id": stable_id("TERR", territory_number, 3),
                "territory_name": f"{region} {segment}", "parent_territory_id": regional_id,
                "region": region, "segment": segment,
                "territory_owner_employee_id": stable_id("EMP", 6 + (territory_number % max(10, min(200, ctx.profile["employees"] - 6)))),
                "annual_arr_quota": money(rng.uniform(2_000_000, 9_000_000)),
                "territory_status": "active", "parent_territory_status_reason": "parent_assigned",
            })
    ctx.add("sales_territories", territories)
    territory_lookup = {(t["region"], t["segment"]): t["territory_id"] for t in territories}

    customers = []
    customer_count = ctx.profile["customers"]
    for i in range(1, customer_count + 1):
        region = weighted(rng, ["NA", "EMEA", "APAC", "LATAM"], [43, 27, 22, 8])
        segment = weighted(rng, ["Commercial", "Mid-Market", "Enterprise", "Strategic"], [18, 29, 39, 14])
        status = weighted(rng, ["prospect", "trial", "active", "at_risk", "past_due", "paused", "churned"], [10, 4, 65, 8, 4, 2, 7])
        signup = date_between(rng, date(2015, 1, 1), ctx.as_of_date - timedelta(days=15))
        is_child = i > 25 and rng.random() < 0.18
        parent_number = rng.randint(1, min(25, i - 1)) if is_child else i
        territory_id = territory_lookup[(region, segment)]
        customers.append({
            "customer_id": stable_id("CUST", i),
            "parent_customer_id": stable_id("CUST", parent_number),
            "company_name": f"{rng.choice(COMPANY_PREFIXES)} {rng.choice(COMPANY_SUFFIXES)} {i:04d}",
            "account_type": "former_customer" if status == "churned" else ("prospect" if status in {"prospect", "trial"} else "customer"),
            "segment": segment,
            "industry": rng.choice(INDUSTRIES),
            "region": region,
            "country": rng.choice(REGION_COUNTRIES[region]),
            "territory_id": territory_id,
            "signup_date": iso(signup),
            "customer_status": status,
            "account_owner_employee_id": stable_id("EMP", 6 + (i % max(10, min(240, ctx.profile["employees"] - 6)))),
            "csm_employee_id": stable_id("EMP", 8 + (i % max(10, min(180, ctx.profile["employees"] - 8)))),
            "health_score": 0 if status == "prospect" else (rng.randint(25, 58) if status in {"at_risk", "past_due", "churned"} else rng.randint(59, 96)),
            "employee_count_band": weighted(rng, ["100-499", "500-999", "1000-4999", "5000-19999", "20000+"], [14, 18, 35, 23, 10]),
            "annual_revenue_band": weighted(rng, ["$10M-$50M", "$50M-$250M", "$250M-$1B", "$1B-$10B", "$10B+"], [10, 24, 32, 25, 9]),
            "strategic_account_flag": segment == "Strategic",
            "parent_customer_status_reason": "subsidiary_parent_assigned" if is_child else "standalone_self_reference",
        })
    ctx.add("customers", customers)
    customer_by_id = {c["customer_id"]: c for c in customers}

    contacts = []
    contacts_by_customer: dict[str, list[str]] = defaultdict(list)
    contact_roles = ["economic_buyer", "champion", "technical_buyer", "procurement", "legal", "admin", "executive_sponsor", "end_user"]
    for i in range(1, ctx.profile["contacts"] + 1):
        customer = customers[(i - 1) % customer_count]
        role = contact_roles[(i - 1) % len(contact_roles)]
        contact_id = stable_id("CONT", i)
        token = customer["company_name"].lower().replace(" ", "").replace("&", "")[:18]
        contacts.append({
            "contact_id": contact_id,
            "customer_id": customer["customer_id"],
            "full_name": f"Contact {i:06d}",
            "job_title": {"economic_buyer":"Chief Financial Officer", "champion":"Director of Cloud Operations", "technical_buyer":"Principal Architect", "procurement":"Strategic Sourcing Manager", "legal":"Corporate Counsel", "admin":"Platform Administrator", "executive_sponsor":"Chief Technology Officer", "end_user":"Cloud Operations Analyst"}[role],
            "email": f"contact{i:06d}@{token}.example",
            "contact_role": role,
            "influence_level": "decision_maker" if role in {"economic_buyer", "executive_sponsor"} else ("high" if role in {"champion", "technical_buyer", "procurement", "legal"} else "medium"),
            "is_primary_contact": len(contacts_by_customer[customer["customer_id"]]) == 0,
            "contact_status": weighted(rng, ["active", "inactive", "left_company"], [93, 4, 3]),
            "consent_status": weighted(rng, ["opted_in", "opted_out", "legitimate_interest", "not_applicable"], [45, 8, 42, 5]),
        })
        contacts_by_customer[customer["customer_id"]].append(contact_id)
    # The profile guarantees at least two contacts per customer; keep the fallback deterministic.
    ctx.add("customer_contacts", contacts)

    products = ctx.rows["products"]
    plans_by_product: dict[str, list[dict]] = defaultdict(list)
    for plan in ctx.rows["subscription_plans"]:
        plans_by_product[plan["product_id"]].append(plan)

    opportunities = []
    opportunity_products = []
    won_opportunities = []
    line_number = 0
    for i in range(1, ctx.profile["opportunities"] + 1):
        customer = rng.choice(customers)
        signup = date.fromisoformat(customer["signup_date"])
        created = date_between(rng, signup, ctx.as_of_date - timedelta(days=5))
        stage = weighted(rng, ["prospecting", "discovery", "qualified", "solution_validation", "proposal", "security_review", "procurement", "negotiation", "closed_won", "closed_lost"], [7, 8, 9, 9, 8, 6, 5, 6, 29, 13])
        is_closed = stage in {"closed_won", "closed_lost"}
        close_limit = min(ctx.as_of_date, created + timedelta(days=rng.randint(45, 240)))
        close_date = close_limit if is_closed else min(ctx.as_of_date + timedelta(days=180), close_limit + timedelta(days=rng.randint(10, 120)))
        line_count = weighted(rng, ["1", "2", "3"], [55, 32, 13])
        selected_products = rng.sample(products, k=int(line_count))
        total_arr = 0.0
        total_tcv = 0.0
        local_lines = []
        for product in selected_products:
            plan = rng.choice(plans_by_product[product["product_id"]])
            quantity = rng.randint(100, 4000) if customer["segment"] in {"Enterprise", "Strategic"} else rng.randint(25, 750)
            term = weighted(rng, [12, 24, 36, 48], [25, 32, 36, 7])
            discount = round(rng.uniform(4, 34), 2)
            gross_arr = plan["monthly_platform_fee"] * 12 + quantity * plan["price_per_seat_monthly"] * 12
            net_arr = money(gross_arr * (1 - discount / 100))
            total_arr += net_arr
            total_tcv += net_arr * term / 12
            line_number += 1
            local_lines.append({
                "opportunity_product_id": stable_id("OPLINE", line_number),
                "opportunity_id": stable_id("OPP", i), "product_id": product["product_id"],
                "plan_id": plan["plan_id"], "quantity": quantity,
                "list_unit_price": plan["price_per_seat_monthly"], "discount_percentage": discount,
                "net_arr": net_arr, "contract_term_months": term,
                "line_status": "won" if stage == "closed_won" else ("lost" if stage == "closed_lost" else "proposed"),
            })
        probability_by_stage = {"prospecting":10, "discovery":20, "qualified":35, "solution_validation":50, "proposal":65, "security_review":72, "procurement":80, "negotiation":90, "closed_won":100, "closed_lost":0}
        opportunity = {
            "opportunity_id": stable_id("OPP", i), "customer_id": customer["customer_id"],
            "owner_employee_id": customer["account_owner_employee_id"], "territory_id": customer["territory_id"],
            "opportunity_name": f"{customer['company_name']} - {rng.choice(['Platform Expansion', 'Enterprise Agreement', 'Cloud Transformation', 'Strategic Renewal'])}",
            "opportunity_type": weighted(rng, ["new_logo", "expansion", "cross_sell", "renewal", "contraction", "win_back"], [35, 24, 15, 20, 2, 4]),
            "source": weighted(rng, ["inbound", "outbound", "partner", "expansion", "event", "customer_success"], [18, 26, 18, 15, 10, 13]),
            "stage": stage,
            "forecast_category": "closed" if stage == "closed_won" else ("omitted" if stage == "closed_lost" else ("commit" if stage in {"procurement", "negotiation"} else ("best_case" if stage in {"proposal", "security_review"} else "pipeline"))),
            "expected_mrr": money(total_arr / 12), "expected_arr": money(total_arr),
            "total_contract_value": money(total_tcv), "probability": probability_by_stage[stage],
            "created_date": iso(created), "close_date": iso(close_date),
            "next_step": "not_applicable" if is_closed else rng.choice(["Complete discovery", "Schedule technical validation", "Submit security package", "Review proposal", "Align procurement timeline"]),
            "loss_reason": rng.choice(["budget", "competitor", "timing", "security_requirements", "no_decision"]) if stage == "closed_lost" else "not_applicable",
            "loss_reason_status_reason": "closed_lost_reason_recorded" if stage == "closed_lost" else "not_applicable_for_current_stage",
        }
        opportunities.append(opportunity)
        opportunity_products.extend(local_lines)
        if stage == "closed_won":
            won_opportunities.append((opportunity, local_lines))
    ctx.add("sales_opportunities", opportunities)
    ctx.add("opportunity_products", opportunity_products)

    contracts = []
    for i, (opportunity, lines) in enumerate(won_opportunities, 1):
        customer = customer_by_id[opportunity["customer_id"]]
        signature = date.fromisoformat(opportunity["close_date"])
        term = max(line["contract_term_months"] for line in lines)
        start = signature + timedelta(days=rng.randint(1, 45))
        end = start + timedelta(days=round(term * 30.4375) - 1)
        contacts_for_customer = contacts_by_customer[customer["customer_id"]]
        contracts.append({
            "contract_id": stable_id("CON", i), "customer_id": customer["customer_id"],
            "opportunity_id": opportunity["opportunity_id"],
            "legal_entity_id": {"NA":"LE001", "EMEA":"LE004", "APAC":"LE006", "LATAM":"LE008"}[customer["region"]],
            "customer_signatory_contact_id": rng.choice(contacts_for_customer),
            "internal_owner_employee_id": opportunity["owner_employee_id"],
            "contract_number": f"CP-{signature.year}-{i:07d}",
            "contract_type": weighted(rng, ["msa", "order_form", "renewal", "amendment", "pilot"], [18, 48, 21, 10, 3]),
            "contract_status": "active" if end >= ctx.as_of_date else "expired",
            "signature_date": iso(signature), "start_date": iso(start), "end_date": iso(end),
            "term_months": term, "total_contract_value": opportunity["total_contract_value"],
            "currency": weighted(rng, ["USD", "EUR", "GBP", "CAD", "AUD"], [72, 12, 7, 5, 4]),
            "billing_frequency": weighted(rng, ["monthly", "quarterly", "annual", "upfront"], [7, 18, 63, 12]),
            "payment_terms_days": weighted(rng, [30, 45, 60, 90], [45, 25, 25, 5]),
            "auto_renew": rng.random() < 0.78, "renewal_notice_days": weighted(rng, [30, 60, 90, 120], [12, 28, 50, 10]),
            "governing_law": {"NA":"Delaware", "EMEA":"England and Wales", "APAC":"Singapore", "LATAM":"New York"}[customer["region"]],
        })
    if not contracts:
        raise ValueError("Scale profile produced no closed-won contracts")
    ctx.add("contracts", contracts)
