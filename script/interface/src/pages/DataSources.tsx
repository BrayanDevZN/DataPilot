import { useCallback, useEffect, useState, type FormEvent } from "react";
import toast from "react-hot-toast";
import { Database, FileSpreadsheet, Plus, RefreshCcw, Trash2, UploadCloud } from "lucide-react";

import AppLayout from "../components/AppLayout";
import Loading from "../components/Loading";
import {
  createFileDataSource,
  deleteDataSource,
  getDataSource,
  getDataSources,
  getLinkedDashboards,
  replaceDataSourceFile,
  updateDataSource,
} from "../api/dataSources";
import { refreshDashboard } from "../api/dashboards";
import type { Dashboard, DataSource } from "../types";
import { emit } from "../utils/appEvents";
import { errorMessage } from "../utils/errors";

const ROWS_STEP = 25;
const FILE_TYPES = ".csv,.xlsx,.xls,.json,.parquet";

const describe = (source: DataSource) => `Arquivo - ${source.file_name || "Arquivo"}`;

const refreshNotice = (days: string) =>
  days ? `A cada ${days} dia${Number(days) === 1 ? "" : "s"}, esta fonte será consultada de novo.` : "";

/** The refresh interval as the backend wants it: a positive number of days, or null for manual. */
function parseDays(value: string): number | null {
  const days = Number(value);
  return value.trim() && Number.isInteger(days) && days > 0 ? days : null;
}

interface SourceFieldsProps {
  fileLabel: string;
  file: File | null;
  onFile: (file: File | null) => void;
  days: string;
  onDays: (value: string) => void;
}

function SourceFields({ fileLabel, file, onFile, days, onDays }: SourceFieldsProps) {
  const notice = refreshNotice(days);

  return (
    <>
      <label className="settings-label">
        {fileLabel}
        <label className="custom-file-upload">
          <input type="file" accept={FILE_TYPES} onChange={(event) => onFile(event.target.files?.[0] ?? null)} />
          <UploadCloud size={18} />
          <span>{file ? file.name : "Selecionar arquivo"}</span>
        </label>
      </label>

      <label className="settings-label">
        Dias de atualização
        <input type="number" min="1" value={days} onChange={(event) => onDays(event.target.value)} placeholder="Ex: 7 (vazio = manual)" />
      </label>

      {notice && <p className="source-refresh-notice">{notice}</p>}
    </>
  );
}

export default function DataSources() {
  const [dataSources, setDataSources] = useState<DataSource[]>([]);
  const [selected, setSelected] = useState<DataSource | null>(null);
  const [visibleRows, setVisibleRows] = useState(ROWS_STEP);

  const [modal, setModal] = useState<"create" | "update" | "linked" | "delete" | null>(null);
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [days, setDays] = useState("");
  const [linked, setLinked] = useState<Dashboard[]>([]);

  const [loadingList, setLoadingList] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const loadList = useCallback(async () => {
    setLoadingList(true);
    try {
      setDataSources(await getDataSources());
      setError("");
    } catch (err) {
      setError(errorMessage(err, "Erro ao carregar fontes de dados."));
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  async function open(id: number) {
    try {
      setVisibleRows(ROWS_STEP);
      setSelected(await getDataSource(id));
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao abrir a fonte."));
    }
  }

  function closeModal() {
    if (busy) return;
    setModal(null);
    setName("");
    setFile(null);
    setDays("");
    setLinked([]);
  }

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return toast.error("Digite um nome para a fonte.");
    if (!file) return toast.error("Selecione um arquivo.");

    setBusy("create");
    try {
      let source = await createFileDataSource(name.trim(), file);
      const interval = parseDays(days);
      if (interval) source = { ...source, ...(await updateDataSource(source.id, { refresh_interval_days: interval })) };

      setDataSources((prev) => [source, ...prev]);
      setModal(null);
      setName("");
      setFile(null);
      setDays("");
      await open(source.id);
      toast.success("Fonte criada com sucesso.");
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao criar a fonte."));
    } finally {
      setBusy("");
    }
  }

  function openUpdate() {
    if (!selected) return;
    setFile(null);
    setDays(selected.refresh_interval_days ? String(selected.refresh_interval_days) : "");
    setModal("update");
  }

  /** The new file (if any) replaces the data; the interval changes on its own. */
  async function saveSource(): Promise<DataSource | null> {
    if (!selected) return null;
    let source = file ? await replaceDataSourceFile(selected.id, file) : selected;
    const interval = parseDays(days);
    if (interval !== source.refresh_interval_days) source = { ...source, ...(await updateDataSource(source.id, { refresh_interval_days: interval })) };
    return source;
  }

  async function finishUpdate(source: DataSource, message: string) {
    setDataSources((prev) => prev.map((item) => (item.id === source.id ? { ...item, ...source, file_data: undefined } : item)));
    setModal(null);
    setFile(null);
    setLinked([]);
    await open(source.id);
    toast.success(message);
  }

  async function handleUpdate(event: FormEvent) {
    event.preventDefault();
    if (!selected) return;
    if (!file && parseDays(days) === selected.refresh_interval_days) return toast.error("Nada para atualizar.");

    setBusy("update");
    try {
      // new data only matters to dashboards when the file changed
      const dashboards = file ? await getLinkedDashboards(selected.id) : [];
      if (dashboards.length > 0) {
        setLinked(dashboards);
        setModal("linked");
        return;
      }
      await finishUpdate((await saveSource()) as DataSource, "Fonte atualizada.");
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao atualizar a fonte."));
    } finally {
      setBusy("");
    }
  }

  async function updateAndRefresh(refreshDashboards: boolean) {
    setBusy(refreshDashboards ? "refresh" : "update");
    try {
      const source = await saveSource();
      if (!source) return;

      if (refreshDashboards) {
        const results = await Promise.allSettled(linked.map((dashboard) => refreshDashboard(dashboard)));
        const failed = results.filter((result) => result.status === "rejected").length;
        emit("collaborations-updated");
        if (failed) toast.error(`${failed} dashboard(s) não puderam ser atualizados.`);
      }
      await finishUpdate(source, refreshDashboards ? "Fonte e dashboards atualizados." : "Fonte atualizada.");
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao atualizar a fonte."));
    } finally {
      setBusy("");
    }
  }

  async function confirmDelete() {
    if (!selected) return;
    setBusy("delete");
    try {
      await deleteDataSource(selected.id);
      setDataSources((prev) => prev.filter((item) => item.id !== selected.id));
      setSelected(null);
      setModal(null);
      toast.success("Fonte excluída.");
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao excluir a fonte."));
    } finally {
      setBusy("");
    }
  }

  const allRows = selected?.file_data ?? [];
  const previewRows = allRows.slice(0, visibleRows);
  const previewColumns = previewRows.length > 0 ? Object.keys(previewRows[0]) : [];

  return (
    <AppLayout>
      <main className="data-sources-page">
        <section className="data-sources-header">
          <div>
            <span className="data-sources-eyebrow">
              <Database size={18} />
              Fontes de Dados
            </span>

            <h1>Gerencie suas fontes de dados</h1>

            <p>Adicione planilhas, atualize arquivos existentes e reutilize as mesmas fontes para criar vários dashboards.</p>
          </div>

          <div className="data-sources-actions">
            <button type="button" className="data-source-secondary-button" onClick={openUpdate} disabled={!selected}>
              <RefreshCcw size={18} />
              Atualizar fonte
            </button>

            <button type="button" className="data-source-primary-button" onClick={() => setModal("create")}>
              <Plus size={18} />
              Adicionar fonte
            </button>
          </div>
        </section>

        {error && <p className="error-message">{error}</p>}

        <section className="data-sources-layout">
          <aside className="data-sources-panel">
            <div className="data-sources-panel-top">
              <h2>Suas fontes</h2>
              <span>{dataSources.length}</span>
            </div>

            <div className="data-sources-list">
              {loadingList ? (
                <Loading compact label="Carregando fontes" description="Sincronizando seus arquivos." />
              ) : dataSources.length === 0 ? (
                <p className="data-source-empty">Nenhuma fonte cadastrada ainda.</p>
              ) : (
                dataSources.map((source) => (
                  <button
                    key={source.id}
                    type="button"
                    className={`data-source-item ${selected?.id === source.id ? "is-active" : ""}`}
                    onClick={() => open(source.id)}
                  >
                    <FileSpreadsheet size={18} />

                    <span>
                      <strong>{source.name}</strong>
                      <small>{describe(source)}</small>
                    </span>
                  </button>
                ))
              )}
            </div>
          </aside>

          <section className="data-source-content">
            {!selected ? (
              <div className="data-source-empty-state">
                <Database size={46} />
                <h2>Selecione uma fonte</h2>
                <p>Escolha uma fonte na lista ou adicione uma nova planilha para começar.</p>
              </div>
            ) : (
              <>
                <div className="data-source-details-card">
                  <div>
                    <h2>{selected.name}</h2>
                    <p>{describe(selected)}</p>
                  </div>

                  <button type="button" className="data-source-danger-button" onClick={() => setModal("delete")}>
                    <Trash2 size={18} />
                    Excluir
                  </button>
                </div>

                <div className="data-source-stats">
                  <div>
                    <span>Linhas</span>
                    <strong>{selected.row_count || 0}</strong>
                  </div>

                  <div>
                    <span>Colunas</span>
                    <strong>{selected.column_count || 0}</strong>
                  </div>

                  <div>
                    <span>Arquivo</span>
                    <strong>{selected.file_name || "Arquivo"}</strong>
                  </div>
                  <div>
                    <span>Atualização</span>
                    <strong>
                      {selected.refresh_interval_days
                        ? `${selected.refresh_interval_days} dia${selected.refresh_interval_days === 1 ? "" : "s"}`
                        : "Manual"}
                    </strong>
                  </div>
                </div>

                <div className="data-source-preview-card">
                  <div className="data-source-preview-header">
                    <h3>Prévia dos dados</h3>
                    <span>
                      Mostrando {previewRows.length} de {allRows.length} linhas
                    </span>
                  </div>

                  {previewRows.length === 0 ? (
                    <p className="data-source-empty">Nenhum dado disponível para visualização.</p>
                  ) : (
                    <>
                      <div className="data-source-table-scroll">
                        <table className="data-source-table">
                          <thead>
                            <tr>
                              {previewColumns.map((column) => (
                                <th key={column}>{column}</th>
                              ))}
                            </tr>
                          </thead>

                          <tbody>
                            {previewRows.map((row, index) => (
                              <tr key={index}>
                                {previewColumns.map((column) => (
                                  <td key={column}>{row[column] === null || row[column] === undefined ? "-" : String(row[column])}</td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      {previewRows.length < allRows.length && (
                        <div className="data-source-load-more">
                          <button type="button" onClick={() => setVisibleRows((current) => current + ROWS_STEP)}>
                            Ver mais
                          </button>
                        </div>
                      )}
                    </>
                  )}
                </div>
              </>
            )}
          </section>
        </section>

        {modal === "create" && (
          <div className="modal-overlay">
            <form className="modal-card modal-card-wide" onSubmit={handleCreate}>
              <div className="modal-icon">
                <UploadCloud size={22} />
              </div>

              <h2>Adicionar fonte</h2>
              <p>Escolha um nome e envie um arquivo CSV, XLSX, JSON ou Parquet.</p>

              <label className="settings-label">
                Nome da fonte
                <input value={name} onChange={(event) => setName(event.target.value)} placeholder="Ex: Marketing 2026" autoFocus />
              </label>

              <SourceFields fileLabel="Arquivo" file={file} onFile={setFile} days={days} onDays={setDays} />

              <div className="modal-actions">
                <button type="button" className="modal-cancel" onClick={closeModal} disabled={!!busy}>
                  Cancelar
                </button>

                <button type="submit" className="modal-confirm" disabled={!!busy}>
                  {busy === "create" ? "Salvando..." : "Salvar fonte"}
                </button>
              </div>
            </form>
          </div>
        )}

        {modal === "update" && (
          <div className="modal-overlay">
            <form className="modal-card modal-card-wide" onSubmit={handleUpdate}>
              <div className="modal-icon">
                <RefreshCcw size={22} />
              </div>

              <h2>Atualizar fonte</h2>

              <p>
                Envie uma nova planilha para substituir os dados de <strong>{selected?.name}</strong>.
              </p>

              <SourceFields fileLabel="Nova planilha" file={file} onFile={setFile} days={days} onDays={setDays} />

              <div className="modal-actions">
                <button type="button" className="modal-cancel" onClick={closeModal} disabled={!!busy}>
                  Cancelar
                </button>

                <button type="submit" className="modal-confirm" disabled={!!busy}>
                  {busy === "update" ? "Verificando..." : "Continuar"}
                </button>
              </div>
            </form>
          </div>
        )}

        {modal === "linked" && (
          <div className="modal-overlay">
            <div className="modal-card modal-card-wide">
              <div className="modal-icon">
                <RefreshCcw size={22} />
              </div>

              <h2>Atualizar dashboards vinculados?</h2>

              <p>
                Essa fonte está ligada a <strong>{linked.length}</strong> dashboard{linked.length === 1 ? "" : "s"}. Ao atualizar todos, as análises serão
                refeitas usando o mesmo prompt de cada dashboard.
              </p>

              <div className="linked-dashboard-list">
                {linked.map((dashboard) => (
                  <div key={dashboard.id} className="linked-dashboard-item">
                    <strong>{dashboard.title}</strong>
                    <small>{dashboard.prompt}</small>
                  </div>
                ))}
              </div>

              <div className="modal-actions">
                <button type="button" className="modal-cancel" onClick={() => updateAndRefresh(false)} disabled={!!busy}>
                  {busy === "update" ? "Atualizando fonte..." : "Atualizar só a fonte"}
                </button>

                <button type="button" className="modal-confirm" onClick={() => updateAndRefresh(true)} disabled={!!busy}>
                  {busy === "refresh" ? "Atualizando dashboards..." : "Atualizar tudo"}
                </button>
              </div>

              <button type="button" className="modal-link-button" onClick={closeModal} disabled={!!busy}>
                Cancelar
              </button>
            </div>
          </div>
        )}

        {modal === "delete" && (
          <div className="modal-overlay">
            <div className="modal-card">
              <div className="modal-icon modal-icon-danger">
                <Trash2 size={22} />
              </div>

              <h2>Excluir fonte</h2>

              <p>
                Tem certeza que deseja excluir <strong>{selected?.name}</strong>?
              </p>

              <div className="modal-actions">
                <button type="button" className="modal-cancel" onClick={closeModal} disabled={!!busy}>
                  Cancelar
                </button>

                <button type="button" className="delete-confirm-button" onClick={confirmDelete} disabled={!!busy}>
                  {busy === "delete" ? "Excluindo..." : "Excluir"}
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </AppLayout>
  );
}
