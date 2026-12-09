import { useCallback, useEffect, useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Database, FileSpreadsheet, Play, Plus, RefreshCcw, Server, Trash2, UploadCloud } from "lucide-react";

import Button from "@/components/Button";
import ConfirmDialog from "@/components/ConfirmDialog";
import Loading from "@/components/Loading";
import { Reveal } from "@/components/motion/Reveal";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Textarea } from "@/components/ui/textarea";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";
import {
  createFileDataSource,
  createSqlDataSource,
  deleteDataSource,
  emptyConnection,
  executeSqlDataSource,
  getDataSource,
  getDataSources,
  getLinkedDashboards,
  parseDatabaseUrl,
  replaceDataSourceFile,
  updateDataSource,
  updateSqlDataSource,
  type DatabaseConnection,
} from "../api/dataSources";
import { refreshDashboard } from "../api/dashboards";
import type { Dashboard, DataSource } from "../types";
import { emit } from "../utils/appEvents";
import { errorMessage } from "../utils/errors";

const ROWS_STEP = 25;
const FILE_TYPES = ".csv,.xlsx,.xls,.json,.parquet";

const isDatabase = (source: DataSource) => source.source_type === "database";
const describe = (source: DataSource) => (isDatabase(source) ? "Banco de dados - PostgreSQL" : `Arquivo - ${source.file_name || "Arquivo"}`);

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
    <FieldGroup>
      <Field>
        <FieldLabel>{fileLabel}</FieldLabel>
        <label className="hover:border-primary hover:bg-primary/5 flex cursor-pointer items-center gap-3 rounded-xl border-2 border-dashed p-4 transition-colors">
          <input type="file" accept={FILE_TYPES} onChange={(event) => onFile(event.target.files?.[0] ?? null)} className="sr-only" />
          <UploadCloud className="text-primary size-6 shrink-0" />
          <span className="flex min-w-0 flex-col">
            <strong className="truncate text-sm">{file ? file.name : "Selecionar arquivo"}</strong>
            <small className="text-muted-foreground">CSV, XLSX, XLS, JSON ou Parquet (até 25 MB)</small>
          </span>
        </label>
      </Field>

      <Field>
        <FieldLabel htmlFor="days">Dias de atualização</FieldLabel>
        <Input id="days" type="number" min="1" value={days} onChange={(event) => onDays(event.target.value)} placeholder="Ex: 7 (vazio = manual)" />
        {notice && <FieldDescription>{notice}</FieldDescription>}
      </Field>
    </FieldGroup>
  );
}

interface DatabaseFieldsProps {
  connection: DatabaseConnection;
  onConnection: (connection: DatabaseConnection) => void;
  query: string;
  onQuery: (value: string) => void;
  days: string;
  onDays: (value: string) => void;
}

function DatabaseFields({ connection, onConnection, query, onQuery, days, onDays }: DatabaseFieldsProps) {
  const set = (key: keyof DatabaseConnection) => (event: { target: { value: string } }) => onConnection({ ...connection, [key]: event.target.value });
  const notice = refreshNotice(days);

  return (
    <FieldGroup>
      <div className="grid grid-cols-[1fr_6rem] gap-3">
        <Field>
          <FieldLabel htmlFor="db-host">Host</FieldLabel>
          <Input id="db-host" value={connection.host} onChange={set("host")} placeholder="localhost" />
        </Field>
        <Field>
          <FieldLabel htmlFor="db-port">Porta</FieldLabel>
          <Input id="db-port" value={connection.port} onChange={set("port")} inputMode="numeric" />
        </Field>
      </div>
      <Field>
        <FieldLabel htmlFor="db-name">Banco</FieldLabel>
        <Input id="db-name" value={connection.database} onChange={set("database")} placeholder="meu_banco" />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field>
          <FieldLabel htmlFor="db-user">Usuário</FieldLabel>
          <Input id="db-user" value={connection.username} onChange={set("username")} autoComplete="off" />
        </Field>
        <Field>
          <FieldLabel htmlFor="db-pass">Senha</FieldLabel>
          <Input id="db-pass" type="password" value={connection.password} onChange={set("password")} autoComplete="new-password" />
        </Field>
      </div>
      <Field>
        <FieldLabel htmlFor="db-query">Consulta SQL</FieldLabel>
        <Textarea id="db-query" value={query} onChange={(event) => onQuery(event.target.value)} placeholder="SELECT * FROM vendas" rows={4} className="font-mono text-sm" />
        <FieldDescription>Somente leitura: uma única consulta SELECT (até 50.000 linhas).</FieldDescription>
      </Field>
      <Field>
        <FieldLabel htmlFor="db-days">Dias de atualização</FieldLabel>
        <Input id="db-days" type="number" min="1" value={days} onChange={(event) => onDays(event.target.value)} placeholder="Ex: 7 (vazio = manual)" />
        {notice && <FieldDescription>{notice}</FieldDescription>}
      </Field>
    </FieldGroup>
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
  const [kind, setKind] = useState<"file" | "database">("file");
  const [connection, setConnection] = useState<DatabaseConnection>(emptyConnection);
  const [query, setQuery] = useState("");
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
    setKind("file");
    setConnection(emptyConnection());
    setQuery("");
    setLinked([]);
  }

  const connectionReady = connection.host.trim() && connection.database.trim() && connection.username.trim() && query.trim();

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return toast.error("Digite um nome para a fonte.");
    if (kind === "file" && !file) return toast.error("Selecione um arquivo.");
    if (kind === "database" && !connectionReady) return toast.error("Preencha host, banco, usuário e a consulta SQL.");

    setBusy("create");
    try {
      const interval = parseDays(days);
      let source: DataSource;
      if (kind === "database") {
        source = await createSqlDataSource(name.trim(), { connection, query: query.trim(), refreshIntervalDays: interval });
      } else {
        source = await createFileDataSource(name.trim(), file as File);
        if (interval) source = { ...source, ...(await updateDataSource(source.id, { refresh_interval_days: interval })) };
      }

      setDataSources((prev) => [source, ...prev]);
      setModal(null);
      setName("");
      setFile(null);
      setDays("");
      setKind("file");
      setConnection(emptyConnection());
      setQuery("");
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
    if (isDatabase(selected)) {
      setConnection(parseDatabaseUrl(selected.connection_config.database_url));
      setQuery(selected.sql_query ?? "");
    }
    setModal("update");
  }

  /** The new file (if any) replaces the data; the interval changes on its own. */
  async function saveSource(): Promise<DataSource | null> {
    if (!selected) return null;
    if (isDatabase(selected)) return updateSqlDataSource(selected.id, { connection, query: query.trim(), refreshIntervalDays: parseDays(days) });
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
    const database = isDatabase(selected);
    if (database && !connectionReady) return toast.error("Preencha host, banco, usuário e a consulta SQL.");
    if (!database && !file && parseDays(days) === selected.refresh_interval_days) return toast.error("Nada para atualizar.");

    setBusy("update");
    try {
      // new data only matters to dashboards when the file changed (a database source is always read again)
      const dashboards = file || database ? await getLinkedDashboards(selected.id) : [];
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

  /** Reads the database again with the saved query and replaces the data of the source. */
  async function runQuery() {
    if (!selected) return;
    setBusy("run");
    try {
      const source = await executeSqlDataSource(selected.id);
      setDataSources((prev) => prev.map((item) => (item.id === source.id ? { ...item, ...source, file_data: undefined } : item)));
      await open(source.id);
      toast.success("Consulta executada e dados atualizados.");
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao executar a consulta."));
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
    <div className="mx-auto flex max-w-7xl flex-col gap-5">
      <Reveal>
        <Card className="glass relative overflow-hidden">
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-cyan-400/10 to-transparent" />
          <CardHeader className="relative flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-col gap-1.5">
              <Badge variant="secondary" className="w-fit gap-1.5">
                <Database /> Fontes de Dados
              </Badge>
              <CardTitle className="text-2xl sm:text-3xl">Gerencie suas fontes de dados</CardTitle>
              <CardDescription>Adicione planilhas ou consultas SQL, atualize as fontes existentes e reutilize as mesmas fontes em vários dashboards.</CardDescription>
            </div>
            <div className="flex gap-2">
              <Button variant="outline" onClick={openUpdate} disabled={!selected}>
                <RefreshCcw data-icon="inline-start" /> Atualizar
              </Button>
              <Button onClick={() => setModal("create")}>
                <Plus data-icon="inline-start" /> Adicionar fonte
              </Button>
            </div>
          </CardHeader>
        </Card>
      </Reveal>

      {error && <p className="text-destructive text-sm">{error}</p>}

      <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
        <Reveal delay={0.1}>
          <Card className="glass lg:sticky lg:top-20">
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle>Suas fontes</CardTitle>
              <Badge variant="secondary">{dataSources.length}</Badge>
            </CardHeader>
            <CardContent>
              <ScrollArea className="max-h-72 lg:max-h-[60svh]">
                <div className="flex flex-col gap-2 pr-2">
                  {loadingList ? (
                    <Loading compact label="Carregando fontes" />
                  ) : dataSources.length === 0 ? (
                    <p className="text-muted-foreground py-4 text-center text-sm">Nenhuma fonte cadastrada ainda.</p>
                  ) : (
                    dataSources.map((source) => (
                      <button
                        key={source.id}
                        type="button"
                        onClick={() => open(source.id)}
                        className={cn("hover:bg-accent flex items-center gap-3 rounded-xl border p-3 text-left transition-all hover:translate-x-0.5", selected?.id === source.id && "border-primary bg-primary/10 ring-primary/30 ring-2")}
                      >
                        {isDatabase(source) ? <Server className="text-primary size-5 shrink-0" /> : <FileSpreadsheet className="text-primary size-5 shrink-0" />}
                        <span className="flex min-w-0 flex-col">
                          <strong className="truncate text-sm">{source.name}</strong>
                          <small className="text-muted-foreground truncate">{describe(source)}</small>
                        </span>
                      </button>
                    ))
                  )}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </Reveal>

        <Reveal delay={0.15}>
          {!selected ? (
            <Empty className="glass h-full min-h-72">
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <Database />
                </EmptyMedia>
                <EmptyTitle>Selecione uma fonte</EmptyTitle>
                <EmptyDescription>Escolha uma fonte na lista ou adicione uma nova planilha para começar.</EmptyDescription>
              </EmptyHeader>
            </Empty>
          ) : (
            <div className="flex min-w-0 flex-col gap-5">
              <Card className="glass">
                <CardHeader className="flex-row items-start justify-between gap-3">
                  <div className="min-w-0">
                    <CardTitle className="truncate text-xl">{selected.name}</CardTitle>
                    <CardDescription>{describe(selected)}</CardDescription>
                  </div>
                  <div className="flex gap-2">
                    {isDatabase(selected) && (
                      <Button variant="outline" size="sm" onClick={runQuery} loading={busy === "run"} disabled={!!busy}>
                        <Play data-icon="inline-start" /> {busy === "run" ? "Executando..." : "Executar consulta"}
                      </Button>
                    )}
                    <Button variant="destructive" size="sm" onClick={() => setModal("delete")}>
                      <Trash2 data-icon="inline-start" /> Excluir
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                  {[
                    ["Linhas", selected.row_count || 0],
                    ["Colunas", selected.column_count || 0],
                    [isDatabase(selected) ? "Tipo" : "Arquivo", isDatabase(selected) ? "PostgreSQL" : selected.file_name || "Arquivo"],
                    ["Atualização", selected.refresh_interval_days ? `${selected.refresh_interval_days} dia${selected.refresh_interval_days === 1 ? "" : "s"}` : "Manual"],
                  ].map(([label, value]) => (
                    <div key={label} className="bg-muted/50 flex min-w-0 flex-col rounded-xl p-3">
                      <span className="text-muted-foreground text-xs">{label}</span>
                      <strong className="truncate text-lg">{value}</strong>
                    </div>
                  ))}
                </CardContent>
              </Card>

              {isDatabase(selected) && selected.sql_query && (
                <Card className="glass">
                  <CardHeader>
                    <CardTitle>Consulta SQL salva</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <pre className="bg-muted/50 max-h-48 overflow-auto rounded-lg p-3 font-mono text-sm whitespace-pre-wrap">{selected.sql_query}</pre>
                  </CardContent>
                </Card>
              )}

              <Card className="glass">
                <CardHeader className="flex-row items-center justify-between gap-2">
                  <CardTitle>Prévia dos dados</CardTitle>
                  <span className="text-muted-foreground text-xs">
                    {previewRows.length} de {allRows.length} linhas
                  </span>
                </CardHeader>
                <CardContent>
                  {previewRows.length === 0 ? (
                    <p className="text-muted-foreground text-sm">Nenhum dado disponível para visualização.</p>
                  ) : (
                    <>
                      <div className="max-h-[50svh] overflow-auto rounded-lg border">
                        <Table>
                          <TableHeader className="bg-muted/60 sticky top-0">
                            <TableRow>
                              {previewColumns.map((column) => (
                                <TableHead key={column}>{column}</TableHead>
                              ))}
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {previewRows.map((row, index) => (
                              <TableRow key={index}>
                                {previewColumns.map((column) => (
                                  <TableCell key={column} className="max-w-56 truncate">
                                    {row[column] === null || row[column] === undefined ? "-" : String(row[column])}
                                  </TableCell>
                                ))}
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>

                      {previewRows.length < allRows.length && (
                        <div className="mt-3 flex justify-center">
                          <Button variant="outline" size="sm" onClick={() => setVisibleRows((current) => current + ROWS_STEP)}>
                            Ver mais
                          </Button>
                        </div>
                      )}
                    </>
                  )}
                </CardContent>
              </Card>
            </div>
          )}
        </Reveal>
      </div>

      <Dialog open={modal === "create"} onOpenChange={(open) => !open && closeModal()}>
        <DialogContent className="sm:max-w-lg">
          <form onSubmit={handleCreate} className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>Adicionar fonte</DialogTitle>
              <DialogDescription>Envie um arquivo (CSV, XLSX, JSON ou Parquet) ou conecte um banco PostgreSQL.</DialogDescription>
            </DialogHeader>
            <ToggleGroup type="single" variant="outline" value={kind} onValueChange={(value) => value && setKind(value as "file" | "database")} className="w-full">
              <ToggleGroupItem value="file" className="flex-1 gap-2">
                <FileSpreadsheet /> Arquivo
              </ToggleGroupItem>
              <ToggleGroupItem value="database" className="flex-1 gap-2">
                <Server /> Banco de dados
              </ToggleGroupItem>
            </ToggleGroup>
            <Field>
              <FieldLabel htmlFor="source-name">Nome da fonte</FieldLabel>
              <Input id="source-name" value={name} onChange={(event) => setName(event.target.value)} placeholder="Ex: Marketing 2026" autoFocus />
            </Field>
            {kind === "file" ? (
              <SourceFields fileLabel="Arquivo" file={file} onFile={setFile} days={days} onDays={setDays} />
            ) : (
              <DatabaseFields connection={connection} onConnection={setConnection} query={query} onQuery={setQuery} days={days} onDays={setDays} />
            )}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={closeModal} disabled={!!busy}>
                Cancelar
              </Button>
              <Button type="submit" loading={busy === "create"}>
                {busy === "create" ? "Salvando..." : "Salvar fonte"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={modal === "update"} onOpenChange={(open) => !open && closeModal()}>
        <DialogContent className="sm:max-w-lg">
          <form onSubmit={handleUpdate} className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>Atualizar fonte</DialogTitle>
              <DialogDescription>
                {selected && isDatabase(selected) ? "Altere a conexão ou a consulta de " : "Envie uma nova planilha para substituir os dados de "}
                <strong>{selected?.name}</strong>.
              </DialogDescription>
            </DialogHeader>
            {selected && isDatabase(selected) ? (
              <DatabaseFields connection={connection} onConnection={setConnection} query={query} onQuery={setQuery} days={days} onDays={setDays} />
            ) : (
              <SourceFields fileLabel="Nova planilha" file={file} onFile={setFile} days={days} onDays={setDays} />
            )}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={closeModal} disabled={!!busy}>
                Cancelar
              </Button>
              <Button type="submit" loading={busy === "update"}>
                {busy === "update" ? "Verificando..." : "Continuar"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={modal === "linked"} onOpenChange={(open) => !open && closeModal()}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Atualizar dashboards vinculados?</DialogTitle>
            <DialogDescription>
              Essa fonte está ligada a <strong>{linked.length}</strong> dashboard{linked.length === 1 ? "" : "s"}. Ao atualizar todos, as análises serão refeitas com o mesmo prompt de cada um.
            </DialogDescription>
          </DialogHeader>
          <ScrollArea className="max-h-48">
            <div className="flex flex-col gap-2">
              {linked.map((dashboard) => (
                <div key={dashboard.id} className="flex flex-col rounded-lg border p-3">
                  <strong className="text-sm">{dashboard.title}</strong>
                  <small className="text-muted-foreground line-clamp-2">{dashboard.prompt}</small>
                </div>
              ))}
            </div>
          </ScrollArea>
          <DialogFooter className="flex-col gap-2 sm:flex-row">
            <Button variant="ghost" onClick={closeModal} disabled={!!busy}>
              Cancelar
            </Button>
            <Button variant="outline" onClick={() => updateAndRefresh(false)} loading={busy === "update"} disabled={!!busy}>
              Atualizar só a fonte
            </Button>
            <Button onClick={() => updateAndRefresh(true)} loading={busy === "refresh"} disabled={!!busy}>
              {busy === "refresh" ? "Atualizando dashboards..." : "Atualizar tudo"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={modal === "delete"}
        title="Excluir fonte"
        description={<>Tem certeza que deseja excluir <strong>{selected?.name}</strong>?</>}
        confirmLabel="Excluir"
        destructive
        loading={busy === "delete"}
        onConfirm={confirmDelete}
        onCancel={closeModal}
      />
    </div>
  );
}
