-- ============================================================================
-- NovaMall 星云商城 · 完整表结构 (schema.sql)
-- ============================================================================
-- 这是【参考用的最终表结构】。
--
-- 正常路径是：写 SQLAlchemy 模型 → alembic revision --autogenerate → upgrade head
-- 由 Alembic 建表，不需要手动执行这个文件。
--
-- 它存在的意义：
--   1. 让你能一眼看到 12 张表最终长什么样（字段名、类型、索引、外键）；
--   2. 在不想跑迁移、只想快速把表建出来的场景下，可以直接执行。
--
-- 注意：如果手动执行了本文件，再去跑 alembic 迁移会撞「表已存在」的错误。
--       想改回 Alembic 管理，先 DROP 掉这些表，或者用 alembic stamp head 对齐版本。
--
-- 字段、类型、精度、索引均与 docs/03-数据库设计.md 第二节保持一致。
-- ============================================================================

SET NAMES utf8mb4;

-- ----------------------------------------------------------------------------
-- 1. users —— 用户
-- ----------------------------------------------------------------------------
CREATE TABLE users (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    username      VARCHAR(50)     NOT NULL                COMMENT '登录名',
    email         VARCHAR(100)    NOT NULL                COMMENT '邮箱',
    phone         VARCHAR(20)     DEFAULT NULL            COMMENT '手机号',
    password_hash VARCHAR(255)    NOT NULL                COMMENT 'bcrypt 哈希，60 字符，$2b$12$ 开头',
    nickname      VARCHAR(50)     DEFAULT NULL            COMMENT '昵称',
    avatar        VARCHAR(255)    DEFAULT NULL            COMMENT '头像 URL',
    role          VARCHAR(20)     NOT NULL DEFAULT 'user' COMMENT 'user / admin',
    status        TINYINT         NOT NULL DEFAULT 1      COMMENT '1正常 0禁用',
    last_login_at DATETIME        DEFAULT NULL,
    created_at    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_users_username (username),
    UNIQUE KEY uk_users_email (email),
    UNIQUE KEY uk_users_phone (phone)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户';

-- ----------------------------------------------------------------------------
-- 2. user_addresses —— 收货地址
-- ----------------------------------------------------------------------------
CREATE TABLE user_addresses (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id        BIGINT UNSIGNED NOT NULL,
    receiver_name  VARCHAR(50)     NOT NULL COMMENT '收货人',
    receiver_phone VARCHAR(20)     NOT NULL COMMENT '收货电话',
    province       VARCHAR(50)     NOT NULL,
    city           VARCHAR(50)     NOT NULL,
    district       VARCHAR(50)     NOT NULL,
    detail         VARCHAR(255)    NOT NULL COMMENT '详细地址',
    postal_code    VARCHAR(10)     DEFAULT NULL,
    is_default     TINYINT         NOT NULL DEFAULT 0 COMMENT '1默认地址',
    created_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_addresses_user (user_id, is_default)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='收货地址';

-- ----------------------------------------------------------------------------
-- 3. categories —— 商品分类（两级，parent_id 自关联）
-- ----------------------------------------------------------------------------
CREATE TABLE categories (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    parent_id  INT UNSIGNED DEFAULT NULL COMMENT 'NULL 表示顶级分类',
    name       VARCHAR(50)  NOT NULL,
    icon       VARCHAR(255) DEFAULT NULL,
    sort_order INT          NOT NULL DEFAULT 0 COMMENT '越大越靠前',
    is_active  TINYINT      NOT NULL DEFAULT 1,
    created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_categories_parent (parent_id, sort_order),
    CONSTRAINT fk_categories_parent FOREIGN KEY (parent_id)
        REFERENCES categories(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商品分类';

-- ----------------------------------------------------------------------------
-- 4. products —— 商品
-- ----------------------------------------------------------------------------
CREATE TABLE products (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    category_id    INT UNSIGNED    NOT NULL,
    name           VARCHAR(200)    NOT NULL,
    subtitle       VARCHAR(255)    DEFAULT NULL COMMENT '副标题/卖点',
    description    TEXT            DEFAULT NULL COMMENT '详情，富文本或 Markdown',
    main_image     VARCHAR(255)    DEFAULT NULL COMMENT '主图',
    price          DECIMAL(10,2)   NOT NULL                COMMENT '现价',
    original_price DECIMAL(10,2)   DEFAULT NULL            COMMENT '划线价，仅展示',
    stock          INT UNSIGNED    NOT NULL DEFAULT 0      COMMENT '库存',
    sales          INT UNSIGNED    NOT NULL DEFAULT 0      COMMENT '销量',
    unit           VARCHAR(20)     NOT NULL DEFAULT '件',
    status         TINYINT         NOT NULL DEFAULT 1      COMMENT '1上架 0下架',
    is_deleted     TINYINT         NOT NULL DEFAULT 0      COMMENT '1已删除',
    version        INT UNSIGNED    NOT NULL DEFAULT 0      COMMENT '乐观锁版本号',
    created_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_products_category (category_id, status, is_deleted),
    KEY idx_products_hot      (status, is_deleted, sales DESC),
    KEY idx_products_price    (price),
    KEY idx_products_name     (name(50)),
    CONSTRAINT fk_products_category FOREIGN KEY (category_id)
        REFERENCES categories(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商品';

-- ----------------------------------------------------------------------------
-- 5. product_images —— 商品图片
-- ----------------------------------------------------------------------------
CREATE TABLE product_images (
    id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    product_id BIGINT UNSIGNED NOT NULL,
    url        VARCHAR(255)    NOT NULL,
    sort_order INT             NOT NULL DEFAULT 0,
    created_at DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_product_images_product (product_id, sort_order),
    CONSTRAINT fk_product_images_product FOREIGN KEY (product_id)
        REFERENCES products(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商品图片';

-- ----------------------------------------------------------------------------
-- 6. orders —— 订单
-- ----------------------------------------------------------------------------
CREATE TABLE orders (
    id               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    order_no         VARCHAR(32)     NOT NULL COMMENT '对外订单号',
    user_id          BIGINT UNSIGNED NOT NULL,
    status           VARCHAR(20)     NOT NULL DEFAULT 'pending'
                     COMMENT 'pending待支付/paid已支付/shipped已发货/finished已完成/canceled已取消',
    total_amount     DECIMAL(10,2)   NOT NULL                COMMENT '商品总额',
    discount_amount  DECIMAL(10,2)   NOT NULL DEFAULT 0.00   COMMENT '优惠金额',
    freight_amount   DECIMAL(10,2)   NOT NULL DEFAULT 0.00   COMMENT '运费',
    pay_amount       DECIMAL(10,2)   NOT NULL                COMMENT '实付 = total - discount + freight',
    user_coupon_id   BIGINT UNSIGNED DEFAULT NULL            COMMENT '使用的用户优惠券',
    address_snapshot JSON            NOT NULL                COMMENT '★ 收货地址快照',
    remark           VARCHAR(255)    DEFAULT NULL,
    pay_channel      VARCHAR(20)     DEFAULT NULL            COMMENT '支付渠道，模拟值',
    trade_no         VARCHAR(64)     DEFAULT NULL            COMMENT '支付平台流水号',
    paid_at          DATETIME        DEFAULT NULL,
    shipped_at       DATETIME        DEFAULT NULL,
    finished_at      DATETIME        DEFAULT NULL,
    canceled_at      DATETIME        DEFAULT NULL,
    cancel_reason    VARCHAR(100)    DEFAULT NULL,
    version          INT UNSIGNED    NOT NULL DEFAULT 0,
    created_at       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_orders_order_no (order_no),
    KEY idx_orders_user     (user_id, status, created_at DESC),
    KEY idx_orders_timeout  (status, created_at),
    KEY idx_orders_paid_at  (paid_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='订单';

-- ----------------------------------------------------------------------------
-- 7. order_items —— 订单项（含商品快照，product_id 不做外键约束）
-- ----------------------------------------------------------------------------
CREATE TABLE order_items (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    order_id      BIGINT UNSIGNED NOT NULL,
    product_id    BIGINT UNSIGNED NOT NULL             COMMENT '仅追溯用，不做外键约束',
    product_name  VARCHAR(200)    NOT NULL             COMMENT '★ 快照',
    product_image VARCHAR(255)    DEFAULT NULL         COMMENT '★ 快照',
    price         DECIMAL(10,2)   NOT NULL             COMMENT '★ 快照：下单时单价',
    quantity      INT UNSIGNED    NOT NULL,
    subtotal      DECIMAL(10,2)   NOT NULL             COMMENT 'price * quantity',
    created_at    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_order_items_order   (order_id),
    KEY idx_order_items_product (product_id),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id)
        REFERENCES orders(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='订单项';

-- ----------------------------------------------------------------------------
-- 8. coupons —— 优惠券
-- ----------------------------------------------------------------------------
CREATE TABLE coupons (
    id             INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    name           VARCHAR(100)  NOT NULL,
    type           VARCHAR(20)   NOT NULL COMMENT 'full_reduction满减 / discount折扣',
    threshold      DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '使用门槛：满多少',
    amount         DECIMAL(10,2) DEFAULT NULL          COMMENT '满减金额（type=full_reduction）',
    discount       DECIMAL(3,2)  DEFAULT NULL          COMMENT '折扣率，0.85 = 8.5折（type=discount）',
    max_discount   DECIMAL(10,2) DEFAULT NULL          COMMENT '折扣券最高抵扣，NULL 不封顶',
    total_count    INT UNSIGNED  NOT NULL              COMMENT '发行总量',
    received_count INT UNSIGNED  NOT NULL DEFAULT 0    COMMENT '已领取数',
    per_user_limit INT UNSIGNED  NOT NULL DEFAULT 1    COMMENT '每人限领',
    start_at       DATETIME      NOT NULL,
    end_at         DATETIME      NOT NULL,
    is_active      TINYINT       NOT NULL DEFAULT 1,
    created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_coupons_active (is_active, start_at, end_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='优惠券';

-- ----------------------------------------------------------------------------
-- 9. user_coupons —— 用户持有的券
-- ----------------------------------------------------------------------------
CREATE TABLE user_coupons (
    id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id     BIGINT UNSIGNED NOT NULL,
    coupon_id   INT UNSIGNED    NOT NULL,
    status      VARCHAR(20)     NOT NULL DEFAULT 'unused'
                COMMENT 'unused未使用/used已使用/expired已过期',
    order_id    BIGINT UNSIGNED DEFAULT NULL COMMENT '使用它的订单',
    received_at DATETIME        NOT NULL,
    used_at     DATETIME        DEFAULT NULL,
    expired_at  DATETIME        NOT NULL COMMENT '冗余券的 end_at，方便直接查过期',
    created_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_user_coupons_user   (user_id, status),
    KEY idx_user_coupons_coupon (coupon_id),
    KEY idx_user_coupons_expire (status, expired_at),
    CONSTRAINT fk_user_coupons_coupon FOREIGN KEY (coupon_id)
        REFERENCES coupons(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户优惠券';

-- ----------------------------------------------------------------------------
-- 10. reviews —— 商品评价
-- ----------------------------------------------------------------------------
CREATE TABLE reviews (
    id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id      BIGINT UNSIGNED NOT NULL,
    product_id   BIGINT UNSIGNED NOT NULL,
    order_id     BIGINT UNSIGNED NOT NULL,
    rating       TINYINT UNSIGNED NOT NULL COMMENT '1-5 星',
    content      VARCHAR(1000)   DEFAULT NULL,
    images       JSON            DEFAULT NULL COMMENT '图片 URL 数组',
    is_anonymous TINYINT         NOT NULL DEFAULT 0,
    created_at   DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_reviews_order_product (order_id, product_id)
        COMMENT '同一订单的同一商品只能评价一次',
    KEY idx_reviews_product (product_id, created_at DESC),
    KEY idx_reviews_user    (user_id, created_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商品评价';

-- ----------------------------------------------------------------------------
-- 11. seckill_activities —— 秒杀活动
-- ----------------------------------------------------------------------------
CREATE TABLE seckill_activities (
    id             INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    product_id     BIGINT UNSIGNED NOT NULL,
    seckill_price  DECIMAL(10,2) NOT NULL,
    total_stock    INT UNSIGNED  NOT NULL,
    sold_count     INT UNSIGNED  NOT NULL DEFAULT 0,
    per_user_limit INT UNSIGNED  NOT NULL DEFAULT 1,
    start_at       DATETIME      NOT NULL,
    end_at         DATETIME      NOT NULL,
    status         TINYINT       NOT NULL DEFAULT 0 COMMENT '0未开始 1进行中 2已结束',
    created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_seckill_time    (status, start_at, end_at),
    KEY idx_seckill_product (product_id),
    CONSTRAINT fk_seckill_product FOREIGN KEY (product_id)
        REFERENCES products(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='秒杀活动';

-- ----------------------------------------------------------------------------
-- 12. operation_logs —— 操作日志（只追加表）
-- ----------------------------------------------------------------------------
CREATE TABLE operation_logs (
    id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id     BIGINT UNSIGNED DEFAULT NULL,
    action      VARCHAR(50)     NOT NULL COMMENT '如 product.create / order.ship',
    target_type VARCHAR(50)     DEFAULT NULL,
    target_id   VARCHAR(64)     DEFAULT NULL,
    detail      JSON            DEFAULT NULL COMMENT '变更内容',
    ip          VARCHAR(45)     DEFAULT NULL COMMENT '兼容 IPv6',
    user_agent  VARCHAR(255)    DEFAULT NULL,
    created_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_logs_user   (user_id, created_at DESC),
    KEY idx_logs_action (action, created_at DESC),
    KEY idx_logs_target (target_type, target_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='操作日志';
