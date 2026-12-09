import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { toast } from "sonner";
import { BarChart3, Ban, Bell, ChevronLeft, ChevronRight, Database, Eye, LayoutDashboard, MessageSquare, MoreHorizontal, Pencil, RotateCcw, Search, ShieldCheck, Trash2, UserCog, Users, UsersRound } from "lucide-react";

import Button from "@/components/Button";
import ConfirmDialog from "@/components/ConfirmDialog";
import CountUp from "@/components/motion/CountUp";
import { Reveal, stagger } from "@/components/motion/Reveal";
import ProfileAvatar from "@/components/ProfileAvatar";
import { Badge } from "@/components/ui/badge";
import { Button as UiButton } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { InputGroup, InputGroupAddon, InputGroupInput } from "@/components/ui/input-group";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";

import { banUser, sendNotification, deleteAdminDashboard, deleteAdminUser, getAdminDashboards, getAdminStats, getAdminUser, getAdminUsers, renameAdminDashboard, unbanUser, updateAdminUser, type Page } from "../api/admin";
import { useAuth } from "../auth/AuthContext";
import { ROLE_LABEL, type AdminDashboardRow, type AdminStats, type AdminUserRow, type Role } from "../types";
import { errorMessage } from "../utils/errors";

const PAGE_SIZE = 12;

const formatDate = (iso: string) => new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "short", year: "numeric" });

/** The search box waits for a pause in the typing before asking the server. */
function useDebounced<T>(value: T, delay = 350): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timeout = window.setTimeout(() => setDebounced(value), delay);
    return () => window.clearTimeout(timeout);
  }, [value, delay]);
  return debounced;
}

function Pager({ page, total, onChange }: { page: number; total: number; onChange: (page: number) => void }) {
  const first = total === 0 ? 0 : page * PAGE_SIZE + 1;
  const last = Math.min(total, (page + 1) * PAGE_SIZE);
  return (
    <div className="flex items-center justify-between gap-3 pt-2 text-sm">
      <span className="text-muted-foreground">
        {first}–{last} de {total}
      </span>
      <div className="flex gap-1">
        <UiButton variant="outline" size="icon-sm" disabled={page === 0} onClick={() => onChange(page - 1)} aria-label="Página anterior">
          <ChevronLeft />
        </UiButton>
        <UiButton variant="outline" size="icon-sm" disabled={last >= total} onClick={() => onChange(page + 1)} aria-label="Próxima página">
          <ChevronRight />
        </UiButton>
      </div>
    </div>
  );
}

const STATS: { key: keyof AdminStats; label: string; icon: typeof Users; tone: string }[] = [
  { key: "users", label: "Usuários", icon: Users, tone: "from-chart-1/25" },
  { key: "owners", label: "Donos", icon: ShieldCheck, tone: "from-chart-1/25" },
  { key: "admins", label: "Administradores", icon: ShieldCheck, tone: "from-chart-2/25" },
  { key: "banned", label: "Banidos", icon: Ban, tone: "from-chart-5/25" },
  { key: "dashboards", label: "Dashboards", icon: LayoutDashboard, tone: "from-chart-3/25" },
  { key: "charts", label: "Gráficos", icon: BarChart3, tone: "from-chart-4/25" },
  { key: "data_sources", label: "Fontes de dados", icon: Database, tone: "from-chart-2/25" },
  { key: "conversations", label: "Conversas", icon: MessageSquare, tone: "from-chart-1/25" },
  { key: "messages", label: "Mensagens", icon: MessageSquare, tone: "from-chart-3/25" },
  { key: "collaborations", label: "Colaborações", icon: UsersRound, tone: "from-chart-4/25" },
];

function Overview({ stats }: { stats: AdminStats | null }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-3">
      {STATS.map((item, index) => (
        <Reveal key={item.key} delay={stagger(index, 0.05)}>
          <Card className={`glass glass-hover relative overflow-hidden bg-gradient-to-br ${item.tone} to-transparent`}>
            <CardContent className="flex items-center gap-4">
              <span className="bg-background/70 text-primary grid size-11 shrink-0 place-items-center rounded-xl">
                <item.icon className="size-5" />
              </span>
              <span className="flex flex-col">
                <small className="text-muted-foreground">{item.label}</small>
                <strong className="text-2xl tabular-nums">{stats ? <CountUp value={stats[item.key]} /> : <Skeleton className="h-7 w-12" />}</strong>
              </span>
            </CardContent>
          </Card>
        </Reveal>
      ))}
    </div>
  );
}

type UserAction = { kind: "role" | "delete"; user: AdminUserRow } | null;

function UsersPanel({ me, onShowDashboards, onChanged }: { me: number; onShowDashboards: (user: AdminUserRow) => void; onChanged: () => void }) {
  const [search, setSearch] = useState("");
  const debounced = useDebounced(search);
  const [role, setRole] = useState<Role | "all">("all");
  const [state, setState] = useState<"all" | "active" | "banned">("all");
  const [page, setPage] = useState(0);
  const [data, setData] = useState<Page<AdminUserRow> | null>(null);
  const [loading, setLoading] = useState(true);

  const [action, setAction] = useState<UserAction>(null);
  const [acting, setActing] = useState(false);
  const [banTarget, setBanTarget] = useState<AdminUserRow | null>(null);
  const [reason, setReason] = useState("");
  const [detail, setDetail] = useState<AdminUserRow | null>(null);
  const [notifyTargets, setNotifyTargets] = useState<AdminUserRow[] | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await getAdminUsers({ search: debounced, role: role === "all" ? "" : role, banned: state === "all" ? null : state === "banned", limit: PAGE_SIZE, offset: page * PAGE_SIZE }));
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao carregar os usuários."));
    } finally {
      setLoading(false);
    }
  }, [debounced, role, state, page]);

  useEffect(() => {
    void load();
  }, [load]);

  // a new filter starts again from the first page
  useEffect(() => setPage(0), [debounced, role, state]);

  async function run(task: () => Promise<unknown>, done: string) {
    setActing(true);
    try {
      await task();
      toast.success(done);
      await load();
      onChanged();
    } catch (err) {
      toast.error(errorMessage(err, "Não foi possível concluir a ação."));
    } finally {
      setActing(false);
    }
  }

  async function confirmAction() {
    if (!action) return;
    const { kind, user } = action;
    await run(
      () => (kind === "delete" ? deleteAdminUser(user.user_id) : updateAdminUser(user.user_id, { role: user.role === "admin" ? "user" : "admin" })),
      kind === "delete" ? "Usuário excluído." : user.role === "admin" ? "Agora é um usuário comum." : "Agora é administrador.",
    );
    setAction(null);
  }

  async function confirmBan() {
    if (!banTarget) return;
    await run(() => banUser(banTarget.user_id, reason), "Usuário banido.");
    setBanTarget(null);
    setReason("");
  }

  async function openDetail(user: AdminUserRow) {
    setDetail(user);
    try {
      setDetail(await getAdminUser(user.user_id));
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao carregar os detalhes."));
    }
  }

  const users = data?.items ?? [];

  return (
    <Card className="glass">
      <CardHeader>
        <CardTitle>Usuários</CardTitle>
        <CardDescription>Veja as contas, envie avisos e gerencie quem está abaixo do seu cargo.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <InputGroup className="w-full sm:max-w-xs">
            <InputGroupAddon>
              <Search />
            </InputGroupAddon>
            <InputGroupInput value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Nome, @usuário ou e-mail" aria-label="Buscar usuários" />
          </InputGroup>

          <UiButton variant="outline" className="sm:ml-auto" onClick={() => setNotifyTargets([])}>
            <Bell data-icon="inline-start" /> Aviso para todos
          </UiButton>

          <Select value={role} onValueChange={(value) => setRole(value as Role | "all")}>
            <SelectTrigger className="w-40" aria-label="Filtrar por cargo">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                <SelectItem value="all">Todos os cargos</SelectItem>
                <SelectItem value="user">Usuários</SelectItem>
                <SelectItem value="admin">Administradores</SelectItem>
                <SelectItem value="owner">Donos</SelectItem>
              </SelectGroup>
            </SelectContent>
          </Select>

          <Select value={state} onValueChange={(value) => setState(value as "all" | "active" | "banned")}>
            <SelectTrigger className="w-40" aria-label="Filtrar por situação">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                <SelectItem value="all">Qualquer situação</SelectItem>
                <SelectItem value="active">Ativos</SelectItem>
                <SelectItem value="banned">Banidos</SelectItem>
              </SelectGroup>
            </SelectContent>
          </Select>
        </div>

        {loading && !data ? (
          <div className="flex flex-col gap-2">
            {Array.from({ length: 5 }, (_, index) => (
              <Skeleton key={index} className="h-12 w-full" />
            ))}
          </div>
        ) : users.length === 0 ? (
          <Empty className="p-6">
            <EmptyHeader>
              <EmptyTitle>Nenhum usuário encontrado</EmptyTitle>
              <EmptyDescription>Tente outra busca ou mude os filtros.</EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : (
          <div className={loading ? "opacity-60 transition-opacity" : "transition-opacity"}>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Usuário</TableHead>
                  <TableHead className="hidden md:table-cell">E-mail</TableHead>
                  <TableHead>Cargo</TableHead>
                  <TableHead>Situação</TableHead>
                  <TableHead className="hidden lg:table-cell">Criado em</TableHead>
                  <TableHead className="w-10" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {users.map((user) => {
                  const itsMe = user.user_id === me;
                  return (
                    <TableRow key={user.user_id}>
                      <TableCell>
                        <div className="flex items-center gap-3">
                          <ProfileAvatar name={user.name} size="medium" />
                          <span className="flex min-w-0 flex-col">
                            <strong className="truncate text-sm">
                              {user.name} {itsMe && <span className="text-muted-foreground font-normal">(você)</span>}
                            </strong>
                            <small className="text-muted-foreground">@{user.username}</small>
                          </span>
                        </div>
                      </TableCell>
                      <TableCell className="text-muted-foreground hidden md:table-cell">{user.email}</TableCell>
                      <TableCell>
                        <Badge variant={user.role === "user" ? "secondary" : "default"}>{ROLE_LABEL[user.role]}</Badge>
                      </TableCell>
                      <TableCell>
                        <Badge variant={user.banned ? "destructive" : "outline"}>{user.banned ? "Banido" : "Ativo"}</Badge>
                      </TableCell>
                      <TableCell className="text-muted-foreground hidden lg:table-cell">{formatDate(user.created_at)}</TableCell>
                      <TableCell>
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <UiButton variant="ghost" size="icon-sm" aria-label={`Ações para ${user.username}`}>
                              <MoreHorizontal />
                            </UiButton>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end">
                            <DropdownMenuGroup>
                              <DropdownMenuItem onSelect={() => void openDetail(user)}>
                                <Eye /> Ver detalhes
                              </DropdownMenuItem>
                              <DropdownMenuItem onSelect={() => onShowDashboards(user)}>
                                <LayoutDashboard /> Ver dashboards
                              </DropdownMenuItem>
                            </DropdownMenuGroup>
                            <DropdownMenuGroup>
                              <DropdownMenuItem disabled={itsMe} onSelect={() => setNotifyTargets([user])}>
                                <Bell /> Enviar aviso
                              </DropdownMenuItem>
                            </DropdownMenuGroup>
                            {user.manageable && (
                              <>
                                <DropdownMenuSeparator />
                                <DropdownMenuGroup>
                                  {user.can_change_role && user.role !== "owner" && (
                                    <DropdownMenuItem onSelect={() => setAction({ kind: "role", user })}>
                                      <UserCog /> {user.role === "admin" ? "Tornar usuário comum" : "Tornar administrador"}
                                    </DropdownMenuItem>
                                  )}
                                  {user.banned ? (
                                    <DropdownMenuItem onSelect={() => void run(() => unbanUser(user.user_id), "Usuário desbanido.")}>
                                      <RotateCcw /> Desbanir
                                    </DropdownMenuItem>
                                  ) : (
                                    <DropdownMenuItem onSelect={() => setBanTarget(user)}>
                                      <Ban /> Banir
                                    </DropdownMenuItem>
                                  )}
                                  <DropdownMenuItem variant="destructive" onSelect={() => setAction({ kind: "delete", user })}>
                                    <Trash2 /> Excluir conta
                                  </DropdownMenuItem>
                                </DropdownMenuGroup>
                              </>
                            )}
                          </DropdownMenuContent>
                        </DropdownMenu>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </div>
        )}

        <Pager page={page} total={data?.total ?? 0} onChange={setPage} />
      </CardContent>

      <ConfirmDialog
        open={action !== null}
        title={action?.kind === "delete" ? "Excluir conta" : action?.user.role === "admin" ? "Remover administrador" : "Tornar administrador"}
        description={
          action?.kind === "delete"
            ? `Isso apaga @${action.user.username} e tudo o que ela tem (dashboards, fontes e conversas). Não dá para desfazer.`
            : action?.user.role === "admin"
              ? `@${action?.user.username} perde o acesso a este painel.`
              : `@${action?.user.username} poderá ver e gerenciar todos os usuários e dashboards.`
        }
        confirmLabel={action?.kind === "delete" ? "Excluir" : "Confirmar"}
        destructive={action?.kind === "delete"}
        loading={acting}
        onConfirm={() => void confirmAction()}
        onCancel={() => setAction(null)}
      />

      <Dialog open={banTarget !== null} onOpenChange={(open) => !open && !acting && setBanTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Banir @{banTarget?.username}</DialogTitle>
            <DialogDescription>A pessoa perde o acesso na hora, mesmo se estiver logada. Você pode desbanir quando quiser.</DialogDescription>
          </DialogHeader>
          <Field>
            <FieldLabel htmlFor="ban-reason">Motivo (aparece para ela ao tentar entrar)</FieldLabel>
            <Textarea id="ban-reason" value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} placeholder="Ex: uso indevido da plataforma" />
          </Field>
          <DialogFooter>
            <UiButton variant="outline" onClick={() => setBanTarget(null)} disabled={acting}>
              Cancelar
            </UiButton>
            <Button variant="destructive" loading={acting} onClick={() => void confirmBan()}>
              <Ban data-icon="inline-start" /> Banir
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <NotifyDialog targets={notifyTargets} onClose={() => setNotifyTargets(null)} />

      <Dialog open={detail !== null} onOpenChange={(open) => !open && setDetail(null)}>
        <DialogContent>
          {detail && (
            <>
              <DialogHeader>
                <DialogTitle className="flex items-center gap-3">
                  <ProfileAvatar name={detail.name} size="large" />
                  <span className="flex flex-col">
                    {detail.name}
                    <small className="text-muted-foreground font-normal">@{detail.username}</small>
                  </span>
                </DialogTitle>
                <DialogDescription>{detail.email}</DialogDescription>
              </DialogHeader>
              <div className="grid grid-cols-2 gap-2 text-sm">
                <Info label="Cargo" value={ROLE_LABEL[detail.role]} />
                <Info label="Situação" value={detail.banned ? "Banido" : "Ativo"} />
                <Info label="Criado em" value={formatDate(detail.created_at)} />
                <Info label="Entrada" value={detail.password_set ? "E-mail e senha" : "Google"} />
                <Info label="Verificação em 2 etapas" value={detail.auth2 ? "Ativada" : "Desativada"} />
                <Info label="Idade" value={detail.age > 0 ? String(detail.age) : "Não informada"} />
                <Info label="Dashboards" value={detail.counts ? String(detail.counts.dashboards) : "…"} />
                <Info label="Fontes de dados" value={detail.counts ? String(detail.counts.data_sources) : "…"} />
                <Info label="Conversas" value={detail.counts ? String(detail.counts.conversations) : "…"} />
                <Info label="Mensagens" value={detail.counts ? String(detail.counts.messages) : "…"} />
              </div>
              {detail.banned && <p className="bg-destructive/10 text-destructive rounded-lg p-3 text-sm">Motivo do banimento: {detail.banned_reason || "não informado"}</p>}
            </>
          )}
        </DialogContent>
      </Dialog>
    </Card>
  );
}

/** Writes a notice for the chosen users (targets = []) means everyone. */
function NotifyDialog({ targets, onClose }: { targets: AdminUserRow[] | null; onClose: () => void }) {
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const everyone = targets !== null && targets.length === 0;

  async function send() {
    if (!targets || !message.trim()) return;
    setSending(true);
    try {
      const { sent } = await sendNotification(message.trim(), everyone ? { everyone: true } : { userIds: targets.map((target) => target.user_id) });
      toast.success(sent === 1 ? "Aviso enviado para 1 pessoa." : `Aviso enviado para ${sent} pessoas.`);
      setMessage("");
      onClose();
    } catch (err) {
      toast.error(errorMessage(err, "Não foi possível enviar o aviso."));
    } finally {
      setSending(false);
    }
  }

  return (
    <Dialog open={targets !== null} onOpenChange={(open) => !open && !sending && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{everyone ? "Aviso para todos" : `Aviso para @${targets?.[0]?.username}`}</DialogTitle>
          <DialogDescription>A mensagem aparece nas notificações, com o seu nome.</DialogDescription>
        </DialogHeader>
        <Field>
          <FieldLabel htmlFor="notice-text">Mensagem</FieldLabel>
          <Textarea id="notice-text" value={message} onChange={(event) => setMessage(event.target.value)} maxLength={1000} placeholder="Escreva o aviso" />
        </Field>
        <DialogFooter>
          <UiButton variant="outline" onClick={onClose} disabled={sending}>
            Cancelar
          </UiButton>
          <Button loading={sending} disabled={!message.trim()} onClick={() => void send()}>
            <Bell data-icon="inline-start" /> Enviar
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-muted/50 flex flex-col rounded-lg p-2.5">
      <small className="text-muted-foreground">{label}</small>
      <strong>{value}</strong>
    </div>
  );
}

function DashboardsPanel({ owner, onClearOwner, onChanged }: { owner: AdminUserRow | null; onClearOwner: () => void; onChanged: () => void }) {
  const [search, setSearch] = useState("");
  const debounced = useDebounced(search);
  const [page, setPage] = useState(0);
  const [data, setData] = useState<Page<AdminDashboardRow> | null>(null);
  const [loading, setLoading] = useState(true);

  const [renaming, setRenaming] = useState<AdminDashboardRow | null>(null);
  const [title, setTitle] = useState("");
  const [deleting, setDeleting] = useState<AdminDashboardRow | null>(null);
  const [acting, setActing] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await getAdminDashboards({ search: debounced, userId: owner?.user_id ?? null, limit: PAGE_SIZE, offset: page * PAGE_SIZE }));
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao carregar os dashboards."));
    } finally {
      setLoading(false);
    }
  }, [debounced, owner, page]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => setPage(0), [debounced, owner]);

  async function run(task: () => Promise<unknown>, done: string) {
    setActing(true);
    try {
      await task();
      toast.success(done);
      await load();
      onChanged();
    } catch (err) {
      toast.error(errorMessage(err, "Não foi possível concluir a ação."));
    } finally {
      setActing(false);
    }
  }

  const items = data?.items ?? [];

  return (
    <Card className="glass">
      <CardHeader>
        <CardTitle>Dashboards</CardTitle>
        <CardDescription>Todos os dashboards da plataforma. Renomeie ou exclua os que precisarem.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <InputGroup className="w-full sm:max-w-xs">
            <InputGroupAddon>
              <Search />
            </InputGroupAddon>
            <InputGroupInput value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Título ou @dono" aria-label="Buscar dashboards" />
          </InputGroup>
          {owner && (
            <Badge variant="secondary" className="gap-1.5 py-1.5">
              Dono: @{owner.username}
              <button type="button" onClick={onClearOwner} className="hover:text-destructive" aria-label="Remover filtro de dono">
                ×
              </button>
            </Badge>
          )}
        </div>

        {loading && !data ? (
          <div className="flex flex-col gap-2">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="h-12 w-full" />
            ))}
          </div>
        ) : items.length === 0 ? (
          <Empty className="p-6">
            <EmptyHeader>
              <EmptyTitle>Nenhum dashboard encontrado</EmptyTitle>
              <EmptyDescription>Tente outra busca.</EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : (
          <div className={loading ? "opacity-60 transition-opacity" : "transition-opacity"}>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Dashboard</TableHead>
                  <TableHead>Dono</TableHead>
                  <TableHead className="hidden sm:table-cell">Gráficos</TableHead>
                  <TableHead className="hidden lg:table-cell">Atualizado</TableHead>
                  <TableHead className="w-24 text-right">Ações</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.map((dashboard) => (
                  <TableRow key={dashboard.id}>
                    <TableCell>
                      <span className="flex min-w-0 flex-col">
                        <strong className="max-w-64 truncate text-sm">{dashboard.title}</strong>
                        {dashboard.is_outdated && <small className="text-muted-foreground">Dados desatualizados</small>}
                      </span>
                    </TableCell>
                    <TableCell className="text-muted-foreground">@{dashboard.owner_username}</TableCell>
                    <TableCell className="hidden sm:table-cell">
                      <Badge variant="secondary">{dashboard.charts}</Badge>
                    </TableCell>
                    <TableCell className="text-muted-foreground hidden lg:table-cell">{formatDate(dashboard.updated_at)}</TableCell>
                    <TableCell>
                      <div className="flex justify-end gap-1">
                        {dashboard.manageable && <UiButton
                          variant="ghost"
                          size="icon-sm"
                          onClick={() => {
                            setRenaming(dashboard);
                            setTitle(dashboard.title);
                          }}
                          aria-label={`Renomear ${dashboard.title}`}
                        >
                          <Pencil />
                        </UiButton>}
                        {dashboard.manageable && <UiButton variant="ghost" size="icon-sm" className="text-destructive" onClick={() => setDeleting(dashboard)} aria-label={`Excluir ${dashboard.title}`}>
                          <Trash2 />
                        </UiButton>}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}

        <Pager page={page} total={data?.total ?? 0} onChange={setPage} />
      </CardContent>

      <Dialog open={renaming !== null} onOpenChange={(open) => !open && !acting && setRenaming(null)}>
        <DialogContent>
          <form
            className="flex flex-col gap-4"
            onSubmit={async (event) => {
              event.preventDefault();
              if (!renaming || !title.trim()) return;
              await run(() => renameAdminDashboard(renaming.id, title.trim()), "Dashboard renomeado.");
              setRenaming(null);
            }}
          >
            <DialogHeader>
              <DialogTitle>Renomear dashboard</DialogTitle>
              <DialogDescription>De @{renaming?.owner_username}.</DialogDescription>
            </DialogHeader>
            <Field>
              <FieldLabel htmlFor="dash-title">Título</FieldLabel>
              <Input id="dash-title" value={title} onChange={(event) => setTitle(event.target.value)} maxLength={300} autoFocus />
            </Field>
            <DialogFooter>
              <UiButton type="button" variant="outline" onClick={() => setRenaming(null)} disabled={acting}>
                Cancelar
              </UiButton>
              <Button type="submit" loading={acting} disabled={!title.trim()}>
                Salvar
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={deleting !== null}
        title="Excluir dashboard"
        description={`"${deleting?.title}" de @${deleting?.owner_username} será apagado junto com os gráficos. Não dá para desfazer.`}
        confirmLabel="Excluir"
        destructive
        loading={acting}
        onConfirm={async () => {
          if (!deleting) return;
          await run(() => deleteAdminDashboard(deleting.id), "Dashboard excluído.");
          setDeleting(null);
        }}
        onCancel={() => setDeleting(null)}
      />
    </Card>
  );
}

export default function Admin() {
  const { user } = useAuth();
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [tab, setTab] = useState("overview");
  const [owner, setOwner] = useState<AdminUserRow | null>(null);

  const loadStats = useCallback(() => {
    getAdminStats()
      .then(setStats)
      .catch((err) => toast.error(errorMessage(err, "Erro ao carregar os números.")));
  }, []);

  useEffect(() => {
    if (user && (user.role === "admin" || user.role === "owner")) loadStats();
  }, [user, loadStats]);

  // the menu hides this page from everyone else, and the server refuses it anyway
  if (!user || (user.role !== "admin" && user.role !== "owner")) return <Navigate to="/home" replace />;

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <Reveal>
        <Card className="glass gradient-border relative overflow-hidden">
          <div className="from-primary/15 pointer-events-none absolute inset-0 bg-gradient-to-r to-transparent" />
          <CardHeader className="relative">
            <Badge variant="secondary" className="w-fit gap-1.5">
              <ShieldCheck /> Administração
            </Badge>
            <CardTitle className="text-2xl sm:text-3xl">Painel de administração</CardTitle>
            <CardDescription>{user.role === "owner" ? "Você é o dono: gerencia administradores, usuários e dashboards." : "Você gerencia os usuários comuns e seus dashboards."}</CardDescription>
          </CardHeader>
        </Card>
      </Reveal>

      <Reveal delay={0.1}>
        <Tabs value={tab} onValueChange={setTab} className="gap-4">
          <TabsList className="w-full sm:w-fit">
            <TabsTrigger value="overview">Visão geral</TabsTrigger>
            <TabsTrigger value="users">Usuários</TabsTrigger>
            <TabsTrigger value="dashboards">Dashboards</TabsTrigger>
          </TabsList>

          <TabsContent value="overview">
            <Overview stats={stats} />
          </TabsContent>
          <TabsContent value="users">
            <UsersPanel
              me={user.user_id}
              onChanged={loadStats}
              onShowDashboards={(selected) => {
                setOwner(selected);
                setTab("dashboards");
              }}
            />
          </TabsContent>
          <TabsContent value="dashboards">
            <DashboardsPanel owner={owner} onClearOwner={() => setOwner(null)} onChanged={loadStats} />
          </TabsContent>
        </Tabs>
      </Reveal>
    </div>
  );
}
