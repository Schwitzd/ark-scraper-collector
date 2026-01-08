import re

_URL_CRED_RE = re.compile(r"((?:amqps?|https?)://)([^:/\s]+):([^@/\s]+)@")
_SENSITIVE_KV_RE = re.compile(r"(?i)\b(api[_-]?key|token|password|secret)=([^\s]+)")
_BEARER_RE = re.compile(r"(?i)\b(bearer)\s+([^\s]+)")


def redact_text(text: str) -> str:
    text = _URL_CRED_RE.sub(r"\1\2:********@", text)
    text = _SENSITIVE_KV_RE.sub(r"\1=********", text)
    text = _BEARER_RE.sub(r"\1 ********", text)
    return text
