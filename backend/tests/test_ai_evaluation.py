from app.ai.evaluation.eval_suite import run_synthetic_ai_evaluation
from app.models.organization import Organization


def test_synthetic_ai_evaluation_suite_passes(db_session) -> None:
    org = Organization(name="Eval Org", slug="eval-org")
    db_session.add(org)
    db_session.commit()
    db_session.refresh(org)

    summary = run_synthetic_ai_evaluation(db=db_session, org_id=org.id)
    assert summary.total_cases == 4
    assert summary.passed_cases == 4
    assert summary.pass_rate == 1.0
    assert summary.hallucination_count == 0
