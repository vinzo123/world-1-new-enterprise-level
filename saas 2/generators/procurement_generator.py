"""Vendor, supplier contract, purchase order, AP, and software inventory generators."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from .base_generator import GenerationContext, date_between, iso, money, stable_id, weighted


VENDOR_ROOTS = [
    "Aegis", "Alpine", "Arc", "Bright", "Canyon", "Civic", "Clearwater", "Core",
    "Crown", "Everest", "Fathom", "Global", "Greenline", "Ironwood", "Kinetic",
    "Lattice", "Metro", "Northwind", "Orbit", "Pacific", "Prime", "Rapid", "Sapphire",
    "Sentinel", "Skyline", "Stonebridge", "Stratus", "Titan", "Unified", "Vantage",
]
VENDOR_ENDINGS = ["Cloud", "Consulting", "Data", "Digital", "Facilities", "Group", "Labs", "Legal", "Networks", "Partners", "Security", "Software", "Solutions", "Systems", "Technologies"]
CATEGORIES = ["cloud", "software", "contractor", "agency", "data", "office", "legal", "security", "recruiting", "facilities"]


def generate_procurement(ctx: GenerationContext) -> None:
    rng = ctx.rng
    vendors = []
    for i in range(1, ctx.profile["vendors"] + 1):
        category = weighted(rng, CATEGORIES, [14, 27, 12, 8, 8, 5, 5, 8, 6, 7])
        risk = "critical" if category == "cloud" and rng.random() < 0.45 else weighted(rng, ["low", "medium", "high", "critical"], [31, 42, 21, 6])
        processes_data = category in {"cloud", "software", "data", "security", "recruiting"} and rng.random() < 0.78
        vendors.append({
            "vendor_id": stable_id("VEND", i),
            "vendor_name": f"{rng.choice(VENDOR_ROOTS)} {rng.choice(VENDOR_ENDINGS)} {i:04d}",
            "category": category, "country": rng.choice(["United States", "Canada", "United Kingdom", "Germany", "India", "Singapore", "Australia", "Brazil", "Netherlands"]),
            "risk_tier": risk,
            "payment_terms": weighted(rng, ["Net 15", "Net 30", "Net 45", "Net 60", "Due on Receipt"], [8, 49, 21, 17, 5]),
            "vendor_manager_employee_id": stable_id("EMP", 17 + (i % max(5, min(120, ctx.profile["employees"] - 17)))),
            "security_review_status": weighted(rng, ["not_required", "pending", "approved", "conditional", "rejected"], [24, 8, 58, 8, 2]) if processes_data else "not_required",
            "data_processing_flag": processes_data, "is_active": rng.random() < 0.94,
        })
    ctx.add("vendors", vendors)

    vendor_contracts = []
    contracts_by_vendor: dict[str, list[dict]] = defaultdict(list)
    vendor_contract_count = round(len(vendors) * 1.25)
    for i in range(1, vendor_contract_count + 1):
        vendor = vendors[(i - 1) % len(vendors)]
        start = date_between(rng, date(2022, 1, 1), ctx.as_of_date - timedelta(days=30))
        term_months = weighted(rng, [12, 24, 36, 48], [23, 34, 36, 7])
        end = start + timedelta(days=round(term_months * 30.4375))
        status = "active" if end >= ctx.as_of_date else "expired"
        annual = money(rng.uniform(8_000, 2_500_000) * (2.2 if vendor["risk_tier"] == "critical" else 1.0))
        contract = {
            "vendor_contract_id": stable_id("VCON", i), "vendor_id": vendor["vendor_id"],
            "legal_entity_id": stable_id("LE", rng.randint(1, 8), 3),
            "owner_employee_id": vendor["vendor_manager_employee_id"],
            "contract_number": f"SUP-{start.year}-{i:06d}", "contract_status": status,
            "start_date": iso(start), "end_date": iso(end), "annual_committed_value": annual,
            "total_contract_value": money(annual * term_months / 12),
            "currency": weighted(rng, ["USD", "EUR", "GBP", "CAD", "AUD", "INR", "SGD"], [67, 10, 7, 4, 4, 5, 3]),
            "auto_renew": rng.random() < 0.71, "renewal_notice_days": weighted(rng, [30, 60, 90, 120], [15, 29, 46, 10]),
            "next_review_date": iso(min(end, ctx.as_of_date + timedelta(days=rng.randint(30, 330)))),
        }
        vendor_contracts.append(contract)
        contracts_by_vendor[vendor["vendor_id"]].append(contract)
    ctx.add("vendor_contracts", vendor_contracts)

    purchase_orders = []
    for i in range(1, ctx.profile["purchase_orders"] + 1):
        contract = rng.choice(vendor_contracts)
        vendor = next(v for v in vendors if v["vendor_id"] == contract["vendor_id"])
        start = date.fromisoformat(contract["start_date"])
        order_date = date_between(rng, start, ctx.as_of_date)
        committed = money(rng.uniform(2_500, max(5_000, contract["annual_committed_value"] * 0.7)))
        status = weighted(rng, ["draft", "pending_approval", "approved", "issued", "partially_billed", "fully_billed", "closed", "cancelled"], [2, 4, 8, 18, 25, 25, 15, 3])
        billed = 0.0 if status in {"draft", "pending_approval", "approved", "issued", "cancelled"} else money(committed * (rng.uniform(0.15, 0.85) if status == "partially_billed" else 1.0))
        service_start = order_date + timedelta(days=rng.randint(0, 30))
        purchase_orders.append({
            "purchase_order_id": stable_id("PO", i), "vendor_id": vendor["vendor_id"],
            "vendor_contract_id": contract["vendor_contract_id"],
            "department_id": stable_id("DEP", rng.randint(2, 18), 3),
            "requester_employee_id": stable_id("EMP", 2 + (i % max(5, ctx.profile["employees"] - 2))),
            "approver_employee_id": stable_id("EMP", 2 + (i % min(17, ctx.profile["employees"] - 2))),
            "order_date": iso(order_date), "purchase_order_status": status,
            "spend_category": vendor["category"], "committed_amount": committed,
            "billed_amount": billed, "currency": contract["currency"],
            "service_start_date": iso(service_start),
            "service_end_date": iso(service_start + timedelta(days=weighted(rng, [90, 180, 365, 730], [10, 15, 60, 15]))),
        })
    ctx.add("purchase_orders", purchase_orders)

    vendor_by_id = {v["vendor_id"]: v for v in vendors}
    vendor_bills = []
    for i in range(1, ctx.profile["vendor_bills"] + 1):
        po = rng.choice(purchase_orders)
        vendor = vendor_by_id[po["vendor_id"]]
        bill_date = date_between(rng, date.fromisoformat(po["order_date"]), ctx.as_of_date)
        terms_days = {"Net 15":15, "Net 30":30, "Net 45":45, "Net 60":60, "Due on Receipt":0}[vendor["payment_terms"]]
        status = weighted(rng, ["draft", "submitted", "approved", "scheduled", "paid", "rejected", "disputed", "overdue"], [3, 8, 14, 11, 51, 2, 4, 7])
        match_status = weighted(rng, ["matched", "quantity_exception", "price_exception", "missing_receipt"], [86, 4, 6, 4])
        vendor_bills.append({
            "vendor_bill_id": stable_id("VBILL", i), "vendor_id": po["vendor_id"],
            "purchase_order_id": po["purchase_order_id"], "department_id": po["department_id"],
            "owner_employee_id": po["requester_employee_id"],
            "vendor_invoice_number": f"{vendor['vendor_id']}-{bill_date.year}-{i:07d}",
            "bill_date": iso(bill_date), "due_date": iso(bill_date + timedelta(days=terms_days)),
            "amount": money(min(po["committed_amount"], rng.uniform(500, max(1000, po["committed_amount"] * 0.65)))),
            "currency": po["currency"], "bill_status": status,
            "approval_status": "rejected" if status == "rejected" else ("pending" if status in {"draft", "submitted"} else "approved"),
            "match_status": match_status, "spend_category": po["spend_category"],
        })
    ctx.add("vendor_bills", vendor_bills)

    software_vendors = [v for v in vendors if v["category"] in {"software", "cloud", "security", "data"}]
    software_contracts = [c for c in vendor_contracts if vendor_by_id[c["vendor_id"]] in software_vendors]
    if not software_contracts:
        software_contracts = vendor_contracts
    license_count = max(60, round(ctx.profile["employees"] * 0.22))
    licenses = []
    for i in range(1, license_count + 1):
        contract = rng.choice(software_contracts)
        vendor = vendor_by_id[contract["vendor_id"]]
        seats = rng.randint(25, max(50, min(ctx.profile["employees"], 2500)))
        assigned = rng.randint(round(seats * 0.55), seats)
        active = rng.randint(round(assigned * 0.35), assigned)
        licenses.append({
            "license_id": stable_id("LIC", i), "vendor_id": vendor["vendor_id"],
            "vendor_contract_id": contract["vendor_contract_id"],
            "department_id": stable_id("DEP", rng.randint(2, 18), 3),
            "product_name": f"{vendor['vendor_name']} {rng.choice(['Enterprise', 'Cloud', 'Pro', 'Platform', 'Suite'])}",
            "license_type": weighted(rng, ["seat", "usage", "concurrent", "platform"], [63, 13, 9, 15]),
            "seats_purchased": seats, "seats_assigned": assigned, "monthly_active_users": active,
            "monthly_cost": money(rng.uniform(500, 95_000)),
            "renewal_date": iso(max(ctx.as_of_date + timedelta(days=rng.randint(10, 365)), date.fromisoformat(contract["end_date"]))),
            "license_status": weighted(rng, ["active", "pending_renewal", "rationalization_review", "cancelled"], [78, 10, 9, 3]),
            "owner_employee_id": vendor["vendor_manager_employee_id"],
            "single_sign_on_enabled": rng.random() < 0.84,
        })
    ctx.add("software_licenses", licenses)
