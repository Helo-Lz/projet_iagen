"""
CRUD endpoints for user profiles.

Handles creation, retrieval, listing, updating, and deletion
of runner profiles stored in the database.
"""

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.models import UserProfile
from app.schemas import UserProfileCreate, UserProfileResponse, UserProfileUpdate

router = APIRouter()


@router.post("/profile", response_model=UserProfileResponse)
def create_profile(profile: UserProfileCreate, db: DBSession = Depends(get_db)):
    """Create a new runner profile."""
    data = profile.model_dump()
    # Serialize availability_days list to JSON string for DB storage
    data["availability_days"] = json.dumps(
        data["availability_days"], ensure_ascii=False
    )
    db_profile = UserProfile(**data)
    db.add(db_profile)
    db.commit()
    db.refresh(db_profile)
    return db_profile


@router.get("/profile/{profile_id}", response_model=UserProfileResponse)
def get_profile(profile_id: int, db: DBSession = Depends(get_db)):
    """Retrieve a single runner profile by ID."""
    profile = db.query(UserProfile).filter(UserProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@router.get("/profiles", response_model=list[UserProfileResponse])
def list_profiles(db: DBSession = Depends(get_db)):
    """List all runner profiles."""
    return db.query(UserProfile).all()


@router.put("/profile/{profile_id}", response_model=UserProfileResponse)
def update_profile(
    profile_id: int,
    update: UserProfileUpdate,
    db: DBSession = Depends(get_db),
):
    """Partially update an existing runner profile."""
    profile = db.query(UserProfile).filter(UserProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    update_data = update.model_dump(exclude_unset=True)
    # Serialize availability_days list to JSON string if present
    if (
        "availability_days" in update_data
        and update_data["availability_days"] is not None
    ):
        update_data["availability_days"] = json.dumps(
            update_data["availability_days"], ensure_ascii=False
        )

    for key, value in update_data.items():
        setattr(profile, key, value)

    db.commit()
    db.refresh(profile)
    return profile


@router.delete("/profile/{profile_id}")
def delete_profile(profile_id: int, db: DBSession = Depends(get_db)):
    """Delete a runner profile and all associated data."""
    profile = db.query(UserProfile).filter(UserProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    db.delete(profile)
    db.commit()
    return {"detail": "Profile deleted"}
