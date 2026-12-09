"""Import every model so they all register in Base.metadata."""

from .users import User
from .validation import Validation
from .validation_account import ValidationAccount
from .conversations import Conversation
from .messages import Message
from .data_sources import DataSource
from .dashboards import Dashboard
from .dashboard_charts import DashboardChart
from .dashboard_chart_settings import DashboardChartSettings
from .dashboard_collaborations import DashboardCollaboration
from .collaboration_notifications import CollaborationNotification
from .dashboard_share_links import DashboardShareLink
