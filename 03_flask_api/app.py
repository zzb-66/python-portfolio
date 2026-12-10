# -*- coding: utf-8 -*-
"""
一个迷你 REST API：待办事项（Todo）
==================================

技术栈：Flask + SQLite（Python 自带 sqlite3，无需额外数据库）
特点：
  - 标准 REST 风格：GET / POST / PATCH / DELETE
  - JSON 请求与响应，状态码规范（200/201/204/400/401/404）
  - 可选 API Key 鉴权（设置环境变量 API_KEY 后生效）
  - 用工厂函数 create_app() 方便写测试

启动：
  python app.py
  # 或 flask --app app run --debug

接口：
  GET    /                     查看接口说明
  GET    /health               健康检查
  GET    /api/todos            列表（?done=true / ?done=false 可筛选）
  POST   /api/todos            新建  {"title": "买牛奶"}
  GET    /api/todos/<id>       查看单条
  PATCH  /api/todos/<id>       修改  {"title": "...", "done": true}
  DELETE /api/todos/<id>       删除
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MAX_TITLE_LEN = 200


# ------------------------------------------------------------------ 数据库
def _init_db(db_path: str) -> None:
    # 注意：sqlite3 的 with 语句只负责提交/回滚事务，不会关闭连接，
    # 所以这里用 try/finally 显式 close，否则 Windows 上文件会被占用而删不掉。
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS todos (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT    NOT NULL,
                done       INTEGER NOT NULL DEFAULT 0,
                created_at TEXT    NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
        "created_at": row["created_at"],
    }


# ------------------------------------------------------------------ 应用工厂
def create_app(db_path: str | None = None, api_key: str | None = None) -> Flask:
    app = Flask(__name__)

    app.config["DB_PATH"] = db_path or os.environ.get("TODO_DB", os.path.join(BASE_DIR, "todos.db"))
    # api_key 显式传入时优先（测试传 "" 关闭鉴权）；否则读环境变量
    app.config["API_KEY"] = api_key if api_key is not None else os.environ.get("API_KEY", "")

    _init_db(app.config["DB_PATH"])

    # -------- 数据库连接（每个请求一个连接，用完自动关闭） --------
    def get_db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    # -------- 可选鉴权 --------
    @app.before_request
    def check_auth():
        key = app.config.get("API_KEY")
        if not key or request.path == "/health":
            return None
        if request.headers.get("X-API-Key") != key:
            return jsonify(error="unauthorized", message="缺少或错误的 X-API-Key"), 401
        return None

    # -------- 通用错误处理 --------
    @app.errorhandler(404)
    def not_found(_e):
        return jsonify(error="not_found", message="资源不存在"), 404

    @app.errorhandler(405)
    def method_not_allowed(_e):
        return jsonify(error="method_not_allowed", message="不支持的请求方法"), 405

    # -------- 根路径：接口说明 --------
    @app.get("/")
    def index():
        return jsonify(
            name="Todo API",
            version="1.0",
            endpoints={
                "GET /health": "健康检查",
                "GET /api/todos": "列表，可加 ?done=true|false",
                "POST /api/todos": "新建，body: {title}",
                "GET /api/todos/<id>": "单条",
                "PATCH /api/todos/<id>": "修改，body: {title?, done?}",
                "DELETE /api/todos/<id>": "删除",
            },
        )

    @app.get("/health")
    def health():
        return jsonify(status="ok", time=datetime.now(timezone.utc).isoformat())

    # -------- 列表 --------
    @app.get("/api/todos")
    def list_todos():
        db = get_db()
        sql = "SELECT * FROM todos"
        params = []

        done_filter = request.args.get("done")
        if done_filter is not None:
            if done_filter.lower() not in ("true", "false", "1", "0"):
                return jsonify(error="bad_request", message="done 只能是 true/false"), 400
            sql += " WHERE done = ?"
            params.append(1 if done_filter.lower() in ("true", "1") else 0)

        sql += " ORDER BY id DESC"
        rows = db.execute(sql, params).fetchall()
        return jsonify(count=len(rows), items=[_row_to_dict(r) for r in rows])

    # -------- 新建 --------
    @app.post("/api/todos")
    def create_todo():
        payload = request.get_json(silent=True)
        if payload is None:
            return jsonify(error="bad_request", message="请求体必须是 JSON"), 400

        title = payload.get("title")
        if not isinstance(title, str) or not title.strip():
            return jsonify(error="bad_request", message="title 不能为空"), 400
        title = title.strip()
        if len(title) > MAX_TITLE_LEN:
            return jsonify(error="bad_request", message=f"title 最长 {MAX_TITLE_LEN} 字符"), 400

        created = datetime.now(timezone.utc).isoformat()
        db = get_db()
        cur = db.execute(
            "INSERT INTO todos (title, done, created_at) VALUES (?, 0, ?)",
            (title, created),
        )
        db.commit()

        row = db.execute("SELECT * FROM todos WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(_row_to_dict(row)), 201

    # -------- 单条 --------
    @app.get("/api/todos/<int:todo_id>")
    def get_todo(todo_id: int):
        row = get_db().execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
        if row is None:
            return jsonify(error="not_found", message=f"id={todo_id} 不存在"), 404
        return jsonify(_row_to_dict(row))

    # -------- 修改 --------
    @app.patch("/api/todos/<int:todo_id>")
    def update_todo(todo_id: int):
        db = get_db()
        row = db.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
        if row is None:
            return jsonify(error="not_found", message=f"id={todo_id} 不存在"), 404

        payload = request.get_json(silent=True)
        if payload is None:
            return jsonify(error="bad_request", message="请求体必须是 JSON"), 400

        updates, params = [], []

        if "title" in payload:
            title = payload["title"]
            if not isinstance(title, str) or not title.strip():
                return jsonify(error="bad_request", message="title 不能为空"), 400
            title = title.strip()
            if len(title) > MAX_TITLE_LEN:
                return jsonify(error="bad_request", message=f"title 最长 {MAX_TITLE_LEN} 字符"), 400
            updates.append("title = ?")
            params.append(title)

        if "done" in payload:
            if not isinstance(payload["done"], bool):
                return jsonify(error="bad_request", message="done 必须是布尔值"), 400
            updates.append("done = ?")
            params.append(1 if payload["done"] else 0)

        if not updates:
            return jsonify(error="bad_request", message="没有可更新的字段"), 400

        params.append(todo_id)
        db.execute(f"UPDATE todos SET {', '.join(updates)} WHERE id = ?", params)
        db.commit()

        row = db.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
        return jsonify(_row_to_dict(row))

    # -------- 删除 --------
    @app.delete("/api/todos/<int:todo_id>")
    def delete_todo(todo_id: int):
        db = get_db()
        cur = db.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        db.commit()
        if cur.rowcount == 0:
            return jsonify(error="not_found", message=f"id={todo_id} 不存在"), 404
        return "", 204

    return app


# flask --app app run  /  python app.py 都能用
app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
