import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { BarChart3, FileDown, PencilLine, RefreshCcw, Save, Share2, Sparkles, Trash2, UsersRound } from "lucide-react";

import Cube3D from "@/components/brand/Cube3D";
import Button from "@/components/Button";
import ChartControls from "@/components/ChartControls";
import ChartView from "@/components/ChartView";
import ConfirmDialog from "@/components/ConfirmDialog";
import AiProgress from "@/components/AiProgress";
import Loading from "@/components/Loading";
import StreamText from "@/components/motion/StreamText";
import { Reveal, stagger } from "@/components/motion/Reveal";
import ProfileAvatar from "@/components/ProfileAvatar";
import { Badge } from "@/components/ui/badge";
import { Button as UiButton } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { getDashboards, getDashboard, refreshDashboard, saveChartSettings, type DashboardDetail } from "../api/dashboards";
import { deleteCollaboration, getCollaborations } from "../api/collaborations";
import { useAuth } from "../auth/AuthContext";
import type { Collaboration, Dashboard } from "../types";
import { emit } from "../utils/appEvents";
import { DEFAULT_LOOK, toLook, type Look } from "../utils/chartSettings";
import { takeCreatedDashboardHandoff } from "../utils/dashboardHandoff";
import type { DrillStep } from "../utils/drillDown";
import { errorMessage } from "../utils/errors";

/** The analysis of a dashboard is written out the first time it is shown in this visit, not on every return. */
const streamed = new Set<string>();

export default function Dashboards() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { user } = useAuth();
  const dashboardId = Number(searchParams.get("dashboard_id")) || null;

  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [selected, setSelected] = useState<DashboardDetail | null>(null);
  const [refreshStatus, setRefreshStatus] = useState("");
  const [looks, setLooks] = useState<Record<number, Look>>({});
  const [drills, setDrills] = useState<Record<number, DrillStep[]>>({});

  const [showPromptModal, setShowPromptModal] = useState(false);
  const [showPromptConfirmation, setShowPromptConfirmation] = useState(false);
  const [promptDraft, setPromptDraft] = useState("");
  const [showAccessModal, setShowAccessModal] = useState(false);
  const [access, setAccess] = useState<Collaboration[]>([]);
  const [collaborationId, setCollaborationId] = useState<number | null>(null);

  const [loadingList, setLoadingList] = useState(false);
  const [savingSettings, setSavingSettings] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const charts = selected?.charts ?? [];
  const permission = selected?.access ?? "owner";
  const isOwner = permission === "owner";
  const canEdit = permission !== "read";
  const hasSource = selected?.data_source_id != null;

  const fail = (message: string) => {
    setError(message);
    toast.error(message);
  };

  const open = useCallback(async (id: number) => {
    setError("");
    try {
      setSelected(await getDashboard(id));
    } catch (err) {
      setError(errorMessage(err, "Erro ao abrir dashboard."));
    }
  }, []);

  // list + the dashboard of the URL (or the first one)
  useEffect(() => {
    const handoff = dashboardId ? takeCreatedDashboardHandoff(dashboardId) : null;
    if (handoff) setSelected(handoff);

    setLoadingList(true);
    setError("");
    getDashboards()
      .then(async (list) => {
        setDashboards(list);
        if (dashboardId) {
          if (!handoff) await open(dashboardId);
        } else if (list[0]) {
          await open(list[0].id);
        }
      })
      .catch((err) => setError(errorMessage(err, "Erro ao buscar dashboards.")))
      .finally(() => setLoadingList(false));
  }, [dashboardId, open]);

  // the look of each chart: the dashboard default, then the chart's own
  useEffect(() => {
    if (!selected) {
      setLooks({});
      setDrills({});
      return;
    }
    const base = toLook(selected.chart_settings.find((item) => item.chart_id === null));
    setLooks(Object.fromEntries(selected.charts.map((chart) => [chart.id, toLook(selected.chart_settings.find((item) => item.chart_id === chart.id), base)])));
    setDrills({});
  }, [selected]);

  // the invitation of a shared dashboard, to leave it
  useEffect(() => {
    setCollaborationId(null);
    if (!selected || isOwner || !user) return;
    getCollaborations(selected.id)
      .then((items) => setCollaborationId(items.find((item) => item.collaborator?.user_id === user.user_id)?.id ?? null))
      .catch(() => undefined);
  }, [selected, isOwner, user]);

  const lookOf = (chartId: number) => looks[chartId] ?? DEFAULT_LOOK;

  const changeLook = <K extends keyof Look>(chartId: number, key: K, value: Look[K]) =>
    setLooks((prev) => ({ ...prev, [chartId]: { ...(prev[chartId] ?? DEFAULT_LOOK), [key]: value } }));

  const changePieColor = (chartId: number, index: number, value: string) => {
    const colors = [...lookOf(chartId).pieColors];
    colors[index] = value;
    changeLook(chartId, "pieColors", colors);
  };

  const setPath = (chartId: number, change: (path: DrillStep[]) => DrillStep[]) => setDrills((prev) => ({ ...prev, [chartId]: change(prev[chartId] ?? []) }));

  async function openAccessModal() {
    if (!selected) return;
    try {
      const items = await getCollaborations(selected.id);
      setAccess(items.filter((item) => item.owner?.user_id === user?.user_id && item.status === "accepted"));
      setShowAccessModal(true);
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao buscar acessos."));
    }
  }

  async function leaveSharedDashboard() {
    if (collaborationId === null) return;
    try {
      await deleteCollaboration(collaborationId);
      emit("collaborations-updated");
      toast.success("Compartilhamento removido.");
      navigate("/home");
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao remover o acesso."));
    }
  }

  async function handleSaveSettings() {
    if (!selected) return fail("Nenhum dashboard selecionado.");
    if (!charts.length) return fail("Nenhum gráfico encontrado.");

    try {
      setSavingSettings(true);
      setError("");
      await Promise.all(
        charts.map((chart) => {
          const look = lookOf(chart.id);
          return saveChartSettings({
            dashboard_id: selected.id,
            chart_id: chart.id,
            chart_color: look.chartColor,
            chart_background: look.chartBackground,
            x_axis_text_color: look.xAxisTextColor,
            y_axis_text_color: look.yAxisTextColor,
            grid_color: look.gridColor,
            grid_style: look.gridStyle,
            bar_style: look.barStyle,
            pie_colors: look.pieColors,
            show_legend: look.showLegend,
          });
        }),
      );
      toast.success("Configurações de todos os gráficos salvas.");
    } catch (err) {
      fail(errorMessage(err, "Erro ao salvar configurações."));
    } finally {
      setSavingSettings(false);
    }
  }

  async function handleExportPdf() {
    try {
      setExportingPdf(true);
      setError("");

      const element = document.getElementById("dashboard-export-area");
      if (!element) return fail("Área de exportação não encontrada.");

      const [{ default: html2canvas }, { default: jsPDF }] = await Promise.all([import("html2canvas"), import("jspdf")]);
      const canvas = await html2canvas(element, { scale: 2, useCORS: true, backgroundColor: "#ffffff" });
      const pdf = new jsPDF({ orientation: "landscape", unit: "px", format: [canvas.width, canvas.height] });
      pdf.addImage(canvas.toDataURL("image/png"), "PNG", 0, 0, canvas.width, canvas.height);
      pdf.save(`${selected?.title || "dashboard"}.pdf`);
      toast.success("PDF exportado com sucesso.");
    } catch {
      fail("Erro ao exportar PDF.");
    } finally {
      setExportingPdf(false);
    }
  }

  async function refreshSelected(prompt?: string) {
    if (!selected) return fail("Nenhum dashboard selecionado.");
    if (!hasSource) return fail("Este dashboard não está ligado a uma fonte de dados.");

    try {
      setRefreshing(true);
      setError("");
      const refreshed = await refreshDashboard(selected, prompt, setRefreshStatus);
      setSelected(refreshed);
      setDashboards(await getDashboards());
      toast.success("Dashboard atualizado com sucesso.");
    } catch (err) {
      console.error("Erro ao atualizar dashboard:", err);
      fail(errorMessage(err, "Erro ao atualizar dashboard."));
    } finally {
      setRefreshing(false);
    }
  }

  function openPromptModal() {
    if (!selected || !hasSource) return fail("Este dashboard não está ligado a uma fonte de dados.");
    setPromptDraft(selected.prompt || "");
    setShowPromptConfirmation(false);
    setShowPromptModal(true);
  }

  function closePromptModal() {
    if (refreshing) return;
    setShowPromptModal(false);
    setShowPromptConfirmation(false);
    setPromptDraft("");
  }

  function requestPromptUpdate(event: FormEvent) {
    event.preventDefault();
    if (!promptDraft.trim()) return fail("Digite um prompt para refazer a análise.");
    setError("");
    setShowPromptModal(false);
    setShowPromptConfirmation(true);
  }

  async function confirmPromptUpdate() {
    const next = promptDraft.trim();
    setShowPromptConfirmation(false);
    await refreshSelected(next);
    setPromptDraft("");
  }

  const busy = refreshing || savingSettings || exportingPdf;

  const action = (icon: React.ReactNode, label: string, props: React.ComponentProps<typeof UiButton>) => (
    <UiButton variant="outline" size="sm" aria-label={label} title={props.title ?? label} {...props}>
      {icon}
      <span className="hidden xl:inline">{label}</span>
    </UiButton>
  );

  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-5">
      {error && <p className="text-destructive text-sm">{error}</p>}

      {!selected ? (
        <Empty className="glass min-h-96">
          <EmptyHeader>
            <Cube3D size={80} className="animate-float mb-6" />
            <EmptyTitle>Nenhum dashboard aberto</EmptyTitle>
            <EmptyDescription>
              {loadingList ? "Buscando suas análises mais recentes..." : dashboards.length === 0 ? "Crie seu primeiro dashboard para visualizar uma análise." : "Selecione um dashboard pela barra lateral para visualizar."}
            </EmptyDescription>
          </EmptyHeader>
          {loadingList ? <Loading compact label="Carregando dashboards" /> : <Button onClick={() => emit("open-dashboard-modal")}>Criar dashboard</Button>}
        </Empty>
      ) : (
        <>
          {refreshing && (
            <div className="bg-background/70 fixed inset-0 z-50 grid place-items-center p-4 backdrop-blur-sm">
              <AiProgress className="w-full max-w-md" current={refreshStatus} description="Recalculando os gráficos e preparando uma nova análise." />
            </div>
          )}

          <Reveal>
            <Card className="glass">
              <CardContent className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="flex min-w-0 flex-col gap-1.5">
                  <h2 className="truncate text-2xl font-bold tracking-tight">{selected.title}</h2>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="secondary" className="gap-1">
                      <BarChart3 /> {charts.length} gráfico{charts.length === 1 ? "" : "s"}
                    </Badge>
                    {!isOwner && <Badge>{permission === "edit" ? "Pode editar" : permission === "full" ? "Acesso geral" : "Somente leitura"}</Badge>}
                    {selected.is_outdated && <Badge variant="destructive">Precisa atualizar</Badge>}
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  {isOwner && action(<Share2 />, "Compartilhar", { onClick: () => navigate(`/collaborations?dashboard_id=${selected.id}`) })}
                  {isOwner && action(<UsersRound />, "Acessos", { onClick: openAccessModal })}
                  {!isOwner && action(<Trash2 />, "Remover acesso", { onClick: leaveSharedDashboard, disabled: collaborationId === null })}
                  {action(<Save />, savingSettings ? "Salvando..." : "Salvar", { onClick: handleSaveSettings, disabled: busy || !canEdit })}
                  {action(<PencilLine />, "Atualizar prompt", {
                    onClick: openPromptModal,
                    disabled: busy || !hasSource || !isOwner,
                    title: hasSource ? "Alterar o prompt e refazer toda a análise" : "Este dashboard não está ligado a uma fonte de dados",
                  })}
                  {action(<RefreshCcw />, refreshing ? "Atualizando..." : "Atualizar", {
                    onClick: () => refreshSelected(),
                    disabled: busy || !hasSource || !isOwner,
                    title: hasSource ? "Atualizar usando a fonte de dados atual" : "Este dashboard não está ligado a uma fonte de dados",
                  })}
                  {action(<FileDown />, exportingPdf ? "Exportando..." : "Exportar", { onClick: handleExportPdf, disabled: exportingPdf || refreshing })}
                </div>
              </CardContent>
            </Card>
          </Reveal>

          {charts.length > 0 ? (
            <>
              <div id="dashboard-export-area" className="flex flex-col gap-5 bg-transparent">
                {charts.map((chart, index) => (
                  <Reveal key={chart.id} delay={stagger(index, 0.08)}>
                    <Card className="glass glass-hover">
                      <CardContent>
                        <ChartControls
                          chart={chart}
                          index={index}
                          look={lookOf(chart.id)}
                          editable={canEdit}
                          onChange={(key, value) => changeLook(chart.id, key, value)}
                          onPieColor={(slice, value) => changePieColor(chart.id, slice, value)}
                        />

                        <ChartView
                          chart={chart}
                          look={lookOf(chart.id)}
                          path={drills[chart.id] ?? []}
                          onDrill={(column, value) => value != null && setPath(chart.id, (path) => [...path, { column, value: String(value) }])}
                          onDrillUp={() => setPath(chart.id, (path) => path.slice(0, -1))}
                          onDrillReset={(depth = 0) => setPath(chart.id, (path) => path.slice(0, depth))}
                        />
                      </CardContent>
                    </Card>
                  </Reveal>
                ))}
              </div>

              <Reveal delay={0.2}>
                <Card className="glass">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <Sparkles className="text-primary size-5" /> Análise da IA
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <StreamText key={`${selected.id}:${selected.ai_suggestion}`} text={selected.ai_suggestion || "Sem análise disponível."} animate={!streamed.has(`${selected.id}:${selected.ai_suggestion}`)} onDone={() => streamed.add(`${selected.id}:${selected.ai_suggestion}`)} maxSeconds={5} />
                  </CardContent>
                </Card>
              </Reveal>
            </>
          ) : loadingList ? (
            <Skeleton className="h-96 w-full rounded-2xl" />
          ) : (
            <p className="text-muted-foreground text-center">Nenhum gráfico encontrado.</p>
          )}
        </>
      )}

      <Dialog open={showPromptModal} onOpenChange={(open) => !open && closePromptModal()}>
        <DialogContent className="sm:max-w-lg">
          <form onSubmit={requestPromptUpdate} className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Sparkles className="text-primary size-5" /> Atualizar prompt
              </DialogTitle>
              <DialogDescription>Descreva o que você deseja analisar. A IA usará este novo prompt para reconstruir o dashboard.</DialogDescription>
            </DialogHeader>
            <Field>
              <FieldLabel htmlFor="new-prompt">Novo prompt</FieldLabel>
              <Textarea id="new-prompt" value={promptDraft} onChange={(event) => setPromptDraft(event.target.value)} placeholder="Ex: Compare o desempenho mensal por categoria e destaque os produtos com maior crescimento." className="min-h-32" autoFocus />
              <FieldDescription>{promptDraft.trim().length} caracteres</FieldDescription>
            </Field>
            <DialogFooter>
              <UiButton type="button" variant="outline" onClick={closePromptModal}>
                Cancelar
              </UiButton>
              <UiButton type="submit">Continuar</UiButton>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={showPromptConfirmation}
        title="Refazer toda a análise?"
        description={
          <>
            O prompt atual será substituído e todos os gráficos e a análise textual serão gerados novamente.
            <span className="bg-muted mt-3 block rounded-lg p-3 text-sm">{promptDraft.trim()}</span>
          </>
        }
        confirmLabel="Sim, refazer dashboard"
        cancelLabel="Voltar"
        loading={refreshing}
        onConfirm={confirmPromptUpdate}
        onCancel={() => {
          setShowPromptConfirmation(false);
          setShowPromptModal(true);
        }}
      />

      <Dialog open={showAccessModal} onOpenChange={setShowAccessModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Pessoas com acesso</DialogTitle>
            <DialogDescription>Quem aceitou o convite para este dashboard.</DialogDescription>
          </DialogHeader>
          {access.length === 0 ? (
            <p className="text-muted-foreground text-sm">Nenhum colaborador aceitou o convite ainda.</p>
          ) : (
            <div className="flex flex-col gap-2">
              {access.map((item) => (
                <div className="flex items-center gap-3 rounded-lg border p-3" key={item.id}>
                  <ProfileAvatar image={item.collaborator?.profile_image} name={item.collaborator?.name ?? ""} />
                  <span className="flex flex-1 flex-col">
                    <strong className="text-sm">@{item.collaborator?.username}</strong>
                    <small className="text-muted-foreground">{item.collaborator?.name}</small>
                  </span>
                  <Badge variant="secondary">{item.permission}</Badge>
                </div>
              ))}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
