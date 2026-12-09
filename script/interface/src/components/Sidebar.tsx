import { useCallback, useEffect, useMemo, useState, type FormEvent, type MouseEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bell,
  ChevronLeft,
  CircleHelp,
  Database,
  Home,
  LayoutDashboard,
  LogOut,
  MessageSquareText,
  Plus,
  Settings,
  Sparkles,
  Trash2,
  UsersRound,
} from "lucide-react";

import { createConversation, deleteConversation, getConversations } from "../api/conversations";
import { deleteDashboard, generateDashboard, getDashboards, getSharedDashboards } from "../api/dashboards";
import { getDataSources } from "../api/dataSources";
import { getNotifications, markNotificationRead } from "../api/collaborations";
import { useAuth } from "../auth/AuthContext";
import type { Conversation, Dashboard, DataSource, Notification, SharedDashboard } from "../types";
import { emitUnreadNotifications, listen } from "../utils/appEvents";
import { saveCreatedDashboardHandoff } from "../utils/dashboardHandoff";
import { errorMessage } from "../utils/errors";
import Loading from "./Loading";

type OpenMenu = { kind: "chat" | "dashboard"; id: number } | null;

const MENU_WIDTH = 136;
const MENU_GAP = 8;
const POLL_MS = 15_000;

function menuPosition(button: HTMLElement): { top: number; left: number } {
  const rect = button.getBoundingClientRect();
  let left = rect.right + MENU_GAP;
  if (left + MENU_WIDTH > window.innerWidth - 12) left = rect.left - MENU_WIDTH - MENU_GAP;
  return { top: rect.top + rect.height / 2, left };
}

export default function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { signOut } = useAuth();

  const [collapsed, setCollapsed] = useState(false);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [sharedDashboards, setSharedDashboards] = useState<SharedDashboard[]>([]);
  const [dashboardSources, setDashboardSources] = useState<DataSource[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadingConversations, setLoadingConversations] = useState(false);
  const [loadingDashboards, setLoadingDashboards] = useState(false);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [showNotifications, setShowNotifications] = useState(false);

  const [showNewChatModal, setShowNewChatModal] = useState(false);
  const [chatTitle, setChatTitle] = useState("");

  const [showNewDashboardModal, setShowNewDashboardModal] = useState(false);
  const [dashboardTitle, setDashboardTitle] = useState("");
  const [dashboardPrompt, setDashboardPrompt] = useState("");
  const [selectedDataSourceId, setSelectedDataSourceId] = useState("");
  const [dashboardGenerationStatus, setDashboardGenerationStatus] = useState("");

  const [modalError, setModalError] = useState("");

  const [openMenu, setOpenMenu] = useState<OpenMenu>(null);
  const [popoverPosition, setPopoverPosition] = useState({ top: 0, left: 0 });

  const [conversationToDelete, setConversationToDelete] = useState<number | null>(null);
  const [dashboardToDelete, setDashboardToDelete] = useState<number | null>(null);
  const [showLogoutModal, setShowLogoutModal] = useState(false);

  const activeArea = useMemo(() => {
    const path = location.pathname;
    if (path.startsWith("/dashboards")) return "dashboards";
    if (path.startsWith("/chat")) return "ia";
    if (path.startsWith("/data-sources")) return "data-sources";
    if (path.startsWith("/collaborations")) return "collaborations";
    if (path.startsWith("/help")) return "help";
    if (path.startsWith("/settings")) return "settings";
    return "inicio";
  }, [location.pathname]);

  const activeDashboardId = useMemo(() => Number(new URLSearchParams(location.search).get("dashboard_id")) || null, [location.search]);

  const activeChatId = useMemo(() => {
    if (!location.pathname.startsWith("/chat/")) return null;
    return Number(location.pathname.split("/")[2]) || null;
  }, [location.pathname]);

  const closeMenus = useCallback(() => setOpenMenu(null), []);

  function goToChat(id: number, title: string) {
    closeMenus();
    navigate(`/chat/${id}`, { state: { title } });
  }

  function goToHome() {
    closeMenus();
    navigate("/home");
  }

  function goToDashboard(id: number) {
    closeMenus();
    navigate(`/dashboards?dashboard_id=${id}`);
  }

  function goToDataSources() {
    setShowNewDashboardModal(false);
    setModalError("");
    navigate("/data-sources");
  }

  const loadConversations = useCallback(async () => {
    try {
      setLoadingConversations(true);
      setConversations(await getConversations());
    } catch (err) {
      console.error("Erro ao carregar conversas:", err);
      setConversations([]);
    } finally {
      setLoadingConversations(false);
    }
  }, []);

  const loadDashboards = useCallback(async (silent = false) => {
    try {
      if (!silent) setLoadingDashboards(true);
      const [own, shared] = await Promise.all([getDashboards(), getSharedDashboards()]);
      setDashboards(own);
      setSharedDashboards(shared);
    } catch (err) {
      console.error("Erro ao carregar dashboards:", err);
      setDashboards([]);
      setSharedDashboards([]);
    } finally {
      if (!silent) setLoadingDashboards(false);
    }
  }, []);

  async function loadDashboardSources() {
    try {
      const sources = await getDataSources();
      setDashboardSources(sources);
      if (sources.length > 0) setSelectedDataSourceId(String(sources[0].id));
    } catch (err) {
      console.error("Erro ao carregar fontes de dados:", err);
      setDashboardSources([]);
      setSelectedDataSourceId("");
    }
  }

  const loadNotifications = useCallback(async () => {
    try {
      const items = await getNotifications();
      setNotifications(items);
      emitUnreadNotifications(items.filter((item) => !item.is_read).length);
    } catch (err) {
      console.error("Erro ao carregar notificações:", err);
    }
  }, []);

  const openNotifications = useCallback(async () => {
    setShowNotifications(true);
    const unread = notifications.filter((item) => !item.is_read);
    await Promise.all(unread.map((item) => markNotificationRead(item.id))).catch((err) => console.error(err));
    setNotifications((current) => current.map((item) => ({ ...item, is_read: true })));
    emitUnreadNotifications(0);
  }, [notifications]);

  function openNotificationTarget(notification: Notification) {
    setShowNotifications(false);
    navigate(notification.dashboard_id ? `/collaborations?dashboard_id=${notification.dashboard_id}` : "/collaborations");
  }

  function openNewChatModal() {
    setChatTitle("");
    setModalError("");
    setShowNewChatModal(true);
  }

  function closeNewChatModal() {
    if (loading) return;
    setChatTitle("");
    setModalError("");
    setShowNewChatModal(false);
  }

  const openNewDashboardModal = useCallback(() => {
    setDashboardTitle("");
    setDashboardPrompt("");
    setSelectedDataSourceId("");
    setDashboardGenerationStatus("");
    setModalError("");
    setShowNewDashboardModal(true);
    void loadDashboardSources();
  }, []);

  function closeNewDashboardModal() {
    if (loading) return;
    setDashboardTitle("");
    setDashboardPrompt("");
    setSelectedDataSourceId("");
    setDashboardGenerationStatus("");
    setModalError("");
    setShowNewDashboardModal(false);
  }

  async function handleCreateChat(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const title = chatTitle.trim();
    if (!title) return setModalError("Digite um nome para o chat.");

    try {
      setLoading(true);
      setModalError("");

      const conversation = await createConversation(title);
      setConversations((prev) => [conversation, ...prev]);
      setChatTitle("");
      setShowNewChatModal(false);
      goToChat(conversation.id, title);
    } catch (err) {
      console.error("Erro ao criar conversa:", err);
      setModalError(errorMessage(err, "Erro ao criar conversa."));
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateDashboard(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const title = dashboardTitle.trim();
    if (!title) return setModalError("Digite um nome para o dashboard.");
    if (!selectedDataSourceId) return setModalError("Selecione uma fonte de dados.");

    try {
      setLoading(true);
      setModalError("");

      const created = await generateDashboard({
        title,
        prompt: dashboardPrompt.trim(),
        dataSourceId: Number(selectedDataSourceId),
        onStatus: setDashboardGenerationStatus,
      });

      setDashboards((prev) => [created, ...prev.filter((dashboard) => dashboard.id !== created.id)]);
      saveCreatedDashboardHandoff(created);
      setDashboardTitle("");
      setDashboardPrompt("");
      setSelectedDataSourceId("");
      setDashboardGenerationStatus("");
      setShowNewDashboardModal(false);

      goToDashboard(created.id);
      void loadDashboards(true);
    } catch (err) {
      console.error("Erro ao criar dashboard:", err);
      setModalError(errorMessage(err, "Erro ao criar dashboard."));
    } finally {
      setLoading(false);
      setDashboardGenerationStatus("");
    }
  }

  function toggleMenu(event: MouseEvent<HTMLButtonElement>, kind: "chat" | "dashboard", id: number) {
    event.stopPropagation();
    if (openMenu?.kind === kind && openMenu.id === id) return setOpenMenu(null);
    setPopoverPosition(menuPosition(event.currentTarget));
    setOpenMenu({ kind, id });
  }

  function askDeleteChat(event: MouseEvent<HTMLButtonElement>, id: number) {
    event.stopPropagation();
    setConversationToDelete(id);
    setOpenMenu(null);
  }

  async function confirmDeleteChat() {
    if (conversationToDelete === null) return;
    try {
      await deleteConversation(conversationToDelete);
      setConversations((prev) => prev.filter((conversation) => conversation.id !== conversationToDelete));
      if (window.location.pathname === `/chat/${conversationToDelete}`) navigate("/home");
      setConversationToDelete(null);
    } catch (err) {
      console.error("Erro ao deletar conversa:", err);
      alert(errorMessage(err, "Erro ao deletar conversa."));
    }
  }

  function askDeleteDashboard(event: MouseEvent<HTMLButtonElement>, id: number) {
    event.stopPropagation();
    setDashboardToDelete(id);
    setOpenMenu(null);
  }

  async function confirmDeleteDashboard() {
    if (dashboardToDelete === null) return;
    try {
      await deleteDashboard(dashboardToDelete);
      setDashboards((prev) => prev.filter((dashboard) => dashboard.id !== dashboardToDelete));
      setDashboardToDelete(null);
      if (window.location.pathname.startsWith("/dashboards")) navigate("/home");
    } catch (err) {
      console.error("Erro ao deletar dashboard:", err);
      alert(errorMessage(err, "Erro ao deletar dashboard."));
    }
  }

  async function confirmLogout() {
    await signOut();
    navigate("/");
  }

  useEffect(() => {
    void loadConversations();
    void loadDashboards();
    void loadNotifications();
    const interval = setInterval(() => {
      void loadDashboards(true);
      void loadNotifications();
    }, POLL_MS);
    return () => clearInterval(interval);
  }, [loadConversations, loadDashboards, loadNotifications]);

  useEffect(() => {
    const stops = [
      listen("open-chat-modal", openNewChatModal),
      listen("open-dashboard-modal", openNewDashboardModal),
      listen("open-notifications-modal", () => void openNotifications()),
      listen("collaborations-updated", () => {
        void loadDashboards();
        void loadNotifications();
      }),
    ];
    return () => stops.forEach((stop) => stop());
  }, [openNewDashboardModal, openNotifications, loadDashboards, loadNotifications]);

  useEffect(() => {
    window.addEventListener("click", closeMenus);
    window.addEventListener("scroll", closeMenus, true);
    window.addEventListener("resize", closeMenus);
    return () => {
      window.removeEventListener("click", closeMenus);
      window.removeEventListener("scroll", closeMenus, true);
      window.removeEventListener("resize", closeMenus);
    };
  }, [closeMenus]);

  function popover(onDelete: (event: MouseEvent<HTMLButtonElement>) => void) {
    return (
      <div
        className="sidebar-popover-menu"
        onClick={(event) => event.stopPropagation()}
        style={{ top: `${popoverPosition.top}px`, left: `${popoverPosition.left}px` }}
      >
        <button type="button" className="delete-confirm-button sidebar-delete-button" onClick={onDelete}>
          <Trash2 size={14} />
          Excluir
        </button>
      </div>
    );
  }

  return (
    <>
      <aside className={`sidebar ${collapsed ? "sidebar-collapsed" : ""}`}>
        <div className="sidebar-top">
          <div className="sidebar-brand">
            <button type="button" className="sidebar-logo-button" onClick={goToHome} aria-label="Ir para o início">
              {collapsed ? <div className="sidebar-mark">D</div> : <img src="/datapilot-logo-light.svg" alt="DataPilot AI" />}
            </button>
          </div>

          <nav className="sidebar-main-nav" aria-label="Navegação principal">
            <button
              type="button"
              className={`sidebar-nav-item ${activeArea === "inicio" ? "is-active" : ""}`}
              onClick={goToHome}
              title="Início"
            >
              <Home size={20} />
              {!collapsed && <span>Início</span>}
            </button>

            <button
              type="button"
              className={`sidebar-nav-item ${activeArea === "data-sources" ? "is-active" : ""}`}
              onClick={() => navigate("/data-sources")}
              title="Fontes de Dados"
            >
              <Database size={20} />
              {!collapsed && <span>Fontes de Dados</span>}
            </button>

            <button
              type="button"
              className={`sidebar-nav-item ${activeArea === "collaborations" ? "is-active" : ""}`}
              onClick={() => navigate("/collaborations")}
              title="Colaborações"
            >
              <UsersRound size={20} />
              {!collapsed && <span>Colaborações</span>}
            </button>
          </nav>

          <div className="sidebar-section">
            <div className="sidebar-section-title">
              <span>{collapsed ? "Dash" : "Dashboards"}</span>
              {!collapsed && (
                <button type="button" onClick={openNewDashboardModal} disabled={loading}>
                  <Plus size={15} />
                </button>
              )}
            </div>

            <div className="sidebar-list">
              {loadingDashboards ? (
                !collapsed && <Loading compact label="Carregando dashboards" description="Atualizando sua lista." />
              ) : dashboards.length === 0 ? (
                !collapsed && <p className="sidebar-empty">Nenhum dashboard ainda.</p>
              ) : (
                dashboards.map((dashboard) => (
                  <div key={dashboard.id} className="sidebar-row">
                    <button
                      className={`sidebar-row-main ${activeArea === "dashboards" && activeDashboardId === dashboard.id ? "is-active" : ""}`}
                      onClick={() => goToDashboard(dashboard.id)}
                      title={dashboard.title}
                    >
                      <BarChart3 size={16} />
                      {!collapsed && <span>{dashboard.title}</span>}
                    </button>

                    {!collapsed && (
                      <button
                        type="button"
                        className="sidebar-menu-button"
                        onClick={(event) => toggleMenu(event, "dashboard", dashboard.id)}
                        aria-label="Mais opcoes"
                      >
                        <span className="sidebar-menu-dots">...</span>
                      </button>
                    )}

                    {openMenu?.kind === "dashboard" && openMenu.id === dashboard.id && popover((event) => askDeleteDashboard(event, dashboard.id))}
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="sidebar-section sidebar-shared-section">
            <div className="sidebar-section-title">
              <span>{collapsed ? "Comp." : "Compartilhados"}</span>
            </div>

            <div className="sidebar-list">
              {loadingDashboards ? (
                !collapsed && <Loading compact label="Carregando compartilhados" description="Buscando acessos." />
              ) : sharedDashboards.length === 0 ? (
                !collapsed && <p className="sidebar-empty">Nenhum compartilhado.</p>
              ) : (
                sharedDashboards.map((dashboard) => (
                  <div key={dashboard.id} className="sidebar-row">
                    <button
                      className="sidebar-row-main"
                      onClick={() => goToDashboard(dashboard.id)}
                      title={`${dashboard.title} · @${dashboard.creator_username}`}
                    >
                      <UsersRound size={16} />
                      {!collapsed && <span>{dashboard.title}</span>}
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="sidebar-section sidebar-chat-section">
            <div className="sidebar-section-title">
              <span>{collapsed ? "IA" : "Chats da IA"}</span>
              {!collapsed && (
                <button type="button" onClick={openNewChatModal} disabled={loading}>
                  <Plus size={15} />
                </button>
              )}
            </div>

            <div className="sidebar-list">
              {loadingConversations ? (
                !collapsed && <Loading compact label="Carregando chats" description="Sincronizando conversas." />
              ) : conversations.length === 0 ? (
                !collapsed && <p className="sidebar-empty">Nenhuma conversa ainda.</p>
              ) : (
                conversations.map((conversation) => {
                  const title = conversation.title || `Conversa #${conversation.id}`;

                  return (
                    <div key={conversation.id} className="sidebar-row">
                      <button
                        className={`sidebar-row-main ${activeArea === "ia" && activeChatId === conversation.id ? "is-active" : ""}`}
                        onClick={() => goToChat(conversation.id, title)}
                        title={title}
                      >
                        <MessageSquareText size={16} />
                        {!collapsed && <span>{title}</span>}
                      </button>

                      {!collapsed && (
                        <button
                          type="button"
                          className="sidebar-menu-button"
                          onClick={(event) => toggleMenu(event, "chat", conversation.id)}
                          aria-label="Mais opcoes"
                        >
                          <span className="sidebar-menu-dots">...</span>
                        </button>
                      )}

                      {openMenu?.kind === "chat" && openMenu.id === conversation.id && popover((event) => askDeleteChat(event, conversation.id))}
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>

        <div className="sidebar-footer">
          <button
            type="button"
            className={`sidebar-nav-item sidebar-footer-nav-item ${activeArea === "help" ? "is-active" : ""}`}
            onClick={() => navigate("/help")}
            title="Ajuda"
          >
            <CircleHelp size={20} />
            {!collapsed && <span>Ajuda</span>}
          </button>

          <button
            type="button"
            className={`sidebar-nav-item sidebar-footer-nav-item ${activeArea === "settings" ? "is-active" : ""}`}
            onClick={() => navigate("/settings")}
            title="Configurações"
          >
            <Settings size={20} />
            {!collapsed && <span>Configurações</span>}
          </button>

          <button
            type="button"
            className="sidebar-nav-item sidebar-footer-nav-item"
            onClick={() => {
              closeMenus();
              setShowLogoutModal(true);
            }}
            title="Sair"
          >
            <LogOut size={20} />
            {!collapsed && <span>Sair</span>}
          </button>

          <button type="button" className="sidebar-collapse-button" onClick={() => setCollapsed((prev) => !prev)} aria-label="Recolher menu">
            <ChevronLeft size={20} className={collapsed ? "rotate" : ""} />
          </button>
        </div>
      </aside>

      {showNotifications && (
        <div className="modal-overlay" onClick={() => setShowNotifications(false)}>
          <div className="modal-card notification-modal" onClick={(event) => event.stopPropagation()}>
            <div className="modal-icon">
              <Bell size={22} />
            </div>
            <h2>Notificações</h2>
            {notifications.length === 0 ? (
              <p>Nenhuma notificação ainda.</p>
            ) : (
              <div className="notification-list">
                {notifications.map((item) => (
                  <button type="button" key={item.id} className="notification-item" onClick={() => openNotificationTarget(item)}>
                    <Bell size={18} />
                    <span>{item.message}</span>
                  </button>
                ))}
              </div>
            )}
            <button type="button" className="modal-confirm" onClick={() => setShowNotifications(false)}>
              Fechar
            </button>
          </div>
        </div>
      )}

      {showNewChatModal && (
        <div className="modal-overlay">
          <form className="modal-card" onSubmit={handleCreateChat}>
            <div className="modal-icon">
              <Sparkles size={22} />
            </div>

            <h2>Novo chat</h2>
            <p>Escolha um nome para encontrar essa conversa depois.</p>

            <input value={chatTitle} onChange={(event) => setChatTitle(event.target.value)} placeholder="Ex: Análise de vendas" autoFocus />

            {modalError && <p className="modal-error">{modalError}</p>}

            <div className="modal-actions">
              <button type="button" className="modal-cancel" onClick={closeNewChatModal} disabled={loading}>
                Cancelar
              </button>

              <button type="submit" className="modal-confirm" disabled={loading}>
                {loading ? "Criando..." : "Criar chat"}
              </button>
            </div>
          </form>
        </div>
      )}

      {showNewDashboardModal && (
        <div className="modal-overlay">
          <form className="modal-card modal-card-wide" onSubmit={handleCreateDashboard}>
            <div className="modal-icon">
              <LayoutDashboard size={22} />
            </div>

            <h2>Novo dashboard</h2>
            <p>Escolha uma fonte de dados e descreva qual análise a IA deve gerar.</p>

            <label className="settings-label">
              Nome do dashboard
              <input value={dashboardTitle} onChange={(event) => setDashboardTitle(event.target.value)} placeholder="Ex: Vendas" autoFocus />
            </label>

            <label className="settings-label">
              Fonte de dados
              <div className="dashboard-source-picker">
                {dashboardSources.length === 0 ? (
                  <div className="dashboard-source-empty">
                    <Database size={24} />

                    <span>Nenhuma fonte cadastrada ainda.</span>

                    <button type="button" onClick={goToDataSources}>
                      <Plus size={16} />
                      Criar nova fonte
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="dashboard-source-list">
                      {dashboardSources.map((source) => (
                        <button
                          key={source.id}
                          type="button"
                          className={`dashboard-source-option ${Number(selectedDataSourceId) === source.id ? "is-selected" : ""}`}
                          onClick={() => setSelectedDataSourceId(String(source.id))}
                        >
                          <Database size={18} />

                          <span>
                            <strong>{source.name}</strong>
                            <small>
                              {source.row_count || 0} linhas • {source.column_count || 0} colunas
                            </small>
                          </span>
                        </button>
                      ))}
                    </div>

                    <button type="button" className="dashboard-source-add-button" onClick={goToDataSources}>
                      <Plus size={16} />
                      Adicionar nova fonte
                    </button>
                  </>
                )}
              </div>
            </label>

            <label className="settings-label">
              Prompt da análise (opcional)
              <textarea
                value={dashboardPrompt}
                onChange={(event) => setDashboardPrompt(event.target.value)}
                placeholder="Ex: Analise os produtos mais vendidos. Se deixar vazio, a IA fará uma análise geral completa."
              />
            </label>

            {dashboardGenerationStatus && (
              <Loading compact label={dashboardGenerationStatus} description="Assim que terminar, o dashboard abre automaticamente." />
            )}

            {modalError && <p className="modal-error">{modalError}</p>}

            <div className="modal-actions">
              <button type="button" className="modal-cancel" onClick={closeNewDashboardModal} disabled={loading}>
                Cancelar
              </button>

              <button type="submit" className="modal-confirm" disabled={loading}>
                {loading ? "Gerando..." : "Gerar dashboard"}
              </button>
            </div>
          </form>
        </div>
      )}

      {conversationToDelete !== null && (
        <div className="modal-overlay">
          <div className="modal-card">
            <div className="modal-icon modal-icon-danger">
              <Trash2 size={22} />
            </div>

            <h2>Excluir conversa</h2>
            <p>Tem certeza que deseja excluir esta conversa?</p>

            <div className="modal-actions">
              <button type="button" className="modal-cancel" onClick={() => setConversationToDelete(null)}>
                Cancelar
              </button>

              <button type="button" className="delete-confirm-button" onClick={confirmDeleteChat}>
                Excluir
              </button>
            </div>
          </div>
        </div>
      )}

      {dashboardToDelete !== null && (
        <div className="modal-overlay">
          <div className="modal-card">
            <div className="modal-icon modal-icon-danger">
              <Trash2 size={22} />
            </div>

            <h2>Excluir dashboard</h2>
            <p>Tem certeza que deseja excluir este dashboard?</p>

            <div className="modal-actions">
              <button type="button" className="modal-cancel" onClick={() => setDashboardToDelete(null)}>
                Cancelar
              </button>

              <button type="button" className="delete-confirm-button" onClick={confirmDeleteDashboard}>
                Excluir
              </button>
            </div>
          </div>
        </div>
      )}

      {showLogoutModal && (
        <div className="modal-overlay">
          <div className="modal-card">
            <div className="modal-icon modal-icon-danger">
              <LogOut size={22} />
            </div>

            <h2>Sair da conta?</h2>
            <p>Tem certeza que deseja sair da sua conta agora?</p>

            <div className="modal-actions">
              <button type="button" className="modal-cancel logout-cancel-button" onClick={() => setShowLogoutModal(false)}>
                Não
              </button>

              <button type="button" className="logout-confirm-button" onClick={confirmLogout}>
                Sair
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
