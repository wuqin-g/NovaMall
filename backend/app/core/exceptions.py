from enum import IntEnum

class ErrorCode(IntEnum):
    SUCCESS=0


    # ---- 1xxx 通用/系统 ----
    VALIDATION = 1001  # 400 业务层校验（Pydantic 管不到的，如「结束时间早于开始时间」）
    UNAUTHORIZED = 1002  # 401 没带 token / 无效 / 过期 / 已在黑名单
    FORBIDDEN = 1003  # 403 普通用户访问 admin 接口
    NOT_FOUND = 1004  # 404 通用兜底
    TOO_MANY_REQUESTS = 1005  # 429 触发限流
    INTERNAL = 1006  # 500 未捕获异常
    DEPENDENCY_UNAVAILABLE = 1007  # 500 /health/db、/health/redis 探针失败

    # ---- 2xxx 用户与认证 ----
    USERNAME_TAKEN = 2001  # 400 用户名已存在
    EMAIL_TAKEN = 2002  # 400 邮箱已被注册
    BAD_CREDENTIALS = 2003  # 400 用户名或密码错误（故意不区分是哪个错）
    USER_DISABLED = 2004  # 403 账号已被禁用
    LOGIN_TOO_MANY_FAILURES = 2005  # 429 15 分钟内失败 ≥ 5 次
    WRONG_OLD_PASSWORD = 2006  # 400 修改密码时原密码不对
    CAPTCHA_INVALID = 2007  # 400 验证码错误或已过期
    USER_NOT_FOUND = 2008  # 404
    TOKEN_EXPIRED = 2009  # 401 refresh token 不在白名单（已登出/已被轮换掉）→ 前端清登录态跳登录页

    # ---- 3xxx 商品与分类 ----
    PRODUCT_NOT_FOUND = 3001  # 404
    PRODUCT_OFF_SHELF = 3002  # 400 已下架时加购或下单
    STOCK_NOT_ENOUGH = 3003  # 400 下单/加购时 stock < quantity
    CATEGORY_NOT_FOUND = 3004  # 404
    CATEGORY_NOT_EMPTY = 3005  # 400 删分类时它下面还有商品

    # ---- 4xxx 订单与购物车 ----
    ORDER_NOT_FOUND = 4001  # 404
    ORDER_STATUS_INVALID = 4002  # 400 对已取消的订单调支付
    CART_EMPTY = 4003  # 400 没勾选任何商品就下单
    ORDER_NOT_OWNED = 4004  # 403 查别人的订单
    ADDRESS_NOT_FOUND = 4005  # 404
    SYSTEM_BUSY = 4006  # 400 获取库存锁失败，请重试

    # ---- 5xxx 优惠券 ----
    COUPON_NOT_FOUND = 5001  # 404
    COUPON_SOLD_OUT = 5002  # 400 received_count >= total_count
    COUPON_OUT_OF_DATE = 5003  # 400 不在 start_at ~ end_at 内
    COUPON_LIMIT_EXCEEDED = 5004  # 400 超过每人限领数量
    COUPON_THRESHOLD_NOT_MET = 5005  # 400 订单金额 < threshold
    COUPON_USED = 5006  # 400

    # ---- 6xxx 秒杀 ----
    SECKILL_NOT_FOUND = 6001  # 404
    SECKILL_NOT_STARTED = 6002  # 400
    SECKILL_ENDED = 6003  # 400
    SECKILL_SOLD_OUT = 6004  # 400 Redis 库存扣减返回 0
    SECKILL_ALREADY_JOINED = 6005  # 400 Redis Set 里已有该用户


# 基础Exception 可以被raise 和 except 捕获
class BizError(Exception):
    """ 所有业务异常的基类 """
    def __init__(self,code:ErrorCode|int ,message:str,http_status:int=400):
        self.code=int(code)
        self.message=message
        self.http_status=http_status
        # 调用父类的初始化方法 并将message传进去
        super().__init__(message)

# 语义化子类：让service里抛异常时更易读，也让处理器能区分
class UnauthorizedError(BizError):
    def __init__(self,message="未登录或者凭证无效"):
        super().__init__(ErrorCode.UNAUTHORIZED,message,http_status=401)

class ForbiddenError(BizError):
    def __init__(self,message="无权限"):
        super().__init__(ErrorCode.FORBIDDEN,message,http_status=403)

class NotFoundError(BizError):
    def __init__(self, message="资源不存在",code=ErrorCode.NOT_FOUND):
        super().__init__(code, message, http_status=404)












