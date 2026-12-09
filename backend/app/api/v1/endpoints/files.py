from typing import Annotated

from fastapi import APIRouter, UploadFile, File, Query

from app.core.deps import CurrentUser
from app.core.response import success
from app.services import file as file_service

router=APIRouter(prefix="/files",tags=["文件"])

@router.post("/upload",status_code=201)
async def upload_file(
        user:CurrentUser,
        file:Annotated[UploadFile,File()],
        file_type:Annotated[str,Query(alias="type")]

):
    return success(
        data=await file_service.upload_image(file,file_type),
        message="上传成功"
    )