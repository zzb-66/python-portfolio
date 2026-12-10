# 迷你 Todo REST API（Flask + SQLite）

一个标准 REST 风格的小接口，带参数校验、状态码、可选鉴权和单元测试。

![效果预览](../docs/screenshots/flask_api.jpg)

## 安装

```bash
pip install -r requirements.txt
```

## 启动

```bash
python app.py
# 或
flask --app app run --debug
```

默认地址：`http://127.0.0.1:5000`
打开 `http://127.0.0.1:5000/demo` 可在浏览器里直接体验增删改查。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 接口说明 |
| GET | `/health` | 健康检查 |
| GET | `/demo` | 内置演示页（浏览器体验增删改查） |
| GET | `/api/todos` | 列表（`?done=true` / `?done=false` 筛选） |
| POST | `/api/todos` | 新建，body: `{"title": "买牛奶"}` |
| GET | `/api/todos/<id>` | 查看单条 |
| PATCH | `/api/todos/<id>` | 修改，body: `{"title": "...", "done": true}` |
| DELETE | `/api/todos/<id>` | 删除 |

## 示例

```bash
# 新建
curl -X POST http://127.0.0.1:5000/api/todos ^
     -H "Content-Type: application/json" ^
     -d "{\"title\":\"买牛奶\"}"

# 列表
curl http://127.0.0.1:5000/api/todos

# 标记完成
curl -X PATCH http://127.0.0.1:5000/api/todos/1 ^
     -H "Content-Type: application/json" ^
     -d "{\"done\":true}"

# 删除
curl -X DELETE http://127.0.0.1:5000/api/todos/1
```

## 鉴权（可选）

设置环境变量即可开启 API Key 校验：

```powershell
$env:API_KEY="your-secret"
python app.py
```

开启后，除 `/health` 外的请求都要带请求头：

```
X-API-Key: your-secret
```

## 测试

```bash
python -m unittest test_api -v
```

覆盖：CRUD、参数校验、列表筛选、鉴权、404。

## 可以继续扩展的方向

- 用户注册/登录（JWT）
- 分页、排序
- 用 SQLAlchemy 替换手写 SQL
- Docker 化部署
- 加一个简单前端页面
