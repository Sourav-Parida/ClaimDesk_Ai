"""Application-specific exception hierarchy."""
class KnowledgeHubError(Exception):
    def __init__(self, message: str, error_code: str = "KNOWLEDGEHUB_ERROR", details=None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}

    def to_dict(self):
        return {"error_code": self.error_code, "message": self.message, "details": self.details}


class ConfigurationError(KnowledgeHubError): pass
class ValidationError(KnowledgeHubError): pass
class PermissionDeniedError(KnowledgeHubError): pass
class ExternalServiceError(KnowledgeHubError): pass
class WorkflowError(KnowledgeHubError): pass


class ResourceNotFoundError(KnowledgeHubError):
    def __init__(self, resource_type: str, resource_id: str):
        super().__init__(
            f"{resource_type} not found",
            error_code=f"{resource_type.upper()}_NOT_FOUND",
            details={"resource_type": resource_type, "resource_id": resource_id},
        )
