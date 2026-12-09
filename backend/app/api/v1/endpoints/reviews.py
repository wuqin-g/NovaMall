from fastapi import APIRouter

from app.core.deps import CurrentUser,DbSession
from app.core.response import ApiResponse,success
from app.schemas.review import CreateReviewIn,ReviewOut
from app.services import review as review_service



router=APIRouter(
    prefix="/reviews",
    tags=["评价"]
)

@router.post(
    "",
    response_model=ApiResponse[ReviewOut],
    status_code=201
)
async def create_review(
        db:DbSession,
        user:CurrentUser,
        data:CreateReviewIn,
):
    result=await  review_service.create_review(
        db,
        user,
        data,
    )
    return success(
        data=result,
        message="评价成功"
    )