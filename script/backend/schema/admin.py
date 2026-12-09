"""Schemas for the admin routes."""

from typing import Literal

from pydantic import Field, model_validator

from .common import StrictSchema

Role = Literal["user", "admin"]


class AdminUserUpdate(StrictSchema):
    role: Role | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    username: str | None = Field(default=None, min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_]+$")


class AdminNotificationCreate(StrictSchema):
    """A notice from the administration: to some users or to everyone."""

    message: str = Field(min_length=1, max_length=1000)
    user_ids: list[int] = Field(default_factory=list, max_length=200)
    everyone: bool = False

    @model_validator(mode="after")
    def one_audience(self):
        if self.everyone == bool(self.user_ids):
            raise ValueError("choose the users or everyone, not both and not none")
        if any(user_id < 1 for user_id in self.user_ids):
            raise ValueError("user ids must be positive")
        return self


class AdminBan(StrictSchema):
    reason: str | None = Field(default=None, max_length=500)


class AdminDashboardUpdate(StrictSchema):
    title: str = Field(min_length=1, max_length=300)
