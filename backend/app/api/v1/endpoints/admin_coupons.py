from fastapi import Depends,APIRouter


from app.core.deps import require_admin, DbSession
from app.core.response import success
from app.schemas.coupon import CouponCreateIn
from app.services import coupon as coupon_service

router=APIRouter(
    prefix="/admin/coupons",
    tags=["后台-优惠券"],
    dependencies=[Depends(require_admin)]
)
@router.get("")
async def get_coupons(db:DbSession):
    return success(
        data=await coupon_service.list_admin_coupons(db)
    )


@router.post("",status_code=201)
async def create_coupon(
        db:DbSession,
        data:CouponCreateIn,
):
    return success(
        data=await coupon_service.create_coupon(db,data),
        message="创建成功"
    )
