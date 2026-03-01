from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.models.family import Family, FamilyMember
from src.schemas.schemas import FamilyCreate, FamilyRead, MemberCreate, MemberRead, MemberUpdate

router = APIRouter(prefix="/api", tags=["members"])


# ── Families ──────────────────────────────────────────────────────

@router.post("/families", response_model=FamilyRead)
async def create_family(body: FamilyCreate, db: AsyncSession = Depends(get_db)):
    family = Family(name=body.name)
    db.add(family)
    await db.commit()
    await db.refresh(family)
    return family


@router.get("/families", response_model=list[FamilyRead])
async def list_families(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Family).order_by(Family.created_at))
    return result.scalars().all()


@router.get("/families/{family_id}", response_model=FamilyRead)
async def get_family(family_id: str, db: AsyncSession = Depends(get_db)):
    family = await db.get(Family, family_id)
    if not family:
        raise HTTPException(status_code=404, detail="Family not found")
    return family


# ── Members ───────────────────────────────────────────────────────

@router.post("/families/{family_id}/members", response_model=MemberRead)
async def create_member(family_id: str, body: MemberCreate, db: AsyncSession = Depends(get_db)):
    family = await db.get(Family, family_id)
    if not family:
        raise HTTPException(status_code=404, detail="Family not found")
    member = FamilyMember(family_id=family_id, **body.model_dump())
    db.add(member)
    await db.commit()
    await db.refresh(member)
    return member


@router.get("/families/{family_id}/members", response_model=list[MemberRead])
async def list_members(family_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(FamilyMember).where(FamilyMember.family_id == family_id).order_by(FamilyMember.name)
    )
    return result.scalars().all()


@router.get("/members/{member_id}", response_model=MemberRead)
async def get_member(member_id: str, db: AsyncSession = Depends(get_db)):
    member = await db.get(FamilyMember, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    return member


@router.patch("/members/{member_id}", response_model=MemberRead)
async def update_member(member_id: str, body: MemberUpdate, db: AsyncSession = Depends(get_db)):
    member = await db.get(FamilyMember, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(member, key, value)
    await db.commit()
    await db.refresh(member)
    return member


@router.delete("/members/{member_id}")
async def delete_member(member_id: str, db: AsyncSession = Depends(get_db)):
    member = await db.get(FamilyMember, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    await db.delete(member)
    await db.commit()
    return {"ok": True}
