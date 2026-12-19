"""Seed synthetic payment transactions, events, and webhooks for local demos.

Usage (from backend/):
    .venv/bin/python scripts/seed_demo_data.py
    .venv/bin/python scripts/seed_demo_data.py --org-id <ORGANIZATION_UUID>
"""

import argparse
import sys
import uuid
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.models  # noqa: E402, F401
from app.core.database import SessionLocal  # noqa: E402
from app.models.organization import Organization  # noqa: E402
from app.schemas.payment import PaymentEventCreate, TransactionCreate  # noqa: E402
from app.services.payment_service import PaymentService  # noqa: E402
from sqlalchemy import select  # noqa: E402

SAMPLE_TRANSACTIONS = [
    TransactionCreate(
        transaction_id="TXN1001",
        gateway="PAYU",
        gateway_reference="PAYU_REF_1001",
        gateway_status="SUCCESS",
        internal_status="PENDING",
        amount=Decimal("1500.00"),
        currency="INR",
    ),
    TransactionCreate(
        transaction_id="TXN1002",
        gateway="PAYU",
        gateway_reference="PAYU_REF_1002",
        gateway_status="SUCCESS",
        internal_status="SUCCESS",
        amount=Decimal("2500.00"),
        currency="INR",
    ),
    TransactionCreate(
        transaction_id="TXN1003",
        gateway="SIMULATED",
        gateway_reference="SIM_REF_1003",
        gateway_status="FAILED",
        internal_status="FAILED",
        amount=Decimal("899.00"),
        currency="INR",
    ),
    TransactionCreate(
        transaction_id="TXN1004",
        gateway="PAYU",
        gateway_reference="PAYU_REF_1004",
        gateway_status="SUCCESS",
        internal_status="SUCCESS",
        amount=Decimal("2000.00"),
        currency="INR",
    ),
    TransactionCreate(
        transaction_id="TXN1005",
        gateway="PAYU",
        gateway_reference="PAYU_REF_1005",
        gateway_status="SUCCESS",
        internal_status="SUCCESS",
        amount=Decimal("500.00"),
        currency="INR",
    ),
]


def seed(org_id_arg: str | None) -> None:
    with SessionLocal() as db:
        if org_id_arg:
            org_id = uuid.UUID(org_id_arg)
            org = db.scalar(
                select(Organization).where(Organization.id == org_id)
            )
        else:
            org = db.scalar(
                select(Organization).order_by(Organization.created_at.asc())
            )

        if org is None:
            print(
                "No organization found. Please register and create an organization "
                "in http://localhost:3000 first, then re-run this script."
            )
            sys.exit(1)

        svc = PaymentService(db)
        for txn in SAMPLE_TRANSACTIONS:
            svc.upsert_transaction(org.id, txn)

        svc.record_payment_event(
            org.id,
            PaymentEventCreate(
                event_id="demo_evt_1001",
                transaction_id="TXN1001",
                event_type="payment.initiated",
                gateway="PAYU",
                gateway_status="PENDING",
                internal_status="PENDING",
                payload={"note": "Checkout started"},
            ),
        )
        svc.simulate_webhook(
            org.id,
            request=__import__(
                "app.schemas.payment", fromlist=["WebhookSimulateRequest"]
            ).WebhookSimulateRequest(
                transaction_id="TXN1002",
                gateway="SIMULATED",
                event_id="demo_wh_1002",
                gateway_status="SUCCESS",
                amount=Decimal("2500.00"),
                currency="INR",
            ),
        )
        print(
            f"Seeded {len(SAMPLE_TRANSACTIONS)} synthetic transactions, events, "
            f"and webhooks for organization '{org.name}' ({org.id})."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed PayMind AI demo data.")
    parser.add_argument("--org-id", help="Target Organization UUID", default=None)
    args = parser.parse_args()
    seed(args.org_id)
