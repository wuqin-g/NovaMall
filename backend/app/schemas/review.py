from typing import Annotated

from pydantic import BaseModel, Field

from app.core.response import PageData
from app.schemas.common import UtcDateTime


class ReviewOut(BaseModel):
    id:int
    user_id:int
    username:str
    user_avatar:str|None
    product_id:int
    rating:int
    content:str|None
    images:list[str]
    is_anonymous:int
    created_at:UtcDateTime

class ReviewStatsOut(BaseModel):
    average:str
    total:int
    distribution:list[int]

class ReviewListOut(PageData[ReviewOut]):
    stats:ReviewStatsOut

class CreateReviewIn(BaseModel):
    order_id:int=Field(gt=0,strict=True)
    product_id:int=Field(gt=0,strict=True)
    rating:int=Field(ge=1,le=5,strict=True)
    content:str|None=Field(
        default=None,
        max_length=1000,
    )
    images:list[Annotated[str,Field(max_length=255)]]=Field(
        default_factory=list,
        max_length=9,
    )
    is_anonymous:int=Field(
        default=0,
        ge=0,
        le=1,
        strict=True,
    )

