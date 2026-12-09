"""Single entry point with every table operation."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.logs import logger
from script.backend.repository.database.operations.users import UserOperations
from script.backend.repository.database.operations.validation import ValidationOperations
from script.backend.repository.database.operations.validation_account import ValidationAccountOperations
from script.backend.repository.database.operations.conversations import ConversationOperations
from script.backend.repository.database.operations.messages import MessageOperations
from script.backend.repository.database.operations.data_sources import DataSourceOperations
from script.backend.repository.database.operations.dashboards import DashboardOperations
from script.backend.repository.database.operations.dashboard_charts import DashboardChartOperations
from script.backend.repository.database.operations.dashboard_chart_settings import DashboardChartSettingsOperations
from script.backend.repository.database.operations.dashboard_collaborations import DashboardCollaborationOperations
from script.backend.repository.database.operations.dashboard_share_links import DashboardShareLinkOperations
from script.backend.repository.database.operations.admin import AdminOperations
from script.backend.repository.database.operations.collaboration_notifications import CollaborationNotificationOperations


class Operations(
    UserOperations,
    ValidationOperations,
    ValidationAccountOperations,
    ConversationOperations,
    MessageOperations,
    DataSourceOperations,
    DashboardOperations,
    DashboardChartOperations,
    DashboardChartSettingsOperations,
    DashboardCollaborationOperations,
    DashboardShareLinkOperations,
    AdminOperations,
    CollaborationNotificationOperations,
):
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        super().__init__(session_maker)
        logger.info("Operations ready")
