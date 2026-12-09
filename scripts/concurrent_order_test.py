#!/usr/bin/env python
"""NovaMall · 并发下单测试 —— 验证库存不超卖。

用 httpx + asyncio 对【同一个商品】同时发起 N 个下单请求，
对比下单前后的库存，判断后端有没有把并发处理好
（SELECT ... FOR UPDATE 行锁 / version 乐观锁 / Redis 预扣减）。

判断标准：
  · 成功下单数 × 每单数量 不应超过 下单前库存；
  · 下单后库存不能为负；
  · 若全部符合 → ✅ 说明没超卖；否则 → ❌ 说明存在超卖 bug。

依赖：pip install httpx
用法：python concurrent_order_test.py --product-id 1 --users 20
详细说明见 scripts/README.md。
"""
import argparse
import asyncio
import json
import sys
import time
import unicodedata

try:
    import httpx
except ImportError:  # pragma: no cover
    sys.stderr.write("缺少依赖 httpx，请先执行: pip install httpx\n")
    raise SystemExit(2)

if hasattr(sys.stdout, "reconfigure"):  # 防 Windows 控制台 GBK 编码报错
    sys.stdout.reconfigure(encoding="utf-8")


# --------------------------------------------------------------------------- #
# 小工具
# --------------------------------------------------------------------------- #
def disp_width(s: str) -> int:
    """按终端显示宽度计算字符串宽度（中文算 2）。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def pad(s: str, width: int) -> str:
    """右侧补空格到指定显示宽度。"""
    return s + " " * max(0, width - disp_width(s))


def find_key(obj, key):
    """在嵌套的 JSON（dict/list）里递归找第一个同名 key，兼容统一响应体外层包裹。"""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = find_key(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_key(v, key)
            if r is not None:
                return r
    return None


# --------------------------------------------------------------------------- #
# HTTP 操作
# --------------------------------------------------------------------------- #
async def login(client, username, password):
    """登录并取出 access_token；失败返回 None。"""
    try:
        resp = await client.post("/auth/login", json={"username": username, "password": password})
    except httpx.HTTPError as e:
        return None, f"网络错误: {e}"
    if resp.status_code >= 400:
        return None, f"HTTP {resp.status_code}"
    try:
        token = find_key(resp.json(), "access_token")
    except Exception:
        token = None
    return (token, None) if token else (None, "响应里没有 access_token")


async def get_stock(client, path, product_id):
    """查商品当前库存。"""
    url = path.format(product_id=product_id)
    resp = await client.get(url)
    resp.raise_for_status()
    stock = find_key(resp.json(), "stock")
    if stock is None:
        raise ValueError("商品响应里找不到 stock 字段")
    return int(stock)


async def register_user(client, username, password):
    """注册一个临时压测用户。已存在也算成功（重复跑脚本时会遇到）。"""
    try:
        resp = await client.post("/auth/register", json={
            "username": username,
            "email": username + "@example.com",
            "password": password,
            "confirm_password": password,
            "nickname": username,
        })
    except httpx.HTTPError as e:
        return False, "网络错误: %s" % e

    if resp.status_code < 400:
        return True, None
    try:
        if find_key(resp.json(), "code") == 2001:      # 用户名已存在
            return True, None
    except Exception:
        pass
    return False, "HTTP %d" % resp.status_code


def _unwrap(resp):
    """取出统一响应体里的 data 字段。"""
    try:
        body = resp.json()
    except Exception:
        return None
    return body.get("data") if isinstance(body, dict) else None


async def ensure_address(client, token, index):
    """确保该用户有收货地址，返回可用的 address_id。

    新注册的用户地址簿是空的，而下单必须有 address_id ——
    少了这一步，所有请求都会因为「收货地址不存在」失败。
    """
    headers = {"Authorization": "Bearer " + token}

    try:
        resp = await client.get("/users/addresses", headers=headers)
        if resp.status_code < 400:
            items = _unwrap(resp)
            if isinstance(items, list) and items:
                return int(items[0]["id"])
    except httpx.HTTPError:
        pass

    payload = {
        "receiver_name": "压测用户%d" % index,
        "receiver_phone": "13800138000",
        "province": "浙江省",
        "city": "杭州市",
        "district": "西湖区",
        "detail": "并发测试地址 %d 号" % index,
        "is_default": 1,
    }
    try:
        resp = await client.post("/users/addresses", headers=headers, json=payload)
    except httpx.HTTPError:
        return None

    created = _unwrap(resp)
    if isinstance(created, dict) and "id" in created:
        return int(created["id"])
    return None


async def add_to_cart(client, token, product_id, quantity):
    """把目标商品放进该用户的购物车。

    下单契约是 {address_id, cart_item_ids}，商品必须先在购物车里，
    否则会被后端以「购物车为空」拒绝。
    """
    try:
        resp = await client.post(
            "/cart/items",
            headers={"Authorization": "Bearer " + token},
            json={"product_id": product_id, "quantity": quantity},
        )
    except httpx.HTTPError:
        return False
    return resp.status_code < 400


async def create_order(client, order_path, headers, body, timeout):
    """发起一次下单。返回 (是否成功, 状态码/错误, 服务端消息)。"""
    try:
        resp = await client.post(order_path, headers=headers, json=body, timeout=timeout)
    except httpx.HTTPError as e:
        return False, "ERR", f"网络错误: {e}"

    detail = ""
    try:
        data = resp.json()
        detail = str(find_key(data, "message") or find_key(data, "detail") or find_key(data, "msg") or "")
    except Exception:
        data = None

    ok = 200 <= resp.status_code < 300
    if ok and isinstance(data, dict) and isinstance(data.get("code"), int):
        ok = data["code"] in (0, 200)          # 统一响应体：code 非 0 视为业务失败
    return ok, str(resp.status_code), detail


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
async def run(args):
    base = args.base_url.rstrip("/")
    accounts = []
    for pair in args.accounts.split(","):
        pair = pair.strip()
        if pair:
            u, _, p = pair.partition(":")
            accounts.append((u, p or "user123"))

    line = "=" * 60
    print(line)
    print("NovaMall · 并发下单测试（库存不超卖验证）")
    print(line)
    print(pad("接口地址", 12) + ": " + base)
    print(pad("目标商品", 12) + ": id=" + str(args.product_id))
    print(pad("每单数量", 12) + ": " + str(args.quantity))
    print(pad("并发请求数", 12) + ": " + str(args.users))
    print(pad("下单接口", 12) + ": POST " + args.order_path)
    print("-" * 60)

    limits = httpx.Limits(max_connections=max(args.users + 5, 20), max_keepalive_connections=20)
    async with httpx.AsyncClient(base_url=base, limits=limits, timeout=args.timeout) as client:
        # 1) 准备并发用户
        #
        # 下单契约是 {address_id, cart_item_ids}：商品必须先在购物车里，
        # 且下单后该条目会被移出购物车。所以「N 个并发下单」必须是
        # N 个不同的用户，每人各自有地址、购物车里都有这个商品。
        #
        # 这一步很关键：少了任何一个前置条件，请求都会被后端【正确地】拒绝，
        # 于是测出来的「0 个成功」是环境问题而不是并发问题，会让人误判。
        tokens = []
        if args.token:
            tokens = [args.token]
            print("鉴权方式     : 使用 --token（单用户，购物车只能下单一次）")
        else:
            print("鉴权方式     : 账号登录")
            for u, p in accounts:
                token, err = await login(client, u, p)
                if token:
                    tokens.append(token)
                    print("  ✓ 登录成功 %s" % u)
                else:
                    print("  ✗ 登录失败 %s: %s" % (u, err))

        # 账号不够就注册临时用户。否则并发数上不去，根本压不出超卖
        if args.auto_register and not args.token:
            need = args.users - len(tokens)
            if need > 0:
                stamp = str(int(time.time()))[-6:]
                print("  · 账号不足，自动注册 %d 个临时用户 ..." % need)
                for i in range(need):
                    uname = "ct_%s_%d" % (stamp, i)
                    ok, err = await register_user(client, uname, args.password)
                    if not ok:
                        print("    ✗ 注册失败 %s: %s" % (uname, err))
                        continue
                    token, _ = await login(client, uname, args.password)
                    if token:
                        tokens.append(token)
                print("  ✓ 现有可用登录态 %d 个" % len(tokens))

        if not tokens:
            print("\n❌ 没有任何可用登录态，无法继续。请检查账号或改用 --token。")
            return 2

        # 2) 为每个用户准备地址 + 购物车
        sessions = []
        if args.prepare_cart:
            print("  · 准备收货地址与购物车 ...")
            for i, token in enumerate(tokens):
                address_id = await ensure_address(client, token, i)
                if address_id is None:
                    continue
                if not await add_to_cart(client, token, args.product_id, args.quantity):
                    continue
                sessions.append({"token": token, "address_id": address_id})
            print("  ✓ 就绪用户 %d 个" % len(sessions))
            if not sessions:
                print("\n❌ 没有准备好任何用户，无法继续。")
                print("   检查：商品是否存在且已上架、库存是否 > 0、账号是否有权限下单。")
                return 2
        else:
            sessions = [{"token": t, "address_id": args.address_id} for t in tokens]

        if args.users > len(sessions):
            print("  ⚠️ 并发数 %d > 就绪用户数 %d：多出来的请求会复用同一批购物车，"
                  % (args.users, len(sessions)))
            print("     而一个购物车条目只能下单一次，所以实际最多成功 %d 单。" % len(sessions))
            print("     想压出更高的并发，去掉 --no-auto-register 让脚本自动注册用户。")

        # 2) 记录下单前库存
        try:
            stock_before = await get_stock(client, args.product_path, args.product_id)
        except Exception as e:
            print("\n❌ 读取商品库存失败: %s" % e)
            print("   确认后端已启动、商品 id 正确、接口路径对得上（--product-path）。")
            return 2
        print("-" * 60)
        print(pad("下单前库存", 12) + ": " + str(stock_before))
        print("-" * 60)
        print("发起 " + str(args.users) + " 个并发下单请求 ...")

        # 3) 并发下单
        template = args.body
        prepared = []
        for i in range(args.users):
            session = sessions[i % len(sessions)]
            body = (template
                    .replace("{product_id}", str(args.product_id))
                    .replace("{quantity}", str(args.quantity))
                    .replace("{address_id}", str(session["address_id"]))
                    .replace("{cart_item_id}", str(args.cart_item_id)))
            prepared.append((session["token"], json.loads(body)))

        async def one(idx, token, body):
            return await create_order(client, args.order_path,
                                      {"Authorization": "Bearer " + token}, body, args.timeout)

        results = await asyncio.gather(*(one(i, t, b) for i, (t, b) in enumerate(prepared)))

        # 4) 记录下单后库存
        try:
            stock_after = await get_stock(client, args.product_path, args.product_id)
        except Exception as e:
            stock_after = None
            print("⚠️ 读取下单后库存失败: %s" % e)

    success = sum(1 for ok, _, _ in results if ok)
    failure = len(results) - success
    bought = success * args.quantity

    # 失败原因归类
    reasons = {}
    for ok, code, msg in results:
        if not ok:
            key = code + ((" " + msg[:40]) if msg else "")
            reasons[key] = reasons.get(key, 0) + 1

    print("-" * 60)
    print(pad("成功下单", 12) + ": " + str(success))
    print(pad("失败下单", 12) + ": " + str(failure))
    if reasons:
        print("  " + pad("失败原因", 10) + ":")
        for k, v in sorted(reasons.items(), key=lambda x: -x[1]):
            print("    - " + pad(k, 30) + " ×" + str(v))
    print(pad("成功售出", 12) + ": " + str(bought) + " 件")
    print(pad("下单后库存", 12) + ": " + ("查询失败" if stock_after is None else str(stock_after)))
    print("-" * 60)

    # 5) 断言
    oversold = bought > stock_before or (stock_after is not None and stock_after < 0)
    conserved = (stock_after is None) or (stock_after == stock_before - bought)

    if oversold:
        print("❌ 测试失败：检测到超卖！")
        print("   成功卖出 %d 件，但下单前库存只有 %d 件。" % (bought, stock_before))
        if stock_after is not None and stock_after < 0:
            print("   且下单后库存为负数（%d）。" % stock_after)
        print("   这说明并发下单没有做到原子扣减。排查方向：")
        print("     · 扣库存前有没有 SELECT ... FOR UPDATE 锁住商品行？")
        print("     · 事务边界对不对？锁和扣减必须在同一个事务里。")
        print("     · 若是乐观锁，UPDATE 有没有带 version 条件并检查影响行数？")
        print("     · 若是 Redis 预扣，Lua 脚本 / DECR 与 DB 落库是否保持一致？")
        return 1

    if stock_after is not None and not conserved:
        print("⚠️ 结果存疑：成功卖出 %d 件，但库存从 %d 变成 %d（应为 %d）。"
              % (bought, stock_before, stock_after, stock_before - bought))
        print("   没有超卖，但库存对不上，检查是否有其他扣减来源或回滚逻辑。")
        return 1

    if success == 0 and stock_before > 0:
        print("⚠️ 一个都没成功，也没有超卖。多半是请求本身被拒了，看上面的失败原因。")
        print("   常见：未登录/鉴权失败、请求体字段不对（用 --body 适配你的接口契约）。")
        return 1

    print("✅ 测试通过：库存扣减正确，未发现超卖。")
    print("   成功卖出 %d 件，库存 %d → %d，符合预期。" % (bought, stock_before, stock_after))
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        description="NovaMall 并发下单测试：验证同一商品在并发下单时不会超卖。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python concurrent_order_test.py --product-id 1 --users 20\n"
            "  python concurrent_order_test.py --product-id 14 --users 50 --quantity 1\n"
            "  python concurrent_order_test.py --product-id 1 --users 20 --no-auto-register\n\n"
            "说明:\n"
            "  · 默认请求体对齐项目的下单契约：\n"
            "    {\"address_id\": <id>, \"cart_item_ids\": [<product_id>], \"remark\": \"并发下单测试\"}\n"
            "    注意 cart_item_ids 里放的是【商品 id】（购物车 Hash 的 field）。\n"
            "  · 脚本会自动完成前置准备：登录 → 补收货地址 → 加购物车 → 并发下单。\n"
            "    账号不够时还会自动注册临时用户（用户名形如 ct_123456_0），\n"
            "    因为一个购物车条目只能下单一次，N 个并发必须是 N 个不同用户。\n"
            "    不想要临时账号就加 --no-auto-register，此时并发上限 = 账号数。\n"
            "  · 目标商品选 seed 数据里库存紧张的（id 1/14/22/25/57/79/93），\n"
            "    并发数设得比库存大，才能压出超卖。"
        ),
    )
    p.add_argument("--base-url", default="http://localhost:8000/api/v1",
                   help="API 根地址（默认 http://localhost:8000/api/v1）")
    p.add_argument("--product-id", type=int, required=True, help="要抢购的商品 id（必填）")
    p.add_argument("--quantity", type=int, default=1, help="每单购买数量（默认 1）")
    p.add_argument("--users", type=int, default=20, help="并发请求数 / 用户数（默认 20）")
    p.add_argument("--token", default=None, help="直接指定 access_token，跳过登录")
    p.add_argument("--accounts", default="zhangsan:user123,lisi:user123,wangwu:user123",
                   help="自动登录用的账号，格式 user:pass 逗号分隔")
    p.add_argument("--password", default="user123", help="自动注册临时用户时使用的密码")
    p.add_argument("--order-path", default="/orders", help="下单接口路径（默认 /orders）")
    p.add_argument("--product-path", default="/products/{product_id}",
                   help="商品详情接口路径，含 {product_id} 占位（默认 /products/{product_id}）")
    p.add_argument("--body",
                   default='{"address_id": {address_id}, "cart_item_ids": [{product_id}], '
                           '"remark": "并发下单测试"}',
                   help="下单请求体 JSON 模板，占位符支持 {product_id} {quantity} "
                        "{address_id} {cart_item_id}")
    p.add_argument("--address-id", type=int, default=1,
                   help="不使用自动准备时，请求里 {address_id} 的取值")
    p.add_argument("--cart-item-id", type=int, default=1, help="请求里 {cart_item_id} 的取值")
    p.add_argument("--prepare-cart", dest="prepare_cart", action="store_true", default=True,
                   help="自动准备地址与购物车（默认开启）")
    p.add_argument("--no-prepare-cart", dest="prepare_cart", action="store_false",
                   help="跳过准备步骤，直接用 --body 发请求")
    p.add_argument("--auto-register", dest="auto_register", action="store_true", default=True,
                   help="账号不足时自动注册临时用户（默认开启）")
    p.add_argument("--no-auto-register", dest="auto_register", action="store_false",
                   help="只用 --accounts 里的账号")
    p.add_argument("--timeout", type=float, default=15.0, help="单次请求超时秒数（默认 15）")
    return p


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(build_parser().parse_args())))
