from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from script.backend.repository.database.base import Base

if TYPE_CHECKING:
    from .dashboards import Dashboard


class DashboardShareLink(Base):
    """A link that gives whoever opens it (logged in) access to a dashboard, until it expires or is revoked."""

    __tablename__ = "dashboard_share_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dashboard_id: Mapped[int] = mapped_column(ForeignKey("dashboards.id", ondelete="CASCADE"))
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))
    token: Mapped[str] = mapped_column(String(64))
    permission: Mapped[str] = mapped_column(String(10))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)  # UTC; None = never expires
    uses: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    __table_args__ = (
        CheckConstraint("permission IN ('read', 'edit', 'full')"),
        Index("dashboard_share_links_token_unique", token, unique=True),
        Index("dashboard_share_links_dashboard_idx", dashboard_id),
    )

    dashboard: Mapped["Dashboard"] = relationship("Dashboard", foreign_keys="DashboardShareLink.dashboard_id", lazy="raise")
