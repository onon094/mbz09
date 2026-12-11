"""analytics 独立路由；业务端点由对应组员添加。"""

from fastapi import APIRouter

router = APIRouter(prefix="/analytics", tags=["analytics"])
