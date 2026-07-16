"""Subscription, billing, collection, and churn generators."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from .base_generator import GenerationContext, OPEN_DATE, date_between, iso, money, stable_id, weighted


def generate_revenue(ctx: GenerationContext) -> None:
    rng = ctx.rng
    contracts = [c for c in ctx.rows["contracts"] if date.fromisoformat(c["start_date"]) <= ctx.as_of_date]
    opportunity_lines: dict[str, list[dict]] = defaultdict(list)
    for line in ctx.rows["opportunity_products"]:
        opportunity_lines[line["opportunity_id"]].append(line)
    plan_by_id = {p["plan_id"]: p for p in ctx.rows["subscription_plans"]}

    subscriptions = []
    for i in range(1, ctx.profile["subscriptions"] + 1):
        contract = contracts[(i - 1) % len(contracts)] if i <= len(contracts) else rng.choice(contracts)
        deal_line = rng.choice(opportunity_lines[contract["opportunity_id"]])
        start = date.fromisoformat(contract["start_date"]) + timedelta(days=rng.randint(0, 20))
        contract_end = date.fromisoformat(contract["end_date"])
        if contract_end < ctx.as_of_date:
            status = weighted(rng, ["cancelled", "churned"], [35, 65])
        else:
            status = weighted(rng, ["provisioning", "active", "past_due", "suspended", "paused", "cancelled", "churned"], [2, 83, 5, 2, 2, 3, 3])
        is_ended = status in {"cancelled", "churned"}
        actual_end = min(contract_end, date_between(rng, start + timedelta(days=30), min(ctx.as_of_date, contract_end))) if is_ended else None
        current_mrr = 0.0 if status in {"provisioning", "suspended", "paused", "cancelled", "churned"} else money(deal_line["net_arr"] / 12)
        subscription_id = stable_id("SUB", i)
        subscriptions.append({
            "subscription_id": subscription_id, "customer_id": contract["customer_id"],
            "contract_id": contract["contract_id"], "product_id": deal_line["product_id"],
            "plan_id": deal_line["plan_id"], "subscription_status": status,
            "start_date": iso(start), "end_date": iso(actual_end) if actual_end else OPEN_DATE,
            "seats_purchased": deal_line["quantity"], "billing_cycle": contract["billing_frequency"] if contract["billing_frequency"] != "upfront" else "multi_year",
            "mrr": current_mrr, "arr": money(current_mrr * 12),
            "renewal_date": iso(contract_end + timedelta(days=1)) if not is_ended else OPEN_DATE,
            "auto_renew": contract["auto_renew"], "billing_start_date": iso(start),
            "committed_usage_quantity": rng.randint(0, 2_500_000) if deal_line["product_id"] in {"PROD003", "PROD005", "PROD006"} else 0,
            "end_date_status_reason": "ended_actual_date" if is_ended else "active_open_date_sentinel",
            "renewal_date_status_reason": "ended_no_renewal_sentinel" if is_ended else "contract_renewal_date",
        })
    ctx.add("subscriptions", subscriptions)

    invoices = []
    invoice_lines = []
    invoice_line_number = 0
    invoice_count = ctx.profile["invoices"]
    billable_subscriptions = [s for s in subscriptions if date.fromisoformat(s["billing_start_date"]) <= ctx.as_of_date]
    for i in range(1, invoice_count + 1):
        subscription = billable_subscriptions[(i - 1) % len(billable_subscriptions)] if i <= len(billable_subscriptions) else rng.choice(billable_subscriptions)
        start = date.fromisoformat(subscription["billing_start_date"])
        invoice_date = date_between(rng, start, ctx.as_of_date)
        contract = next(c for c in contracts if c["contract_id"] == subscription["contract_id"])
        due_date = invoice_date + timedelta(days=contract["payment_terms_days"])
        base_amount = max(125.0, subscription["mrr"] if subscription["mrr"] > 0 else plan_by_id[subscription["plan_id"]]["monthly_platform_fee"])
        periods = weighted(rng, [1, 3, 12], [18, 20, 62])
        subtotal = money(base_amount * periods)
        has_credit = rng.random() < 0.06
        credit = money(-subtotal * rng.uniform(0.02, 0.15)) if has_credit else 0.0
        subtotal = money(subtotal + credit)
        tax_rate = weighted(rng, [0.0, 0.05, 0.075, 0.10, 0.20], [34, 12, 16, 22, 16])
        tax = money(max(0, subtotal) * tax_rate)
        amount = money(subtotal + tax)
        age_days = (ctx.as_of_date - due_date).days
        status = "overdue" if age_days > 0 and rng.random() < 0.22 else weighted(rng, ["issued", "partially_paid", "paid", "disputed", "void"], [14, 8, 72, 3, 3])
        balance = 0.0 if status in {"paid", "void"} else (money(amount * rng.uniform(0.15, 0.75)) if status == "partially_paid" else amount)
        invoice_id = stable_id("INV", i)
        invoices.append({
            "invoice_id": invoice_id, "customer_id": subscription["customer_id"],
            "contract_id": subscription["contract_id"], "subscription_id": subscription["subscription_id"],
            "invoice_date": iso(invoice_date), "due_date": iso(due_date),
            "billing_period": invoice_date.strftime("%Y-%m"), "subtotal_amount": subtotal,
            "tax_amount": tax, "amount": amount, "balance_due": balance,
            "invoice_status": status, "currency": contract["currency"],
        })
        service_end = invoice_date + timedelta(days=round(periods * 30.4375) - 1)
        invoice_line_number += 1
        invoice_lines.append({
            "invoice_line_item_id": stable_id("ILINE", invoice_line_number), "invoice_id": invoice_id,
            "subscription_id": subscription["subscription_id"], "product_id": subscription["product_id"],
            "line_type": "subscription", "description": f"Recurring subscription charge for {subscription['product_id']}",
            "service_period_start": iso(invoice_date), "service_period_end": iso(service_end),
            "quantity": subscription["seats_purchased"],
            "unit_price": money((base_amount * periods) / max(1, subscription["seats_purchased"])),
            "discount_amount": 0.0, "line_amount": money(base_amount * periods),
        })
        if has_credit:
            invoice_line_number += 1
            invoice_lines.append({
                "invoice_line_item_id": stable_id("ILINE", invoice_line_number), "invoice_id": invoice_id,
                "subscription_id": subscription["subscription_id"], "product_id": subscription["product_id"],
                "line_type": "credit", "description": "Service credit under enterprise SLA",
                "service_period_start": iso(invoice_date), "service_period_end": iso(service_end),
                "quantity": 1.0, "unit_price": credit, "discount_amount": 0.0, "line_amount": credit,
            })
        if subscription["committed_usage_quantity"] > 0 and rng.random() < 0.28:
            usage_charge = money(rng.uniform(150, 6500))
            invoice_line_number += 1
            invoice_lines.append({
                "invoice_line_item_id": stable_id("ILINE", invoice_line_number), "invoice_id": invoice_id,
                "subscription_id": subscription["subscription_id"], "product_id": subscription["product_id"],
                "line_type": "usage", "description": "Metered usage overage charge",
                "service_period_start": iso(invoice_date), "service_period_end": iso(service_end),
                "quantity": float(rng.randint(1000, 100000)), "unit_price": money(usage_charge / 1000),
                "discount_amount": 0.0, "line_amount": usage_charge,
            })
            # Keep header total and line detail aligned.
            invoices[-1]["subtotal_amount"] = money(invoices[-1]["subtotal_amount"] + usage_charge)
            invoices[-1]["tax_amount"] = money(invoices[-1]["subtotal_amount"] * tax_rate)
            invoices[-1]["amount"] = money(invoices[-1]["subtotal_amount"] + invoices[-1]["tax_amount"])
            if status not in {"paid", "void"}:
                invoices[-1]["balance_due"] = invoices[-1]["amount"]
    ctx.add("invoices", invoices)
    ctx.add("invoice_line_items", invoice_lines)

    payments = []
    paid_by_invoice: dict[str, float] = defaultdict(float)
    payment_count = ctx.profile["payments"]
    payable_invoices = [inv for inv in invoices if inv["invoice_status"] != "void"]
    for i in range(1, payment_count + 1):
        invoice = payable_invoices[(i - 1) % len(payable_invoices)] if i <= len(payable_invoices) else rng.choice(payable_invoices)
        invoice_date = date.fromisoformat(invoice["invoice_date"])
        latest_payment = max(invoice_date, min(ctx.as_of_date, date.fromisoformat(invoice["due_date"]) + timedelta(days=45)))
        payment_date = date_between(rng, invoice_date, latest_payment)
        status = weighted(rng, ["settled", "failed", "reversed", "refunded", "pending"], [85, 6, 2, 3, 4])
        remaining = max(0.0, invoice["amount"] - paid_by_invoice[invoice["invoice_id"]])
        amount_paid = money(min(invoice["amount"], max(1.0, remaining if remaining > 0 else invoice["amount"] * rng.uniform(0.1, 0.5))))
        if status == "settled":
            paid_by_invoice[invoice["invoice_id"]] += amount_paid
        payments.append({
            "payment_id": stable_id("PAY", i), "invoice_id": invoice["invoice_id"],
            "customer_id": invoice["customer_id"], "payment_date": iso(payment_date),
            "amount_paid": amount_paid, "currency": invoice["currency"],
            "payment_method": weighted(rng, ["card", "ACH", "wire", "check", "direct_debit", "credits"], [8, 31, 42, 5, 10, 4]),
            "payment_status": status, "transaction_reference": f"TXN-{ctx.seed}-{i:010d}",
            "failure_reason": rng.choice(["insufficient_funds", "bank_rejected", "expired_method", "processor_timeout"]) if status == "failed" else "not_applicable",
        })
    ctx.add("payments", payments)

    churn_events = []
    for i in range(1, ctx.profile["churn_events"] + 1):
        subscription = rng.choice(subscriptions)
        start = date.fromisoformat(subscription["start_date"])
        event_date = date_between(rng, min(ctx.as_of_date, start + timedelta(days=30)), ctx.as_of_date)
        event_type = weighted(rng, ["churn", "cancellation", "downgrade", "contraction", "non_renewal"], [23, 17, 18, 29, 13])
        baseline_mrr = subscription["mrr"] if subscription["mrr"] > 0 else rng.uniform(500, 25000)
        delta = -money(baseline_mrr if event_type in {"churn", "cancellation", "non_renewal"} else baseline_mrr * rng.uniform(0.1, 0.55))
        reason = weighted(rng, ["budget", "competitor", "missing_feature", "low_usage", "support", "consolidation", "security", "acquisition", "unknown"], [18, 17, 12, 17, 9, 10, 5, 5, 7])
        save_applied = rng.random() < 0.58
        churn_events.append({
            "churn_event_id": stable_id("CHURN", i), "customer_id": subscription["customer_id"],
            "subscription_id": subscription["subscription_id"], "product_id": subscription["product_id"],
            "event_date": iso(event_date), "event_type": event_type, "mrr_delta": delta,
            "arr_delta": money(delta * 12), "reason": reason,
            "competitor": rng.choice(["NimbusOps", "VectorCloud", "StackSphere", "BuildGrid"]) if reason == "competitor" else "not_applicable",
            "save_offer_applied": save_applied,
            "save_offer_outcome": weighted(rng, ["accepted", "rejected"], [32, 68]) if save_applied else "not_offered",
            "competitor_status_reason": "competitor_identified" if reason == "competitor" else "not_competitor_related",
        })
    ctx.add("churn_events", churn_events)
