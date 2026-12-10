"""Actionable transfer failures without upstream URLs, proxy credentials or signed queries."""

import errno
import re
import socket
from ssl import SSLCertVerificationError
from urllib.error import HTTPError, URLError


def download_error_message(error):
    if isinstance(error, HTTPError) and error.code == 429:
        return "Download source rate limited requests (HTTP 429); try again later or select another source."
    if isinstance(error, HTTPError):
        return f"Download source returned HTTP {error.code}; check the selected source and access permissions."
    reason = error.reason if isinstance(error, URLError) else error
    if isinstance(reason, SSLCertVerificationError):
        return "HTTPS certificate verification failed; check trusted CA certificates and SSL_CERT_FILE / SSL_CERT_DIR."
    if isinstance(reason, TimeoutError):
        return "Network request timed out; check the selected download source and connection, then retry."
    if isinstance(reason, socket.gaierror):
        return "Download source DNS lookup failed; check the backend network and DNS settings."
    if isinstance(reason, OSError) and reason.errno == errno.ENOSPC:
        return "Insufficient disk space for downloading or extracting files."
    if isinstance(reason, PermissionError):
        return "Download directory is not writable; check the backend directory permissions."
    if isinstance(error, URLError):
        return "Could not connect to the download source; check the backend network, proxy and source settings."
    if isinstance(error, (ValueError, RuntimeError)):
        # Validation/import failures are actionable, but arbitrary URL text may
        # contain userinfo or signed query parameters.
        return re.sub(r"https?://[^\s]+", "[source URL]", str(error))
    return "Download or extraction failed; check available space, network and permissions."
