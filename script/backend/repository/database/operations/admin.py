"""Read-only queries for the admin panel: lists, filters and counts across every user."""

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import (
    Conversation, Dashboard, DashboardChart, DashboardCollaboration, DataSource, Message, User,
)

# what the admin list shows of a user: everything but the password and the (heavy) profile image
USER_COLUMNS = (
    User.user_id, User.public_id, User.name, User.username, User.email, User.role, User.status, User.banned,
    User.banned_reason, User.banned_at, User.auth2, User.password_set, User.age, User.gender, User.created_at,
)


def _like(text: str) -> str:
    escaped = text.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _user_filters(search: str | None, role: str | None, banned: bool | None) -> list[Any]:
    filters: list[Any] = []
    if search and search.strip():
        pattern = _like(search)
        filters.append(or_(
            func.lower(User.name).like(pattern, escape="\\"),
            func.lower(User.username).like(pattern, escape="\\"),
            func.lower(User.email).like(pattern, escape="\\"),
        ))
    if role:
        filters.append(User.role == role)
    if banned is not None:
        filters.append(User.banned == banned)
    return filters


class AdminOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def admin_list_users(
        self, search: str | None, role: str | None, banned: bool | None, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]:
        """(the users of the page, how many users match in total)."""
        logger.info("Listing users (admin)")
        filters = _user_filters(search, role, banned)
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    total = (await session.execute(select(func.count()).select_from(User).where(*filters))).scalar_one()
                    statement = select(*USER_COLUMNS).where(*filters).order_by(User.user_id).limit(limit).offset(offset)
                    rows = (await session.execute(statement)).mappings().all()
                    return [dict(row) for row in rows], total
        except Exception as error:
            logger.error(f"Failed to list users for the admin ({type(error).__name__})")
            raise DatabaseOperationError("list users (admin)") from error

    async def admin_user_counts(self, user_id: int) -> dict[str, int]:
        """How much a user has."""
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    async def count(model: Any, column: Any) -> int:
                        return (await session.execute(select(func.count()).select_from(model).where(column == user_id))).scalar_one()

                    conversations = await count(Conversation, Conversation.user_id)
                    messages = (await session.execute(
                        select(func.count()).select_from(Message).join(Conversation, Message.conversation_id == Conversation.id)
                        .where(Conversation.user_id == user_id)
                    )).scalar_one()
                    return {
                        "dashboards": await count(Dashboard, Dashboard.user_id),
                        "data_sources": await count(DataSource, DataSource.user_id),
                        "conversations": conversations,
                        "messages": messages,
                    }
        except Exception as error:
            logger.error(f"Failed to count what a user has ({type(error).__name__})")
            raise DatabaseOperationError("count user data (admin)") from error

    async def admin_has_owner(self) -> bool:
        """True when some account is the owner, banned or not (this closes the sign up of the owner)."""
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    count = (await session.execute(select(func.count()).select_from(User).where(User.role == "owner"))).scalar_one()
                    return count > 0
        except Exception as error:
            logger.error(f"Failed to look for the owner ({type(error).__name__})")
            raise DatabaseOperationError("look for the owner") from error

    async def admin_list_user_ids(self, excluding: int | None = None) -> list[int]:
        """The ids of the users who can still log in (for a notice to everyone)."""
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = select(User.user_id).where(User.banned.is_(False))
                    if excluding is not None:
                        statement = statement.where(User.user_id != excluding)
                    return list((await session.execute(statement.order_by(User.user_id))).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list the user ids ({type(error).__name__})")
            raise DatabaseOperationError("list user ids") from error

    async def admin_totals(self) -> dict[str, int]:
        logger.info("Counting the totals (admin)")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    async def count(model: Any, *where: Any) -> int:
                        return (await session.execute(select(func.count()).select_from(model).where(*where))).scalar_one()

                    return {
                        "users": await count(User),
                        "owners": await count(User, User.role == "owner"),
                        "admins": await count(User, User.role == "admin"),
                        "banned": await count(User, User.banned.is_(True)),
                        "dashboards": await count(Dashboard),
                        "charts": await count(DashboardChart),
                        "data_sources": await count(DataSource),
                        "conversations": await count(Conversation),
                        "messages": await count(Message),
                        "collaborations": await count(DashboardCollaboration),
                    }
        except Exception as error:
            logger.error(f"Failed to count the totals ({type(error).__name__})")
            raise DatabaseOperationError("count totals (admin)") from error

    async def admin_list_dashboards(
        self, search: str | None, user_id: int | None, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]:
        """(the dashboards of the page with their owner and number of charts, how many match in total)."""
        logger.info("Listing dashboards (admin)")
        filters: list[Any] = []
        if search and search.strip():
            pattern = _like(search)
            filters.append(or_(
                func.lower(Dashboard.title).like(pattern, escape="\\"),
                func.lower(User.username).like(pattern, escape="\\"),
            ))
        if user_id is not None:
            filters.append(Dashboard.user_id == user_id)
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    base = select(Dashboard.id).join(User, Dashboard.user_id == User.user_id).where(*filters)
                    total = (await session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
                    charts = (
                        select(func.count()).select_from(DashboardChart).where(DashboardChart.dashboard_id == Dashboard.id).scalar_subquery()
                    )
                    statement = (
                        select(
                            Dashboard.id, Dashboard.title, Dashboard.prompt, Dashboard.file_name, Dashboard.is_outdated,
                            Dashboard.created_at, Dashboard.updated_at, Dashboard.user_id,
                            User.username.label("owner_username"), User.name.label("owner_name"), User.role.label("owner_role"),
                            charts.label("charts"),
                        )
                        .join(User, Dashboard.user_id == User.user_id)
                        .where(*filters)
                        .order_by(Dashboard.id.desc())
                        .limit(limit)
                        .offset(offset)
                    )
                    rows = (await session.execute(statement)).mappings().all()
                    return [dict(row) for row in rows], total
        except Exception as error:
            logger.error(f"Failed to list dashboards for the admin ({type(error).__name__})")
            raise DatabaseOperationError("list dashboards (admin)") from error
