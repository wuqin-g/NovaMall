from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import BizError, ErrorCode
from app.core.response import paginate
from app.crud import review as review_crud
from app.models import Product, User, Order, Review



from decimal import Decimal, ROUND_HALF_UP

from app.schemas.review import (
    ReviewListOut,
    ReviewOut,
    ReviewStatsOut, CreateReviewIn
)

async def list_reviews(
        db:AsyncSession,
        product_id:int,
        *,
        page:int,
        size:int,
        rating:int|None,
)->ReviewListOut:
    product=await db.get(Product,product_id)

    if product is None or product.is_deleted ==1:
        raise BizError(
            ErrorCode.PRODUCT_NOT_FOUND,
            "商品不存在",
            http_status=404,
        )
    stats_total,average,distribution=(
        await review_crud.get_stats(db,product_id)
    )

    total=(
        stats_total
        if rating is None
        else distribution[rating-1]
    )

    rows =await review_crud.list_paged(
        db,
        product_id,
        page=page,
        size=size,
        rating=rating
    )
    items=[
        ReviewOut(
            id=review.id,
            user_id=review.user_id,
            username=username,
            user_avatar=avatar,
            product_id=review.product_id,
            rating=review.rating,
            content=review.content,
            images=review.images or [],
            is_anonymous=review.is_anonymous,
            created_at=review.created_at,
        )
        for review,username,avatar in rows
    ]

    average_text=(
        str(
            Decimal(str(average)).quantize(
                Decimal("0.1"),
                rounding=ROUND_HALF_UP,
            )
        )
        if average is not None
        else "0.0"
    )

    return ReviewListOut(
        **paginate(items,total,page,size),
        stats=ReviewStatsOut(
            average=average_text,
            total=stats_total,
            distribution=distribution
        )
    )

async def create_review(
        db:AsyncSession,
        user:User,
        data:CreateReviewIn,
)->ReviewOut:
    order=await db.get(Order,data.order_id)

    if order is None:
        raise BizError(
            ErrorCode.ORDER_NOT_FOUND,
            "订单不存在",
            http_status=404,
        )
    if order.user_id!=user.id:
        raise BizError(
            ErrorCode.ORDER_NOT_OWNED,
            "订单不属于当前用户",
            http_status=403
        )

    if order.status!="finished":
        raise BizError(
            ErrorCode.ORDER_STATUS_INVALID,
            "只有已完成的订单才能评价"
        )
    if not await review_crud.has_order_product(
        db,
        order.id,
        data.product_id,
    ):
        raise BizError(
            ErrorCode.VALIDATION,
            "该订单中没有这个商品"
        )
    review=Review(
        user_id=user.id,
        order_id=order.id,
        product_id=data.product_id,
        rating=data.rating,
        content=data.content,
        images=data.images,
        is_anonymous=data.is_anonymous
    )
    try:
        review=await review_crud.create(db,review)

        out=ReviewOut(
            id=review.id,
            user_id=review.user_id,
            username=user.username,
            user_avatar=user.avatar,
            product_id=review.product_id,
            rating=review.rating,
            content=review.content,
            images=review.images or [],
            is_anonymous=review.is_anonymous,
            created_at=review.created_at,
        )

        await db.commit()

    except IntegrityError as exc:
        await db.rollback()

        if(
            exc.orig.args
            and exc.orig.args[0]==1062
            and "uk_reviews_order_product" in str(exc.orig)
        ):
            raise BizError(
                ErrorCode.VALIDATION,
                "该订单的该商品已评价过",
            )from exc

        raise

    return out
