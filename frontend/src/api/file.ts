import { request } from './request'
import type { UploadResult } from '@/types'

export const fileApi = {
  /**
   * 上传文件。
   *
   * ⚠️ 上传时必须用 multipart/form-data，且【不要手动设置 Content-Type】。
   *    手动写 'multipart/form-data' 会丢掉 boundary 参数，
   *    后端解析会直接失败。交给浏览器自动生成。
   */
  upload(file: File, type: 'avatar' | 'product' = 'product') {
    const form = new FormData()
    form.append('file', file)
    return request.post<UploadResult>('/files/upload', form, {
      params: { type },
      headers: { 'Content-Type': undefined },
    })
  },
}
