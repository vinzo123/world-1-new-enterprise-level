"""Corporate structure, workforce, and headcount planning generators."""

from __future__ import annotations

from datetime import date, timedelta

from .base_generator import GenerationContext, OPEN_DATE, date_between, iso, money, stable_id, weighted


FIRST_NAMES = [
    "Aarav", "Aisha", "Akira", "Amara", "Ana", "Arjun", "Bao", "Camila",
    "Chloe", "Daniel", "David", "Diego", "Elena", "Fatima", "Grace", "Hana",
    "Hugo", "Ibrahim", "Isabella", "James", "Jia", "Jonas", "Kavya", "Kenji",
    "Leila", "Liam", "Lucas", "Maya", "Mei", "Mina", "Nadia", "Nikhil",
    "Noah", "Olivia", "Omar", "Priya", "Rafael", "Ravi", "Sofia", "Tariq",
    "Theo", "Valentina", "Wei", "Yara", "Yuki", "Zara",
]
LAST_NAMES = [
    "Ahmed", "Andersson", "Brown", "Chen", "Costa", "Dubois", "Garcia", "Gupta",
    "Hernandez", "Ivanov", "Johnson", "Khan", "Kim", "Kumar", "Lee", "Li",
    "Martin", "Martinez", "Miller", "Nguyen", "Okafor", "Patel", "Rossi", "Sato",
    "Schmidt", "Silva", "Singh", "Smith", "Tanaka", "Taylor", "Wang", "Williams",
]


def generate_corporate(ctx: GenerationContext) -> None:
    rng = ctx.rng
    entity_specs = [
        ("CloudPilot Systems, Inc.", "United States", "USD", "2013-04-18"),
        ("CloudPilot Systems Canada Ltd.", "Canada", "CAD", "2017-02-06"),
        ("CloudPilot Systems UK Ltd.", "United Kingdom", "GBP", "2016-08-22"),
        ("CloudPilot Systems Europe B.V.", "Netherlands", "EUR", "2018-01-15"),
        ("CloudPilot Systems India Pvt. Ltd.", "India", "INR", "2019-06-03"),
        ("CloudPilot Systems Singapore Pte. Ltd.", "Singapore", "SGD", "2020-03-12"),
        ("CloudPilot Systems Australia Pty Ltd.", "Australia", "AUD", "2021-05-24"),
        ("CloudPilot Systems Brazil Ltda.", "Brazil", "BRL", "2022-09-01"),
    ]
    entities = []
    for i, (name, country, currency, incorporated) in enumerate(entity_specs, 1):
        entities.append({
            "legal_entity_id": stable_id("LE", i, 3),
            "legal_entity_name": name,
            "country": country,
            "functional_currency": currency,
            "tax_registration_number": f"TAX-{country[:2].upper()}-{910000 + i * 7919}",
            "entity_status": "active",
            "incorporation_date": incorporated,
        })
    ctx.add("legal_entities", entities)

    office_specs = [
        ("San Francisco HQ", "San Francisco", "United States", "NA", "headquarters", 850, 1),
        ("New York", "New York", "United States", "NA", "regional", 420, 1),
        ("Austin", "Austin", "United States", "NA", "satellite", 300, 1),
        ("Toronto", "Toronto", "Canada", "NA", "regional", 260, 2),
        ("London", "London", "United Kingdom", "EMEA", "regional", 460, 3),
        ("Amsterdam", "Amsterdam", "Netherlands", "EMEA", "regional", 220, 4),
        ("Dublin", "Dublin", "Ireland", "EMEA", "satellite", 180, 4),
        ("Berlin", "Berlin", "Germany", "EMEA", "satellite", 180, 4),
        ("Bengaluru", "Bengaluru", "India", "APAC", "regional", 900, 5),
        ("Pune", "Pune", "India", "APAC", "satellite", 380, 5),
        ("Singapore", "Singapore", "Singapore", "APAC", "regional", 260, 6),
        ("Sydney", "Sydney", "Australia", "APAC", "regional", 220, 7),
        ("Tokyo", "Tokyo", "Japan", "APAC", "satellite", 150, 6),
        ("Sao Paulo", "Sao Paulo", "Brazil", "LATAM", "regional", 210, 8),
        ("Mexico City", "Mexico City", "Mexico", "LATAM", "satellite", 130, 1),
        ("Remote Americas", "Remote", "Global", "NA", "virtual", 0, 1),
        ("Remote EMEA", "Remote", "Global", "EMEA", "virtual", 0, 3),
        ("Remote APAC", "Remote", "Global", "APAC", "virtual", 0, 6),
        ("Remote LATAM", "Remote", "Global", "LATAM", "virtual", 0, 8),
    ]
    offices = []
    for i, (name, city, country, region, kind, capacity, entity_number) in enumerate(office_specs, 1):
        offices.append({
            "office_id": stable_id("OFF", i, 3),
            "legal_entity_id": stable_id("LE", entity_number, 3),
            "office_name": name,
            "city": city,
            "country": country,
            "region": region,
            "office_type": kind,
            "capacity": capacity,
            "office_status": "active",
        })
    ctx.add("office_locations", offices)

    department_specs = [
        ("Executive", "G&A", 1), ("Finance", "G&A", 1), ("People", "G&A", 1),
        ("Legal & Compliance", "G&A", 1), ("Security", "Operations", 1),
        ("Sales", "GTM", 1), ("Marketing", "GTM", 1),
        ("Customer Success", "GTM", 1), ("Support", "Operations", 1),
        ("Professional Services", "Operations", 1), ("Product", "Product", 1),
        ("Engineering", "Engineering", 1), ("Platform Engineering", "Engineering", 12),
        ("Site Reliability", "Engineering", 12), ("Data & AI", "Engineering", 12),
        ("IT", "Operations", 1), ("Procurement", "G&A", 2),
        ("Business Operations", "Operations", 1),
    ]
    departments = []
    for i, (name, group, parent_number) in enumerate(department_specs, 1):
        is_root = i == 1
        departments.append({
            "department_id": stable_id("DEP", i, 3),
            "department_name": name,
            "department_group": group,
            "parent_department_id": stable_id("DEP", i if is_root else parent_number, 3),
            "cost_center_code": f"CC-{1000 + i * 10}",
            "budget_owner_employee_id": stable_id("EMP", i),
            "annual_budget": money(900_000 + i * 430_000 + rng.randint(0, 750_000)),
            "department_status": "active",
            "parent_department_status_reason": "root_self_reference" if is_root else "parent_assigned",
            "budget_owner_status_reason": "active_budget_owner",
        })
    ctx.add("departments", departments)

    role_map = {
        1: ("Chief Executive Officer", "Executive Leadership"),
        2: ("Finance Manager", "Finance"), 3: ("People Operations Manager", "People"),
        4: ("Corporate Counsel", "Legal"), 5: ("Security Engineer", "Security"),
        6: ("Account Executive", "Sales"), 7: ("Growth Marketing Manager", "Marketing"),
        8: ("Customer Success Manager", "Customer Success"), 9: ("Support Engineer", "Support"),
        10: ("Implementation Consultant", "Professional Services"),
        11: ("Product Manager", "Product"), 12: ("Software Engineer", "Engineering"),
        13: ("Platform Engineer", "Engineering"), 14: ("Site Reliability Engineer", "Engineering"),
        15: ("Data Engineer", "Data"), 16: ("IT Systems Engineer", "IT"),
        17: ("Procurement Specialist", "Procurement"), 18: ("Business Operations Analyst", "Operations"),
    }
    department_weights = [2, 5, 5, 4, 5, 15, 8, 10, 9, 6, 10, 28, 10, 7, 8, 5, 3, 5]
    employees = []
    employee_count = ctx.profile["employees"]
    office_ids = [o["office_id"] for o in offices]
    office_by_id = {o["office_id"]: o for o in offices}
    entity_ids = [e["legal_entity_id"] for e in entities]
    for i in range(1, employee_count + 1):
        dep_number = i if i <= len(department_specs) else rng.choices(range(1, 19), weights=department_weights, k=1)[0]
        dep_id = stable_id("DEP", dep_number, 3)
        if i == 1:
            office_id = "OFF001"
        else:
            office_id = rng.choice(office_ids)
        office = office_by_id[office_id]
        role_title, job_family = role_map[dep_number]
        if i <= 18:
            role_title = "Chief Executive Officer" if i == 1 else f"Vice President, {department_specs[dep_number - 1][0]}"
            level = "CEO" if i == 1 else "VP"
        else:
            level = weighted(rng, ["IC1", "IC2", "IC3", "IC4", "IC5", "M1", "M2", "Director"], [4, 10, 25, 24, 12, 10, 9, 6])
            if level.startswith("M") or level == "Director":
                role_title = role_title.replace("Engineer", "Engineering Manager").replace("Specialist", "Manager")
        hire = date_between(rng, date(2013, 5, 1), ctx.as_of_date - timedelta(days=45))
        status = weighted(rng, ["active", "leave", "terminated"], [91, 2, 7])
        termination = OPEN_DATE
        termination_reason = "active_or_leave_open_date_sentinel"
        if status == "terminated":
            end_min = min(hire + timedelta(days=90), ctx.as_of_date)
            termination = iso(date_between(rng, end_min, ctx.as_of_date))
            termination_reason = "terminated_actual_date"
        manager_number = 1 if i <= 18 else max(1, dep_number)
        if i == 1:
            manager_number = 1
        base_salary = 45_000 + {"IC1": 0, "IC2": 12_000, "IC3": 30_000, "IC4": 55_000, "IC5": 90_000, "M1": 65_000, "M2": 95_000, "Director": 145_000, "VP": 220_000, "CEO": 380_000}.get(level, 35_000)
        currency = next(e["functional_currency"] for e in entities if e["legal_entity_id"] == office["legal_entity_id"])
        quota = dep_number == 6 and ("IC" in level or level in {"M1", "M2", "Director"})
        employees.append({
            "employee_id": stable_id("EMP", i),
            "full_name": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            "legal_entity_id": office["legal_entity_id"] if office["legal_entity_id"] in entity_ids else "LE001",
            "department_id": dep_id,
            "office_id": office_id,
            "role_title": role_title,
            "job_family": job_family,
            "job_level": level,
            "office_location": office["office_name"],
            "hire_date": iso(hire),
            "termination_date": termination,
            "employment_status": status,
            "employment_type": weighted(rng, ["full_time", "part_time", "fixed_term", "intern"], [92, 2, 4, 2]),
            "manager_employee_id": stable_id("EMP", manager_number),
            "annual_salary": money(base_salary * rng.uniform(0.86, 1.25)),
            "salary_currency": currency,
            "is_quota_carrying": quota,
            "annual_quota": money(rng.uniform(650_000, 1_800_000)) if quota else 0.0,
            "manager_status_reason": "root_self_reference" if i == 1 else "manager_assigned",
            "termination_status_reason": termination_reason,
        })
    ctx.add("employees", employees)

    requisitions = []
    for i in range(1, ctx.profile["headcount_requisitions"] + 1):
        dep_number = rng.choices(range(2, 19), weights=department_weights[1:], k=1)[0]
        status = weighted(rng, ["approved", "recruiting", "filled", "frozen", "cancelled"], [16, 34, 35, 9, 6])
        created = date_between(rng, date(2025, 1, 1), ctx.as_of_date - timedelta(days=14))
        target = created + timedelta(days=rng.randint(30, 150))
        filled = status == "filled"
        filled_emp = stable_id("EMP", rng.randint(1, employee_count)) if filled else "EMP000001"
        requisitions.append({
            "requisition_id": stable_id("REQ", i),
            "department_id": stable_id("DEP", dep_number, 3),
            "hiring_manager_employee_id": stable_id("EMP", dep_number),
            "office_id": rng.choice(office_ids),
            "role_title": role_map[dep_number][0],
            "job_level": weighted(rng, ["IC2", "IC3", "IC4", "IC5", "M1", "M2"], [12, 32, 28, 12, 10, 6]),
            "requisition_status": status,
            "open_date": iso(created if status not in {"frozen", "cancelled"} else created + timedelta(days=7)),
            "target_start_date": iso(target),
            "filled_by_employee_id": filled_emp,
            "budgeted_salary": money(rng.uniform(65_000, 210_000)),
            "filled_status_reason": "filled_employee_assigned" if filled else "not_filled_system_placeholder",
        })
    ctx.add("headcount_requisitions", requisitions)
