"""Enterprise business-rule and cross-table consistency validation."""

from __future__ import annotations

from collections import defaultdict

from .common import (
    OPEN_DATE_TEXT,
    Dataset,
    ValidationResult,
    actual_date,
    close_enough,
    make_result,
    parse_date,
    parse_number,
)


def validate(dataset: Dataset, issue_limit: int = 1000) -> list[ValidationResult]:
    results: list[ValidationResult] = [
        _customer_before_subscription(dataset, issue_limit),
        _subscription_before_invoice(dataset, issue_limit),
        _invoice_before_payment(dataset, issue_limit),
        _contract_before_renewal(dataset, issue_limit),
        _vendor_contract_before_renewal(dataset, issue_limit),
        make_result(
            "business.employee_hire_before_performance_review",
            "business_rules",
            "Employee hire date precedes each performance review.",
            "employees",
            issue_limit,
            severity="warning",
        ).skip("Not applicable: the Phase 2 schema has no performance-review table or review-date column."),
        _ticket_creation_before_resolution(dataset, issue_limit),
        _security_incident_before_remediation(dataset, issue_limit),
        _usage_during_active_subscription(dataset, issue_limit),
        _invoice_line_reconciliation(dataset, issue_limit),
        _payment_caps(dataset, issue_limit),
        _subscription_consistency(dataset, issue_limit),
        _invoice_consistency(dataset, issue_limit),
        _payment_consistency(dataset, issue_limit),
        _ticket_consistency(dataset, issue_limit),
        _usage_consistency(dataset, issue_limit),
        _churn_consistency(dataset, issue_limit),
        _invoice_header_math(dataset, issue_limit),
        _subscription_arr(dataset, issue_limit),
        _procurement_consistency(dataset, issue_limit),
        _software_seats(dataset, issue_limit),
        _explicit_cross_table_relationships(dataset, issue_limit),
    ]
    return [result.finalize() for result in results]


def _customer_before_subscription(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.customer_signup_before_subscription", "business_rules",
        "Customer signup date is on or before subscription start date.", "subscriptions", limit,
    )
    customers = dataset.index("customers", "customer_id")
    for ordinal, row in enumerate(dataset.rows("subscriptions"), start=1):
        customer = customers.get(row.get("customer_id", ""))
        result.checked += 1
        signup = parse_date(customer.get("signup_date")) if customer else None
        start = parse_date(row.get("start_date"))
        if customer and signup and start and signup > start:
            result.fail(row_id=dataset.row_id("subscriptions", row, ordinal), column="start_date", value=row.get("start_date"), message=f"Subscription starts before customer signup {customer['signup_date']}.")
    return result


def _subscription_before_invoice(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.subscription_before_invoice", "business_rules",
        "Subscription billing start is on or before invoice date.", "invoices", limit,
    )
    subscriptions = dataset.index("subscriptions", "subscription_id")
    for ordinal, row in enumerate(dataset.rows("invoices"), start=1):
        subscription = subscriptions.get(row.get("subscription_id", ""))
        result.checked += 1
        start = parse_date(subscription.get("billing_start_date")) if subscription else None
        invoice_date = parse_date(row.get("invoice_date"))
        if subscription and start and invoice_date and start > invoice_date:
            result.fail(row_id=dataset.row_id("invoices", row, ordinal), column="invoice_date", value=row.get("invoice_date"), message=f"Invoice predates subscription billing start {subscription['billing_start_date']}.")
    return result


def _invoice_before_payment(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.invoice_before_payment", "business_rules",
        "Invoice date is on or before payment date.", "payments", limit,
    )
    invoices = dataset.index("invoices", "invoice_id")
    for ordinal, row in enumerate(dataset.rows("payments"), start=1):
        invoice = invoices.get(row.get("invoice_id", ""))
        result.checked += 1
        invoice_date = parse_date(invoice.get("invoice_date")) if invoice else None
        payment_date = parse_date(row.get("payment_date"))
        if invoice and invoice_date and payment_date and invoice_date > payment_date:
            result.fail(row_id=dataset.row_id("payments", row, ordinal), column="payment_date", value=row.get("payment_date"), message=f"Payment predates invoice {invoice['invoice_date']}.")
    return result


def _contract_before_renewal(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.contract_before_renewal", "business_rules",
        "Executed customer contract predates each non-sentinel subscription renewal date.", "subscriptions", limit,
    )
    contracts = dataset.index("contracts", "contract_id")
    for ordinal, row in enumerate(dataset.rows("subscriptions"), start=1):
        renewal = actual_date(row.get("renewal_date"))
        if renewal is None:
            continue
        contract = contracts.get(row.get("contract_id", ""))
        result.checked += 1
        signature = parse_date(contract.get("signature_date")) if contract else None
        if contract and signature and signature > renewal:
            result.fail(row_id=dataset.row_id("subscriptions", row, ordinal), column="renewal_date", value=row.get("renewal_date"), message=f"Renewal predates contract signature {contract['signature_date']}.")
    return result


def _vendor_contract_before_renewal(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.vendor_contract_before_renewal", "business_rules",
        "Vendor contract starts before its software-license renewal date.", "software_licenses", limit,
    )
    contracts = dataset.index("vendor_contracts", "vendor_contract_id")
    for ordinal, row in enumerate(dataset.rows("software_licenses"), start=1):
        contract = contracts.get(row.get("vendor_contract_id", ""))
        result.checked += 1
        start = parse_date(contract.get("start_date")) if contract else None
        renewal = parse_date(row.get("renewal_date"))
        if contract and start and renewal and start > renewal:
            result.fail(row_id=dataset.row_id("software_licenses", row, ordinal), column="renewal_date", value=row.get("renewal_date"), message=f"License renewal predates vendor contract start {contract['start_date']}.")
    return result


def _ticket_creation_before_resolution(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.ticket_creation_before_resolution", "business_rules",
        "Ticket creation date precedes first response and any actual closure.", "support_tickets", limit,
    )
    for ordinal, row in enumerate(dataset.rows("support_tickets"), start=1):
        result.checked += 1
        created = parse_date(row.get("created_date"))
        response = parse_date(row.get("first_response_date"))
        closed = actual_date(row.get("closed_date"))
        if created and ((response and response < created) or (closed and closed < created)):
            result.fail(row_id=dataset.row_id("support_tickets", row, ordinal), column="created_date,first_response_date,closed_date", value=f"{row.get('created_date')},{row.get('first_response_date')},{row.get('closed_date')}", message="Ticket response or closure predates creation.")
    return result


def _security_incident_before_remediation(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.security_incident_before_remediation", "business_rules",
        "Security incident starts before the assigned systemic remediation project.", "production_incidents", limit,
    )
    projects = dataset.index("engineering_projects", "engineering_project_id")
    for ordinal, row in enumerate(dataset.rows("production_incidents"), start=1):
        if row.get("root_cause_category") != "security":
            continue
        if row.get("remediation_status_reason") != "systemic_remediation_project_assigned":
            continue
        result.checked += 1
        project = projects.get(row.get("remediation_project_id", ""))
        incident_date = parse_date(row.get("started_date"))
        remediation_date = parse_date(project.get("start_date")) if project else None
        if project and incident_date and remediation_date and remediation_date < incident_date:
            result.fail(row_id=dataset.row_id("production_incidents", row, ordinal), column="remediation_project_id", value=row.get("remediation_project_id"), message=f"Remediation project started {project['start_date']} before incident {row['started_date']}.")
    if result.checked == 0:
        result.skip("No security incidents with systemic remediation assignments were present.")
    return result


def _usage_during_active_subscription(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.usage_only_for_active_subscription", "business_rules",
        "Usage event occurs within the referenced subscription's active date interval.", "usage_events", limit,
    )
    subscriptions = dataset.index("subscriptions", "subscription_id")
    for ordinal, row in enumerate(dataset.rows("usage_events"), start=1):
        subscription = subscriptions.get(row.get("subscription_id", ""))
        result.checked += 1
        event_date = parse_date(row.get("event_date"))
        start = parse_date(subscription.get("start_date")) if subscription else None
        end = actual_date(subscription.get("end_date")) if subscription else None
        if subscription and event_date and start and (event_date < start or (end and event_date > end)):
            result.fail(row_id=dataset.row_id("usage_events", row, ordinal), column="event_date", value=row.get("event_date"), message=f"Usage lies outside subscription interval {subscription['start_date']}..{subscription['end_date']}.")
    return result


def _invoice_line_reconciliation(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.invoice_line_reconciliation", "business_rules",
        "Invoice subtotal equals the sum of its line-item amounts within currency rounding tolerance.", "invoices", limit,
    )
    line_totals: defaultdict[str, float] = defaultdict(float)
    line_counts: defaultdict[str, int] = defaultdict(int)
    for line in dataset.rows("invoice_line_items"):
        amount = parse_number(line.get("line_amount"))
        if amount is not None:
            line_totals[line.get("invoice_id", "")] += amount
            line_counts[line.get("invoice_id", "")] += 1
    for ordinal, row in enumerate(dataset.rows("invoices"), start=1):
        result.checked += 1
        invoice_id = row.get("invoice_id", "")
        subtotal = parse_number(row.get("subtotal_amount"))
        total = line_totals[invoice_id]
        if line_counts[invoice_id] == 0 or subtotal is None or not close_enough(subtotal, total):
            result.fail(row_id=dataset.row_id("invoices", row, ordinal), column="subtotal_amount", value=row.get("subtotal_amount"), message=f"Line count={line_counts[invoice_id]}, line total={total:.2f}.")
    return result


def _payment_caps(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.payment_not_over_invoice", "business_rules",
        "Individual payments and aggregate settled payments do not exceed invoice amount.", "payments", limit,
    )
    invoices = dataset.index("invoices", "invoice_id")
    settled: defaultdict[str, float] = defaultdict(float)
    for ordinal, row in enumerate(dataset.rows("payments"), start=1):
        result.checked += 1
        invoice_id = row.get("invoice_id", "")
        invoice = invoices.get(invoice_id)
        paid = parse_number(row.get("amount_paid"))
        invoice_amount = parse_number(invoice.get("amount")) if invoice else None
        if invoice and paid is not None and invoice_amount is not None and paid > invoice_amount + 0.02:
            result.fail(row_id=dataset.row_id("payments", row, ordinal), column="amount_paid", value=paid, message=f"Payment exceeds invoice amount {invoice_amount:.2f}.")
        if row.get("payment_status") == "settled" and paid is not None:
            settled[invoice_id] += paid
    for invoice_id, total in settled.items():
        invoice = invoices.get(invoice_id)
        amount = parse_number(invoice.get("amount")) if invoice else None
        if amount is not None and total > amount + 0.02:
            result.fail(row_id=invoice_id, column="amount_paid", value=f"{total:.2f}", message=f"Aggregate settled payments exceed invoice amount {amount:.2f}.")
    return result


def _subscription_consistency(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "cross.subscription_consistency", "cross_table",
        "Subscription customer and product agree with its contract and plan.", "subscriptions", limit,
    )
    contracts = dataset.index("contracts", "contract_id")
    plans = dataset.index("subscription_plans", "plan_id")
    for ordinal, row in enumerate(dataset.rows("subscriptions"), start=1):
        result.checked += 1
        contract = contracts.get(row.get("contract_id", ""))
        plan = plans.get(row.get("plan_id", ""))
        if contract and contract.get("customer_id") != row.get("customer_id"):
            result.fail(row_id=dataset.row_id("subscriptions", row, ordinal), column="customer_id", value=row.get("customer_id"), message="Subscription customer differs from contract customer.")
        if plan and plan.get("product_id") != row.get("product_id"):
            result.fail(row_id=dataset.row_id("subscriptions", row, ordinal), column="product_id", value=row.get("product_id"), message="Subscription product differs from plan product.")
    return result


def _invoice_consistency(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "cross.invoice_consistency", "cross_table",
        "Invoice customer and contract agree with its subscription.", "invoices", limit,
    )
    subscriptions = dataset.index("subscriptions", "subscription_id")
    for ordinal, row in enumerate(dataset.rows("invoices"), start=1):
        result.checked += 1
        subscription = subscriptions.get(row.get("subscription_id", ""))
        if subscription and (subscription.get("customer_id") != row.get("customer_id") or subscription.get("contract_id") != row.get("contract_id")):
            result.fail(row_id=dataset.row_id("invoices", row, ordinal), column="customer_id,contract_id", value=f"{row.get('customer_id')},{row.get('contract_id')}", message="Invoice customer or contract differs from subscription.")
    return result


def _payment_consistency(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "cross.payment_consistency", "cross_table",
        "Payment customer and currency agree with its invoice.", "payments", limit,
    )
    invoices = dataset.index("invoices", "invoice_id")
    for ordinal, row in enumerate(dataset.rows("payments"), start=1):
        result.checked += 1
        invoice = invoices.get(row.get("invoice_id", ""))
        if invoice and (invoice.get("customer_id") != row.get("customer_id") or invoice.get("currency") != row.get("currency")):
            result.fail(row_id=dataset.row_id("payments", row, ordinal), column="customer_id,currency", value=f"{row.get('customer_id')},{row.get('currency')}", message="Payment customer or currency differs from invoice.")
    return result


def _ticket_consistency(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "cross.ticket_consistency", "cross_table",
        "Support ticket customer and product agree with its subscription.", "support_tickets", limit,
    )
    subscriptions = dataset.index("subscriptions", "subscription_id")
    for ordinal, row in enumerate(dataset.rows("support_tickets"), start=1):
        result.checked += 1
        subscription = subscriptions.get(row.get("subscription_id", ""))
        if subscription and (subscription.get("customer_id") != row.get("customer_id") or subscription.get("product_id") != row.get("product_id")):
            result.fail(row_id=dataset.row_id("support_tickets", row, ordinal), column="customer_id,product_id", value=f"{row.get('customer_id')},{row.get('product_id')}", message="Ticket customer or product differs from subscription.")
    return result


def _usage_consistency(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "cross.usage_consistency", "cross_table",
        "Usage customer and product agree with subscription; feature belongs to the same product.", "usage_events", limit,
    )
    subscriptions = dataset.index("subscriptions", "subscription_id")
    features = dataset.index("product_features", "feature_id")
    for ordinal, row in enumerate(dataset.rows("usage_events"), start=1):
        result.checked += 1
        subscription = subscriptions.get(row.get("subscription_id", ""))
        feature = features.get(row.get("feature_id", ""))
        invalid = subscription and (subscription.get("customer_id") != row.get("customer_id") or subscription.get("product_id") != row.get("product_id"))
        invalid = invalid or (feature and feature.get("product_id") != row.get("product_id"))
        active = parse_number(row.get("active_users"))
        seats = parse_number(row.get("seats_purchased_snapshot"))
        invalid = invalid or (active is not None and seats is not None and active > seats)
        if invalid:
            result.fail(row_id=dataset.row_id("usage_events", row, ordinal), column="customer_id,product_id,feature_id,active_users", value=f"{row.get('customer_id')},{row.get('product_id')},{row.get('feature_id')},{row.get('active_users')}", message="Usage relationship or seat snapshot is inconsistent.")
    return result


def _churn_consistency(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "cross.churn_consistency", "cross_table",
        "Churn customer and product agree with subscription and revenue deltas are non-positive and annualized.", "churn_events", limit,
    )
    subscriptions = dataset.index("subscriptions", "subscription_id")
    for ordinal, row in enumerate(dataset.rows("churn_events"), start=1):
        result.checked += 1
        subscription = subscriptions.get(row.get("subscription_id", ""))
        mrr = parse_number(row.get("mrr_delta"))
        arr = parse_number(row.get("arr_delta"))
        invalid = subscription and (subscription.get("customer_id") != row.get("customer_id") or subscription.get("product_id") != row.get("product_id"))
        invalid = invalid or (mrr is not None and mrr > 0) or (arr is not None and arr > 0)
        invalid = invalid or (mrr is not None and arr is not None and not close_enough(arr, mrr * 12))
        if invalid:
            result.fail(row_id=dataset.row_id("churn_events", row, ordinal), column="customer_id,product_id,mrr_delta,arr_delta", value=f"{row.get('customer_id')},{row.get('product_id')},{row.get('mrr_delta')},{row.get('arr_delta')}", message="Churn relationship or revenue delta is inconsistent.")
    return result


def _invoice_header_math(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.invoice_header_math", "business_rules",
        "Invoice amount equals subtotal plus tax and balance is within zero and amount.", "invoices", limit,
    )
    for ordinal, row in enumerate(dataset.rows("invoices"), start=1):
        result.checked += 1
        subtotal = parse_number(row.get("subtotal_amount"))
        tax = parse_number(row.get("tax_amount"))
        amount = parse_number(row.get("amount"))
        balance = parse_number(row.get("balance_due"))
        invalid = None in {subtotal, tax, amount, balance}
        if not invalid:
            invalid = not close_enough(amount, subtotal + tax) or balance < 0 or balance > amount + 0.02
        if invalid:
            result.fail(row_id=dataset.row_id("invoices", row, ordinal), column="subtotal_amount,tax_amount,amount,balance_due", value=f"{subtotal},{tax},{amount},{balance}", message="Invoice header amounts do not reconcile.")
    return result


def _subscription_arr(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.subscription_arr", "business_rules",
        "Subscription ARR equals MRR multiplied by 12; non-revenue statuses carry zero revenue.", "subscriptions", limit,
    )
    non_revenue = {"provisioning", "suspended", "paused", "cancelled", "churned"}
    for ordinal, row in enumerate(dataset.rows("subscriptions"), start=1):
        result.checked += 1
        mrr = parse_number(row.get("mrr"))
        arr = parse_number(row.get("arr"))
        invalid = mrr is not None and arr is not None and not close_enough(arr, mrr * 12)
        invalid = invalid or (row.get("subscription_status") in non_revenue and (abs(mrr or 0) > 0.02 or abs(arr or 0) > 0.02))
        if invalid:
            result.fail(row_id=dataset.row_id("subscriptions", row, ordinal), column="mrr,arr", value=f"{row.get('mrr')},{row.get('arr')}", message="Subscription MRR/ARR is inconsistent with status.")
    return result


def _procurement_consistency(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "cross.procurement_consistency", "cross_table",
        "Purchase-order billing is capped and vendor bills match purchase-order vendor and department.", "purchase_orders,vendor_bills", limit,
    )
    purchase_orders = dataset.index("purchase_orders", "purchase_order_id")
    for ordinal, row in enumerate(dataset.rows("purchase_orders"), start=1):
        result.checked += 1
        committed = parse_number(row.get("committed_amount"))
        billed = parse_number(row.get("billed_amount"))
        if committed is not None and billed is not None and billed > committed + 0.02:
            result.fail(row_id=dataset.row_id("purchase_orders", row, ordinal), table="purchase_orders", column="billed_amount", value=billed, message=f"Billed amount exceeds committed amount {committed:.2f}.")
    for ordinal, row in enumerate(dataset.rows("vendor_bills"), start=1):
        result.checked += 1
        po = purchase_orders.get(row.get("purchase_order_id", ""))
        if po and (po.get("vendor_id") != row.get("vendor_id") or po.get("department_id") != row.get("department_id") or po.get("spend_category") != row.get("spend_category")):
            result.fail(row_id=dataset.row_id("vendor_bills", row, ordinal), table="vendor_bills", column="vendor_id,department_id,spend_category", value=f"{row.get('vendor_id')},{row.get('department_id')},{row.get('spend_category')}", message="Vendor bill differs from its purchase order.")
    return result


def _software_seats(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "business.software_license_seats", "business_rules",
        "Assigned seats and monthly active users do not exceed purchased software seats.", "software_licenses", limit,
    )
    for ordinal, row in enumerate(dataset.rows("software_licenses"), start=1):
        result.checked += 1
        purchased = parse_number(row.get("seats_purchased"))
        assigned = parse_number(row.get("seats_assigned"))
        active = parse_number(row.get("monthly_active_users"))
        if None not in {purchased, assigned, active} and (assigned > purchased or active > purchased):
            result.fail(row_id=dataset.row_id("software_licenses", row, ordinal), column="seats_purchased,seats_assigned,monthly_active_users", value=f"{purchased},{assigned},{active}", message="License seat utilization exceeds purchased seats.")
    return result


def _explicit_cross_table_relationships(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "cross.required_relationships", "cross_table",
        "Customers have parent organizations, employees have departments, invoices have subscriptions, payments have invoices, and tickets have customers.",
        "multiple", limit,
    )
    specs = [
        ("customers", "parent_customer_id", "customers", "customer_id"),
        ("employees", "department_id", "departments", "department_id"),
        ("invoices", "subscription_id", "subscriptions", "subscription_id"),
        ("payments", "invoice_id", "invoices", "invoice_id"),
        ("support_tickets", "customer_id", "customers", "customer_id"),
    ]
    for table, column, parent_table, parent_column in specs:
        parents = dataset.index(parent_table, parent_column)
        for ordinal, row in enumerate(dataset.rows(table), start=1):
            result.checked += 1
            if row.get(column, "") not in parents:
                result.fail(row_id=dataset.row_id(table, row, ordinal), table=table, column=column, value=row.get(column), message=f"Missing required {parent_table} relationship.")
    return result
