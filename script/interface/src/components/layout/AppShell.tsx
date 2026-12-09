import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import { BarChart3, Bell, ShieldCheck, Database, FileQuestion, Home, MessageSquareText, Plus, Search, Settings, Sparkles, UsersRound, type LucideIcon } from "lucide-react";

import Aurora from "@/components/brand/Aurora";
import ThemeToggle from "@/components/ThemeToggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Command, CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command";
import { Separator } from "@/components/ui/separator";
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { TooltipProvider } from "@/components/ui/tooltip";

import { getConversations } from "../../api/conversations";
import { getDashboards } from "../../api/dashboards";
import { getDataSources } from "../../api/dataSources";
import type { Conversation, Dashboard, DataSource } from "../../types";
import { useAuth } from "../../auth/AuthContext";
import { emit, listenUnreadNotifications } from "../../utils/appEvents";
import { rank, type Searchable } from "../../utils/search";
import AppSidebar from "./AppSidebar";

interface Result extends Searchable {
  key: string;
  kind: "Página" | "Dashboard" | "Chat" | "Fonte de dados";
  icon: LucideIcon;
  path: string;
  state?: unknown;
}

const PAGES: Result[] = [
  { key: "p-home", kind: "Página", icon: Home, title: "Início", keywords: "home painel resumo", path: "/home" },
  { key: "p-sources", kind: "Página", icon: Database, title: "Fontes de Dados", keywords: "planilha arquivo csv excel dados upload", path: "/data-sources" },
  { key: "p-collab", kind: "Página", icon: UsersRound, title: "Colaborações", keywords: "compartilhar convite acesso equipe", path: "/collaborations" },
  { key: "p-settings", kind: "Página", icon: Settings, title: "Configurações", keywords: "perfil senha conta segurança foto", path: "/settings" },
  { key: "p-help", kind: "Página", icon: FileQuestion, title: "Ajuda", keywords: "suporte duvidas como usar", path: "/help" },
];

const TITLES: [string, string][] = [
  ["/admin", "Administração"],
  ["/dashboards", "Dashboards"],
  ["/data-sources", "Fontes de Dados"],
  ["/collaborations", "Colaborações"],
  ["/chat", "IA Financeira"],
  ["/settings", "Configurações"],
  ["/help", "Ajuda"],
];

export default function AppShell() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();
  const title = TITLES.find(([prefix]) => location.pathname.startsWith(prefix))?.[1] ?? "Início";

  const [searchOpen, setSearchOpen] = useState(false);
  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [sources, setSources] = useState<DataSource[]>([]);
  const [query, setQuery] = useState("");
  const [unread, setUnread] = useState(0);

  useEffect(() => listenUnreadNotifications(setUnread), []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearchOpen((open) => !open);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!searchOpen) return;
    setQuery("");
    Promise.all([getDashboards(), getConversations(), getDataSources().catch(() => [] as DataSource[])])
      .then(([dashboardList, conversationList, sourceList]) => {
        setDashboards(dashboardList);
        setConversations(conversationList);
        setSources(sourceList);
      })
      .catch((err) => console.error("Erro ao carregar pesquisa:", err));
  }, [searchOpen]);

  const everything = useMemo<Result[]>(
    () => [
      ...PAGES,
      ...((user?.role === "admin" || user?.role === "owner") ? [{ key: "p-admin", kind: "Página" as const, icon: ShieldCheck, title: "Administração", keywords: "admin painel usuarios banir cargos", path: "/admin" }] : []),
      ...dashboards.map((dashboard): Result => ({ key: `d${dashboard.id}`, kind: "Dashboard", icon: BarChart3, title: dashboard.title, keywords: `dashboard grafico ${dashboard.prompt ?? ""}`, path: `/dashboards?dashboard_id=${dashboard.id}` })),
      ...conversations.map((chat): Result => ({ key: `c${chat.id}`, kind: "Chat", icon: MessageSquareText, title: chat.title || `Conversa #${chat.id}`, keywords: "chat conversa ia", path: `/chat/${chat.id}`, state: { title: chat.title } })),
      ...sources.map((source): Result => ({ key: `s${source.id}`, kind: "Fonte de dados", icon: Database, title: source.name, keywords: `fonte dados ${source.file_name}`, path: "/data-sources" })),
    ],
    [dashboards, conversations, sources, user?.role],
  );

  const typed = query.trim().length > 0;
  const similar = useMemo(() => (typed ? rank(query, everything) : []), [typed, query, everything]);
  const suggestions = useMemo(() => {
    const first = (kind: Result["kind"], count: number) => everything.filter((item) => item.kind === kind).slice(0, count);
    return [
      { heading: "Ir para", items: PAGES },
      { heading: "Dashboards", items: first("Dashboard", 4) },
      { heading: "Chats", items: first("Chat", 4) },
      { heading: "Fontes de dados", items: first("Fonte de dados", 3) },
    ].filter((group) => group.items.length > 0);
  }, [everything]);

  const pick = useMemo(
    () => (path: string, state?: unknown) => {
      setSearchOpen(false);
      navigate(path, { state });
    },
    [navigate],
  );

  return (
    <TooltipProvider delayDuration={150}>
      <SidebarProvider>
        <Aurora />
        <AppSidebar />

        <SidebarInset className="min-w-0 bg-transparent">
          <header className="glass sticky top-0 z-20 flex h-14 shrink-0 items-center gap-2 border-x-0 border-t-0 px-3 sm:px-4">
            {/* on phones the menu is a drawer, so its opener stays here; on desktop it is inside the menu */}
            <SidebarTrigger className="md:hidden" />
            <Separator orientation="vertical" className="mx-1 h-5 md:hidden" />
            <h1 className="truncate text-base font-semibold">{title}</h1>

            <div className="ml-auto flex items-center gap-1.5">
              <Button variant="outline" size="sm" className="text-muted-foreground hidden gap-2 sm:flex" onClick={() => setSearchOpen(true)}>
                <Search /> Pesquisar
                <kbd className="bg-muted rounded px-1.5 text-[10px]">Ctrl K</kbd>
              </Button>
              <Button variant="ghost" size="icon" className="sm:hidden" onClick={() => setSearchOpen(true)} aria-label="Pesquisar">
                <Search />
              </Button>

              <Button variant="ghost" size="icon" className="relative" onClick={() => emit("open-notifications-modal")} aria-label="Notificações">
                <Bell />
                {unread > 0 && <Badge className="absolute -top-1 -right-1 h-4 min-w-4 px-1 text-[10px]">{unread}</Badge>}
              </Button>

              <Button variant="outline" size="sm" onClick={() => emit("open-chat-modal")} className="hidden md:flex">
                <MessageSquareText data-icon="inline-start" /> Novo chat
              </Button>
              <Button size="sm" onClick={() => emit("open-dashboard-modal")}>
                <Plus data-icon="inline-start" />
                <span className="hidden sm:inline">Novo dashboard</span>
                <span className="sm:hidden">Novo</span>
              </Button>
              <ThemeToggle />
            </div>
          </header>

          <AnimatePresence mode="wait">
            <motion.main key={location.pathname} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }} className="flex-1 p-3 sm:p-5 lg:p-6">
              <Outlet />
            </motion.main>
          </AnimatePresence>
        </SidebarInset>

        <CommandDialog open={searchOpen} onOpenChange={setSearchOpen} title="Pesquisar" description="Encontre dashboards e chats">
          {/* the list is ranked by similarity in utils/search.ts, so cmdk's own filter is off */}
          <Command shouldFilter={false}>
            <CommandInput value={query} onValueChange={setQuery} placeholder="Pesquisar dashboards, chats, fontes e páginas..." />
            <CommandList>
              {typed && similar.length === 0 && <CommandEmpty>Nada parecido com &ldquo;{query.trim()}&rdquo;. Tente outra palavra.</CommandEmpty>}

              {typed ? (
                <CommandGroup heading="Mais parecidos">
                  {similar.map((item, index) => (
                    <CommandItem key={item.key} value={item.key} onSelect={() => pick(item.path, item.state)}>
                      <item.icon />
                      <span className="truncate">{item.title}</span>
                      {index === 0 && (
                        <Badge variant="secondary" className="gap-1">
                          <Sparkles /> melhor resultado
                        </Badge>
                      )}
                      <span className="text-muted-foreground ml-auto text-xs">{item.kind}</span>
                    </CommandItem>
                  ))}
                </CommandGroup>
              ) : (
                suggestions.map((group) => (
                  <CommandGroup key={group.heading} heading={group.heading}>
                    {group.items.map((item) => (
                      <CommandItem key={item.key} value={item.key} onSelect={() => pick(item.path, item.state)}>
                        <item.icon />
                        <span className="truncate">{item.title}</span>
                      </CommandItem>
                    ))}
                  </CommandGroup>
                ))
              )}
            </CommandList>
          </Command>
        </CommandDialog>
      </SidebarProvider>
    </TooltipProvider>
  );
}
