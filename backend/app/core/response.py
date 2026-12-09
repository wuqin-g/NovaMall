from math import ceil
from typing import TypeVar,Generic
from pydantic import BaseModel


# `TypeVar` 是 Python 类型提示里定义类型变量，用来写泛型，作用：让一个函数支持任意类型，但保证类型一致
T=TypeVar("T")

class ApiResponse(BaseModel,Generic[T]):
    code:int=0
    message:str="success"
    data:T|None=None

def success(data=None,message:str="success"):
    return {"code":0,"message":message,"data":data}


class PageData(BaseModel,Generic[T]):
    items:list[T]
    total:int
    page:int
    size:int
    pages:int


# 分页返回结果
def paginate(items:list[T],total:int,page:int,size:int):
    return {
        "items":items, # 商品列表
        "total":total, # 总数
        "page":page,   # 当前页码
        "size":size,   #  每页条数
        "pages":ceil(total/size) if size else 0  # 总页数
    }

