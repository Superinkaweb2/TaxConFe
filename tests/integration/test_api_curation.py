from backend.services.curation_service import CurationSubmission


def test_curation_submission_contract() -> None:
    payload = CurationSubmission(
        consultation_id="cons-001",
        action="approve",
        verified_legal_basis=["TUO Ley del IGV Art. 18"],
        reviewer_user_id="usr-001",
    )
    assert payload.action == "approve"
