import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { BarChart3, Bell, CircleHelp, Database, Home, LayoutDashboard, LogOut, MessageSquareText, MoreHorizontal, Plus, Settings, ShieldCheck, Sparkles, Trash2, UsersRound } from "lucide-react";

import Button from "@/components/Button";
import ConfirmDialog from "@/components/ConfirmDialog";
import AiProgress from "@/components/AiProgress";
import Loading from "@/components/Loading";
import Logo from "@/components/brand/Logo";
import ProfileAvatar from "@/components/ProfileAvatar";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupAction,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
  SidebarTrigger,
  SidebarSeparator,
  useSidebar,
} from "@/components/ui/sidebar";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

import { getNotifications, markNotificationRead } from "../../api/collaborations";
import { createConversation, deleteConversation, getConversations } from "../../api/conversations";
import { deleteDashboard, generateDashboard, getDashboards, getSharedDashboards } from "../../api/dashboards";
import { getDataSources } from "../../api/dataSources";
import { useAuth } from "../../auth/AuthContext";
import type { Conversation, Dashboard, DataSource, Notification, SharedDashboard } from "../../types";
import { emitUnreadNotifications, listen } from "../../utils/appEvents";
import { saveCreatedDashboardHandoff } from "../../utils/dashboardHandoff";
import { errorMessage } from "../../utils/errors";

const POLL_MS = 10_000;

type Area = "admin" | "inicio" | "dashboards" | "ia" | "data-sources" | "collaborations" | "help" | "settings";

function areaOf(pathname: string): Area {
  const prefixes: [string, Area][] = [
    ["/admin", "admin"],
    ["/dashboards", "dashboards"],
    ["/chat", "ia"],
    ["/data-sources", "data-sources"],
    ["/collaborations", "collaborations"],
    ["/help", "help"],
    ["/settings", "settings"],
  ];
  return prefixes.find(([prefix]) => pathname.startsWith(prefix))?.[1] ?? "inicio";
}

interface RowMenuProps {
  onDelete: () => void;
}

function RowMenu({ onDelete }: RowMenuProps) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <SidebarMenuAction showOnHover aria-label="Mais opções">
          <MoreHorizontal />
        </SidebarMenuAction>
      </DropdownMenuTrigger>
      <DropdownMenuContent side="right" align="start">
        <DropdownMenuGroup>
          <DropdownMenuItem variant="destructive" onClick={onDelete}>
            <Trash2 /> Excluir
          </DropdownMenuItem>
        </DropdownMenuGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export default function AppSidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, signOut } = useAuth();
  const { setOpenMobile } = useSidebar();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [sharedDashboards, setSharedDashboards] = useState<SharedDashboard[]>([]);
  const [dashboardSources, setDashboardSources] = useState<DataSource[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [loadingConversations, setLoadingConversations] = useState(false);
  const [loadingDashboards, setLoadingDashboards] = useState(false);
  const [loading, setLoading] = useState(false);
  const [modalError, setModalError] = useState("");

  const [showNotifications, setShowNotifications] = useState(false);
  const [showNewChat, setShowNewChat] = useState(false);
  const [chatTitle, setChatTitle] = useState("");
  const [showNewDashboard, setShowNewDashboard] = useState(false);
  const [dashboardTitle, setDashboardTitle] = useState("");
  const [dashboardPrompt, setDashboardPrompt] = useState("");
  const [selectedSource, setSelectedSource] = useState<number | null>(null);
  const [status, setStatus] = useState("");

  const [chatToDelete, setChatToDelete] = useState<number | null>(null);
  const [dashboardToDelete, setDashboardToDelete] = useState<number | null>(null);
  const [showLogout, setShowLogout] = useState(false);

  const area = useMemo(() => areaOf(location.pathname), [location.pathname]);
  const activeDashboardId = useMemo(() => Number(new URLSearchParams(location.search).get("dashboard_id")) || null, [location.search]);
  const activeChatId = useMemo(() => (location.pathname.startsWith("/chat/") ? Number(location.pathname.split("/")[2]) || null : null), [location.pathname]);

  const go = useCallback(
    (path: string, state?: unknown) => {
      setOpenMobile(false);
      navigate(path, { state });
    },
    [navigate, setOpenMobile],
  );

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
    } finally {
      if (!silent) setLoadingDashboards(false);
    }
  }, []);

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
    // read the list again first: what arrived since the last poll must show up, and be marked as read too
    let items = notifications;
    try {
      items = await getNotifications();
      setNotifications(items);
    } catch (err) {
      console.error("Erro ao carregar notificações:", err);
    }
    await Promise.all(items.filter((item) => !item.is_read).map((item) => markNotificationRead(item.id))).catch((err) => console.error(err));
    emitUnreadNotifications(0);
  }, [notifications]);

  const openNewChat = useCallback(() => {
    setChatTitle("");
    setModalError("");
    setShowNewChat(true);
  }, []);

  const openNewDashboard = useCallback(() => {
    setDashboardTitle("");
    setDashboardPrompt("");
    setStatus("");
    setModalError("");
    setSelectedSource(null);
    setShowNewDashboard(true);
    getDataSources()
      .then((sources) => {
        setDashboardSources(sources);
        setSelectedSource(sources[0]?.id ?? null);
      })
      .catch(() => setDashboardSources([]));
  }, []);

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
      listen("open-chat-modal", openNewChat),
      listen("open-dashboard-modal", openNewDashboard),
      listen("open-notifications-modal", () => void openNotifications()),
      listen("collaborations-updated", () => {
        void loadDashboards();
        void loadNotifications();
      }),
    ];
    return () => stops.forEach((stop) => stop());
  }, [openNewChat, openNewDashboard, openNotifications, loadDashboards, loadNotifications]);

  async function handleCreateChat(event: FormEvent) {
    event.preventDefault();
    const title = chatTitle.trim();
    if (!title) return setModalError("Digite um nome para o chat.");

    try {
      setLoading(true);
      setModalError("");
      const conversation = await createConversation(title);
      setConversations((prev) => [conversation, ...prev]);
      setShowNewChat(false);
      go(`/chat/${conversation.id}`, { title });
    } catch (err) {
      setModalError(errorMessage(err, "Erro ao criar conversa."));
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateDashboard(event: FormEvent) {
    event.preventDefault();
    const title = dashboardTitle.trim();
    if (!title) return setModalError("Digite um nome para o dashboard.");
    if (selectedSource === null) return setModalError("Selecione uma fonte de dados.");

    try {
      setLoading(true);
      setModalError("");
      const created = await generateDashboard({ title, prompt: dashboardPrompt.trim(), dataSourceId: selectedSource, onStatus: setStatus });
      setDashboards((prev) => [created, ...prev.filter((dashboard) => dashboard.id !== created.id)]);
      saveCreatedDashboardHandoff(created);
      setShowNewDashboard(false);
      go(`/dashboards?dashboard_id=${created.id}`);
      void loadDashboards(true);
      void loadNotifications();
    } catch (err) {
      setModalError(errorMessage(err, "Erro ao criar dashboard."));
    } finally {
      setLoading(false);
      setStatus("");
    }
  }

  async function confirmDeleteChat() {
    if (chatToDelete === null) return;
    try {
      await deleteConversation(chatToDelete);
      setConversations((prev) => prev.filter((conversation) => conversation.id !== chatToDelete));
      if (location.pathname === `/chat/${chatToDelete}`) go("/home");
    } catch (err) {
      setModalError(errorMessage(err, "Erro ao deletar conversa."));
    } finally {
      setChatToDelete(null);
    }
  }

  async function confirmDeleteDashboard() {
    if (dashboardToDelete === null) return;
    try {
      await deleteDashboard(dashboardToDelete);
      setDashboards((prev) => prev.filter((dashboard) => dashboard.id !== dashboardToDelete));
      if (location.pathname.startsWith("/dashboards") && activeDashboardId === dashboardToDelete) go("/home");
    } catch (err) {
      setModalError(errorMessage(err, "Erro ao deletar dashboard."));
    } finally {
      setDashboardToDelete(null);
    }
  }

  async function confirmLogout() {
    await signOut();
    navigate("/");
  }

  const nav: { area: Area; label: string; icon: typeof Home; path: string }[] = [
    { area: "inicio", label: "Início", icon: Home, path: "/home" },
    { area: "data-sources", label: "Fontes de Dados", icon: Database, path: "/data-sources" },
    { area: "collaborations", label: "Colaborações", icon: UsersRound, path: "/collaborations" },
    ...((user?.role === "admin" || user?.role === "owner") ? [{ area: "admin" as Area, label: "Administração", icon: ShieldCheck, path: "/admin" }] : []),
  ];

  const unread = notifications.filter((item) => !item.is_read).length;

  return (
    <>
      <Sidebar collapsible="icon">
        <SidebarHeader className="flex-row items-center justify-between gap-1 group-data-[collapsible=icon]:justify-center">
          <button type="button" onClick={() => go("/home")} className="flex items-center gap-2 px-1 py-1.5 outline-none group-data-[collapsible=icon]:hidden" aria-label="Ir para o início">
            <Logo />
          </button>
          {/* the button that closes (and reopens) the menu lives inside the menu itself */}
          <SidebarTrigger className="shrink-0" />
        </SidebarHeader>

        <SidebarContent>
          <SidebarGroup>
            <SidebarGroupContent>
              <SidebarMenu>
                {nav.map((item) => (
                  <SidebarMenuItem key={item.area}>
                    <SidebarMenuButton isActive={area === item.area} tooltip={item.label} onClick={() => go(item.path)}>
                      <item.icon />
                      <span>{item.label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>

          <SidebarGroup>
            <SidebarGroupLabel>Dashboards</SidebarGroupLabel>
            <SidebarGroupAction title="Novo dashboard" onClick={openNewDashboard}>
              <Plus />
            </SidebarGroupAction>
            <SidebarGroupContent>
              {loadingDashboards ? (
                <Loading compact label="Carregando" className="group-data-[collapsible=icon]:hidden" />
              ) : dashboards.length === 0 ? (
                <p className="text-muted-foreground px-2 text-xs group-data-[collapsible=icon]:hidden">Nenhum dashboard ainda.</p>
              ) : (
                <SidebarMenu>
                  {dashboards.map((dashboard) => (
                    <SidebarMenuItem key={dashboard.id}>
                      <SidebarMenuButton isActive={area === "dashboards" && activeDashboardId === dashboard.id} tooltip={dashboard.title} onClick={() => go(`/dashboards?dashboard_id=${dashboard.id}`)}>
                        <BarChart3 />
                        <span>{dashboard.title}</span>
                      </SidebarMenuButton>
                      <RowMenu onDelete={() => setDashboardToDelete(dashboard.id)} />
                    </SidebarMenuItem>
                  ))}
                </SidebarMenu>
              )}
            </SidebarGroupContent>
          </SidebarGroup>

          {sharedDashboards.length > 0 && (
            <SidebarGroup>
              <SidebarGroupLabel>Compartilhados</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  {sharedDashboards.map((dashboard) => (
                    <SidebarMenuItem key={dashboard.id}>
                      <SidebarMenuButton isActive={area === "dashboards" && activeDashboardId === dashboard.id} tooltip={`${dashboard.title} · @${dashboard.creator_username}`} onClick={() => go(`/dashboards?dashboard_id=${dashboard.id}`)}>
                        <UsersRound />
                        <span>{dashboard.title}</span>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  ))}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          )}

          <SidebarGroup className="min-h-0 flex-1">
            <SidebarGroupLabel>Chats da IA</SidebarGroupLabel>
            <SidebarGroupAction title="Novo chat" onClick={openNewChat}>
              <Plus />
            </SidebarGroupAction>
            <SidebarGroupContent className="min-h-0 flex-1">
              <ScrollArea className="h-full">
                {loadingConversations ? (
                  <Loading compact label="Carregando" className="group-data-[collapsible=icon]:hidden" />
                ) : conversations.length === 0 ? (
                  <p className="text-muted-foreground px-2 text-xs group-data-[collapsible=icon]:hidden">Nenhuma conversa ainda.</p>
                ) : (
                  <SidebarMenu>
                    {conversations.map((conversation) => {
                      const title = conversation.title || `Conversa #${conversation.id}`;
                      return (
                        <SidebarMenuItem key={conversation.id}>
                          <SidebarMenuButton isActive={area === "ia" && activeChatId === conversation.id} tooltip={title} onClick={() => go(`/chat/${conversation.id}`, { title })}>
                            <MessageSquareText />
                            <span>{title}</span>
                          </SidebarMenuButton>
                          <RowMenu onDelete={() => setChatToDelete(conversation.id)} />
                        </SidebarMenuItem>
                      );
                    })}
                  </SidebarMenu>
                )}
              </ScrollArea>
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>

        <SidebarFooter>
          <SidebarSeparator />
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton tooltip="Notificações" onClick={() => void openNotifications()}>
                <Bell />
                <span>Notificações</span>
                {unread > 0 && <Badge className="ml-auto h-5 min-w-5 px-1.5">{unread}</Badge>}
              </SidebarMenuButton>
            </SidebarMenuItem>
            <SidebarMenuItem>
              <SidebarMenuButton isActive={area === "help"} tooltip="Ajuda" onClick={() => go("/help")}>
                <CircleHelp />
                <span>Ajuda</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
            <SidebarMenuItem>
              <SidebarMenuButton isActive={area === "settings"} tooltip="Configurações" onClick={() => go("/settings")}>
                <Settings />
                <span>Configurações</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
            <SidebarMenuItem>
              <SidebarMenuButton tooltip="Sair" onClick={() => setShowLogout(true)}>
                <LogOut />
                <span>Sair</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>

          {user && (
            <div className="flex items-center gap-2 rounded-lg p-2 group-data-[collapsible=icon]:hidden">
              <ProfileAvatar image={user.profile_image} name={user.name} size="small" />
              <span className="flex min-w-0 flex-col leading-tight">
                <strong className="truncate text-sm">{user.name}</strong>
                <small className="text-muted-foreground truncate">@{user.username}</small>
              </span>
            </div>
          )}
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>

      <Dialog open={showNotifications} onOpenChange={setShowNotifications}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Notificações</DialogTitle>
            <DialogDescription>Convites e avisos de colaboração.</DialogDescription>
          </DialogHeader>
          {notifications.length === 0 ? (
            <Empty>
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <Bell />
                </EmptyMedia>
                <EmptyTitle>Nenhuma notificação</EmptyTitle>
                <EmptyDescription>Quando alguém compartilhar um dashboard, avisamos aqui.</EmptyDescription>
              </EmptyHeader>
            </Empty>
          ) : (
            <ScrollArea className="max-h-80">
              <div className="flex flex-col gap-2">
                {notifications.map((item) => (
                  <button
                    type="button"
                    key={item.id}
                    className="hover:bg-accent flex items-start gap-3 rounded-lg border p-3 text-left text-sm transition-colors"
                    onClick={() => {
                      setShowNotifications(false);
                      go(item.dashboard_id ? `/collaborations?dashboard_id=${item.dashboard_id}` : "/collaborations");
                    }}
                  >
                    <Bell className="text-primary mt-0.5 size-4 shrink-0" />
                    <span>{item.message}</span>
                  </button>
                ))}
              </div>
            </ScrollArea>
          )}
        </DialogContent>
      </Dialog>

      <Dialog open={showNewChat} onOpenChange={(open) => !loading && setShowNewChat(open)}>
        <DialogContent>
          <form onSubmit={handleCreateChat} className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Sparkles className="text-primary size-5" /> Novo chat
              </DialogTitle>
              <DialogDescription>Escolha um nome para encontrar essa conversa depois.</DialogDescription>
            </DialogHeader>
            <Field data-invalid={!!modalError}>
              <Input value={chatTitle} onChange={(event) => setChatTitle(event.target.value)} placeholder="Ex: Análise de vendas" aria-invalid={!!modalError} autoFocus />
              {modalError && <FieldError>{modalError}</FieldError>}
            </Field>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setShowNewChat(false)} disabled={loading}>
                Cancelar
              </Button>
              <Button type="submit" loading={loading}>
                {loading ? "Criando..." : "Criar chat"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={showNewDashboard} onOpenChange={(open) => !loading && setShowNewDashboard(open)}>
        <DialogContent className="sm:max-w-xl">
          <form onSubmit={handleCreateDashboard} className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <LayoutDashboard className="text-primary size-5" /> Novo dashboard
              </DialogTitle>
              <DialogDescription>Escolha uma fonte de dados e descreva qual análise a IA deve gerar.</DialogDescription>
            </DialogHeader>

            <FieldGroup>
              <Field>
                <FieldLabel htmlFor="dashboard-title">Nome do dashboard</FieldLabel>
                <Input id="dashboard-title" value={dashboardTitle} onChange={(event) => setDashboardTitle(event.target.value)} placeholder="Ex: Vendas" autoFocus />
              </Field>

              <Field>
                <FieldLabel>Fonte de dados</FieldLabel>
                {dashboardSources.length === 0 ? (
                  <Empty className="border border-dashed p-6">
                    <EmptyHeader>
                      <EmptyMedia variant="icon">
                        <Database />
                      </EmptyMedia>
                      <EmptyTitle>Nenhuma fonte cadastrada</EmptyTitle>
                      <EmptyDescription>Envie uma planilha para gerar o dashboard.</EmptyDescription>
                    </EmptyHeader>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => {
                        setShowNewDashboard(false);
                        go("/data-sources");
                      }}
                    >
                      <Plus data-icon="inline-start" /> Criar nova fonte
                    </Button>
                  </Empty>
                ) : (
                  <ScrollArea className="max-h-44">
                    <div className="grid gap-2 sm:grid-cols-2">
                      {dashboardSources.map((source) => (
                        <button
                          key={source.id}
                          type="button"
                          onClick={() => setSelectedSource(source.id)}
                          className={cn("hover:bg-accent flex items-center gap-3 rounded-lg border p-3 text-left transition-all", selectedSource === source.id && "border-primary bg-primary/10 ring-primary/40 ring-2")}
                        >
                          <Database className="text-primary size-4 shrink-0" />
                          <span className="flex min-w-0 flex-col">
                            <strong className="truncate text-sm">{source.name}</strong>
                            <small className="text-muted-foreground">
                              {source.row_count || 0} linhas • {source.column_count || 0} colunas
                            </small>
                          </span>
                        </button>
                      ))}
                    </div>
                  </ScrollArea>
                )}
              </Field>

              <Field>
                <FieldLabel htmlFor="dashboard-prompt">Prompt da análise (opcional)</FieldLabel>
                <Textarea id="dashboard-prompt" value={dashboardPrompt} onChange={(event) => setDashboardPrompt(event.target.value)} placeholder="Ex: Analise os produtos mais vendidos. Vazio = análise geral completa." />
                <FieldDescription>Deixe vazio para uma análise geral.</FieldDescription>
              </Field>
            </FieldGroup>

            {status && <AiProgress current={status} description="Assim que terminar, o dashboard abre automaticamente." />}
            {modalError && <p className="text-destructive text-sm">{modalError}</p>}

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setShowNewDashboard(false)} disabled={loading}>
                Cancelar
              </Button>
              <Button type="submit" loading={loading} disabled={dashboardSources.length === 0}>
                {loading ? "Gerando..." : "Gerar dashboard"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog open={chatToDelete !== null} title="Excluir conversa" description="Tem certeza que deseja excluir esta conversa?" confirmLabel="Excluir" destructive onConfirm={confirmDeleteChat} onCancel={() => setChatToDelete(null)} />
      <ConfirmDialog open={dashboardToDelete !== null} title="Excluir dashboard" description="Tem certeza que deseja excluir este dashboard?" confirmLabel="Excluir" destructive onConfirm={confirmDeleteDashboard} onCancel={() => setDashboardToDelete(null)} />
      <ConfirmDialog open={showLogout} title="Sair da conta?" description="Tem certeza que deseja sair da sua conta agora?" confirmLabel="Sair" destructive onConfirm={confirmLogout} onCancel={() => setShowLogout(false)} />
    </>
  );
}
