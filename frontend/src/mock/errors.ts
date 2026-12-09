/* ============================================================
   Mock 错误
   ------------------------------------------------------------
   单独一个模块是为了打破循环依赖：
   index.ts 需要 MockError，handlers.ts 需要 fail()，
   而 index.ts 又 import handlers.ts。
   把这两个东西抽到这里，两边都能引用而不成环。

   ⚠️ fail 必须是【模块级函数声明】而不是对象上的属性。
       TypeScript 只在调用「顶层函数 / const 变量 / readonly 属性」时
       才会因为返回类型是 never 而做控制流收窄。
       写成 ctx.fail(...) 这种「参数对象的可变属性」是不收窄的，
       于是 `if (!x) ctx.fail(...)` 之后的 x 仍被当成可能 undefined，
       一连串 TS18048 就是这么来的。
   ============================================================ */

export class MockError extends Error {
  constructor(
    readonly code: number,
    message: string,
    readonly status = 400,
  ) {
    super(message)
    this.name = 'MockError'
  }
}

/** 抛一个业务错误，会变成规范的 HTTP 错误响应 */
export function fail(code: number, message: string, status = 400): never {
  throw new MockError(code, message, status)
}
