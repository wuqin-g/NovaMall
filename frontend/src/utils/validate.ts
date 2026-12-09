/* ============================================================
   校验规则
   ------------------------------------------------------------
   ⚠️ 密码长度必须按【字节】算，不能按字符算。

   bcrypt 只处理输入的前 72 个【字节】，而 JS 的 string.length 数的是
   UTF-16 码元 —— 两者对非 ASCII 字符完全不同。中文一个字 UTF-8 占
   3 字节：让 "密码".length <= 72 通过，实际是 216 字节，后端会直接拒。

   前端按字节拦掉是为了给出即时反馈；真正的正确性由后端的 Pydantic
   schema 保证（见 docs/05-API接口文档/M1-认证与商品.md）。
   ============================================================ */

/** bcrypt 硬上限，对应后端的 MAX_PASSWORD_BYTES */
export const MAX_PASSWORD_BYTES = 72

/** 最小长度，按【字符】算，纯粹是防弱密码 */
export const MIN_PASSWORD_LENGTH = 6

/** 中文密码的等效上限，只用于文案 */
export const MAX_PASSWORD_CN_CHARS = 24

/** 字符串的 UTF-8 字节数 —— 不要用 .length 代替这个 */
export function utf8ByteLength(value: string): number {
  return new TextEncoder().encode(value).length
}
