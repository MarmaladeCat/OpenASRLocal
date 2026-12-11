"""Bounded, cancellable backend HEAD timing for fixed public source presets."""

import asyncio
import ipaddress
import math
import time
from urllib.parse import urlsplit
from urllib.request import getproxies, proxy_bypass

from aiohttp import ClientSession, ClientTimeout, TCPConnector
from aiohttp.resolver import DefaultResolver

from .. import __version__
from .download_sources import SOURCES


def route_proxy(network, url):
    mode = network["connection"]
    if mode == "direct":
        return None
    if mode == "proxy":
        return network["proxy"]
    # Match urllib ProxyHandler's task semantics, including NO_PROXY, without
    # mutating the long-lived service's process environment.
    host = urlsplit(url).hostname
    return None if proxy_bypass(host) else getproxies().get("https")


class PublicResolver(DefaultResolver):
    def __init__(self, proxy_host=None):
        super().__init__()
        self.proxy_host = proxy_host

    async def resolve(self, host, port=0, family=0):
        rows = await super().resolve(host, port, family)
        if host != self.proxy_host and any(not ipaddress.ip_address(row["host"]).is_global for row in rows):
            raise OSError("source did not resolve to public addresses")
        return rows


class SourceLatency:
    """One batch per server per five seconds; at most three sockets at once."""

    def __init__(self):
        self.next_request = 0
        self.active = False
        self.slots = asyncio.Semaphore(3)

    def retry_after(self):
        # Seven fixed presets, three sockets, three seconds per request: an
        # active batch needs at most nine seconds. Include a scheduling margin.
        return max(1, math.ceil(self.next_request - time.monotonic()), 10 if self.active else 0)

    async def probe(self, key, url, network):
        async with self.slots:
            proxy = route_proxy(network, url)
            resolver = PublicResolver(urlsplit(proxy).hostname if proxy else None)
            connector = TCPConnector(resolver=resolver, limit=1, use_dns_cache=False)
            started = time.monotonic()
            try:
                async with ClientSession(connector=connector, trust_env=False,
                                         timeout=ClientTimeout(total=3),
                                         headers={"User-Agent": "OpenLocalASR/" + __version__}) as session:
                    # No redirects: a public preset must not become an arbitrary
                    # probe target. Do not read a response body or follow model URLs.
                    async with session.head(url, proxy=proxy, allow_redirects=False) as response:
                        status = response.status
                        ok = 200 <= status < 400
                        return {"id": key, "status": "reachable" if ok else "http-error",
                                "http_status": status,
                                "rtt_ms": round((time.monotonic() - started) * 1000) if ok else None}
            except (OSError, ValueError, asyncio.TimeoutError) as error:
                # aiohttp transport errors derive from ClientError, handled below.
                return {"id": key, "status": "timeout" if isinstance(error, asyncio.TimeoutError) else "unreachable",
                        "rtt_ms": None}
            except Exception:
                return {"id": key, "status": "unreachable", "rtt_ms": None}
            finally:
                await resolver.close()

    async def measure(self, group, network):
        if not isinstance(group, str) or group not in SOURCES:
            raise ValueError("select a preset source group")
        now = time.monotonic()
        if self.active or now < self.next_request:
            return None
        self.active = True
        self.next_request = now + 5
        try:
            suffix = "/pip/" if group == "pypi" else "/api/models/Systran/faster-whisper-tiny"
            return await asyncio.gather(*(self.probe(key, row[2] + suffix, network)
                                          for key, row in SOURCES[group].items()))
        finally:
            self.active = False
