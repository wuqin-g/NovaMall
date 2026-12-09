# NovaMall · 星云商城

NovaMall 是一个以商城业务为主线的后端练习项目。配套的 Vue 前端既能用 Mock 数据独立演示，也能连接真实 API。

**技术栈**：FastAPI、SQLAlchemy、MySQL、Redis、arq；Vue 3、TypeScript、Vite。

## 已实现

- 注册、登录、JWT 鉴权和后台权限控制。
- 商品浏览、购物车、优惠券和下单；使用 MySQL 事务和行锁处理下单时的库存扣减。
- 后台商品与订单管理；使用 Redis 预扣秒杀库存，arq 负责异步落单和超时关单。

支付和邮件均为模拟，默认配置仅用于本地开发。

## 快速体验

### 只看前端（Mock）

需要 Node.js 22.12 或更新版本。从仓库根目录运行：

```bash
cd frontend
npm ci
npm run dev
```

打开 [http://localhost:5173](http://localhost:5173)。开发环境默认走 Mock，不需要启动后端。演示账号：`zhangsan` / `user123`（顾客）、`admin` / `admin123`（管理员）。

### 连接真实后端

需要 Python 3.12 和 Docker Compose V2。在仓库根目录准备配置（不会覆盖已有文件）：

```bash
test -f .env || cp .env.example .env
test -f backend/.env || cp backend/.env.example backend/.env
```

新建配置时，把根目录 `.env` 中的 `MYSQL_EXPOSE_PORT` 和 `REDIS_EXPOSE_PORT` 分别改成 `3307` 和 `6380`，与 `backend/.env` 中的 `MYSQL_PORT`、`REDIS_PORT` 对应。若自行修改了端口或密码，两份配置要保持一致。

启动 Docker 后，在仓库根目录运行：

```bash
docker compose -f docker-compose.dev.yml up -d --wait
cd backend
python -m venv .venv
```

激活虚拟环境：Windows Git Bash 用 `source .venv/Scripts/activate`，macOS/Linux 用 `source .venv/bin/activate`。然后在 `backend/` 运行：

```bash
python -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

启动后打开 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) 查看 API。要让前端使用真实 API，在 `frontend/.env.development.local` 中加入以下配置，再重启前端：

```dotenv
VITE_USE_MOCK=false
VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

如需商品等演示数据，迁移完成后在仓库根目录对新库导入一次：

```bash
docker compose -f docker-compose.dev.yml exec -T mysql sh -c \
  'MYSQL_PWD="$MYSQL_PASSWORD" exec mysql -u "$MYSQL_USER" "$MYSQL_DATABASE"' < scripts/seed.sql
```

体验超时关单或秒杀落单时，另开终端，在 `backend/` 激活同一个虚拟环境并运行 `arq app.worker.WorkerSettings`。
