import csv
import io
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

REQUIRED_COLUMNS = {"transaction_id", "gateway", "amount", "currency", "status"}


@dataclass
class SettlementRow:
    """Validated, normalized settlement row."""

    row_number: int
    external_transaction_id: str
    gateway: str
    gateway_reference: str | None
    amount: Decimal
    currency: str
    status: str


@dataclass
class InternalTransactionRecord:
    """Minimal deterministic projection of an internal Transaction."""

    id: Any
    external_transaction_id: str
    gateway: str
    amount: Decimal
    currency: str
    internal_status: str


@dataclass
class ReconciledItemResult:
    """Deterministic reconciliation outcome for a single transaction."""

    transaction_id: Any | None
    external_transaction_id: str
    classification: str
    internal_amount: Decimal | None
    settlement_amount: Decimal | None
    discrepancy_amount: Decimal
    currency: str
    ai_explanation: str | None = None


@dataclass
class ReconciliationEngineResult:
    """Complete deterministic reconciliation output."""

    settlement_rows: list[SettlementRow] = field(default_factory=list)
    row_errors: list[dict[str, Any]] = field(default_factory=list)
    items: list[ReconciledItemResult] = field(default_factory=list)
    matched_count: int = 0
    exception_count: int = 0
    total_internal_amount: Decimal = Decimal("0.0000")
    total_settlement_amount: Decimal = Decimal("0.0000")


def parse_settlement_csv(
    csv_text: str,
) -> tuple[list[SettlementRow], list[dict[str, Any]]]:
    """Parse and validate a gateway settlement CSV deterministically."""
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or missing header row.")

    normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
    missing = sorted(REQUIRED_COLUMNS - normalized_headers)
    if missing:
        raise ValueError(
            f"Missing required CSV columns: {', '.join(missing)}"
        )

    valid_rows: list[SettlementRow] = []
    row_errors: list[dict[str, Any]] = []

    for idx, raw_row in enumerate(reader, start=2):
        row = {
            (k.strip().lower() if k else ""): (v.strip() if v else "")
            for k, v in raw_row.items()
        }
        txn_id = row.get("transaction_id", "")
        gateway = row.get("gateway", "").upper()
        amount_str = row.get("amount", "")
        currency = row.get("currency", "").upper()
        status = row.get("status", "").upper()
        gw_ref = row.get("gateway_reference") or None

        if not txn_id or not gateway or not currency or not status:
            row_errors.append(
                {
                    "row": idx,
                    "error": "Missing required field (transaction_id, gateway, currency, or status).",
                }
            )
            continue

        if len(currency) != 3:
            row_errors.append(
                {
                    "row": idx,
                    "transaction_id": txn_id,
                    "error": f"Invalid 3-letter currency code: '{currency}'.",
                }
            )
            continue

        try:
            amount = Decimal(amount_str).quantize(Decimal("0.0001"))
        except (InvalidOperation, ValueError):
            row_errors.append(
                {
                    "row": idx,
                    "transaction_id": txn_id,
                    "error": f"Invalid decimal amount: '{amount_str}'.",
                }
            )
            continue

        if amount <= Decimal("0"):
            row_errors.append(
                {
                    "row": idx,
                    "transaction_id": txn_id,
                    "error": f"Amount must be positive, got {amount}.",
                }
            )
            continue

        valid_rows.append(
            SettlementRow(
                row_number=idx,
                external_transaction_id=txn_id,
                gateway=gateway,
                gateway_reference=gw_ref,
                amount=amount,
                currency=currency,
                status=status,
            )
        )

    return valid_rows, row_errors


def reconcile_transactions(
    internal_txns: list[InternalTransactionRecord],
    settlement_rows: list[SettlementRow],
    row_errors: list[dict[str, Any]] | None = None,
) -> ReconciliationEngineResult:
    """Deterministically match internal transactions against settlement rows."""
    internal_by_ext = {
        t.external_transaction_id: t for t in internal_txns
    }
    settlement_counts = Counter(
        r.external_transaction_id for r in settlement_rows
    )

    items: list[ReconciledItemResult] = []
    seen_settlement_ids: set[str] = set()
    matched_count = 0
    exception_count = 0
    total_settlement_amount = Decimal("0.0000")
    total_internal_amount = sum(
        (t.amount.quantize(Decimal("0.0001")) for t in internal_txns),
        Decimal("0.0000"),
    )

    for row in settlement_rows:
        total_settlement_amount += row.amount
        ext_id = row.external_transaction_id
        internal = internal_by_ext.get(ext_id)

        if settlement_counts[ext_id] > 1:
            exception_count += 1
            items.append(
                ReconciledItemResult(
                    transaction_id=internal.id if internal else None,
                    external_transaction_id=ext_id,
                    classification="DUPLICATE_SETTLEMENT",
                    internal_amount=internal.amount if internal else None,
                    settlement_amount=row.amount,
                    discrepancy_amount=row.amount,
                    currency=row.currency,
                    ai_explanation=(
                        f"Transaction {ext_id} appeared {settlement_counts[ext_id]} times in the settlement report."
                    ),
                )
            )
            seen_settlement_ids.add(ext_id)
            continue

        seen_settlement_ids.add(ext_id)

        if internal is None:
            exception_count += 1
            items.append(
                ReconciledItemResult(
                    transaction_id=None,
                    external_transaction_id=ext_id,
                    classification="MISSING_IN_INTERNAL",
                    internal_amount=None,
                    settlement_amount=row.amount,
                    discrepancy_amount=row.amount,
                    currency=row.currency,
                    ai_explanation=(
                        f"Settlement {ext_id} ({row.amount} {row.currency}) has no matching internal transaction."
                    ),
                )
            )
            continue

        internal_amt = internal.amount.quantize(Decimal("0.0001"))
        if internal_amt != row.amount or internal.currency != row.currency:
            exception_count += 1
            diff = row.amount - internal_amt
            items.append(
                ReconciledItemResult(
                    transaction_id=internal.id,
                    external_transaction_id=ext_id,
                    classification="AMOUNT_MISMATCH",
                    internal_amount=internal_amt,
                    settlement_amount=row.amount,
                    discrepancy_amount=diff,
                    currency=row.currency,
                    ai_explanation=(
                        f"Amount/currency mismatch for {ext_id}: internal={internal_amt} {internal.currency}, settlement={row.amount} {row.currency}."
                    ),
                )
            )
            continue

        matched_count += 1
        items.append(
            ReconciledItemResult(
                transaction_id=internal.id,
                external_transaction_id=ext_id,
                classification="MATCHED",
                internal_amount=internal_amt,
                settlement_amount=row.amount,
                discrepancy_amount=Decimal("0.0000"),
                currency=row.currency,
            )
        )

    # Detect internal SUCCESS transactions missing from the settlement file
    for txn in internal_txns:
        if (
            txn.external_transaction_id not in seen_settlement_ids
            and txn.internal_status.upper() == "SUCCESS"
        ):
            exception_count += 1
            amt = txn.amount.quantize(Decimal("0.0001"))
            items.append(
                ReconciledItemResult(
                    transaction_id=txn.id,
                    external_transaction_id=txn.external_transaction_id,
                    classification="MISSING_SETTLEMENT",
                    internal_amount=amt,
                    settlement_amount=None,
                    discrepancy_amount=-amt,
                    currency=txn.currency,
                    ai_explanation=(
                        f"Internal SUCCESS transaction {txn.external_transaction_id} ({amt} {txn.currency}) is missing from the settlement report."
                    ),
                )
            )

    return ReconciliationEngineResult(
        settlement_rows=settlement_rows,
        row_errors=row_errors or [],
        items=items,
        matched_count=matched_count,
        exception_count=exception_count,
        total_internal_amount=total_internal_amount,
        total_settlement_amount=total_settlement_amount,
    )
