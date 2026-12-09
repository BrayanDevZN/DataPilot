import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Search, Plus, BarChart3, Bell, MessageSquareText } from "lucide-react";

import Sidebar from "./Sidebar";
import { getConversations } from "../api/conversations";
import { getDashboards } from "../api/dashboards";
import type { Conversation, Dashboard } from "../types";
import { emit, listenUnreadNotifications } from "../utils/appEvents";

interface PageInfo {
  title: string;
  subtitle: string;
}

const PAGES: { prefix: string; info: PageInfo }[] = [
  { prefix: "/dashboards", info: { title: "Dashboards", subtitle: "Visualize dashboards, gráficos e análises geradas." } },
  { prefix: "/data-sources", info: { title: "Fontes de Dados", subtitle: "Gerencie planilhas e fontes usadas nas análises." } },
  { prefix: "/collaborations", info: { title: "Colaborações", subtitle: "Compartilhe dashboards e controle o acesso da sua equipe." } },
  { prefix: "/chat", info: { title: "IA Financeira", subtitle: "Converse com a IA e transforme dados em decisões." } },
  { prefix: "/settings", info: { title: "Configurações", subtitle: "Gerencie seu perfil e preferências de acesso." } },
  { prefix: "/help", info: { title: "Ajuda", subtitle: "Encontre ajuda para usar a plataforma." } },
];

const HOME: PageInfo = { title: "Início", subtitle: "Central da plataforma." };

function getPageInfo(pathname: string): PageInfo {
  return PAGES.find((page) => pathname.startsWith(page.prefix))?.info ?? HOME;
}

interface AppLayoutProps {
  children: ReactNode;
  hideTopbar?: boolean;
}

export default function AppLayout({ children, hideTopbar = false }: AppLayoutProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const page = getPageInfo(location.pathname);

  const [search, setSearch] = useState("");
  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [unreadNotifications, setUnreadNotifications] = useState(0);

  useEffect(() => {
    if (hideTopbar) return;

    Promise.all([getDashboards(), getConversations()])
      .then(([dashboardList, conversationList]) => {
        setDashboards(dashboardList);
        setConversations(conversationList);
      })
      .catch((err) => {
        console.error("Erro ao carregar pesquisa:", err);
        setDashboards([]);
        setConversations([]);
      });
  }, [location.pathname, hideTopbar]);

  useEffect(() => listenUnreadNotifications(setUnreadNotifications), []);

  const searchResults = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return { dashboards: [], chats: [] };

    return {
      dashboards: dashboards.filter((dashboard) => dashboard.title.toLowerCase().includes(term)).slice(0, 5),
      chats: conversations.filter((chat) => chat.title.toLowerCase().includes(term)).slice(0, 5),
    };
  }, [search, dashboards, conversations]);

  function closeSearch() {
    setSearch("");
    setShowSuggestions(false);
  }

  function openDashboard(id: number) {
    closeSearch();
    navigate(`/dashboards?dashboard_id=${id}`);
  }

  function openChat(chat: Conversation) {
    closeSearch();
    navigate(`/chat/${chat.id}`, { state: { title: chat.title || `Conversa #${chat.id}` } });
  }

  const hasResults = searchResults.dashboards.length > 0 || searchResults.chats.length > 0;

  return (
    <main className="app-layout">
      <Sidebar />

      <section className="app-shell">
        {!hideTopbar && (
          <header className="topbar">
            <div className="topbar-title">
              <span className="topbar-eyebrow">DataPilot AI</span>

              <h1>{page.title}</h1>

              <p>{page.subtitle}</p>
            </div>

            <div className="topbar-actions">
              <div className="topbar-search-wrapper">
                <label className="topbar-search" aria-label="Pesquisar">
                  <Search size={18} />

                  <input
                    value={search}
                    placeholder="Pesquisar dashboards e chats..."
                    onChange={(event) => {
                      setSearch(event.target.value);
                      setShowSuggestions(true);
                    }}
                    onFocus={() => setShowSuggestions(true)}
                  />
                </label>

                {showSuggestions && search.trim() && (
                  <div className="topbar-search-suggestions">
                    {hasResults ? (
                      <>
                        {searchResults.dashboards.length > 0 && (
                          <div className="search-group">
                            <span className="search-group-title">Dashboards</span>

                            {searchResults.dashboards.map((dashboard) => (
                              <button
                                key={dashboard.id}
                                type="button"
                                onMouseDown={(event) => event.preventDefault()}
                                onClick={() => openDashboard(dashboard.id)}
                              >
                                <BarChart3 size={17} />

                                <div>
                                  <strong>{dashboard.title}</strong>

                                  <span>Abrir dashboard</span>
                                </div>
                              </button>
                            ))}
                          </div>
                        )}

                        {searchResults.chats.length > 0 && (
                          <div className="search-group">
                            <span className="search-group-title">Chats</span>

                            {searchResults.chats.map((chat) => (
                              <button key={chat.id} type="button" onMouseDown={(event) => event.preventDefault()} onClick={() => openChat(chat)}>
                                <MessageSquareText size={17} />

                                <div>
                                  <strong>{chat.title || `Conversa #${chat.id}`}</strong>

                                  <span>Abrir conversa</span>
                                </div>
                              </button>
                            ))}
                          </div>
                        )}
                      </>
                    ) : (
                      <p className="search-empty">Nenhum resultado encontrado.</p>
                    )}
                  </div>
                )}
              </div>

              <div className="topbar-cta-group">
                <button
                  type="button"
                  className="topbar-notification-button"
                  onClick={() => emit("open-notifications-modal")}
                  title="Notificações"
                  aria-label="Abrir notificações"
                >
                  <Bell size={22} strokeWidth={2.4} />
                  {unreadNotifications > 0 && <span>{unreadNotifications}</span>}
                </button>

                <button type="button" className="topbar-cta topbar-cta-secondary" onClick={() => emit("open-chat-modal")}>
                  <MessageSquareText size={18} />
                  <span>Novo chat</span>
                  <Plus size={16} />
                </button>

                <button type="button" className="topbar-cta" onClick={() => emit("open-dashboard-modal")}>
                  <BarChart3 size={18} />
                  <span>Novo dashboard</span>
                  <Plus size={16} />
                </button>
              </div>
            </div>
          </header>
        )}

        <section className={hideTopbar ? "app-content app-content-full" : "app-content"}>{children}</section>
      </section>
    </main>
  );
}
