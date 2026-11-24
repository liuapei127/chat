"""Integration checks use a temporary database and a local model transport.
No real key, billable model call, or production record is touched.
"""
import json
import os
import tempfile
import unittest
import uuid
from unittest.mock import patch

TEST_DATA = tempfile.TemporaryDirectory(prefix="qingliao-tests-")
os.environ["CHAT_DATA_DIR"] = TEST_DATA.name
os.environ["CHAT_API_KEY"] = "test-only-not-a-real-key"
os.environ["CHAT_MILVUS_URI"] = ""
os.environ["CHAT_DAILY_LIMIT"] = "3"
os.environ["CHAT_MEMORY_INTERVAL"] = "2"
os.environ["CHAT_INVITE_CODE"] = "test-invite"

import httpx
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

from backend import ai, config, store
from backend.main import app

requests = []


def model_transport(request):
    body = json.loads(request.content)
    requests.append(body)
    if body.get("stream"):
        chunks = [
            {"id": "test", "object": "chat.completion.chunk", "created": 1, "model": "test", "choices": [{"index": 0, "delta": {"content": "今天的云很好看。"}, "finish_reason": None}]},
            {"id": "test", "object": "chat.completion.chunk", "created": 1, "model": "test", "choices": [{"index": 0, "delta": {"content": "\n\n想听听你今天的故事。"}, "finish_reason": None}]},
            {"id": "test", "object": "chat.completion.chunk", "created": 1, "model": "test", "choices": [], "usage": {"prompt_tokens": 60, "completion_tokens": 15, "total_tokens": 75}},
        ]
        payload = "".join("data: " + json.dumps(chunk) + "\n\n" for chunk in chunks) + "data: [DONE]\n\n"
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=payload.encode())
    return httpx.Response(200, json={"id": "test-memory", "object": "chat.completion", "created": 1, "model": "test", "choices": [{"index": 0, "message": {"role": "assistant", "content": '["用户喜欢雨天。"]'}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 30, "completion_tokens": 10, "total_tokens": 40}})


def test_model(settings):
    return AsyncOpenAI(api_key="test", base_url="https://test.invalid/v1", max_retries=0,
                       http_client=httpx.AsyncClient(transport=httpx.MockTransport(model_transport)))


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()
        cls.model_patch = patch.object(ai, "client", test_model)
        cls.model_patch.start()

    @classmethod
    def tearDownClass(cls):
        cls.model_patch.stop()
        cls.client.__exit__(None, None, None)
        TEST_DATA.cleanup()

    def setUp(self):
        self.client.cookies.clear()
        self.username = "test_" + uuid.uuid4().hex[:12]
        response = self.client.post('/api/auth/register', json={"username": self.username, "password": "test-password-42", "nickname": "测试朋友", "invite": "test-invite"})
        # Auth rate limiting is separately tested; avoid coupling test order.
        if response.status_code == 429:
            from backend.main import auth_attempts
            auth_attempts.clear()
            response = self.client.post('/api/auth/register', json={"username": self.username, "password": "test-password-42", "nickname": "测试朋友", "invite": "test-invite"})
        self.assertEqual(response.status_code, 200, response.text)
        self.user = response.json()
        self.cid = self.client.get('/api/characters').json()[0]['id']

    def chat(self, text="你好"):
        response = self.client.post(f'/api/characters/{self.cid}/chat', json={"content": text})
        self.assertEqual(response.status_code, 200, response.text)
        return [json.loads(line) for line in response.text.splitlines()]

    def test_auth_cookie_isolation_and_login(self):
        self.assertTrue(self.user['server_configured'])
        self.assertNotIn('password', self.user)
        self.assertNotIn('api_key', self.user)
        old_cookie = self.client.cookies.get('qingliao_session')
        self.client.post('/api/auth/logout')
        self.assertEqual(self.client.get('/api/me').status_code, 401)
        self.assertEqual(self.client.post('/api/auth/login', json={"username": self.username, "password": "wrong-password"}).status_code, 401)
        logged = self.client.post('/api/auth/login', json={"username": self.username, "password": "test-password-42"})
        self.assertEqual(logged.status_code, 200)
        self.assertIn('HttpOnly', logged.headers['set-cookie'])
        with TestClient(app) as other:
            other.post('/api/auth/register', json={"username": "other_" + uuid.uuid4().hex[:8], "password": "test-password-42", "invite": "test-invite"})
            for path in ('messages', 'memories', 'documents', 'export'):
                self.assertEqual(other.get(f'/api/characters/{self.cid}/{path}').status_code, 404)
            self.assertEqual(other.post(f'/api/characters/{self.cid}/chat', json={"content": "test"}).status_code, 404)

    def test_stream_persistence_and_real_usage(self):
        events = self.chat()
        self.assertEqual(events[-1]['type'], 'done')
        self.assertEqual(events[-1]['usage'], {"prompt": 60, "completion": 15})
        rows = self.client.get(f'/api/characters/{self.cid}/messages').json()['items']
        self.assertEqual(rows[-1]['content'], '今天的云很好看。\n\n想听听你今天的故事。')
        self.assertEqual(rows[-2]['status'], 'done')
        self.assertEqual(rows[-1]['status'], 'done')
        usage = self.client.get('/api/usage').json()
        self.assertEqual(usage['today_messages'], 1)
        self.assertEqual(usage['total_tokens'], 75)

    def test_memory_document_and_retrieval(self):
        self.client.post(f'/api/characters/{self.cid}/memories', json={"content": "我的猫叫团子，喜欢吃鱼。"})
        doc = self.client.post(f'/api/characters/{self.cid}/documents', files={"file": ('world.md', '小镇的图书馆在海边。'.encode(), 'text/markdown')})
        self.assertEqual(doc.status_code, 200)
        self.chat('团子喜欢什么？图书馆在哪？')
        system = requests[-1]['messages'][0]['content']
        self.assertIn('团子', system)
        self.assertIn('图书馆', system)
        self.chat('我喜欢雨天。')
        # Complete pending batch-memory work on the server loop.
        self.client.portal.call(lambda: __import__('asyncio').sleep(.15))
        memories = self.client.get(f'/api/characters/{self.cid}/memories').json()
        self.assertTrue(any(m['source'] == 'auto' for m in memories))
        mid = memories[0]['id']
        self.assertEqual(self.client.put(f'/api/characters/{self.cid}/memories/{mid}', json={"content": "改正：我喜欢阴天。"}).status_code, 200)
        self.client.delete(f'/api/characters/{self.cid}/memories/{mid}')
        self.assertFalse(any(m['id'] == mid for m in self.client.get(f'/api/characters/{self.cid}/memories').json()))
        did = doc.json()['id']
        self.client.delete(f'/api/characters/{self.cid}/documents/{did}')
        self.assertEqual(self.client.get(f'/api/characters/{self.cid}/documents').json(), [])

    def test_daily_limit_survives_history_deletion(self):
        for _ in range(3):
            self.chat()
        self.client.delete(f'/api/characters/{self.cid}/messages')
        self.assertEqual(self.client.get('/api/usage').json()['today_messages'], 3)
        self.assertEqual(self.client.post(f'/api/characters/{self.cid}/chat', json={"content": "more"}).status_code, 429)

    def test_missing_key_and_upstream_failure_are_honest(self):
        with patch.object(config, 'API_KEY', ''):
            response = self.client.post(f'/api/characters/{self.cid}/chat', json={"content": "hello"})
            self.assertEqual(response.status_code, 422)
            self.assertIn('API Key', response.json()['detail'])
        def broken(settings):
            return AsyncOpenAI(api_key='test', base_url='https://test.invalid', max_retries=0,
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(401, json={"error": {"message": "invalid", "type": "authentication_error"}}))))
        with patch.object(ai, 'client', broken):
            events = self.chat()
        self.assertEqual(events[-1]['type'], 'error')
        rows = self.client.get(f'/api/characters/{self.cid}/messages').json()['items']
        self.assertEqual(rows[-1]['status'], 'failed')
        self.assertEqual(self.client.get('/api/usage').json()['today_messages'], 0)
        self.chat()  # Failure must release the in-flight slot.

    def test_csrf_and_input_bounds(self):
        self.assertEqual(self.client.put('/api/me', headers={"Origin": "https://elsewhere.invalid"}, json={"nickname": "x"}).status_code, 403)
        self.assertEqual(self.client.post(f'/api/characters/{self.cid}/chat', json={"content": " "}).status_code, 422)
        self.assertEqual(self.client.post(f'/api/characters/{self.cid}/chat', json={"content": "x" * 4001}).status_code, 422)
        self.assertEqual(self.client.post(f'/api/characters/{self.cid}/documents', files={"file": ('bad.html', b'<script>1</script>')}).status_code, 422)
        self.assertEqual(self.client.post(f'/api/characters/{self.cid}/documents', files={"file": ('bad.txt', b'\xff\xfe')}).status_code, 422)
        self.assertEqual(self.client.post(f'/api/characters/{self.cid}/documents', files={"file": ('large.txt', b'a' * (1024 * 1024 + 1))}).status_code, 413)

    def test_byok_encryption_and_server_key_boundary(self):
        profile = {"nickname": "我", "api_key": "private-test-key", "base_url": "https://example.com/v1", "model": "test-model"}
        with patch('backend.security.socket.getaddrinfo', return_value=[(2, 1, 6, '', ('93.184.216.34', 443))]):
            response = self.client.put('/api/me', json=profile)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn('private-test-key', response.text)
        row = store.one('SELECT * FROM users WHERE id=?', (self.user['id'],))
        self.assertNotEqual(row['api_key'], 'private-test-key')
        with patch('backend.security.socket.getaddrinfo', return_value=[(2, 1, 6, '', ('93.184.216.34', 443))]):
            settings = ai.provider(row)
        self.assertEqual(settings[0], 'private-test-key')
        row['api_key'] = ''
        with self.assertRaises(ai.NotConfigured):
            ai.provider(row)

    def test_character_crud_and_export(self):
        created = self.client.post('/api/characters', json={"name": "海风", "greeting": "你好", "avatar": "sea"})
        self.assertEqual(created.status_code, 201)
        cid = created.json()['id']
        self.assertEqual(self.client.put(f'/api/characters/{cid}', json={"name": "小海", "avatar": "sea"}).status_code, 200)
        exported = self.client.get(f'/api/characters/{cid}/export').json()
        self.assertEqual(exported['character']['name'], '小海')
        self.assertEqual(exported['messages'][0]['content'], '你好')
        self.client.delete(f'/api/characters/{cid}')
        self.assertEqual(self.client.get(f'/api/characters/{cid}/messages').status_code, 404)


if __name__ == '__main__':
    unittest.main(verbosity=2)
