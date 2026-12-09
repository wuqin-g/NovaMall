from typing import Annotated,Literal

from pydantic import BaseModel, Field, StringConstraints, ConfigDict, field_validator


class AdminCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id:int
    parent_id:int|None
    name:str
    icon:str|None
    sort_order:int
    is_active:int
    children:list["AdminCategoryOut"]=Field(default_factory=list)

class CategoryCreateIn(BaseModel):
    name:Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=50,
        ),
    ]
    parent_id:int|None=None
    icon:str|None=Field(default=None,max_length=255)
    sort_order:int=Field(
        default=0,
        ge=-2147483648,
        le=2147483647,
    )
    is_active:Literal[0,1]=1

class CategoryUpdateIn(BaseModel):
    model_config =ConfigDict(extra="forbid")
    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=50,
        ),
    ]|None=None
    icon:str|None=Field(default=None,max_length=255)
    sort_order:int|None=Field(
        default=None,
        ge=-2147483648,
        le=2147483647,
    )
    is_active:Literal[0,1]|None=None

    @field_validator("name","sort_order","is_active",mode="before")
    @classmethod
    def reject_null(cls,value):
        if value is None:
            raise ValueError("字段不能为null")
        return value





