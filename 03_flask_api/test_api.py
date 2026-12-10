# -*- coding: utf-8 -*-
"""
Todo API 的自动化测试
运行：python -m unittest test_api -v
"""

import os
import tempfile
import unittest

from app import create_app


class TodoApiTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        db_path = os.path.join(self._tmp.name, "test.db")
        self.app = create_app(db_path=db_path, api_key="")  # 测试时关闭鉴权
        self.client = self.app.test_client()

    def tearDown(self):
        self._tmp.cleanup()

    # -------------------------------------------------- 基础
    def test_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["status"], "ok")

    def test_index(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("endpoints", r.get_json())

    # -------------------------------------------------- CRUD
    def test_create_and_get(self):
        r = self.client.post("/api/todos", json={"title": "买牛奶"})
        self.assertEqual(r.status_code, 201)
        data = r.get_json()
        self.assertEqual(data["title"], "买牛奶")
        self.assertFalse(data["done"])

        r2 = self.client.get(f"/api/todos/{data['id']}")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.get_json()["id"], data["id"])

    def test_create_validation(self):
        self.assertEqual(self.client.post("/api/todos", json={}).status_code, 400)
        self.assertEqual(self.client.post("/api/todos", json={"title": "  "}).status_code, 400)
        self.assertEqual(self.client.post("/api/todos", data="not json").status_code, 400)

    def test_update(self):
        created = self.client.post("/api/todos", json={"title": "写代码"}).get_json()
        r = self.client.patch(
            f"/api/todos/{created['id']}", json={"title": "写测试", "done": True}
        )
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertEqual(data["title"], "写测试")
        self.assertTrue(data["done"])

    def test_update_invalid(self):
        created = self.client.post("/api/todos", json={"title": "x"}).get_json()
        r = self.client.patch(f"/api/todos/{created['id']}", json={"done": "yes"})
        self.assertEqual(r.status_code, 400)

    def test_delete(self):
        created = self.client.post("/api/todos", json={"title": "待删除"}).get_json()
        self.assertEqual(self.client.delete(f"/api/todos/{created['id']}").status_code, 204)
        self.assertEqual(self.client.get(f"/api/todos/{created['id']}").status_code, 404)

    # -------------------------------------------------- 列表与筛选
    def test_list_and_filter(self):
        self.client.post("/api/todos", json={"title": "A"})
        b = self.client.post("/api/todos", json={"title": "B"}).get_json()
        self.client.patch(f"/api/todos/{b['id']}", json={"done": True})

        all_items = self.client.get("/api/todos").get_json()["items"]
        self.assertEqual(len(all_items), 2)

        done_items = self.client.get("/api/todos?done=true").get_json()["items"]
        self.assertEqual(len(done_items), 1)
        self.assertEqual(done_items[0]["title"], "B")

    # -------------------------------------------------- 鉴权
    def test_api_key(self):
        app = create_app(db_path=os.path.join(self._tmp.name, "auth.db"), api_key="secret")
        client = app.test_client()
        self.assertEqual(client.get("/api/todos").status_code, 401)
        ok = client.get("/api/todos", headers={"X-API-Key": "secret"})
        self.assertEqual(ok.status_code, 200)
        # /health 不受鉴权限制
        self.assertEqual(client.get("/health").status_code, 200)


if __name__ == "__main__":
    unittest.main()
