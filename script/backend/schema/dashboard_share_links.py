"""Schemas for dashboard share link routes."""

from typing import Literal

from pydantic import Field

from .common import StrictSchema

Permission = Literal["read", "edit", "full"]


class DashboardShareLinkCreate(StrictSchema):
    dashboard_id: int = Field(gt=0)
    permission: Permission = "read"
    expires_in_days: Literal[1, 7, 30] | None = 7  # None: the link never expires


class DashboardShareLinkJoin(StrictSchema):
    token: str = Field(min_length=20, max_length=64)
