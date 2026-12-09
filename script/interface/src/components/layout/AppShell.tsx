import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import { BarChart3, Bell, MessageSquareText, Plus, Search } from "lucide-react";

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
import type { Conversation, Dashboard } from "../../types";
import { emit, listenUnreadNotifications } from "../../utils/appEvents";
import AppSidebar from "./AppSidebar";

const TITLES: [string, string][] = [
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
  const title = TITLES.find(([prefix]) => location.pathname.startsWith(prefix))?.[1] ?? "Início";

  const [searchOpen, setSearchOpen] = useState(false);
  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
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
    Promise.all([getDashboards(), getConversations()])
      .then(([dashboardList, conversationList]) => {
        setDashboards(dashboardList);
        setConversations(conversationList);
      })
      .catch((err) => console.error("Erro ao carregar pesquisa:", err));
  }, [searchOpen]);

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
            <SidebarTrigger />
            <Separator orientation="vertical" className="mx-1 h-5" />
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
          <Command>
          <CommandInput placeholder="Pesquisar dashboards e chats..." />
          <CommandList>
            <CommandEmpty>Nenhum resultado encontrado.</CommandEmpty>
            <CommandGroup heading="Dashboards">
              {dashboards.map((dashboard) => (
                <CommandItem key={dashboard.id} value={`dashboard ${dashboard.title}`} onSelect={() => pick(`/dashboards?dashboard_id=${dashboard.id}`)}>
                  <BarChart3 /> {dashboard.title}
                </CommandItem>
              ))}
            </CommandGroup>
            <CommandGroup heading="Chats">
              {conversations.map((chat) => (
                <CommandItem key={chat.id} value={`chat ${chat.title} ${chat.id}`} onSelect={() => pick(`/chat/${chat.id}`, { title: chat.title })}>
                  <MessageSquareText /> {chat.title || `Conversa #${chat.id}`}
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
          </Command>
        </CommandDialog>
      </SidebarProvider>
    </TooltipProvider>
  );
}
