from fastapi import APIRouter, Depends

from app.core.deps import require_admin, DbSession
from app.core.response import ApiResponse, success
from app.schemas.admin_dashboard import DashboardStatsOut
from app.services import admin_dashboard as dashboard_service


router=APIRouter(
    prefix="/admin/dashboard",
    tags=["后台-数据看台"],
    dependencies=[Depends(require_admin)],
)

@router.get("/stats",response_model=ApiResponse[DashboardStatsOut])
async def get_dashboard_stats(db:DbSession):
    return success(data=await dashboard_service.get_stats(db))


