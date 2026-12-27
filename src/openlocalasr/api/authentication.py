"""Browser initialization/login endpoints; configuration never carries credentials."""

import asyncio
import ipaddress
import secrets
import time
from urllib.parse import urlsplit

from aiohttp import web

from ..storage.security import AuthError

PREFIX = "/v1/admin/auth"
PUBLIC = {PREFIX + "/status", PREFIX + "/setup", PREFIX + "/login"}


def loopback(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class BrowserAuth:
    def __init__(self, auth, listen_host):
        self.auth, self.listen_host = auth, listen_host
        self.challenges = {}

    def origin(self, request):
        if loopback(self.listen_host) and not loopback(request.url.host):
            raise AuthError("Use the local service address", 403, "ORIGIN_REJECTED")
        origin = request.headers.get("Origin")
        if origin:
            parsed = urlsplit(origin)
            if (parsed.scheme not in {"http", "https"} or parsed.username or parsed.password
                    or parsed.path or parsed.query or parsed.fragment
                    or parsed.netloc.casefold() != request.host.casefold()):
                raise AuthError("Invalid management request origin", 403, "ORIGIN_REJECTED")

    async def handle(self, request):
        self.origin(request)
        action = request.match_info["action"]
        device = request.headers.get("X-Settings-Device")
        remember = request.headers.get("X-Settings-Remember") == "1"
        if (device or remember) and (
            not loopback(request.remote) or not loopback(request.url.host)
            or "Origin" in request.headers or "Sec-Fetch-Site" in request.headers
        ):
            raise AuthError("Local launcher required", 403, "FORBIDDEN")
        if action == "status":
            initialized = self.auth.initialized()
            result = {"initialized": initialized, "passwordMinLength": 12}
            if not initialized:
                now = time.monotonic()
                self.challenges = {key: value for key, value in self.challenges.items() if value[0] > now}
                if len(self.challenges) >= 128:
                    raise AuthError("Too many setup pages; retry later", 429, "AUTH_RATE_LIMITED")
                nonce = secrets.token_urlsafe(32)
                self.challenges[nonce] = (now + 600, request.remote, request.host)
                result["setupChallenge"] = nonce
            return web.json_response(result)
        if action == "logout":
            self.auth.logout(request.headers.get("Authorization", "").removeprefix("Bearer "))
            return web.json_response({"ok": True})
        if request.content_type != "application/json":
            raise AuthError("JSON body required", 415, "INVALID_REQUEST")
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("expected an object")
        self.auth.limit(request.remote or "unknown")
        if action == "setup":
            if self.auth.initialized():
                raise AuthError("Management already initialized", 409, "ALREADY_INITIALIZED")
            challenge = body.get("setupChallenge")
            entry = self.challenges.pop(challenge, None) if isinstance(challenge, str) else None
            if not entry or entry[0] <= time.monotonic() or entry[1:] != (request.remote, request.host):
                raise AuthError("Setup page expired; refresh and retry", 403, "SETUP_CHALLENGE_EXPIRED")
        if action in {"setup", "password"} and body.get("password") != body.get("confirmPassword"):
            raise AuthError("Passwords do not match")
        if action == "setup":
            result = await asyncio.to_thread(self.auth.setup, body.get("password"))
        elif action == "login":
            result = (self.auth.desktop_login(device) if device else
                      await asyncio.to_thread(self.auth.login, body.get("password")))
        elif action == "password":
            result = await asyncio.to_thread(self.auth.change, body.get("currentPassword"), body.get("password"))
        else:
            raise web.HTTPNotFound()
        if remember and not device and action in ("setup", "login"):
            result["deviceToken"] = self.auth.remember(result["token"])
        return web.json_response(result, status=201 if action == "setup" else 200)
