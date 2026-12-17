"""Fail-closed document access filtering."""
from knowledgehub.core.exceptions import PermissionDeniedError

ROLE_ACCESS = {
    "claims_officer": {"shared", "claims_officer"},
    "claims_reviewer": {"shared", "claims_officer", "claims_reviewer"},
}


def allowed_access_levels(role: str | None) -> set[str]:
    if role not in ROLE_ACCESS:
        raise PermissionDeniedError("A recognised application role is required", error_code="UNKNOWN_ROLE")
    return ROLE_ACCESS[role]


def document_is_accessible(metadata: dict, role: str | None) -> bool:
    return metadata.get("access_level") in allowed_access_levels(role)


def filter_accessible_documents(documents: list, role: str | None) -> list:
    allowed = allowed_access_levels(role)
    return [doc for doc in documents if doc.metadata.get("access_level") in allowed]
