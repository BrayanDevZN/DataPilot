/** Shapes returned by the backend (script/backend/schema and the database models). Dates arrive as ISO strings. */

export type Gender = "MASCULINO" | "FEMININO" | "PREFIRO NÃO DIZER";

export interface User {
  user_id: number;
  public_id: string;
  name: string;
  username: string;
  email: string;
  role: string;
  status: boolean;
  banned?: boolean;
  banned_reason?: string | null;
  auth2: boolean;
  /** false for an account made with Google that never chose a password (it uses e-mail codes instead). */
  password_set: boolean;
  age: number;
  gender: string;
  profile_image: string | null;
  created_at: string;
}

export interface LoginResponse {
  authenticated: boolean;
  auth2_required: boolean;
  message: string | null;
  access_expires_at: number | null;
  refresh_expires_at: number | null;
  user: User | null;
}

export interface ItemList<T> {
  items: T[];
  count: number;
}

export interface Conversation {
  id: number;
  user_id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export type MessageRole = "user" | "assistant";

export interface Attachment {
  kind: "image" | "audio";
  /** A data URL. */
  data: string;
  name?: string | null;
}

export interface Message {
  id: number;
  conversation_id: number;
  role: MessageRole;
  content: string;
  /** JSON text of the Attachment list; null when there is none. */
  attachments: string | null;
  created_at: string;
}

export interface Dashboard {
  id: number;
  public_id: string;
  user_id: number;
  title: string;
  prompt: string;
  ai_suggestion: string | null;
  file_name: string | null;
  data_source_id: number | null;
  is_outdated: boolean;
  created_at: string;
  updated_at: string;
}

/** A dashboard another user shared with the current user. */
export interface SharedDashboard extends Dashboard {
  permission: Permission;
  collaboration_id: number;
  creator_username: string;
}

export interface DashboardChart {
  id: number;
  dashboard_id: number;
  chart_type: string;
  title: string;
  chart_data: Record<string, unknown> | unknown[];
  chart_config: Record<string, unknown>;
  created_at: string;
}

export interface ChartSettings {
  id: number;
  dashboard_id: number;
  chart_id: number | null;
  chart_color: string;
  chart_background: string;
  x_axis_text_color: string;
  y_axis_text_color: string;
  grid_color: string;
  grid_style: string;
  bar_style: string;
  pie_colors: string[];
  show_legend: boolean;
  updated_at: string;
}

export type SourceType = "file" | "web" | "database";

export interface DataSource {
  id: number;
  user_id: number;
  name: string;
  file_name: string;
  file_data?: Record<string, unknown>[];
  row_count: number;
  column_count: number;
  source_type: SourceType;
  connection_config: Record<string, unknown>;
  sql_query: string | null;
  refresh_interval_days: number | null;
  last_synced_at: string | null;
  next_sync_at: string | null;
  created_at: string;
  updated_at: string;
}

export type Permission = "read" | "edit" | "full";
export type InvitationStatus = "pending" | "accepted" | "declined";

/** What other users may see about someone. */
export interface PublicUser {
  user_id: number;
  name: string;
  username: string;
  profile_image: string | null;
}

export interface Collaboration {
  id: number;
  owner: PublicUser | null;
  collaborator: PublicUser | null;
  dashboard_title: string | null;
  dashboard_id: number;
  owner_user_id: number;
  collaborator_user_id: number;
  permission: Permission;
  status: InvitationStatus;
  created_at: string;
  updated_at: string;
}

export interface Notification {
  id: number;
  user_id: number;
  collaboration_id: number | null;
  dashboard_id: number | null;
  message: string;
  notification_type: string;
  is_read: boolean;
  created_at: string;
}

export interface ShareLink {
  id: number;
  dashboard_id: number;
  token: string;
  permission: Permission;
  /** UTC date; null when the link never expires. */
  expires_at: string | null;
  uses: number;
  created_at: string;
}

export interface ShareLinkPreview {
  dashboard_id: number;
  dashboard_title: string;
  permission: Permission;
  owner: PublicUser | null;
  is_owner: boolean;
}

export type Role = "user" | "admin" | "owner";

export const ROLE_LABEL: Record<string, string> = { user: "Usuário", admin: "Administrador", owner: "Dono" };

/** A user as the admin panel lists it (no password, no profile image). */
export interface AdminUserRow {
  user_id: number;
  public_id: string;
  name: string;
  username: string;
  email: string;
  role: Role;
  /** what the person logged in may do with this user (decided by the server) */
  manageable?: boolean;
  can_change_role?: boolean;
  status: boolean;
  banned: boolean;
  banned_reason: string | null;
  banned_at: string | null;
  auth2: boolean;
  password_set: boolean;
  age: number;
  gender: string;
  created_at: string;
  counts?: { dashboards: number; data_sources: number; conversations: number; messages: number };
}

export interface AdminDashboardRow {
  id: number;
  title: string;
  prompt: string;
  file_name: string | null;
  is_outdated: boolean;
  created_at: string;
  updated_at: string;
  user_id: number;
  owner_username: string | null;
  owner_name: string | null;
  manageable?: boolean;
  charts: number;
}

export interface AdminStats {
  users: number;
  owners: number;
  admins: number;
  banned: number;
  dashboards: number;
  charts: number;
  data_sources: number;
  conversations: number;
  messages: number;
  collaborations: number;
}
