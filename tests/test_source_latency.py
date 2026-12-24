"""Fixed-source HTTP timing, route equivalence and cancellation; no external network."""

import asyncio
import ipaddress
import os
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestServer

from openlocalasr.api.downloader import network_settings
from openlocalasr.application.download_sources import public_sources
from openlocalasr.application.download_target import network_environment
from openlocalasr.application.source_latency import PublicResolver, SourceLatency, route_proxy


class SourceLatencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_direct_default_proxy_and_environment_follow_task_routes(self):
        env = {"https_proxy": "http://proxy.invalid:8888", "no_proxy": "pypi.org"}
        with patch.dict(os.environ, env, clear=True):
            # Windows exposes environment keys in uppercase, even for lowercase input.
            before = dict(os.environ)
            direct = network_settings({})
            self.assertEqual(direct["connection"], "direct")
            self.assertIsNone(route_proxy(direct, "https://pypi.org"))
            self.assertIsNone(route_proxy(direct, "https://hf-mirror.com"))
            self.assertEqual(network_environment(env, direct), {})
            explicit = network_settings({"connection": "proxy", "proxy": "http://u:secret@proxy.invalid"})
            self.assertEqual(route_proxy(explicit, "https://pypi.org"), explicit["proxy"])
            proxy_env = network_environment(env, explicit)
            self.assertEqual(proxy_env["no_proxy"], "")
            self.assertEqual(proxy_env["https_proxy"], explicit["proxy"])
            inherited = network_settings({"connection": "environment"})
            self.assertIsNone(route_proxy(inherited, "https://pypi.org"))
            self.assertEqual(route_proxy(inherited, "https://hf-mirror.com"), env["https_proxy"])
            self.assertEqual(network_environment(env, inherited), env)
            self.assertEqual(dict(os.environ), before)

    async def test_dns_blocks_private_destinations_but_allows_explicit_proxy_host(self):
        private_example = str(ipaddress.IPv4Address((10 << 24) | 1))  # Synthetic RFC1918 address.
        for address in ["127.0.0.1", "::1", private_example, "169.254.169.254", "0.0.0.0"]:
            with patch("aiohttp.resolver.DefaultResolver.resolve", AsyncMock(return_value=[{"host": address}])):
                resolver = PublicResolver()
                with self.assertRaises(OSError):
                    await resolver.resolve("pypi.org", 443)
                await resolver.close()
                resolver = PublicResolver("proxy.example")
                self.assertEqual((await resolver.resolve("proxy.example", 8080))[0]["host"], address)
                await resolver.close()

    async def test_real_fixture_http_head_no_body_no_redirect_or_credential_disclosure(self):
        methods = []
        async def handler(request):
            methods.append(request.method)
            if request.path == "/redirect":
                return web.Response(status=302, headers={"Location": "http://127.0.0.1:1/private"})
            return web.Response(status=403)
        app = web.Application()
        app.router.add_route("*", "/{path:.*}", handler)
        async with TestServer(app) as server:
            measure = SourceLatency()
            result = await measure.probe("fixture", str(server.make_url("/denied")), network_settings({}))
            self.assertEqual(result, {"id": "fixture", "status": "http-error", "http_status": 403, "rtt_ms": None})
            result = await measure.probe("fixture", str(server.make_url("/redirect")), network_settings({}))
            self.assertEqual(result["http_status"], 302)
            self.assertEqual(methods, ["HEAD", "HEAD"])

    async def test_concurrency_throttle_cancellation_and_unknown_group(self):
        active, peak = 0, 0
        gate = asyncio.Event()
        async def handler(request):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            try:
                await gate.wait()
                return web.Response()
            finally:
                active -= 1
        app = web.Application()
        app.router.add_head("/{path:.*}", handler)
        async with TestServer(app) as server:
            rows = {str(i): ("Fixture", "Fixture", str(server.make_url("/simple"))) for i in range(7)}
            with patch("openlocalasr.application.source_latency.SOURCES", {"pypi": rows}):
                measure = SourceLatency()
                task = asyncio.create_task(measure.measure("pypi", network_settings({})))
                for _ in range(100):
                    if active == 3:
                        break
                    await asyncio.sleep(.01)
                self.assertEqual(active, 3)
                self.assertIsNone(await measure.measure("pypi", network_settings({})))
                self.assertEqual(measure.retry_after(), 10, "an active seven-source batch may outlast cooldown")
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                self.assertFalse(measure.active)
                gate.set()
                self.assertEqual(peak, 3)
                self.assertIsNone(await measure.measure("pypi", network_settings({})))
                self.assertGreaterEqual(measure.retry_after(), 1)
                self.assertLessEqual(measure.retry_after(), 5)
                with self.assertRaises(ValueError):
                    await measure.measure("http://localhost/private", network_settings({}))

    async def test_timeout_has_no_invented_rtt(self):
        async def handler(request):
            await asyncio.sleep(4)
            return web.Response()
        app = web.Application()
        app.router.add_head("/", handler)
        async with TestServer(app) as server:
            result = await SourceLatency().probe("fixture", str(server.make_url("/")), network_settings({}))
            self.assertEqual(result["status"], "timeout")
            self.assertIsNone(result["rtt_ms"])

    async def test_presets_include_required_sources_and_custom_is_not_probeable(self):
        sources = public_sources()
        self.assertEqual(len(sources["pypi"]), 7)
        self.assertTrue({"tsinghua", "sjtu", "sdu"} <= {item["id"] for item in sources["pypi"]})
        self.assertEqual(len(sources["hf"]), 3)
        self.assertNotIn("custom", {item["id"] for rows in sources.values() for item in rows})
