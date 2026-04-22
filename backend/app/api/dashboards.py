from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import aliased

from app.db.database import get_db, DashboardItem, QueryHistory
from app.core.security import get_current_user

router = APIRouter()


class DashboardItemCreate(BaseModel):
    connection_id: int
    generated_sql: str
    title: str
    chart_type: str
    x_axis_col: Optional[str] = None
    y_axis_col: Optional[str] = None
    grid_x: int = 0
    grid_y: int = 0
    grid_w: int = 6
    grid_h: int = 4


class DashboardItemUpdate(BaseModel):
    grid_x: Optional[int] = None
    grid_y: Optional[int] = None
    grid_w: Optional[int] = None
    grid_h: Optional[int] = None


class DashboardItemResponse(BaseModel):
    id: int
    connection_id: int
    generated_sql: str
    title: str
    chart_type: str
    x_axis_col: Optional[str]
    y_axis_col: Optional[str]
    grid_x: int
    grid_y: int
    grid_w: int
    grid_h: int


@router.get("/", response_model=List[DashboardItemResponse])
async def get_dashboard_items(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(DashboardItem).where(DashboardItem.user_id == current_user["user_id"])
    result = await db.execute(query)
    
    response = []
    for item in result.scalars().all():
        response.append(
            DashboardItemResponse(
                id=item.id,
                connection_id=item.connection_id,
                generated_sql=item.generated_sql,
                title=item.title,
                chart_type=item.chart_type,
                x_axis_col=item.x_axis_col,
                y_axis_col=item.y_axis_col,
                grid_x=item.grid_x,
                grid_y=item.grid_y,
                grid_w=item.grid_w,
                grid_h=item.grid_h
            )
        )
    return response


@router.post("/", response_model=DashboardItemResponse)
async def create_dashboard_item(
    item: DashboardItemCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    new_item = DashboardItem(
        user_id=current_user["user_id"],
        connection_id=item.connection_id,
        generated_sql=item.generated_sql,
        title=item.title,
        chart_type=item.chart_type,
        x_axis_col=item.x_axis_col,
        y_axis_col=item.y_axis_col,
        grid_x=item.grid_x,
        grid_y=item.grid_y,
        grid_w=item.grid_w,
        grid_h=item.grid_h
    )
    db.add(new_item)
    await db.commit()
    await db.refresh(new_item)

    return DashboardItemResponse(
        id=new_item.id,
        connection_id=new_item.connection_id,
        generated_sql=new_item.generated_sql,
        title=new_item.title,
        chart_type=new_item.chart_type,
        x_axis_col=new_item.x_axis_col,
        y_axis_col=new_item.y_axis_col,
        grid_x=new_item.grid_x,
        grid_y=new_item.grid_y,
        grid_w=new_item.grid_w,
        grid_h=new_item.grid_h
    )


@router.put("/{item_id}")
async def update_dashboard_item(
    item_id: int,
    data: DashboardItemUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    item = await db.get(DashboardItem, item_id)
    if not item or item.user_id != current_user["user_id"]:
        raise HTTPException(status_code=404, detail="Item not found")

    if data.grid_x is not None: item.grid_x = data.grid_x
    if data.grid_y is not None: item.grid_y = data.grid_y
    if data.grid_w is not None: item.grid_w = data.grid_w
    if data.grid_h is not None: item.grid_h = data.grid_h

    await db.commit()
    return {"updated": True}


@router.delete("/{item_id}")
async def delete_dashboard_item(
    item_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    item = await db.get(DashboardItem, item_id)
    if not item or item.user_id != current_user["user_id"]:
        raise HTTPException(status_code=404, detail="Item not found")

    await db.delete(item)
    await db.commit()
    return {"deleted": True}
