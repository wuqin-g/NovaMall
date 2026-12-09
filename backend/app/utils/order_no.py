import secrets
from datetime import datetime, timezone

# 生成电商订单号
def gen_order_no(user_id:int)->str:
    """NM+UTC时间戳（14）+用户id后4位（4）+随机数（6）=26字符"""
    now = datetime.now(timezone.utc)
    seq=secrets.randbelow(1_000_000)
    return f"NM{now:%Y%m%d%H%M%S}{user_id % 10000:04d}{seq:06d}"



def gen_trade_no()->str:
    return secrets.token_hex(16)








