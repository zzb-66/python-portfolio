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

# /demo 的内置演示页（纯静态 HTML + 调用本接口的 JS，用于演示与截图）
DEMO_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Todo API 演示</title>
<style>
  body{font-family:"Microsoft YaHei",Arial,sans-serif;background:#f5f7fa;margin:0;padding:30px;color:#1f2937}
  .wrap{max-width:620px;margin:0 auto;background:#fff;border-radius:12px;padding:26px 30px;box-shadow:0 2px 12px rgba(0,0,0,.08)}
  h1{font-size:20px;margin:0 0 4px;color:#1F4E78}
  .sub{color:#6b7280;font-size:13px;margin-bottom:18px}
  .row{display:flex;gap:8px;margin-bottom:14px}
  .row input{flex:1;padding:10px 12px;border:1px solid #d1d5db;border-radius:8px;font-size:14px;outline:none}
  .row input:focus{border-color:#1F4E78}
  li input[type=checkbox]{flex:none;width:16px;height:16px}
  button{padding:10px 16px;border:none;border-radius:8px;background:#1F4E78;color:#fff;cursor:pointer;font-size:14px}
  ul{list-style:none;padding:0;margin:0}
  li{display:flex;align-items:center;gap:10px;padding:12px 8px;border-bottom:1px solid #f0f2f5}
  li .title{flex:1;font-size:14px}
  li.done .title{text-decoration:line-through;color:#9ca3af}
  .del{background:#fee2e2;color:#b91c1c;padding:6px 10px;font-size:12px}
  .meta{margin-top:16px;font-size:12px;color:#9ca3af}
</style></head><body>
<div class="wrap">
  <h1>Todo API 演示</h1>
  <div class="sub">Flask + SQLite · 增删改查实时调用 REST 接口</div>
  <div class="row"><input id="t" placeholder="输入待办事项，回车添加"><button onclick="add()">添加</button></div>
  <ul id="list"></ul>
  <div class="meta">接口：GET/POST /api/todos · PATCH/DELETE /api/todos/&lt;id&gt;</div>
</div>
<script>
async function load(){
  const r=await fetch('/api/todos'); const d=await r.json();
  const ul=document.getElementById('list'); ul.innerHTML='';
  d.items.forEach(t=>{
    const li=document.createElement('li'); if(t.done) li.className='done';
    li.innerHTML='<input type="checkbox" '+(t.done?'checked':'')+' onchange="toggle('+t.id+',this.checked)"><span class="title"></span><button class="del" onclick="del('+t.id+')">删除</button>';
    li.querySelector('.title').textContent=t.title;
    ul.appendChild(li);
  });
}
async function add(){const i=document.getElementById('t');const v=i.value.trim();if(!v)return;
  await fetch('/api/todos',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:v})});i.value='';load();}
async function toggle(id,done){await fetch('/api/todos/'+id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({done:done})});load();}
async function del(id){await fetch('/api/todos/'+id,{method:'DELETE'});load();}
document.getElementById('t').addEventListener('keydown',e=>{if(e.key==='Enter')add()});
load();
</script></body></html>"""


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

    @app.get("/demo")
    def demo():
        """一个调用本接口的小页面，方便浏览器里直接体验。"""
        return DEMO_HTML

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
