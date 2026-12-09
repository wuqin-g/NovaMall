from decimal import Decimal
from typing import Literal, Annotated

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BizError, ErrorCode
from app.schemas.common import UtcDateTime
from app.schemas.product import ProductOut

class AdminProductOut(ProductOut):
    is_deleted:int


class AdminProductDetailOut(AdminProductOut):
    description:str|None=None
    unit:str
    category_name:str
    images:list[str]
    created_at:UtcDateTime

class ProductCreateIn(BaseModel):
    name:str=Field(min_length=1,max_length=200)
    subtitle:str|None=Field(default=None,max_length=255)
    description:str|None=None
    main_image:str|None= Field(default=None,max_length=255)

    price:Decimal=Field(
        max_digits=10,
        decimal_places=2,
        allow_inf_nan=False
    )

    original_price:Decimal|None=Field(
        default=None,
        max_digits=10,
        decimal_places=2,
        allow_inf_nan=False
    )

    stock:int=Field(le=4294967295)
    unit:str=Field(default="件",max_length=20)
    category_id:int
    status:Literal[0,1]=1
    images:list[Annotated[str,Field(max_length=255)]]=Field(default_factory=list)

    @field_validator("price","original_price")
    @classmethod
    def normalize_money(cls,value:Decimal|None)->Decimal|None:
        if value is None:
            return None
        return value.quantize(Decimal("0.01"))

class ProductUpdateIn(BaseModel):
    name:str|None=Field(
        default=None,
        min_length=1,
        max_length=200
    )
    subtitle:str|None=Field(default=None,max_length=255)
    description:str|None=None
    main_image:str|None=Field(default=None,max_length=255)

    price:Decimal|None=Field(
        default=None,
        max_digits=10,
        decimal_places=2,
        allow_inf_nan=False,
    )
    original_price:Decimal|None=Field(
        default=None,
        max_digits=10,
        decimal_places=2,
        allow_inf_nan=False
    )

    stock:int|None=Field(default=None,le=4294967295)
    unit:str|None=Field(default=None,max_length=20)
    category_id:int|None=None
    status:Literal[0,1]|None=None
    images:list[Annotated[str,Field(max_length=255)]]|None=None

    @field_validator("name","price","stock","unit","category_id","status","images",mode="before")
    @classmethod
    def reject_null(cls,value):
        if value is None:
            raise ValueError("字段不能为null")
        return value

    @field_validator("price","original_price")
    @classmethod
    def normalize_money(cls,value:Decimal|None)->Decimal|None:
        if value is None:
            return None
        return value.quantize(Decimal("0.01"))

class ProductStatusUpdate(BaseModel):
    status:Literal[0,1]

