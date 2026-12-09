
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class AddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id:int
    receiver_name:str
    receiver_phone:str
    province:str
    city:str
    district:str
    detail:str
    postal_code:str|None=None
    is_default:int
    created_at:datetime
    updated_at:datetime

class AddressCreateIn(BaseModel):
    receiver_name: str = Field(..., min_length=1, max_length=50)
    receiver_phone: str = Field(..., pattern=r"^1[3-9]\d{9}$")
    province: str = Field(..., min_length=1, max_length=50)
    city: str = Field(..., min_length=1, max_length=50)
    district: str = Field(..., min_length=1, max_length=50)
    detail: str = Field(..., min_length=1, max_length=255)
    postal_code: str | None = Field(default=None, max_length=10)
    is_default:int|None=None

class AddressUpdateIn(BaseModel):
    receiver_name: str | None = Field(default=None, min_length=1, max_length=50)
    receiver_phone: str | None = Field(default=None, pattern=r"^1[3-9]\d{9}$")
    province: str | None = Field(default=None, min_length=1, max_length=50)
    city: str | None = Field(default=None, min_length=1, max_length=50)
    district: str | None = Field(default=None, min_length=1, max_length=50)
    detail: str | None = Field(default=None, min_length=1, max_length=255)
    postal_code: str | None = Field(default=None, max_length=10)
    is_default: int | None = None





