MAX_REASON_LENGTH = 300


def describe_failure(subject: str, error: Exception) -> str:
    reason = " ".join(str(error).split())[:MAX_REASON_LENGTH].rstrip(".")
    return f"{subject} failed: {reason or type(error).__name__}."
