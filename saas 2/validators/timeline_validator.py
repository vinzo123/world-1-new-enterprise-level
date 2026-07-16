"""Chronological consistency validation within and across tables."""

from __future__ import annotations

from .common import Dataset, ValidationResult, actual_date, make_result, parse_date


def validate(dataset: Dataset, issue_limit: int = 1000) -> list[ValidationResult]:
    results: list[ValidationResult] = []
    within_specs = [
        ("employees", "hire_date", "termination_date", True),
        ("headcount_requisitions", "open_date", "target_start_date", False),
        ("subscription_plans", "effective_start_date", "effective_end_date", False),
        ("sales_opportunities", "created_date", "close_date", True),
        ("contracts", "signature_date", "start_date", False),
        ("contracts", "start_date", "end_date", False),
        ("subscriptions", "start_date", "billing_start_date", False),
        ("subscriptions", "start_date", "end_date", True),
        ("subscriptions", "start_date", "renewal_date", True),
        ("invoices", "invoice_date", "due_date", False),
        ("invoice_line_items", "service_period_start", "service_period_end", False),
        ("implementation_projects", "kickoff_date", "target_go_live_date", False),
        ("implementation_projects", "kickoff_date", "actual_go_live_date", True),
        ("customer_success_engagements", "scheduled_date", "completed_date", True),
        ("engineering_projects", "start_date", "target_release_date", False),
        ("engineering_projects", "start_date", "completion_date", True),
        ("production_incidents", "started_date", "resolved_date", True),
        ("vendor_contracts", "start_date", "end_date", False),
        ("vendor_contracts", "start_date", "next_review_date", False),
        ("purchase_orders", "order_date", "service_start_date", False),
        ("purchase_orders", "service_start_date", "service_end_date", False),
        ("vendor_bills", "bill_date", "due_date", False),
    ]
    for table, earlier, later, sentinel_aware in within_specs:
        results.append(_within_table(dataset, table, earlier, later, sentinel_aware, issue_limit))
    results.extend(
        [
            _opportunity_after_signup(dataset, issue_limit),
            _contract_after_opportunity(dataset, issue_limit),
            _line_service_after_invoice(dataset, issue_limit),
            _usage_after_launch(dataset, issue_limit),
            _churn_within_subscription(dataset, issue_limit),
            _vendor_bill_after_order(dataset, issue_limit),
            _filled_employee_after_requisition(dataset, issue_limit),
            _employee_assignments_after_hire(dataset, issue_limit),
        ]
    )
    return [result.finalize() for result in results]


def _within_table(
    dataset: Dataset,
    table: str,
    earlier_column: str,
    later_column: str,
    sentinel_aware: bool,
    limit: int,
) -> ValidationResult:
    result = make_result(
        f"timeline.{table}.{earlier_column}_before_{later_column}",
        "timeline",
        f"{table}.{earlier_column} is on or before {later_column}.",
        table,
        limit,
    )
    for ordinal, row in enumerate(dataset.rows(table), start=1):
        earlier = parse_date(row.get(earlier_column))
        later = actual_date(row.get(later_column)) if sentinel_aware else parse_date(row.get(later_column))
        if later is None and sentinel_aware:
            continue
        result.checked += 1
        if earlier and later and earlier > later:
            result.fail(
                row_id=dataset.row_id(table, row, ordinal),
                column=f"{earlier_column},{later_column}",
                value=f"{row.get(earlier_column)},{row.get(later_column)}",
                message=f"{earlier_column} occurs after {later_column}.",
            )
    return result


def _opportunity_after_signup(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "timeline.opportunity_after_customer_signup", "timeline",
        "Sales opportunity creation is on or after customer signup.", "sales_opportunities", limit,
    )
    customers = dataset.index("customers", "customer_id")
    for ordinal, row in enumerate(dataset.rows("sales_opportunities"), start=1):
        result.checked += 1
        customer = customers.get(row.get("customer_id", ""))
        signup = parse_date(customer.get("signup_date")) if customer else None
        created = parse_date(row.get("created_date"))
        if customer and signup and created and created < signup:
            result.fail(row_id=dataset.row_id("sales_opportunities", row, ordinal), column="created_date", value=row.get("created_date"), message=f"Opportunity predates signup {customer['signup_date']}.")
    return result


def _contract_after_opportunity(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "timeline.contract_after_opportunity", "timeline",
        "Contract signature is on or after opportunity creation and close when close is actual.", "contracts", limit,
    )
    opportunities = dataset.index("sales_opportunities", "opportunity_id")
    for ordinal, row in enumerate(dataset.rows("contracts"), start=1):
        result.checked += 1
        opportunity = opportunities.get(row.get("opportunity_id", ""))
        signature = parse_date(row.get("signature_date"))
        created = parse_date(opportunity.get("created_date")) if opportunity else None
        closed = actual_date(opportunity.get("close_date")) if opportunity else None
        if opportunity and signature and ((created and signature < created) or (closed and signature < closed)):
            result.fail(row_id=dataset.row_id("contracts", row, ordinal), column="signature_date", value=row.get("signature_date"), message=f"Contract signature predates opportunity lifecycle {opportunity.get('created_date')}..{opportunity.get('close_date')}.")
    return result


def _line_service_after_invoice(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "timeline.invoice_line_service_after_invoice", "timeline",
        "Invoice-line service period starts on or after invoice date.", "invoice_line_items", limit,
    )
    invoices = dataset.index("invoices", "invoice_id")
    for ordinal, row in enumerate(dataset.rows("invoice_line_items"), start=1):
        result.checked += 1
        invoice = invoices.get(row.get("invoice_id", ""))
        invoice_date = parse_date(invoice.get("invoice_date")) if invoice else None
        service_start = parse_date(row.get("service_period_start"))
        if invoice and invoice_date and service_start and service_start < invoice_date:
            result.fail(row_id=dataset.row_id("invoice_line_items", row, ordinal), column="service_period_start", value=row.get("service_period_start"), message=f"Service starts before invoice date {invoice['invoice_date']}.")
    return result


def _usage_after_launch(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "timeline.usage_after_product_feature_launch", "timeline",
        "Usage event occurs on or after product and feature launch dates.", "usage_events", limit,
    )
    products = dataset.index("products", "product_id")
    features = dataset.index("product_features", "feature_id")
    for ordinal, row in enumerate(dataset.rows("usage_events"), start=1):
        result.checked += 1
        product = products.get(row.get("product_id", ""))
        feature = features.get(row.get("feature_id", ""))
        event_date = parse_date(row.get("event_date"))
        product_launch = parse_date(product.get("launch_date")) if product else None
        feature_launch = parse_date(feature.get("launch_date")) if feature else None
        if event_date and ((product_launch and event_date < product_launch) or (feature_launch and event_date < feature_launch)):
            result.fail(row_id=dataset.row_id("usage_events", row, ordinal), column="event_date", value=row.get("event_date"), message=f"Usage predates product/feature launch ({product.get('launch_date') if product else '?'}/{feature.get('launch_date') if feature else '?'}).")
    return result


def _churn_within_subscription(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "timeline.churn_within_subscription", "timeline",
        "Churn event falls within the referenced subscription interval.", "churn_events", limit,
    )
    subscriptions = dataset.index("subscriptions", "subscription_id")
    for ordinal, row in enumerate(dataset.rows("churn_events"), start=1):
        result.checked += 1
        subscription = subscriptions.get(row.get("subscription_id", ""))
        event = parse_date(row.get("event_date"))
        start = parse_date(subscription.get("start_date")) if subscription else None
        end = actual_date(subscription.get("end_date")) if subscription else None
        if subscription and event and start and (event < start or (end and event > end)):
            result.fail(row_id=dataset.row_id("churn_events", row, ordinal), column="event_date", value=row.get("event_date"), message=f"Churn lies outside subscription {subscription['start_date']}..{subscription['end_date']}.")
    return result


def _vendor_bill_after_order(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "timeline.vendor_bill_after_order", "timeline",
        "Vendor bill date is on or after purchase-order date.", "vendor_bills", limit,
    )
    orders = dataset.index("purchase_orders", "purchase_order_id")
    for ordinal, row in enumerate(dataset.rows("vendor_bills"), start=1):
        result.checked += 1
        order = orders.get(row.get("purchase_order_id", ""))
        order_date = parse_date(order.get("order_date")) if order else None
        bill_date = parse_date(row.get("bill_date"))
        if order and order_date and bill_date and bill_date < order_date:
            result.fail(row_id=dataset.row_id("vendor_bills", row, ordinal), column="bill_date", value=row.get("bill_date"), message=f"Bill predates purchase order {order['order_date']}.")
    return result


def _filled_employee_after_requisition(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "timeline.requisition_before_employee_hire", "timeline",
        "A filled employee's hire date is on or after requisition open date.", "headcount_requisitions", limit,
    )
    employees = dataset.index("employees", "employee_id")
    for ordinal, row in enumerate(dataset.rows("headcount_requisitions"), start=1):
        if row.get("requisition_status") != "filled":
            continue
        result.checked += 1
        employee = employees.get(row.get("filled_by_employee_id", ""))
        opened = parse_date(row.get("open_date"))
        hired = parse_date(employee.get("hire_date")) if employee else None
        if employee and opened and hired and hired < opened:
            result.fail(row_id=dataset.row_id("headcount_requisitions", row, ordinal), column="filled_by_employee_id", value=row.get("filled_by_employee_id"), message=f"Filled employee was hired {employee['hire_date']} before requisition opened {row['open_date']}.")
    return result


def _employee_assignments_after_hire(dataset: Dataset, limit: int) -> ValidationResult:
    result = make_result(
        "timeline.employee_assignment_after_hire", "timeline",
        "Employee owners and assignees are hired by the dated business event they own.", "multiple", limit,
        severity="warning",
    )
    employees = dataset.index("employees", "employee_id")
    specs = [
        ("sales_opportunities", "owner_employee_id", "created_date"),
        ("contracts", "internal_owner_employee_id", "signature_date"),
        ("support_tickets", "assigned_employee_id", "created_date"),
        ("engineering_projects", "project_owner_employee_id", "start_date"),
        ("production_incidents", "incident_commander_employee_id", "started_date"),
        ("vendor_contracts", "owner_employee_id", "start_date"),
        ("purchase_orders", "requester_employee_id", "order_date"),
    ]
    for table, employee_column, event_column in specs:
        for ordinal, row in enumerate(dataset.rows(table), start=1):
            result.checked += 1
            employee = employees.get(row.get(employee_column, ""))
            hired = parse_date(employee.get("hire_date")) if employee else None
            event = parse_date(row.get(event_column))
            if employee and hired and event and hired > event:
                result.fail(row_id=dataset.row_id(table, row, ordinal), table=table, column=employee_column, value=row.get(employee_column), message=f"Employee hire {employee['hire_date']} is after event {row[event_column]}.", severity="warning")
    return result
