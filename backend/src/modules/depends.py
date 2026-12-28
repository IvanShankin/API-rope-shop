from fastapi import Request

from src.core.config import Config
from src.core.redis import AsyncRedisProtocol


def get_config(request: Request) -> Config:
    return request.app.state.config


def get_redis(request: Request) -> AsyncRedisProtocol:
    return request.app.state.redis