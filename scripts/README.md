# scripts —— 种子数据与辅助脚本

这个目录里是数据准备和压测用的小工具。**不含业务代码**，与 `backend/` 解耦，可以直接跑。

| 文件 | 作用 | 什么时候用 |
|---|---|---|
| `schema.sql` | 12 张表的完整 DDL（参考用） | 想一眼看到最终表结构，或不想跑 Alembic 时快速建表 |
| `seed.sql` | 种子数据：分类 / 商品 / 优惠券 / 秒杀活动 | 建完表后灌数据，开发调试阶段反复用 |
| `hash_password.py` | 生成 bcrypt 密码哈希 | 给用户设密码、手动改密码 |
| `concurrent_order_test.py` | 并发下单压测，验证不超卖 | 写完下单接口后，验证并发正确性（M2 核心验收项） |

---

## 一、完整的数据加载流程

数据库里的表**由 Alembic 管理**，`seed.sql` 只负责灌数据，不含建表语句。

```bash
# 1. 起中间件
docker compose -f docker-compose.dev.yml up -d

# 2. 建表（在 backend/ 目录，先把 models 写全、在 models/__init__.py 里 import）
cd backend
alembic revision --autogenerate -m "init"
alembic upgrade head

# 3. 灌种子数据（回到项目根目录）
cd ..
docker exec -i novamall-mysql mysql -unovamall -pnovamall123 novamall < scripts/seed.sql
```

不用 Docker、本机直连 mysql 客户端时：

```bash
mysql -unovamall -pnovamall123 -h 127.0.0.1 novamall < scripts/seed.sql
```

> ⚠️ **别用不带引号的 heredoc**（`<<EOF`）喂这个文件。`seed.sql` 里的 bcrypt 哈希含 `$2b$`，
> 无引号的 heredoc 会让 shell 把 `$2b` 当变量展开成空串，哈希就废了。
> 用上面的 `< 文件` 重定向最稳；必须用 heredoc 时写 `<<'EOF'`（带引号）。

灌完可以跑 `seed.sql` 末尾注释掉的那几条自检 SQL 核对（商品 100 条、图片 240 条、分类 27 条等）。

---

## 二、如何重新灌数据

种子数据是**全固定 id 的批量 INSERT**，重复灌会撞主键。两种做法：

**做法 A：只清数据，保留表结构（推荐，快）**

```bash
# 关外键检查，清掉这 8 张种子表（顺序无所谓，但先关约束最省事）
docker exec -i novamall-mysql mysql -unovamall -pnovamall123 novamall <<'SQL'
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE seckill_activities;
TRUNCATE TABLE user_coupons;
TRUNCATE TABLE coupons;
TRUNCATE TABLE product_images;
TRUNCATE TABLE products;
TRUNCATE TABLE categories;
TRUNCATE TABLE user_addresses;
TRUNCATE TABLE users;
SET FOREIGN_KEY_CHECKS = 1;
SQL

# 再灌一次
docker exec -i novamall-mysql mysql -unovamall -pnovamall123 novamall < scripts/seed.sql
```

> 注意：`orders` / `order_items` / `reviews` / `operation_logs` 不在种子范围，里面是你下单产生的数据。
> 想连它们一起清，就把上面几条 `TRUNCATE` 也补上（先删 `order_items`、`reviews` 再删 `orders`）。

**做法 B：彻底重来（连表一起删）**

```bash
docker compose -f docker-compose.dev.yml down -v     # -v 会删掉 MySQL 数据卷
docker compose -f docker-compose.dev.yml up -d
cd backend && alembic upgrade head                   # 重新建表
cd .. && docker exec -i novamall-mysql mysql -unovamall -pnovamall123 novamall < scripts/seed.sql
```

---

## 三、Demo 账号

| 用户名 | 密码 | 角色 |
|---|---|---|
| `admin` | `admin123` | admin（管理员） |
| `zhangsan` | `user123` | user（张三） |
| `lisi` | `user123` | user（李四） |
| `wangwu` | `user123` | user（王五） |

- zhangsan / lisi 各预置了 3 条收货地址（各含 1 个默认地址），可直接下单。
- zhangsan 预置了 5 张优惠券（含 unused / used / expired 三种状态），方便测券逻辑。

---

## 四、hash_password.py —— 生成 / 重置密码

用 `bcrypt` 直接生成哈希（本项目不用 passlib，见 backend README 的常见坑）。

```bash
pip install bcrypt                       # 只需一次
python scripts/hash_password.py 你的密码
# 输出: $2b$12$........（一长串）
```

**手动重置某个用户的密码**（把输出整串替换进去即可，`$` 在 SQL 里是普通字符，不用转义，但要保证 SQL 用单引号包住）：

```sql
-- 例：把 zhangsan 的密码改成 newpass123
UPDATE users
SET password_hash = '$2b$12$这里粘贴hash_password.py的输出',
    updated_at = '2026-09-14 00:00:00'
WHERE username = 'zhangsan';
```

> 注意：同一段密码每次都生成不同的哈希（bcrypt 每次加随机盐），这是正常的，都能校验通过。
> 校验时必须用 `bcrypt.checkpw(明文, 库里的哈希)`，不能直接比较字符串。

---

## 五、concurrent_order_test.py —— 并发下单测试

**验证目标**：同一件商品被 N 个请求同时抢购时，不会卖出超过库存的数量（不超卖）。

**依赖**：

```bash
pip install httpx
```

**用法**：

```bash
# 先启动后端（uvicorn app.main:app --reload --port 8000）

# 20 个并发抢商品 1（seed 里库存只有 8）
python scripts/concurrent_order_test.py --product-id 1 --users 20

# 50 个并发抢商品 14（库存 5），每单 1 件
python scripts/concurrent_order_test.py --product-id 14 --users 50

# 已有 token，跳过登录
python scripts/concurrent_order_test.py --product-id 1 --token eyJhbGciOi...

# 看全部参数
python scripts/concurrent_order_test.py --help
```

它会：查商品当前库存 → 用 N 个并发请求同时下单 → 统计成功/失败 → 再查库存 → 打印结论。

**期望看到的正确结果**（以商品 1 库存 8、并发 20 为例）：

```
成功下单    : 8
失败下单    : 12
成功售出    : 8 件
下单后库存  : 0
✅ 测试通过：库存扣减正确，未发现超卖。
```

**如果看到 ❌**，脚本会打印排查方向。含义是：成功数超过了初始库存，或库存被扣成负数。
常见原因：扣库存前没用 `SELECT ... FOR UPDATE` 锁商品行、锁和扣减不在同一事务、
乐观锁 `UPDATE` 没带 `version` 条件、Redis 预扣与 DB 落库不一致。

**接口契约需要适配时**：默认请求体是 `{"product_id": <id>, "quantity": <qty>}`。
如果你的下单接口走购物车契约（如 `{"address_id": 1, "cart_item_ids": [10]}`），用 `--body` 覆盖：

```bash
python scripts/concurrent_order_test.py --product-id 1 --users 20 \
  --body '{"address_id": {address_id}, "cart_item_ids": [{cart_item_id}]}'
```

**建议压的商品**（`seed.sql` 里库存紧张，容易压出问题）：
id `1`(库存8)、`14`(5)、`22`(7)、`25`(6)、`57`(4)、`79`(9)、`93`(3)。
另外 id `3`/`13`/`75` 库存为 0，可以拿来验证售罄拦截。

---

## 六、seed.sql 里那些"故意设计"的数据

灌数据时别把它们当脏数据删掉，它们是专门给你做测试的：

| 设计 | 数据 | 用来测什么 |
|---|---|---|
| 库存 = 0 | 商品 id 3 / 13 / 75 | 售罄拦截 |
| 库存 1~10 | id 1 / 14 / 22 / 25 / 57 / 79 / 93 | 并发超卖、Redis 预扣 |
| status = 0 | 商品 id 26 / 47 / 61 | 前台列表 / 详情要过滤下架商品 |
| is_deleted = 1 | 商品 id 42 | 软删除过滤（所有查询都要带 `is_deleted=0`） |
| 已过期券 | coupons id 5（end_at 2026-08-31） | 券过期逻辑 |
| 秒杀三态 | 进行中 / 未开始 / 已结束 | 活动状态校验、抢购 |
