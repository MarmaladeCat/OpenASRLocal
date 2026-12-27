"""First-run browser setup, session isolation, persistence and credential-free settings."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aiohttp import ClientSession
from aiohttp.test_utils import TestServer

from openlocalasr.api.server import HTTP_PATH, create_app
from openlocalasr.application.administration import Administration
from openlocalasr.application.service import ServiceManager
from openlocalasr.storage.access_keys import AccessKeys
from openlocalasr.storage.security import ManagementAuth
from openlocalasr.storage.settings import Settings


class BrowserAuthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        results = Path(__file__).resolve().parents[1] / 'test-results'
        results.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=results)
        self.root = Path(self.temp.name)
        self.manager = ServiceManager(self.root / 'models')
        self.settings = Settings(self.root / 'service.json')
        self.admin = Administration(self.manager, self.settings)
        self.auth = ManagementAuth(self.root / 'service.auth.sqlite3')
        self.server = TestServer(create_app(self.manager, administration=self.admin, auth=self.auth))
        await self.server.start_server()
        self.client = ClientSession()

    async def asyncTearDown(self):
        await self.client.close()
        await self.server.close()
        await self.admin.close()
        await self.manager.close()
        self.temp.cleanup()

    async def request(self, path, method='GET', body=None, token='', **headers):
        async with self.client.request(method, self.server.make_url(path), json=body,
            headers={'Authorization':'Bearer ' + token, **headers}) as response:
            return response.status, await response.json()

    async def setup(self):
        code, status = await self.request('/v1/admin/auth/status')
        self.assertEqual(code, 200)
        self.assertFalse(status['initialized'])
        code, session = await self.request('/v1/admin/auth/setup', 'POST', {
            'password':'fixture-password-123', 'confirmPassword':'fixture-password-123',
            'setupChallenge':status['setupChallenge']})
        self.assertEqual(code, 201, session)
        return session['token']

    async def test_initialization_login_logout_expiry_change_and_restart(self):
        self.assertEqual((await self.request('/v1/config', token='local-asr'))[0], 401)
        token = await self.setup()
        self.assertEqual((await self.request('/v1/config', token=token))[0], 200)
        self.assertEqual((await self.request(HTTP_PATH, 'POST', {}, token))[0], 403)
        self.assertEqual((await self.request('/v1/admin/auth/setup', 'POST', {}))[0], 409)
        self.assertEqual((await self.request('/v1/admin/auth/login', 'POST', {'password':'wrong'}))[0], 401)
        code, session = await self.request('/v1/admin/auth/login', 'POST', {'password':'fixture-password-123'})
        second = session['token']
        self.assertEqual(code, 200)
        self.assertEqual((await self.request('/v1/admin/auth/logout', 'POST', {}, token))[0], 200)
        self.assertFalse(self.auth.authorized(token))
        self.assertTrue(self.auth.authorized(second))
        self.assertEqual((await self.request('/v1/admin/auth/password', 'POST', {
            'currentPassword':'wrong', 'password':'replacement-password', 'confirmPassword':'replacement-password'}, second))[0], 401)
        code, changed = await self.request('/v1/admin/auth/password', 'POST', {
            'currentPassword':'fixture-password-123', 'password':'replacement-password',
            'confirmPassword':'replacement-password'}, second)
        self.assertEqual(code, 200)
        self.assertFalse(self.auth.authorized(second))
        self.assertTrue(self.auth.authorized(changed['token']))
        with patch('openlocalasr.storage.security.time.monotonic', return_value=10**20):
            self.assertFalse(self.auth.authorized(changed['token']))
        restored = ManagementAuth(self.auth.path)
        self.assertTrue(restored.initialized())
        self.assertFalse(restored.authorized(changed['token']))
        self.assertTrue(restored.authorized(restored.login('replacement-password')['token']))
        for value in ['fixture-password-123', 'replacement-password', second, changed['token']]:
            self.assertNotIn(value.encode(), self.auth.path.read_bytes())
        self.assertFalse(self.settings.path.exists())

    async def test_desktop_grant_is_local_persistent_and_revocable(self):
        token = await self.setup()
        device = self.auth.remember(token)
        self.assertNotIn(device.encode(), self.auth.path.read_bytes())
        headers = {'X-Settings-Device': device}
        login = '/v1/admin/auth/login'
        status, _ = await self.request(login, 'POST', {}, **headers, **{'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual(status, 403)
        self.assertEqual((await self.request(login, 'POST', {}, **headers))[0], 200)
        restored = ManagementAuth(self.auth.path)
        self.assertTrue(restored.authorized(restored.desktop_login(device)['token']))
        self.auth.change('fixture-password-123', 'replacement-password')
        self.assertEqual((await self.request(login, 'POST', {}, **headers))[0], 401)

    async def test_origin_challenge_and_rate_limits(self):
        self.assertEqual((await self.request('/v1/admin/auth/status', Origin='https://other.example'))[0], 403)
        self.assertEqual((await self.request('/v1/admin/auth/status', Host='other.example'))[0], 403)
        self.assertEqual((await self.request('/v1/admin/auth/setup', 'POST', {
            'password':'fixture-password-123', 'confirmPassword':'fixture-password-123'}))[0], 403)
        self.assertFalse(self.auth.initialized())
        await self.setup()
        for _ in range(11):
            code, _ = await self.request('/v1/admin/auth/login', 'POST', {'password':'wrong'})
        self.assertEqual(code, 429)

    async def test_two_setup_pages_commit_only_one_password(self):
        async def challenge():
            return (await self.request('/v1/admin/auth/status'))[1]['setupChallenge']

        async def submit(nonce, password, confirm):
            return await self.request('/v1/admin/auth/setup', 'POST', {
                'password': password, 'confirmPassword': confirm, 'setupChallenge': nonce})

        first, second = 'first-fixture-password', 'second-fixture-password'
        nonce = await challenge()
        self.assertEqual((await submit(nonce, first, second))[0], 400)
        self.assertEqual((await submit(nonce, first, first))[0], 403)
        self.assertFalse(self.auth.initialized())
        self.assertEqual((await self.request('/v1/models'))[0], 401)
        a, b = await asyncio.gather(challenge(), challenge())
        results = await asyncio.gather(submit(a, first, first), submit(b, second, second))
        self.assertCountEqual([code for code, _ in results], [201, 409])
        restored = ManagementAuth(self.auth.path)
        for (code, response), password in zip(results, (first, second)):
            if code == 201:
                self.assertTrue(self.auth.authorized(response['token']))
                self.assertFalse(restored.authorized(response['token']))
                self.assertTrue(restored.authorized(restored.login(password)['token']))
            else:
                self.assertNotIn('token', response)
                self.assertEqual(response['code'], 'ALREADY_INITIALIZED')
                self.assertEqual((await self.request('/v1/admin/auth/login', 'POST', {'password': password}))[0], 401)
        self.assertNotIn('setupChallenge', (await self.request('/v1/admin/auth/status'))[1])

    async def test_recognition_keys_are_not_admin_passwords_and_legacy_digest_migration(self):
        token = await self.setup()
        code, issued = await self.request('/v1/keys', 'POST', {'name':'Portal'}, token)
        self.assertEqual(code, 201)
        self.assertEqual((await self.request('/v1/admin/auth/login', 'POST', {'password':issued['key']}))[0], 401)
        self.assertEqual((await self.request('/v1/config', token=issued['key']))[0], 403)
        store = AccessKeys(self.auth.path)
        legacy = self.root / 'legacy.keys.json'
        legacy.write_text(json.dumps(store.records))
        migrated = AccessKeys(self.root / 'migrated.sqlite3', legacy)
        self.assertFalse(legacy.exists())
        self.assertTrue(migrated.accepts(issued['key']))
