#!/usr/bin/env python
"""生成 bcrypt 密码哈希（cost=12，$2b$12$ 开头）。

用途：给种子数据的用户设密码，或手动重置某个用户的密码。
不依赖项目代码，装了 bcrypt 即可：pip install bcrypt
用法：python hash_password.py 你的密码
把输出整串复制去替换 users.password_hash（SQL 里用单引号包住，$ 不用转义）。
"""
import sys
import bcrypt

# Windows 控制台默认是 GBK，直接 print 中文可能报 UnicodeEncodeError。
# 必须在【任何输出之前】统一切到 UTF-8，否则会出现前半段 GBK、后半段 UTF-8
# 的混合输出，在不同终端里表现不一致。
# errors="replace" 保证即使终端不支持也不会崩，只是个别字符显示成 ?。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    if len(sys.argv) != 2:
        print("用法: python hash_password.py 你的密码")
        raise SystemExit(1)
    print(bcrypt.hashpw(sys.argv[1].encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8"))


if __name__ == "__main__":
    main()
