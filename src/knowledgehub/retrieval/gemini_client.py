"""Gemini LangChain model factory and transient-failure retry helper."""
from knowledgehub.config.settings import get_settings
from knowledgehub.core.exceptions import ConfigurationError


def get_chat_model(temperature: float = 0.0):
    settings = get_settings()
    if not settings.gemini_api_key:
        raise ConfigurationError(
            "GEMINI_API_KEY is not configured",
            error_code="GEMINI_KEY_MISSING",
        )
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
    except ImportError as exc:
        raise ConfigurationError(
            "Install langchain-google-genai to call Gemini",
            error_code="GEMINI_DEPENDENCY_MISSING",
        ) from exc

    # The provider's current integration passes HTTP client options to the
    # google-genai SDK. The model itself remains a LangChain chat model.
    timeout_ms = int(settings.request_timeout_seconds * 1000)
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        api_key=settings.gemini_api_key.get_secret_value(),
        temperature=temperature,
        client_args={"http_options": {"timeout": timeout_ms}},
    )


def with_gemini_retry(runnable):
    """Apply LangChain Runnable retry semantics only to transient Gemini errors."""
    settings = get_settings()
    retry_types: tuple[type[Exception], ...] = (TimeoutError, ConnectionError)
    try:
        import langchain_google_genai as google_integration
        provider_errors = tuple(
            error_type
            for name in (
                "GoogleConnectionError",
                "GoogleTimeoutError",
                "GoogleRateLimitError",
            )
            if isinstance((error_type := getattr(google_integration, name, None)), type)
            and issubclass(error_type, Exception)
        )
        retry_types = retry_types + provider_errors
    except ImportError:
        # The built-in network exception types remain the conservative fallback.
        pass

    return runnable.with_retry(
        retry_if_exception_type=retry_types,
        stop_after_attempt=settings.max_retries + 1,
        wait_exponential_jitter=True,
    )
