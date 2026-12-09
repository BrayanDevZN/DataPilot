"""Single entry point with the cache-aside of every table."""

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase
from script.backend.repository.aside.users import UserAside
from script.backend.repository.aside.validation import ValidationAside
from script.backend.repository.aside.validation_account import ValidationAccountAside
from script.backend.repository.aside.conversations import ConversationAside
from script.backend.repository.aside.messages import MessageAside
from script.backend.repository.aside.data_sources import DataSourceAside
from script.backend.repository.aside.dashboards import DashboardAside
from script.backend.repository.aside.dashboard_charts import DashboardChartAside
from script.backend.repository.aside.dashboard_chart_settings import DashboardChartSettingsAside
from script.backend.repository.aside.dashboard_collaborations import DashboardCollaborationAside
from script.backend.repository.aside.dashboard_share_links import DashboardShareLinkAside
from script.backend.repository.aside.collaboration_notifications import CollaborationNotificationAside
from script.backend.repository.cache.manage import CacheManager
from script.backend.repository.database.manage import Database


class Aside(
    UserAside,
    ValidationAside,
    ValidationAccountAside,
    ConversationAside,
    MessageAside,
    DataSourceAside,
    DashboardAside,
    DashboardChartAside,
    DashboardChartSettingsAside,
    DashboardCollaborationAside,
    DashboardShareLinkAside,
    CollaborationNotificationAside,
):
    def __init__(self, cache: CacheManager, database: Database) -> None:
        AsideBase.__init__(self, cache, database)
        logger.info("Aside ready")
