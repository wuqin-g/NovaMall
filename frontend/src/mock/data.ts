/* ============================================================
   Mock 数据
   ------------------------------------------------------------
   后端还没写的时候，前端靠这些数据展示完整效果。

   两个设计决定：

   1. 用【确定性伪随机】而不是 Math.random()
      同一个种子每次得到同样的结果。否则每次刷新页面商品都变，
      UI 会闪，也没法对着截图排查问题。

   2. 商品数据是【模板 + 生成】而不是手写 100 条
      手写 100 条要几百行且容易出重复。用「子分类 → 商品名模板」
      再配确定性随机价格库存，数据量够了也可控。
   ============================================================ */

import type {
  Address,
  CategoryFlat,
  Coupon,
  Order,
  Product,
  ProductDetail,
  Review,
  SeckillActivity,
  User,
  UserCoupon,
} from '@/types'

/* ------------------------------------------------------------
   确定性伪随机
   ------------------------------------------------------------ */

/** mulberry32：短小且分布良好的 PRNG */
function makeRng(seed: number) {
  let a = seed >>> 0
  return function next() {
    a |= 0
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** 字符串 → 稳定的 32 位整数，用于给每张图生成固定的种子 */
export function hashCode(str: string): number {
  let h = 2166136261
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

const rng = makeRng(20260914)
const between = (min: number, max: number) => min + rng() * (max - min)
const intBetween = (min: number, max: number) => Math.floor(between(min, max + 1))

/* ------------------------------------------------------------
   分类
   ------------------------------------------------------------ */

interface SubCategoryDef {
  name: string
  /** 商品：[名称, 卖点, 价格下限, 价格上限] */
  items: Array<[string, string, number, number]>
}

interface TopCategoryDef {
  name: string
  subs: SubCategoryDef[]
}

const CATALOG: TopCategoryDef[] = [
  {
    name: '手机数码',
    subs: [
      {
        name: '手机',
        items: [
          ['华为 Mate 60 Pro 12GB+512GB 雅川青', '超可靠玄武架构 卫星通话', 5499, 7499],
          ['小米 14 Ultra 16GB+512GB 黑色', '徕卡光学四摄 骁龙8Gen3', 5999, 6999],
          ['iPhone 15 Pro 256GB 原色钛金属', 'A17 Pro 芯片 钛金属边框', 7999, 8999],
          ['OPPO Find X7 Ultra 16GB+512GB', '双潜望长焦 哈苏影像', 5999, 6999],
          ['vivo X100 Pro 16GB+1TB', '蔡司 APO 超级长焦', 5499, 6499],
          ['荣耀 Magic6 Pro 12GB+512GB', '鹰眼相机 青海湖电池', 4699, 5699],
          ['Redmi K70 Pro 12GB+256GB', '第二代骁龙8 2K 直屏', 2999, 3599],
          ['一加 12 16GB+512GB 岩板绿', '第三代骁龙8 东方屏', 4299, 4999],
        ],
      },
      {
        name: '平板',
        items: [
          ['iPad Pro 11 英寸 M4 256GB', '超精视网膜 XDR 显示屏', 8299, 9299],
          ['华为 MatePad Pro 13.2 英寸', '柔性 OLED 星闪连接', 4999, 6499],
          ['小米平板 6S Pro 12GB+512GB', '3K 144Hz 骁龙8Gen2', 3299, 3999],
          ['荣耀平板 MagicPad 13', 'IMAX Enhanced 认证', 2599, 3299],
          ['iPad Air 11 英寸 M2 128GB', '轻巧便携 全功能', 4799, 5599],
        ],
      },
      {
        name: '耳机',
        items: [
          ['Apple AirPods Pro 2 USB-C', '主动降噪 自适应通透', 1799, 1999],
          ['索尼 WH-1000XM5 头戴式', '业界领先降噪 30 小时续航', 2299, 2899],
          ['华为 FreeBuds Pro 3', '星闪连接 双单元发声', 1299, 1499],
          ['Bose QC 消噪耳塞 II', '定制化降噪 稳固佩戴', 1899, 2299],
          ['小米 Buds 4 Pro', '48dB 深度降噪', 699, 899],
          ['漫步者 NeoBuds Pro 2', '圈铁混合 空间音频', 599, 799],
        ],
      },
      {
        name: '智能手表',
        items: [
          ['Apple Watch Series 9 45mm', '双指互点 血氧监测', 2999, 3599],
          ['华为 WATCH GT 4 46mm', '八天长续航 科学睡眠', 1488, 1888],
          ['小米 Watch S3 蓝牙版', '百变表圈 全天候血氧', 799, 999],
          ['佳明 Forerunner 265', 'AMOLED 多频定位', 2999, 3499],
        ],
      },
      {
        name: '相机',
        items: [
          ['索尼 A7M4 全画幅微单机身', '3300 万像素 4K60 视频', 15999, 17999],
          ['佳能 EOS R6 Mark II', '2420 万像素 40fps 连拍', 14999, 16999],
          ['富士 X-T5 机身', '4020 万像素 复古操控', 11999, 13499],
          ['尼康 Z6III 机身', '部分堆栈式传感器', 16999, 18999],
        ],
      },
    ],
  },
  {
    name: '电脑办公',
    subs: [
      {
        name: '笔记本',
        items: [
          ['MacBook Pro 14 英寸 M4 Pro 24GB+512GB', 'M4 Pro 芯片 液态视网膜 XDR', 16999, 18999],
          ['ThinkPad X1 Carbon Gen 12', '酷睿 Ultra 7 碳纤维机身', 12999, 14999],
          ['华为 MateBook X Pro 2026', '3.1K 原色屏 980 克', 9999, 12999],
          ['戴尔 XPS 14 酷睿 Ultra 7', 'OLED 触控 轻薄全能', 11999, 13999],
          ['联想小新 Pro 16 锐龙版', '锐龙 R7 32GB 大内存', 5499, 6499],
          ['华硕天选 5 Pro 游戏本', 'i9 + RTX4060 高刷屏', 7999, 9499],
        ],
      },
      {
        name: '台式机',
        items: [
          ['Apple Mac mini M4 16GB+512GB', '小巧机身 强劲性能', 4499, 5299],
          ['联想拯救者刃 7000K 游戏主机', 'i7 + RTX4070 电竞主机', 8999, 10999],
          ['惠普战 99 商用台式机', 'i5 商用稳定可靠', 3999, 4799],
          ['组装主机 锐龙 7 7800X3D + RTX4070Ti', '高帧游戏配置', 9999, 12999],
        ],
      },
      {
        name: '显示器',
        items: [
          ['戴尔 U2723QE 27 英寸 4K', 'IPS Black 出厂校色', 3499, 3999],
          ['LG 27GP950 27 英寸 4K 144Hz', 'Nano IPS 电竞屏', 4299, 4999],
          ['AOC 24G2 24 英寸 165Hz', '入门电竞 高性价比', 899, 1099],
          ['三星 Odyssey G9 49 英寸', '曲面带鱼屏 240Hz', 8999, 10999],
          ['明基 EW3280U 32 英寸 4K', 'HDRi 护眼 内置音箱', 3999, 4599],
        ],
      },
      {
        name: '键盘鼠标',
        items: [
          ['罗技 MX Master 3S 无线鼠标', '静音按键 8000DPI', 699, 799],
          ['Keychron Q1 Pro 客制化键盘', '全铝机身 三模连接', 1099, 1299],
          ['雷蛇炼狱蝰蛇 V3 专业版', '54 克轻量化 无线', 899, 1099],
          ['HHKB Professional Hybrid', '静电容 程序员键盘', 2399, 2799],
          ['罗技 G502 X Plus 无线游戏鼠标', 'HERO 25K 传感器', 899, 1099],
        ],
      },
      {
        name: '打印机',
        items: [
          ['惠普 M283fdw 彩色激光一体机', '无线双面 自动输稿器', 2799, 3299],
          ['爱普生 L3253 墨仓式一体机', '低成本打印 无线连接', 899, 1099],
          ['兄弟 DCP-B7530DN 黑白激光', '自动双面 有线网络', 1499, 1799],
        ],
      },
    ],
  },
  {
    name: '家用电器',
    subs: [
      {
        name: '电视',
        items: [
          ['索尼 XR-65X90L 65 英寸', '4K 全阵列式背光 XR 芯片', 7999, 9499],
          ['小米电视 S Pro 85 英寸', 'Mini LED 144Hz', 6999, 8299],
          ['TCL 65Q10K 65 英寸', 'QD-Mini LED 量子点', 5499, 6499],
          ['海信 75E8N Pro 75 英寸', 'ULED X 信芯画质芯片', 8999, 10999],
          ['LG OLED65C4PCA 65 英寸', 'OLED evo 面板 120Hz', 10999, 12999],
        ],
      },
      {
        name: '冰箱',
        items: [
          ['海尔 BCD-501WGHFD14S9U1 十字对开门', '501 升 全空间保鲜', 4999, 5999],
          ['西门子 KX50NA43TI 对开门', '502 升 变频节能', 5299, 6299],
          ['美的 BCD-508WTPZM 法式多门', '508 升 双系统循环', 3999, 4799],
          ['容声 BCD-535WD11HP 十字对开', '535 升 全空间除菌', 3299, 3999],
        ],
      },
      {
        name: '洗衣机',
        items: [
          ['小天鹅 TG100V88WMUIADY5 滚筒', '10 公斤 水魔方除菌', 2999, 3699],
          ['海尔 EG100MATE81S 滚筒', '10 公斤 直驱变频', 2799, 3399],
          ['西门子 WM12P2602W 滚筒', '10 公斤 智能除渍', 3999, 4799],
          ['松下 XQG100-EG13T 洗烘一体', '10 公斤 光动银除菌', 4599, 5499],
        ],
      },
      {
        name: '空调',
        items: [
          ['格力 KFR-35GW 云锦三代 1.5 匹', '新一级能效 自清洁', 3199, 3799],
          ['美的 KFR-35GW 风酷 1.5 匹', '新一级能效 无风感', 2799, 3299],
          ['海尔 KFR-35GW 静悦 1.5 匹', '新一级能效 除菌自清洁', 2599, 3099],
          ['大金 FTXB336WC-W 1.5 匹', '变频冷暖 静音运行', 4299, 4999],
        ],
      },
      {
        name: '厨房电器',
        items: [
          ['美的电饭煲 MB-FB40 4L', 'IH 电磁加热 柴火饭', 399, 499],
          ['九阳破壁机 L18-Y91A', '静音降噪 免手洗', 699, 899],
          ['苏泊尔炒锅 32cm 无涂层', '精铁锻造 不易粘', 299, 399],
          ['老板油烟机 CXW-260-67A7', '大吸力 免拆洗', 3299, 3999],
          ['飞利浦空气炸锅 HD9270', '7.3 升 双海星底盘', 899, 1199],
        ],
      },
    ],
  },
  {
    name: '服饰鞋包',
    subs: [
      {
        name: '男装',
        items: [
          ['优衣库男装摇粒绒立领外套', '保暖轻便 多色可选', 199, 299],
          ['太平鸟男士休闲西装外套', '修身版型 商务通勤', 599, 899],
          ['海澜之家男士纯棉长袖衬衫', '免烫抗皱 商务正装', 199, 299],
          ['NORTHLAND 男款三合一冲锋衣', '防风防水 可拆内胆', 899, 1299],
        ],
      },
      {
        name: '女装',
        items: [
          ['优衣库女装羊毛混纺大衣', '轻盈保暖 简约廓形', 599, 799],
          ['UR 女装法式碎花连衣裙', '收腰显瘦 甜美气质', 299, 459],
          ['ONLY 女装高腰阔腿牛仔裤', '显瘦垂感 四季百搭', 259, 399],
          ['江南布衣女装棉麻长裙', '文艺简约 透气舒适', 699, 999],
        ],
      },
      {
        name: '运动鞋',
        items: [
          ['Nike Air Force 1 低帮休闲鞋', '经典百搭 全白配色', 699, 899],
          ['Adidas Ultraboost 22 跑鞋', '回弹中底 舒适缓震', 899, 1199],
          ['New Balance 574 复古跑鞋', '经典复古 多层次鞋面', 599, 799],
          ['亚瑟士 GEL-KAYANO 30', '稳定支撑 长距离跑鞋', 1099, 1299],
          ['李宁䨻科技超轻 21 跑鞋', '轻量回弹 国产之光', 499, 699],
          ['安踏 C202 GT 竞速跑鞋', '碳板竞速 破风设计', 899, 1099],
        ],
      },
      {
        name: '箱包',
        items: [
          ['新秀丽拉杆箱 24 英寸', '万向轮 TSA 密码锁', 899, 1299],
          ['小米旅行箱 20 英寸', '德国拜耳 PC 材质', 299, 399],
          ['COACH 女士单肩托特包', '真皮材质 通勤大容量', 1999, 2699],
          ['迪卡侬户外双肩背包 30L', '轻量透气 防泼水', 199, 299],
        ],
      },
      {
        name: '配饰',
        items: [
          ['精工 SEIKO 5 号机械腕表', '自动机械 100 米防水', 1299, 1699],
          ['雷朋飞行员太阳镜', '经典款 偏光镜片', 899, 1199],
          ['潘多拉银色手链', '925 银 可串饰', 699, 999],
          ['爱马仕同款真皮腰带', '头层牛皮 自动扣', 299, 459],
        ],
      },
    ],
  },
  {
    name: '食品生鲜',
    subs: [
      {
        name: '零食',
        items: [
          ['三只松鼠每日坚果 750g', '30 包混合装 新鲜锁鲜', 89, 139],
          ['良品铺子猪肉脯 200g', '靖江特产 蜜汁风味', 39, 59],
          ['乐事薯片桶装 104g×3', '经典原味 追剧必备', 29, 42],
          ['好想你红枣夹核桃 500g', '新疆和田枣 免洗即食', 59, 89],
          ['百草味肉松饼 1000g', '整箱装 皮薄馅多', 35, 55],
        ],
      },
      {
        name: '饮料',
        items: [
          ['农夫山泉天然水 550ml×24', '整箱装 天然弱碱性', 39, 55],
          ['三顿半超即溶咖啡 24 颗', '冷萃精品 3 秒速溶', 199, 289],
          ['元气森林气泡水 480ml×15', '0 糖 0 脂 0 卡', 59, 89],
          ['青岛啤酒经典 500ml×12', '整箱装 醇厚麦香', 79, 109],
          ['伊利金典有机纯牛奶 250ml×12', '有机奶源 高钙蛋白', 69, 99],
        ],
      },
      {
        name: '生鲜',
        items: [
          ['智利车厘子 3J 级 2kg', '空运直达 鲜甜多汁', 199, 329],
          ['挪威三文鱼刺身 500g', '冰鲜空运 可生食级', 129, 199],
          ['阳澄湖大闸蟹 4 对装', '公母各半 鲜活发货', 299, 499],
          ['澳洲谷饲牛排 10 片', '原切非拼接 草饲可选', 259, 399],
        ],
      },
      {
        name: '粮油',
        items: [
          ['金龙鱼稻米油 5L', '富含谷维素 烟点高', 129, 179],
          ['五常大米 10kg', '稻花香 2 号 当季新米', 89, 139],
          ['福临门压榨一级花生油 5L', '物理压榨 浓香型', 159, 199],
        ],
      },
      {
        name: '茶叶',
        items: [
          ['西湖龙井明前特级 250g', '核心产区 手工炒制', 599, 1299],
          ['云南普洱茶饼 357g', '古树料 七年陈化', 299, 699],
          ['正山小种红茶 500g', '桐木关 传统烟熏', 199, 399],
          ['安溪铁观音清香型 500g', '兰花香 七泡有余香', 149, 299],
        ],
      },
    ],
  },
  {
    name: '图书文娱',
    subs: [
      {
        name: '小说文学',
        items: [
          ['《活着》余华 精装版', '茅盾文学奖得主代表作', 32, 45],
          ['《百年孤独》马尔克斯', '魔幻现实主义巅峰之作', 39, 59],
          ['《三体》刘慈欣 全集三册', '雨果奖获奖作品', 68, 98],
          ['《平凡的世界》路遥 全三册', '茅盾文学奖经典', 79, 108],
          ['《红楼梦》脂砚斋批评本', '四大名著 精校注释', 88, 128],
        ],
      },
      {
        name: '经管励志',
        items: [
          ['《穷查理宝典》查理·芒格', '投资与人生的智慧', 78, 108],
          ['《原则》瑞·达利欧', '生活与工作的方法论', 68, 98],
          ['《思考，快与慢》卡尼曼', '诺奖得主行为经济学', 59, 88],
          ['《纳瓦尔宝典》', '财富与幸福的指南', 45, 68],
        ],
      },
      {
        name: '童书',
        items: [
          ['《小王子》精装绘本', '中英双语 全彩插图', 35, 55],
          ['《神奇校车》全套 10 册', '儿童科普经典', 128, 188],
          ['《不一样的卡梅拉》全 12 册', '3-8 岁亲子共读', 99, 148],
          ['《DK 儿童百科全书》', '大英百科 图文并茂', 168, 238],
        ],
      },
      {
        name: '文具',
        items: [
          ['百乐 P500 中性笔 12 支装', '顺滑速干 学生必备', 39, 58],
          ['无印良品再生纸笔记本 5 本', '简约方格 顺滑书写', 45, 68],
          ['晨光 M&G 考试专用套装', '2B 铅笔 答题卡尺', 19, 29],
          ['派克 IM 系列钢笔礼盒', '商务送礼 附赠墨囊', 399, 599],
        ],
      },
      {
        name: '乐器',
        items: [
          ['雅马哈 F310 民谣吉他 41 寸', '入门首选 云杉面板', 799, 999],
          ['卡西欧 CT-S1 电子琴 61 键', '便携轻薄 内置节奏', 899, 1199],
          ['罗兰 FP-30X 电钢琴 88 键', '重锤键盘 蓝牙连接', 3999, 4799],
          ['尤克里里 23 寸初学者套装', '桃花芯木 附教程', 199, 329],
        ],
      },
    ],
  },
]

/* ------------------------------------------------------------
   生成分类与商品
   ------------------------------------------------------------ */

export const mockCategories: CategoryFlat[] = []
const categoryFlatById = new Map<number, CategoryFlat>()

/** 子分类 id → 它的商品模板。在下面同一趟遍历里填充，不靠名字反查。 */
const productsBySubCategory = new Map<number, SubCategoryDef>()

let categoryId = 1
for (const top of CATALOG) {
  const parent: CategoryFlat = {
    id: categoryId++,
    parent_id: null,
    name: top.name,
    icon: null,
    sort_order: 100 - (mockCategories.length + 1) * 5,
    is_active: 1,
    children: [],
  }
  mockCategories.push(parent)
  categoryFlatById.set(parent.id, parent)

  top.subs.forEach((sub, i) => {
    const child: CategoryFlat = {
      id: categoryId++,
      parent_id: parent.id,
      name: sub.name,
      icon: null,
      sort_order: 100 - i * 5,
      is_active: 1,
      children: [],
    }
    parent.children!.push(child)
    categoryFlatById.set(child.id, child)
    productsBySubCategory.set(child.id, sub)
  })
}

/** 价格尾数：让数字看起来像是人定的价，而不是随机数 */
const PRICE_ENDINGS = ['.00', '.90', '.99', '.50']

function toProduct(id: number, categoryId: number, def: [string, string, number, number]): Product {
  const [name, subtitle, lo, hi] = def

  const price = `${Math.round(between(lo, hi))}${PRICE_ENDINGS[id % PRICE_ENDINGS.length]}`
  // 划线价比现价高 8%~35%，取整到十位，看起来更像真实的划线价
  const original = `${Math.round((Number(price) * between(1.08, 1.35)) / 10) * 10}${PRICE_ENDINGS[(id + 2) % PRICE_ENDINGS.length]}`

  // 刻意制造边界数据，让前端和你的后端都能测到各种状态
  let stock = intBetween(30, 500)
  let status = 1
  if (id % 23 === 0) stock = intBetween(1, 8) // 库存紧张 → 测并发超卖
  if (id % 31 === 0) stock = 0 // 售罄
  if (id % 37 === 0) status = 0 // 已下架

  return {
    id,
    name,
    subtitle,
    main_image: `https://picsum.photos/seed/nova-${id}/600/600`,
    price,
    original_price: original,
    stock,
    sales: intBetween(0, 4200),
    category_id: categoryId,
    status,
  }
}

export const mockProducts: Product[] = []
let productId = 1
for (const [catId, sub] of productsBySubCategory) {
  for (const def of sub.items) {
    mockProducts.push(toProduct(productId++, catId, def))
  }
}

/** 软删除的商品：只在后台可见 */
export const mockDeletedProductIds = new Set([mockProducts.length])

export function getMockProductDetail(id: number): ProductDetail | null {
  const p = mockProducts.find((x) => x.id === id)
  if (!p) return null
  const cat = categoryFlatById.get(p.category_id)
  return {
    ...p,
    description: [
      `## 产品亮点`,
      ``,
      `- ${p.subtitle}`,
      `- 正品行货，全国联保`,
      `- 支持 7 天无理由退换`,
      ``,
      `## 规格参数`,
      ``,
      `| 项目 | 参数 |`,
      `| --- | --- |`,
      `| 商品编号 | NV-${String(p.id).padStart(6, '0')} |`,
      `| 所属分类 | ${cat?.name ?? '未分类'} |`,
      `| 库存 | ${p.stock} 件 |`,
      `| 累计销量 | ${p.sales} 件 |`,
    ].join('\n'),
    unit: '件',
    category_name: cat?.name ?? '未分类',
    images: [
      `https://picsum.photos/seed/nova-${p.id}-1/800/800`,
      `https://picsum.photos/seed/nova-${p.id}-2/800/800`,
      `https://picsum.photos/seed/nova-${p.id}-3/800/800`,
      `https://picsum.photos/seed/nova-${p.id}-4/800/800`,
    ],
    created_at: '2026-08-01T10:00:00Z',
  }
}

/* ------------------------------------------------------------
   用户
   ------------------------------------------------------------ */

export const mockUsers: Array<User & { password: string }> = [
  // id 与 scripts/seed.sql 保持一致：1=admin, 2=zhangsan, 3=lisi, 4=wangwu。
  // 两边对不上的话，你在 mock 里调试用的 id 拿到真实数据库里就查不到东西。
  {
    id: 1,
    username: 'admin',
    password: 'admin123',
    email: 'admin@novamall.com',
    nickname: '管理员',
    avatar: null,
    role: 'admin',
    status: 1,
    last_login_at: '2026-09-14T09:00:00Z',
    created_at: '2026-08-01T10:00:00Z',
  },
  {
    id: 2,
    username: 'zhangsan',
    password: 'user123',
    email: 'zhangsan@example.com',
    nickname: '张三',
    avatar: null,
    role: 'user',
    status: 1,
    last_login_at: '2026-09-13T20:15:00Z',
    created_at: '2026-08-02T11:30:00Z',
  },
  {
    id: 3,
    username: 'lisi',
    password: 'user123',
    email: 'lisi@example.com',
    nickname: '李四',
    avatar: null,
    role: 'user',
    status: 1,
    created_at: '2026-08-05T14:20:00Z',
  },
  {
    id: 4,
    username: 'wangwu',
    password: 'user123',
    email: 'wangwu@example.com',
    nickname: '王五',
    avatar: null,
    role: 'user',
    status: 0,
    created_at: '2026-08-09T09:45:00Z',
  },
]

/* ------------------------------------------------------------
   地址
   ------------------------------------------------------------ */

export const mockAddresses: Address[] = [
  {
    id: 1,
    receiver_name: '张三',
    receiver_phone: '13800138001',
    province: '浙江省',
    city: '杭州市',
    district: '西湖区',
    detail: '文三路 478 号华星时代广场 A 座 1201 室',
    postal_code: '310012',
    is_default: 1,
  },
  {
    id: 2,
    receiver_name: '张三',
    receiver_phone: '13800138001',
    province: '上海市',
    city: '上海市',
    district: '浦东新区',
    detail: '张江高科技园区博云路 2 号浦软大厦 8 楼',
    postal_code: '201203',
    is_default: 0,
  },
  {
    id: 3,
    receiver_name: '张小明',
    receiver_phone: '13900139002',
    province: '广东省',
    city: '深圳市',
    district: '南山区',
    detail: '科技园南区深南大道 10000 号腾讯大厦',
    postal_code: '518057',
    is_default: 0,
  },
]

/* ------------------------------------------------------------
   优惠券
   ------------------------------------------------------------ */

function daysFromNow(days: number): string {
  const d = new Date('2026-09-14T00:00:00Z')
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().replace('.000Z', 'Z')
}

export const mockCoupons: Coupon[] = [
  {
    id: 1,
    name: '满 100 减 20',
    type: 'full_reduction',
    threshold: '100.00',
    amount: '20.00',
    discount: null,
    max_discount: null,
    total_count: 10000,
    received_count: 3821,
    per_user_limit: 1,
    start_at: '2026-08-01T00:00:00Z',
    end_at: daysFromNow(108),
    is_active: 1,
    received: false,
  },
  {
    id: 2,
    name: '满 500 减 80',
    type: 'full_reduction',
    threshold: '500.00',
    amount: '80.00',
    discount: null,
    max_discount: null,
    total_count: 5000,
    received_count: 1204,
    per_user_limit: 1,
    start_at: '2026-08-01T00:00:00Z',
    end_at: daysFromNow(108),
    is_active: 1,
    received: false,
  },
  {
    id: 3,
    name: '满 2000 减 300',
    type: 'full_reduction',
    threshold: '2000.00',
    amount: '300.00',
    discount: null,
    max_discount: null,
    total_count: 2000,
    received_count: 1887,
    per_user_limit: 1,
    start_at: '2026-08-01T00:00:00Z',
    end_at: daysFromNow(108),
    is_active: 1,
    received: false,
  },
  {
    id: 4,
    name: '全场 8.5 折（最高减 200）',
    type: 'discount',
    threshold: '0.00',
    amount: null,
    discount: '0.85',
    max_discount: '200.00',
    total_count: 3000,
    received_count: 2456,
    per_user_limit: 3,
    start_at: '2026-08-01T00:00:00Z',
    end_at: daysFromNow(108),
    is_active: 1,
    received: false,
  },
  {
    id: 5,
    name: '新人专享 9 折',
    type: 'discount',
    threshold: '0.00',
    amount: null,
    discount: '0.90',
    max_discount: '50.00',
    total_count: 99999,
    received_count: 12043,
    per_user_limit: 1,
    start_at: '2026-08-01T00:00:00Z',
    // 已过期：用来测过期逻辑
    end_at: '2026-08-31T23:59:59Z',
    is_active: 1,
    received: false,
  },
]

/**
 * 张三持有的券。id / coupon_id / status 全部对齐 `scripts/seed.sql`，
 * 这样你在 mock 里看到的券状态，和切到真库后看到的是同一套。
 */
export const mockUserCoupons: UserCoupon[] = [
  {
    id: 1,
    coupon_id: 1,
    status: 'unused',
    order_id: null,
    received_at: '2026-08-05T10:00:00Z',
    used_at: null,
    expired_at: '2026-12-31T23:59:59Z',
    coupon: mockCoupons[0]!,
  },
  {
    id: 2,
    coupon_id: 2,
    status: 'unused',
    order_id: null,
    received_at: '2026-08-06T11:00:00Z',
    used_at: null,
    expired_at: '2026-12-31T23:59:59Z',
    coupon: mockCoupons[1]!,
  },
  {
    id: 3,
    coupon_id: 4,
    status: 'used',
    order_id: 1001,
    received_at: '2026-08-06T11:05:00Z',
    used_at: '2026-08-20T15:30:00Z',
    expired_at: '2026-12-31T23:59:59Z',
    coupon: mockCoupons[3]!,
  },
  {
    id: 4,
    coupon_id: 5,
    status: 'expired',
    order_id: null,
    received_at: '2026-08-06T11:08:00Z',
    used_at: null,
    expired_at: '2026-08-31T23:59:59Z',
    coupon: mockCoupons[4]!,
  },
  {
    id: 5,
    coupon_id: 3,
    status: 'unused',
    order_id: null,
    received_at: '2026-08-06T11:10:00Z',
    used_at: null,
    expired_at: '2026-12-31T23:59:59Z',
    coupon: mockCoupons[2]!,
  },
]

/* ------------------------------------------------------------
   订单
   ------------------------------------------------------------ */

function makeOrderItem(productId: number, quantity: number, id: number) {
  const p = mockProducts.find((x) => x.id === productId) ?? mockProducts[0]!
  return {
    id,
    product_id: p.id,
    product_name: p.name,
    product_image: p.main_image,
    price: p.price,
    quantity,
    subtotal: (Number(p.price) * quantity).toFixed(2),
  }
}

function buildOrder(
  id: number,
  orderNo: string,
  status: Order['status'],
  entries: Array<[number, number]>,
  createdAt: string,
  extra: Partial<Order> = {},
): Order {
  const items = entries.map(([pid, qty], i) => makeOrderItem(pid, qty, id * 10 + i))
  const total = items.reduce((s, it) => s + Number(it.subtotal), 0)
  const discount = status === 'pending' ? 0 : 20
  const freight = total >= 99 ? 0 : 12
  return {
    id,
    order_no: orderNo,
    status,
    // 种子订单都属于张三。后台列表靠这两个字段显示下单人，
    // 不能拿收货人姓名代替 —— 收货人可能是别人。
    user_id: 2,
    username: 'zhangsan',
    total_amount: total.toFixed(2),
    discount_amount: discount.toFixed(2),
    freight_amount: freight.toFixed(2),
    pay_amount: (total - discount + freight).toFixed(2),
    remark: null,
    address_snapshot: {
      receiver_name: '张三',
      receiver_phone: '13800138001',
      province: '浙江省',
      city: '杭州市',
      district: '西湖区',
      detail: '文三路 478 号华星时代广场 A 座 1201 室',
    },
    items,
    paid_at: null,
    shipped_at: null,
    finished_at: null,
    canceled_at: null,
    cancel_reason: null,
    created_at: createdAt,
    expires_at: status === 'pending' ? addMinutes(createdAt, 30) : null,
    ...extra,
  }
}

function addMinutes(iso: string, minutes: number): string {
  const d = new Date(iso)
  d.setUTCMinutes(d.getUTCMinutes() + minutes)
  return d.toISOString().replace('.000Z', 'Z')
}

export const mockOrders: Order[] = [
  buildOrder(
    1001,
    'NV20260822184012001',
    'finished',
    [
      [1, 1],
      [20, 2],
    ],
    '2026-08-22T18:40:12Z',
    { paid_at: '2026-08-22T18:42:01Z', shipped_at: '2026-08-23T09:10:00Z', finished_at: '2026-08-26T12:00:00Z' },
  ),
  buildOrder(
    1002,
    'NV20260910153344002',
    'shipped',
    [[3, 1]],
    '2026-09-10T15:33:44Z',
    { paid_at: '2026-09-10T15:35:20Z', shipped_at: '2026-09-11T10:00:00Z' },
  ),
  buildOrder(
    1003,
    'NV20260913102233003',
    'paid',
    [
      [45, 1],
      [46, 1],
      [50, 3],
    ],
    '2026-09-13T10:22:33Z',
    { paid_at: '2026-09-13T10:24:10Z' },
  ),
  // 待支付：前端会显示倒计时
  buildOrder(
    1004,
    'NV20260914090011004',
    'pending',
    [[7, 1]],
    new Date(Date.now() - 6 * 60 * 1000).toISOString().replace('.000Z', 'Z'),
  ),
  buildOrder(
    1005,
    'NV20260905141122005',
    'canceled',
    [[12, 2]],
    '2026-09-05T14:11:22Z',
    { canceled_at: '2026-09-05T14:40:00Z', cancel_reason: '超时未支付，系统自动取消' },
  ),
]

/* ------------------------------------------------------------
   秒杀
   ------------------------------------------------------------ */

function hoursFromNow(hours: number): string {
  const d = new Date(Date.now() + hours * 3600 * 1000)
  return d.toISOString().replace('.000Z', 'Z')
}

export const mockSeckill: SeckillActivity[] = [
  {
    id: 1,
    product_id: 2,
    seckill_price: '3999.00',
    total_stock: 50,
    sold_count: 37,
    per_user_limit: 1,
    start_at: hoursFromNow(-1),
    end_at: hoursFromNow(5),
    status: 1,
    product: mockProducts.find((p) => p.id === 2) ?? null,
    remaining_stock: 13,
  },
  {
    id: 2,
    product_id: 9,
    seckill_price: '5899.00',
    total_stock: 30,
    sold_count: 0,
    per_user_limit: 1,
    start_at: hoursFromNow(3),
    end_at: hoursFromNow(9),
    status: 0,
    product: mockProducts.find((p) => p.id === 9) ?? null,
    remaining_stock: 30,
  },
  {
    id: 3,
    product_id: 21,
    seckill_price: '1299.00',
    total_stock: 100,
    sold_count: 100,
    per_user_limit: 2,
    start_at: hoursFromNow(-26),
    end_at: hoursFromNow(-2),
    status: 2,
    product: mockProducts.find((p) => p.id === 21) ?? null,
    remaining_stock: 0,
  },
]

/* ------------------------------------------------------------
   评价
   ------------------------------------------------------------ */

const REVIEW_TEXTS = [
  '物流很快，包装完好，做工细节比预期好，值这个价。',
  '用了两周来追评，日常使用完全够用，续航也扎实。',
  '性价比不错，和描述一致，客服响应也及时。',
  '外观比图片好看，手感扎实，就是配件略少。',
  '整体满意，唯一的小遗憾是发货稍微慢了半天。',
  '第二次回购了，品质稳定，家里人都说好用。',
  '功能都正常，说明书有点简陋，摸索了一会儿。',
  '比线下便宜不少，正品没问题，值得买。',
]

const REVIEW_USERS = ['zhangsan', 'lisi', 'wangwu', 'xiaoming', 'kehu2026', 'shopper_lin']

export function getMockReviews(productId: number): Review[] {
  const r = makeRng(hashCode(`review-${productId}`))
  const count = Math.floor(r() * 6) + 2
  const list: Review[] = []
  for (let i = 0; i < count; i++) {
    const rating = r() < 0.72 ? 5 : r() < 0.8 ? 4 : Math.floor(r() * 3) + 1
    const days = Math.floor(r() * 60) + 1
    const d = new Date('2026-09-14T00:00:00Z')
    d.setUTCDate(d.getUTCDate() - days)
    list.push({
      id: productId * 100 + i,
      user_id: 100 + i,
      username: REVIEW_USERS[Math.floor(r() * REVIEW_USERS.length)]!,
      user_avatar: null,
      product_id: productId,
      rating,
      content: REVIEW_TEXTS[Math.floor(r() * REVIEW_TEXTS.length)]!,
      images: r() < 0.4 ? [`https://picsum.photos/seed/nova-rv-${productId}-${i}/200/200`] : [],
      is_anonymous: 0,
      created_at: d.toISOString().replace('.000Z', 'Z'),
    })
  }
  return list
}

export { categoryFlatById, daysFromNow, hoursFromNow, addMinutes }
