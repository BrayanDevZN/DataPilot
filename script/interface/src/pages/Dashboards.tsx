import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import ReactMarkdown from "react-markdown";
import html2canvas from "html2canvas";
import jsPDF from "jspdf";
import toast from "react-hot-toast";
import { AlertTriangle, FileDown, PencilLine, RefreshCcw, Save, Share2, Sparkles, Trash2, UsersRound } from "lucide-react";

import AppLayout from "../components/AppLayout";
import Button from "../components/Button";
import ChartControls from "../components/ChartControls";
import ChartView from "../components/ChartView";
import Loading from "../components/Loading";
import ProfileAvatar from "../components/ProfileAvatar";
import { getDashboards, getDashboard, refreshDashboard, saveChartSettings, type DashboardDetail } from "../api/dashboards";
import { deleteCollaboration, getCollaborations } from "../api/collaborations";
import { useAuth } from "../auth/AuthContext";
import type { Collaboration, Dashboard } from "../types";
import { emit } from "../utils/appEvents";
import { DEFAULT_LOOK, toLook, type Look } from "../utils/chartSettings";
import { takeCreatedDashboardHandoff } from "../utils/dashboardHandoff";
import type { DrillStep } from "../utils/drillDown";
import { errorMessage } from "../utils/errors";

export default function Dashboards() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { user } = useAuth();
  const dashboardId = Number(searchParams.get("dashboard_id")) || null;

  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [selected, setSelected] = useState<DashboardDetail | null>(null);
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
      const refreshed = await refreshDashboard(selected, prompt);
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

  return (
    <AppLayout>
      <main className="dashboards-page dashboards-page-full">
        <section className="dashboard-content dashboard-content-full">
          <div className="dashboard-scroll-area">
            {error && <p className="error-message">{error}</p>}

            {!selected ? (
              <div className="dashboard-empty">
                <h2>Nenhum dashboard aberto</h2>

                {loadingList ? (
                  <Loading label="Carregando dashboards" description="Buscando suas análises mais recentes." />
                ) : dashboards.length === 0 ? (
                  <p>Crie seu primeiro dashboard para visualizar uma análise.</p>
                ) : (
                  <p>Selecione um dashboard pela sidebar para visualizar.</p>
                )}

                <Button onClick={() => emit("open-dashboard-modal")}>Criar Dashboard</Button>
              </div>
            ) : (
              <div className="dashboard-view">
                {refreshing && <Loading overlay label="Reconstruindo dashboard" description="A IA está recalculando os gráficos e preparando uma nova análise." />}

                <div className="dashboard-view-header">
                  <div>
                    <h2 className="dashboard-title-hidden">{selected.title}</h2>
                    {!isOwner && (
                      <div className="dashboard-creator-badge">
                        <ProfileAvatar image={null} name={selected.title} />
                        <span>Compartilhado com você ({permission === "edit" ? "pode editar" : permission === "full" ? "acesso geral" : "somente leitura"})</span>
                      </div>
                    )}
                  </div>

                  <div className="dashboard-actions">
                    {isOwner && (
                      <button type="button" className="dashboard-action-button" onClick={() => navigate(`/collaborations?dashboard_id=${selected.id}`)}>
                        <Share2 size={18} />
                        <span>Compartilhar</span>
                      </button>
                    )}

                    {isOwner && (
                      <button type="button" className="dashboard-action-button" onClick={openAccessModal}>
                        <UsersRound size={18} />
                        <span>Acessos</span>
                      </button>
                    )}

                    {!isOwner && (
                      <button type="button" className="dashboard-action-button" onClick={leaveSharedDashboard} disabled={collaborationId === null}>
                        <Trash2 size={18} />
                        <span>Remover acesso</span>
                      </button>
                    )}

                    <button type="button" className="dashboard-action-button save-chart-button" onClick={handleSaveSettings} disabled={busy || !canEdit}>
                      <Save size={18} />
                      <span>{savingSettings ? "Salvando..." : "Salvar"}</span>
                    </button>

                    <button
                      type="button"
                      className="dashboard-action-button prompt-chart-button"
                      onClick={openPromptModal}
                      disabled={busy || !hasSource || !isOwner}
                      title={hasSource ? "Alterar o prompt e refazer toda a análise" : "Este dashboard não está ligado a uma fonte de dados"}
                    >
                      <PencilLine size={18} />
                      <span>Atualizar prompt</span>
                    </button>

                    <button
                      type="button"
                      className="dashboard-action-button refresh-chart-button"
                      onClick={() => refreshSelected()}
                      disabled={busy || !hasSource || !isOwner}
                      title={hasSource ? "Atualizar dashboard usando a fonte de dados atual" : "Este dashboard não está ligado a uma fonte de dados"}
                    >
                      <RefreshCcw size={18} />
                      <span>{refreshing ? "Atualizando..." : "Atualizar"}</span>
                    </button>

                    <button type="button" className="dashboard-action-button export-chart-button" onClick={handleExportPdf} disabled={exportingPdf || refreshing}>
                      <FileDown size={18} />
                      <span>{exportingPdf ? "Exportando..." : "Exportar"}</span>
                    </button>
                  </div>
                </div>

                {charts.length > 0 ? (
                  <>
                    <div id="dashboard-export-area" className="dashboard-chart-list">
                      {charts.map((chart, index) => (
                        <div key={chart.id} className="dashboard-chart-card dashboard-chart-card-large">
                          <ChartControls
                            chart={chart}
                            index={index}
                            look={lookOf(chart.id)}
                            editable={canEdit}
                            onChange={(key, value) => changeLook(chart.id, key, value)}
                            onPieColor={(slice, value) => changePieColor(chart.id, slice, value)}
                          />

                          <div className="dashboard-chart-real">
                            <ChartView
                              chart={chart}
                              look={lookOf(chart.id)}
                              path={drills[chart.id] ?? []}
                              onDrill={(column, value) => value != null && setPath(chart.id, (path) => [...path, { column, value: String(value) }])}
                              onDrillUp={() => setPath(chart.id, (path) => path.slice(0, -1))}
                              onDrillReset={(depth = 0) => setPath(chart.id, (path) => path.slice(0, depth))}
                            />
                          </div>
                        </div>
                      ))}
                    </div>

                    <div className="dashboard-analysis-card">
                      <h3>Análise da IA</h3>
                      <ReactMarkdown>{selected.ai_suggestion || "Sem análise disponível."}</ReactMarkdown>
                    </div>
                  </>
                ) : (
                  <p>Nenhum gráfico encontrado.</p>
                )}
              </div>
            )}
          </div>

          {showPromptModal && (
            <div className="modal-overlay">
              <form className="prompt-update-modal" onSubmit={requestPromptUpdate}>
                <div className="prompt-update-modal-header">
                  <div className="prompt-update-icon">
                    <Sparkles size={22} />
                  </div>

                  <div>
                    <span className="prompt-update-kicker">Nova direção para a IA</span>
                    <h2>Atualizar prompt</h2>
                  </div>
                </div>

                <p>Descreva o que você deseja analisar. A IA usará este novo prompt para reconstruir o dashboard.</p>

                <label className="prompt-update-field">
                  Novo prompt
                  <textarea
                    value={promptDraft}
                    onChange={(event) => setPromptDraft(event.target.value)}
                    placeholder="Ex: Compare o desempenho mensal por categoria e destaque os produtos com maior crescimento."
                    autoFocus
                  />
                  <small>{promptDraft.trim().length} caracteres</small>
                </label>

                <div className="prompt-update-actions">
                  <button type="button" className="modal-cancel" onClick={closePromptModal}>
                    Cancelar
                  </button>

                  <button type="submit" className="prompt-update-primary">
                    Continuar
                  </button>
                </div>
              </form>
            </div>
          )}

          {showPromptConfirmation && (
            <div className="modal-overlay">
              <div className="prompt-confirmation-modal">
                <div className="prompt-warning-icon">
                  <AlertTriangle size={24} />
                </div>

                <div>
                  <span className="prompt-update-kicker">Confirme a atualização</span>
                  <h2>Refazer toda a análise?</h2>
                </div>

                <p>O prompt atual será substituído. Todos os gráficos e a análise textual deste dashboard serão gerados novamente com base no novo pedido.</p>

                <div className="prompt-preview">
                  <span>Novo prompt</span>
                  <strong>{promptDraft.trim()}</strong>
                </div>

                <div className="prompt-update-actions">
                  <button
                    type="button"
                    className="modal-cancel"
                    onClick={() => {
                      setShowPromptConfirmation(false);
                      setShowPromptModal(true);
                    }}
                    disabled={refreshing}
                  >
                    Voltar
                  </button>

                  <button type="button" className="prompt-confirm-button" onClick={confirmPromptUpdate} disabled={refreshing}>
                    <RefreshCcw size={17} />
                    {refreshing ? "Atualizando..." : "Sim, refazer dashboard"}
                  </button>
                </div>
              </div>
            </div>
          )}

          {showAccessModal && (
            <div className="modal-overlay" onClick={() => setShowAccessModal(false)}>
              <div className="modal-card notification-modal" onClick={(event) => event.stopPropagation()}>
                <div className="modal-icon">
                  <UsersRound size={22} />
                </div>
                <h2>Pessoas com acesso</h2>
                {access.length === 0 ? (
                  <p>Nenhum colaborador aceitou o convite ainda.</p>
                ) : (
                  <div className="notification-list">
                    {access.map((item) => (
                      <div className="collaborator-row" key={item.id}>
                        <ProfileAvatar image={item.collaborator?.profile_image} name={item.collaborator?.name ?? ""} />
                        <span>
                          <strong>@{item.collaborator?.username}</strong>
                          <small>{item.permission}</small>
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                <button type="button" className="modal-confirm" onClick={() => setShowAccessModal(false)}>
                  Fechar
                </button>
              </div>
            </div>
          )}
        </section>
      </main>
    </AppLayout>
  );
}
