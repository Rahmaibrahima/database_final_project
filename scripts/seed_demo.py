"""Seed demo data — branches, PMs, customers, projects, POs, activities, invoices, collections.

Usage:  python -m scripts.seed_demo
"""
import random
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import text

from app.core.logging import configure_logging, get_logger
from app.core.security import hash_password
from app.db.session import SessionLocal, engine

log = get_logger(__name__)

random.seed(42)


def run():
    db = SessionLocal()
    try:
        # ─── Branches (one per country already seeded) ────
        countries = db.execute(text("SELECT id, iso_code, name FROM country")).all()
        if not countries:
            log.error("No countries found. Run init_db first.")
            return

        branch_rows = []
        for c in countries:
            branch_rows.append({
                "id": str(uuid4()),
                "country_id": str(c[0]),
                "name": f"{c[2]} Operations",
                "code": f"{c[1]}-01",
                "city": "Capital",
                "manager_name": f"MD - {c[2]}",
            })
        db.execute(
            text("""
                INSERT INTO branch (id, country_id, name, code, city, manager_name)
                VALUES (:id, :country_id, :name, :code, :city, :manager_name)
                ON CONFLICT (code) DO NOTHING
            """),
            branch_rows,
        )
        log.info("Branches: %d", len(branch_rows))

        # Fetch branch IDs back
        branches = db.execute(text("SELECT id, code FROM branch")).all()

        # ─── PMs ──────────────────────────────────────────
        pm_names = [
            "Karim El-Nabawy", "Rafaa Younes", "Ahmed Fadel", "Sarah Okello",
            "Joseph Mwangi", "Aisha Mahmoud", "David Tembo", "Fatima Hassan",
        ]
        pm_rows = []
        for i, b in enumerate(branches):
            name = pm_names[i % len(pm_names)]
            pm_rows.append({
                "id": str(uuid4()),
                "branch_id": str(b[0]),
                "employee_id": f"PM-{b[1]}-{i:03d}",
                "full_name": name,
                "email": f"{name.lower().replace(' ', '.')}+{b[1]}@afrotel.local",
                "performance_score": round(random.uniform(65, 95), 2),
                "on_time_delivery_rate": round(random.uniform(70, 95), 2),
                "collection_efficiency": round(random.uniform(60, 90), 2),
            })
        db.execute(
            text("""
                INSERT INTO project_manager (id, branch_id, employee_id, full_name, email,
                    performance_score, on_time_delivery_rate, collection_efficiency)
                VALUES (:id, :branch_id, :employee_id, :full_name, :email,
                        :performance_score, :on_time_delivery_rate, :collection_efficiency)
                ON CONFLICT (employee_id) DO NOTHING
            """),
            pm_rows,
        )
        log.info("PMs: %d", len(pm_rows))

        # ─── Customers ────────────────────────────────────
        customer_names = [
            "Huawei", "Airtel", "Ericsson", "Nokia", "Helios Towers",
            "MTN", "Vodafone", "Orange", "Safaricom", "Tigo",
        ]
        customer_rows = []
        for i, name in enumerate(customer_names):
            for j, b in enumerate(branches[: random.randint(1, 4)]):
                customer_rows.append({
                    "id": str(uuid4()),
                    "branch_id": str(b[0]),
                    "name": name,
                    "code": f"CUST-{b[1]}-{name[:3].upper()}-{i:02d}",
                    "industry": "Telecom",
                    "segment": random.choice(["Enterprise", "SME", "Government"]),
                    "credit_limit": round(random.uniform(100_000, 5_000_000), 2),
                    "payment_terms_days": random.choice([30, 45, 60, 90]),
                    "risk_score": round(random.uniform(20, 85), 2),
                    "outstanding_balance": round(random.uniform(0, 500_000), 2),
                    "blacklisted": random.random() < 0.05,
                })
        db.execute(
            text("""
                INSERT INTO customer (id, branch_id, name, code, industry, segment,
                    credit_limit, payment_terms_days, risk_score, outstanding_balance, blacklisted)
                VALUES (:id, :branch_id, :name, :code, :industry, :segment,
                        :credit_limit, :payment_terms_days, :risk_score, :outstanding_balance, :blacklisted)
                ON CONFLICT (code) DO NOTHING
            """),
            customer_rows,
        )
        log.info("Customers: %d", len(customer_rows))

        # ─── Product/Service catalog ──────────────────────
        products = [
            ("FO-INSTALL",   "Fiber Optic Installation",   "Installation",  "SERVICE", 50000),
            ("BTS-MAINT",    "BTS Maintenance",            "Maintenance",   "SERVICE", 12000),
            ("CORE-NET",     "Core Network Build",         "Build",         "SERVICE", 250000),
            ("NOC-MANAGED",  "Managed NOC Services",       "Managed",       "SUBSCRIPTION", 35000),
            ("RAN-OPT",      "RAN Optimization",           "Optimization",  "SERVICE", 18000),
        ]
        for code, name, cat, ptype, price in products:
            db.execute(
                text("""
                    INSERT INTO product_service (name, code, category, product_type, unit_price)
                    VALUES (:name, :code, :cat, :ptype, :price)
                    ON CONFLICT (code) DO NOTHING
                """),
                {"name": name, "code": code, "cat": cat, "ptype": ptype, "price": price},
            )

        # ─── Projects ─────────────────────────────────────
        customers = db.execute(text("SELECT id, branch_id FROM customer LIMIT 100")).all()
        pms_by_branch: dict = {}
        for row in db.execute(text("SELECT id, branch_id FROM project_manager")).all():
            pms_by_branch.setdefault(str(row[1]), []).append(str(row[0]))

        project_rows = []
        for i, c in enumerate(customers):
            for k in range(random.randint(1, 3)):
                pms = pms_by_branch.get(str(c[1]), [])
                project_rows.append({
                    "id": str(uuid4()),
                    "branch_id": str(c[1]),
                    "customer_id": str(c[0]),
                    "pm_id": random.choice(pms) if pms else None,
                    "name": f"Project #{i}-{k}",
                    "code": f"PRJ-{i:04d}-{k:02d}",
                    "status": random.choices(
                        ["DRAFT", "ACTIVE", "ON_HOLD", "COMPLETED"],
                        weights=[5, 70, 10, 15], k=1,
                    )[0],
                    "start_date": date.today() - timedelta(days=random.randint(30, 600)),
                    "end_date": date.today() + timedelta(days=random.randint(30, 365)),
                    "total_contracted_value": round(random.uniform(100_000, 5_000_000), 2),
                })
        db.execute(
            text("""
                INSERT INTO project (id, branch_id, customer_id, pm_id, name, code, status,
                    start_date, end_date, total_contracted_value)
                VALUES (:id, :branch_id, :customer_id, :pm_id, :name, :code, :status,
                        :start_date, :end_date, :total_contracted_value)
                ON CONFLICT (code) DO NOTHING
            """),
            project_rows,
        )
        log.info("Projects: %d", len(project_rows))

        # ─── POs + Activities + Invoices + Collections ───
        active_projects = db.execute(
            text("SELECT id, branch_id FROM project WHERE status IN ('ACTIVE','COMPLETED')")
        ).all()
        product_ids = [r[0] for r in db.execute(text("SELECT id FROM product_service")).all()]

        po_count = activity_count = invoice_count = collection_count = 0
        for p in active_projects[:80]:  # limit for speed
            project_id = str(p[0])
            for po_idx in range(random.randint(1, 3)):
                po_id = str(uuid4())
                po_date_val = date.today() - timedelta(days=random.randint(60, 500))
                po_amount = round(random.uniform(50_000, 800_000), 2)
                try:
                    db.execute(
                        text("""
                            INSERT INTO purchase_order (id, project_id, po_number, po_date,
                                validity_date, total_amount, status)
                            VALUES (:id, :project_id, :po_number, :po_date, :validity_date,
                                    :total_amount, :status)
                        """),
                        {
                            "id": po_id,
                            "project_id": project_id,
                            "po_number": f"PO-{po_id[:8].upper()}",
                            "po_date": po_date_val,
                            "validity_date": po_date_val + timedelta(days=365),
                            "total_amount": po_amount,
                            "status": "ACTIVE",
                        },
                    )
                    db.commit()
                    po_count += 1
                except Exception as e:
                    db.rollback()
                    log.warning("PO insert failed: %s", e)
                    continue

                for act_idx in range(random.randint(1, 4)):
                    act_id = str(uuid4())
                    act_end = po_date_val + timedelta(days=random.randint(10, 180))
                    if act_end > date.today():
                        act_end = date.today() - timedelta(days=1)
                    act_value = round(po_amount / 4 * random.uniform(0.8, 1.2), 2)
                    inv_id = str(uuid4())
                    make_invoice = random.random() < 0.7
                    make_collection = make_invoice and random.random() < 0.6

                    try:
                        # Activity
                        db.execute(
                            text("""
                                INSERT INTO activity (id, po_id, product_service_id, name, status,
                                    actual_start, actual_end, completion_pct, actual_value, planned_value)
                                VALUES (:id, :po_id, :pid, :name, :status, :start, :end, 100,
                                        :value, :value)
                            """),
                            {
                                "id": act_id,
                                "po_id": po_id,
                                "pid": random.choice(product_ids) if product_ids else None,
                                "name": f"Activity {act_idx + 1}",
                                "status": "DONE",
                                "start": po_date_val + timedelta(days=random.randint(1, 10)),
                                "end": act_end,
                                "value": act_value,
                            },
                        )

                        if make_invoice:
                            inv_date = act_end + timedelta(days=random.randint(5, 60))
                            if inv_date > date.today():
                                inv_date = date.today()
                            due_date_val = inv_date + timedelta(days=30)
                            customer_id = db.execute(
                                text("SELECT customer_id FROM project WHERE id = :pid"),
                                {"pid": project_id},
                            ).scalar()

                            db.execute(
                                text("""
                                    INSERT INTO invoice (id, activity_id, customer_id, invoice_number,
                                        invoice_date, due_date, subtotal_amount, tax_amount,
                                        total_amount, status)
                                    VALUES (:id, :aid, :cid, :num, :idate, :ddate, :sub, :tax,
                                            :total, :status)
                                """),
                                {
                                    "id": inv_id,
                                    "aid": act_id,
                                    "cid": str(customer_id),
                                    "num": f"INV-{inv_id[:8].upper()}",
                                    "idate": inv_date,
                                    "ddate": due_date_val,
                                    "sub": act_value,
                                    "tax": round(Decimal(str(act_value)) * Decimal("0.14"), 2),
                                    "total": round(Decimal(str(act_value)) * Decimal("1.14"), 2),
                                    "status": "ISSUED",
                                },
                            )

                            if make_collection:
                                col_amt = round(Decimal(str(act_value)) * Decimal("1.14"), 2)
                                if random.random() < 0.3:
                                    col_amt = round(col_amt * Decimal(str(random.uniform(0.3, 0.9))), 2)
                                col_date = inv_date + timedelta(days=random.randint(10, 90))
                                if col_date > date.today():
                                    col_date = date.today()
                                db.execute(
                                    text("""
                                        INSERT INTO collection (id, invoice_id, collection_date,
                                            amount_collected, payment_method, status,
                                            reference_number)
                                        VALUES (:id, :iid, :cdate, :amt, :method, 'CLEARED', :ref)
                                    """),
                                    {
                                        "id": str(uuid4()),
                                        "iid": inv_id,
                                        "cdate": col_date,
                                        "amt": col_amt,
                                        "method": random.choice([
                                            "BANK_TRANSFER", "CHEQUE", "ONLINE"
                                        ]),
                                        "ref": f"TXN-{random.randint(100000, 999999)}",
                                    },
                                )

                        db.commit()
                        activity_count += 1
                        if make_invoice:
                            invoice_count += 1
                        if make_collection:
                            collection_count += 1
                    except Exception as e:
                        db.rollback()
                        log.debug("Skipped activity batch: %s", e)
                        continue

        log.info("POs: %d | Activities: %d | Invoices: %d | Collections: %d",
                 po_count, activity_count, invoice_count, collection_count)

        # ─── Sample PM user ────────────────────────────
        first_branch = db.execute(text("SELECT id FROM branch LIMIT 1")).scalar()
        db.execute(
            text("""
                INSERT INTO app_user (username, email, full_name, hashed_password, role, branch_id)
                VALUES (:u, :e, :f, :p, 'PM', :b)
                ON CONFLICT (username) DO NOTHING
            """),
            {
                "u": "pm",
                "e": "pm@trig.local",
                "f": "Demo Project Manager",
                "p": hash_password("pm"),
                "b": first_branch,
            },
        )
        db.execute(
            text("""
                INSERT INTO app_user (username, email, full_name, hashed_password, role)
                VALUES (:u, :e, :f, :p, 'VIEWER')
                ON CONFLICT (username) DO NOTHING
            """),
            {
                "u": "viewer",
                "e": "viewer@trig.local",
                "f": "Demo Viewer",
                "p": hash_password("viewer"),
            },
        )

        # Refresh MV
        db.execute(text("REFRESH MATERIALIZED VIEW mv_executive_kpis"))
        db.commit()
        log.info("Seed complete. Demo users: admin/admin, pm/pm, viewer/viewer")
    finally:
        db.close()


if __name__ == "__main__":
    configure_logging()
    run()
