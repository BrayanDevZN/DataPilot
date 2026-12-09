import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, ArrowRight, BarChart3, Database, MessageSquare, Plus, Settings, Sparkles, type LucideIcon } from "lucide-react";

import Cube3D from "@/components/brand/Cube3D";
import Tilt from "@/components/motion/Tilt";
import CountUp from "@/components/motion/CountUp";
import { Reveal, stagger } from "@/components/motion/Reveal";
import ProfileAvatar from "@/components/ProfileAvatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

import { getConversations } from "../api/conversations";
import { getDashboards, getSharedDashboards } from "../api/dashboards";
import { getDataSources } from "../api/dataSources";
import { useAuth } from "../auth/AuthContext";
import type { Conversation, Dashboard, DataSource, SharedDashboard } from "../types";
import { emit } from "../utils/appEvents";

const RECENT = 4;

interface Kpi {
  label: string;
  value: number;
  icon: LucideIcon;
  path: string;
  tone: string;
}

interface RecentListProps {
  title: string;
  description: string;
  empty: string;
  items: { key: number; icon: LucideIcon; title: string; subtitle: string; onClick: () => void }[];
}

function RecentList({ title, description, empty, items }: RecentListProps) {
  return (
    <Card className="glass">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {items.length === 0 ? (
          <p className="text-muted-foreground py-4 text-center text-sm">{empty}</p>
        ) : (
          items.map((item) => (
            <button key={item.key} type="button" onClick={item.onClick} className="group hover:bg-accent/60 hover:border-primary/30 flex items-center gap-3 rounded-xl border p-3 text-left transition-all duration-300 hover:translate-x-1 hover:shadow-md">
              <span className="bg-primary/12 text-primary grid size-9 shrink-0 place-items-center rounded-lg">
                <item.icon className="size-4" />
              </span>
              <span className="flex min-w-0 flex-1 flex-col">
                <strong className="truncate text-sm">{item.title}</strong>
                <small className="text-muted-foreground truncate">{item.subtitle}</small>
              </span>
              <ArrowRight className="text-muted-foreground size-4 transition-transform group-hover:translate-x-1" />
            </button>
          ))
        )}
      </CardContent>
    </Card>
  );
}

export default function Home() {
  const navigate = useNavigate();
  const { user } = useAuth();

  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [shared, setShared] = useState<SharedDashboard[]>([]);
  const [sources, setSources] = useState<DataSource[]>([]);
  const [chats, setChats] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([getDashboards(), getSharedDashboards(), getDataSources(), getConversations()])
      .then(([ownDashboards, sharedDashboards, dataSources, conversations]) => {
        setDashboards(ownDashboards);
        setShared(sharedDashboards);
        setSources(dataSources);
        setChats(conversations);
      })
      .catch((err) => console.error("Erro ao carregar a central:", err))
      .finally(() => setLoading(false));
  }, []);

  const outdated = useMemo(() => dashboards.filter((dashboard) => dashboard.is_outdated).length, [dashboards]);
  const userName = user?.name || "Usuário";

  const kpis: Kpi[] = [
    { label: "Dashboards", value: dashboards.length, icon: BarChart3, path: "/dashboards", tone: "from-chart-1/25" },
    { label: "Fontes de dados", value: sources.length, icon: Database, path: "/data-sources", tone: "from-chart-2/25" },
    { label: "Conversas IA", value: chats.length, icon: MessageSquare, path: "/chat", tone: "from-chart-3/25" },
    { label: "Atualizações pendentes", value: outdated, icon: AlertTriangle, path: "/dashboards", tone: "from-chart-4/25" },
  ];

  const quick = [
    { icon: Database, title: "Adicionar fonte", text: "Envie CSV, XLSX ou JSON.", onClick: () => navigate("/data-sources") },
    { icon: BarChart3, title: "Criar dashboard", text: "Gere gráficos e análise IA.", onClick: () => emit("open-dashboard-modal") },
    { icon: MessageSquare, title: "Novo chat", text: "Converse com o agente.", onClick: () => emit("open-chat-modal") },
    { icon: Settings, title: "Configurações", text: "Conta, senha e preferências.", onClick: () => navigate("/settings") },
  ];

  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-6">
      <Reveal>
        <Card className="glass relative overflow-hidden">
          <div className="from-primary/20 pointer-events-none absolute inset-0 bg-gradient-to-br via-transparent to-chart-2/10" />
          <CardContent className="relative grid items-center gap-8 py-8 md:grid-cols-[1fr_auto]">
            <div className="flex flex-col gap-5">
              <Badge variant="secondary" className="w-fit gap-1.5">
                <Sparkles /> Seu espaço de trabalho
              </Badge>

              <div className="flex items-center gap-4">
                <ProfileAvatar image={user?.profile_image} name={userName} size="large" />
                <div>
                  <h2 className="text-2xl font-bold tracking-tight sm:text-4xl">
                    Olá, <span className="text-gradient">{userName}</span>
                  </h2>
                  <p className="text-muted-foreground text-sm">@{user?.username || "usuario"} · transforme seus dados em decisões.</p>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <Button onClick={() => emit("open-dashboard-modal")}>
                  <Plus data-icon="inline-start" /> Novo dashboard
                </Button>
                <Button variant="outline" onClick={() => emit("open-chat-modal")}>
                  <MessageSquare data-icon="inline-start" /> Novo chat
                </Button>
                <Button variant="ghost" onClick={() => navigate("/data-sources")}>
                  <Database data-icon="inline-start" /> Nova fonte
                </Button>
              </div>
            </div>

            <div className="hidden h-44 w-56 items-center justify-center md:flex">
              <Cube3D size={110} className="animate-float" />
            </div>
          </CardContent>
        </Card>
      </Reveal>

      <section className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {kpis.map((kpi, index) => (
          <Reveal key={kpi.label} delay={stagger(index) + 0.1}>
            <Tilt max={10}>
              <button type="button" onClick={() => navigate(kpi.path)} className={`glass glass-hover relative w-full overflow-hidden rounded-2xl bg-gradient-to-br ${kpi.tone} to-transparent p-4 text-left sm:p-5`}>
                <kpi.icon className="text-primary mb-3 size-6 sm:size-7" style={{ transform: "translateZ(30px)" }} />
                <small className="text-muted-foreground block text-xs sm:text-sm">{kpi.label}</small>
                {loading ? <Skeleton className="mt-1 h-8 w-12" /> : <strong className="text-3xl font-bold sm:text-4xl"><CountUp value={kpi.value} /></strong>}
              </button>
            </Tilt>
          </Reveal>
        ))}
      </section>

      <Reveal delay={0.25}>
        <Card className="glass">
          <CardHeader>
            <CardTitle>Ações rápidas</CardTitle>
            <CardDescription>Comece pelos caminhos mais usados.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {quick.map((item) => (
              <button key={item.title} type="button" onClick={item.onClick} className="group hover:border-primary/50 hover:bg-accent/50 flex items-center gap-3 rounded-xl border p-4 text-left transition-all hover:-translate-y-0.5 hover:shadow-lg">
                <item.icon className="text-primary size-6 shrink-0" />
                <span className="flex flex-1 flex-col">
                  <strong className="text-sm">{item.title}</strong>
                  <small className="text-muted-foreground">{item.text}</small>
                </span>
                <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" />
              </button>
            ))}
          </CardContent>
        </Card>
      </Reveal>

      <div className="grid gap-4 lg:grid-cols-2">
        <Reveal delay={0.3}>
          <RecentList
            title="Dashboards recentes"
            description="Acesse rapidamente suas análises."
            empty="Nenhum dashboard criado ainda."
            items={dashboards.slice(0, RECENT).map((dashboard) => ({
              key: dashboard.id,
              icon: BarChart3,
              title: dashboard.title,
              subtitle: dashboard.is_outdated ? "Precisa atualizar" : "Atualizado",
              onClick: () => navigate(`/dashboards?dashboard_id=${dashboard.id}`),
            }))}
          />
        </Reveal>

        <Reveal delay={0.35}>
          <RecentList
            title="Chats recentes"
            description="Continue conversas anteriores."
            empty="Nenhum chat criado ainda."
            items={chats.slice(0, RECENT).map((chat) => ({
              key: chat.id,
              icon: MessageSquare,
              title: chat.title || `Conversa #${chat.id}`,
              subtitle: `Atualizada em ${new Date(chat.updated_at).toLocaleDateString("pt-BR")}`,
              onClick: () => navigate(`/chat/${chat.id}`, { state: { title: chat.title } }),
            }))}
          />
        </Reveal>

        <Reveal delay={0.4}>
          <RecentList
            title="Fontes recentes"
            description="Dados disponíveis para análise."
            empty="Nenhuma fonte cadastrada ainda."
            items={sources.slice(0, RECENT).map((source) => ({
              key: source.id,
              icon: Database,
              title: source.name,
              subtitle: `${source.row_count || 0} linhas • ${source.column_count || 0} colunas`,
              onClick: () => navigate("/data-sources"),
            }))}
          />
        </Reveal>

        <Reveal delay={0.45}>
          <RecentList
            title="Compartilhados comigo"
            description="Dashboards enviados pela sua equipe."
            empty="Nenhum dashboard compartilhado com você ainda."
            items={shared.slice(0, RECENT).map((dashboard) => ({
              key: dashboard.id,
              icon: BarChart3,
              title: dashboard.title,
              subtitle: `Criado por @${dashboard.creator_username}`,
              onClick: () => navigate(`/dashboards?dashboard_id=${dashboard.id}`),
            }))}
          />
        </Reveal>
      </div>
    </div>
  );
}
