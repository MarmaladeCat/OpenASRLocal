"""Model HTTP requests with a redirect-safe identity and bounded rate-limit backoff."""

import time
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
from urllib.request import Request

from .. import __version__

MAX_RETRIES = 5
MAX_RETRY_WAIT = 300


def retry_delay(value, attempt, now):
    if value:
        try:
            delay = float(value)
        except ValueError:
            try:
                delay = parsedate_to_datetime(value).timestamp() - now
            except (ValueError, TypeError, OverflowError):
                delay = -1
        if 0 <= delay < float("inf"):
            return max(1, delay)
    return min(60, 5 * 2 ** attempt)


def open_model_url(opener, url, *, timeout=90, on_retry=None):
    request = Request(url) if isinstance(url, str) else url
    request.add_header("User-Agent", "OpenLocalASR/" + __version__)
    waited = 0
    for attempt in range(MAX_RETRIES + 1):
        try:
            return opener(request, timeout=timeout)
        except HTTPError as error:
            if error.code not in {429, 503}:
                error.close()
                raise
            delay = retry_delay(error.headers.get("Retry-After") if error.headers else None,
                                attempt, time.time())
            error.close()
            if attempt == MAX_RETRIES or waited + delay > MAX_RETRY_WAIT:
                raise
            if on_retry:
                on_retry(attempt + 1, delay, error.code)
            time.sleep(delay)
            waited += delay
