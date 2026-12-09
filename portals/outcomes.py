"""Conservative result classification; never infer successful submission."""
def classify(http_status=None,challenge=False,receipt=None,verified=False,attempted=False):
    if challenge:
        return "needs_review"
    if attempted:
        if verified and isinstance(receipt,str) and receipt.strip() and http_status is not None and 200<=http_status<300:
            return "confirmed"
        return "submission_unknown"
    if http_status in (429,500,502,503,504):
        return "retry_read"
    if http_status in (401,403):
        return "needs_review"
    return "not_submitted"
