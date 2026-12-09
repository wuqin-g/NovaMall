from functools import lru_cache

from pathlib import Path
from pydantic import field_validator
from typing import Annotated
from pydantic_settings import BaseSettings, SettingsConfigDict, NoDecode


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",     # 本地读取 .env
        env_file_encoding="utf-8",
        extra="ignore",      # .env里多写的键不报错
        case_sensitive=False # 不区分大小写
    )
    # ----应用----
    APP_NAME:str="NovaMall"
    APP_ENV:str="development"
    DEBUG:bool=True
    LOG_LEVEL:str="DEBUG"

    # ----数据库----
    MYSQL_HOST:str="127.0.0.1"
    MYSQL_PORT:int=3306
    MYSQL_DATABASE:str="novamall"
    MYSQL_USER:str="novamall"
    MYSQL_PASSWORD:str="novamall123"

    # ----Redis----
    REDIS_HOST:str="127.0.0.1"
    REDIS_PORT:int=6379
    REDIS_PASSWORD:str="redis123456"
    REDIS_DB:int=0

    # ----JWT----
    JWT_SECRET_KEY:str
    JWT_ALGORITHM:str="HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES:int=30
    REFRESH_TOKEN_EXPIRE_DAYS:int=7

    # ----业务----
    ORDER_TIMEOUT_MINUTES:int=30
    ORDER_SCAN_INTERVAL_MINUTES:int=1

    # ----CORS----
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    # 算出文件路径  \backend\uploads
    UPLOAD_DIR:Path=Path(__file__).resolve().parents[2]/"uploads"
    MAX_UPLOAD_SIZE_MB:int=5



    @field_validator("CORS_ORIGINS",mode="before")
    @classmethod
    def split_cors(cls,v):
        if isinstance(v,str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def DATABASE_URL(self):
        return (
            f"mysql+aiomysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
            f"?charset=utf8mb4"
        )

    @property
    def REDIS_URL(self):
        return (
            f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}"
            f"/{self.REDIS_DB}"
        )

@lru_cache    # 全局只实例化一次
def get_settings() -> Settings:
    return Settings()

settings= get_settings()






















