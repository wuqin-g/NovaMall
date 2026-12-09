from io import BytesIO
from uuid import uuid4
from pathlib import Path
from PIL import Image
from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.exceptions import BizError, ErrorCode
from app.schemas.file import UploadOut

ALLOWED_EXTENSIONS={
    ".jpg":"image/jpeg",
    ".jpeg":"image/jpeg",
    ".png":"image/png",
    ".gif":"image/gif",
    ".webp":"image/webp"
}
CHUNK_SIZE=64*1024
MAX_IMAGE_PIXELS=20_000_000

def _sniff_image_type(head:bytes)->str|None:
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith((b"GIF87a",b"GIF89a")):
        return "image/gif"
    if head[:4]==b"RIFF" and head[8:12]==b"WEBP":
        return "image/webp"
    return None

def _validate_image(content:bytes,expected_type:str)->None:
    if _sniff_image_type(content[:16])!=expected_type:
        raise BizError(
            ErrorCode.VALIDATION,
            "文件内容与图片类型不一致"
        )
    try:
        # 快速校验：仅读取元数据，防止解压炸弹撑爆内存
        with Image.open(BytesIO(content)) as image:
            if Image.MIME.get(image.format)!=expected_type:
                raise BizError(
                    ErrorCode.VALIDATION,
                    "文件内容与图片类型不一致"
                )
            if image.width*image.height>MAX_IMAGE_PIXELS:
                raise BizError(
                    ErrorCode.VALIDATION,
                    "图片像素不能超过2000万"
                )
        # 深度校验：强制解码全量像素，验证图片完整性及防隐写
        with Image.open(BytesIO(content)) as image:
            image.load()

    except(
        UnicodeDecodeError,
        OSError,
        SyntaxError,
        Image.DecompressionBombError
    ) as exc:
        raise BizError(
            ErrorCode.VALIDATION,
            "文件不是完整有效的图片"
        ) from exc

def _save_file(destination:Path,content:bytes)->None:

    destination.parent.mkdir(parents=True,exist_ok=True)
    created=False
    try:
        with destination.open("xb") as output:
            created= True
            output.write(content)
    except OSError:
        if created:
            destination.unlink(missing_ok=True)
        raise


async def upload_image(
        file:UploadFile,
        file_type:str,
)->UploadOut:
    try:
        if file_type not in {"avatar","product"}:
            raise BizError(
                ErrorCode.VALIDATION,
                "type必须是avatar或product"
            )

        # 获取文件后缀 然后验证
        extension=Path(file.filename or "").suffix.lower()
        expected_type=ALLOWED_EXTENSIONS.get(extension)

        if expected_type is None:
            raise BizError(
                ErrorCode.VALIDATION,
                "不支持的图片扩展名"
            )
        if file.content_type!=expected_type:
            raise BizError(
                ErrorCode.VALIDATION,
                "图片扩展名与MIME类型不一致"
            )
        max_size=settings.MAX_UPLOAD_SIZE_MB*1024*1024
        size=0
        chunks=[]

        # 每次循环读取文件一小部分
        while chunk:=await file.read(CHUNK_SIZE):
            size+=len(chunk)
            if size>max_size:
                raise BizError(
                    ErrorCode.VALIDATION,
                    f"文件大小不能超过{settings.MAX_UPLOAD_SIZE_MB}MB"
                )
            chunks.append(chunk)

        if size==0:
            raise BizError(
                ErrorCode.VALIDATION,
                "文件不能为空"
            )

        # 拼接文件
        content=b"".join(chunks)

        # 放入线程池执行，避免阻塞主事件循环。
        await run_in_threadpool(
            _validate_image,content,expected_type
        )

        # 拼接路径
        filename=f"{uuid4().hex}{extension}"
        destination=settings.UPLOAD_DIR/file_type/filename

        # 保存图片
        await run_in_threadpool(
            _save_file,destination,content
        )
        return UploadOut(
            url=f"/uploads/{file_type}/{filename}",
            filename=filename,
            size=size
        )
    finally:
        await file.close()