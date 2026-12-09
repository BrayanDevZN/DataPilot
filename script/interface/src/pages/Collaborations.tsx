import { useCallback, useEffect, useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Check, Search, Share2, Trash2, UsersRound, X } from "lucide-react";

import Button from "@/components/Button";
import Loading from "@/components/Loading";
import { Reveal } from "@/components/motion/Reveal";
import ProfileAvatar from "@/components/ProfileAvatar";
import ShareLinkCard from "@/components/ShareLinkCard";
import { Badge } from "@/components/ui/badge";
import { Button as UiButton } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { InputGroup, InputGroupAddon, InputGroupInput } from "@/components/ui/input-group";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { cn } from "@/lib/utils";
import { deleteCollaboration, getCollaborations, lookupUser, respondInvitation, shareDashboard, updateCollaboration } from "../api/collaborations";
import { getDashboards, getSharedDashboards } from "../api/dashboards";
import { useAuth } from "../auth/AuthContext";
import type { Collaboration, Dashboard, Permission, PublicUser, SharedDashboard } from "../types";
import { emit } from "../utils/appEvents";
import { errorMessage } from "../utils/errors";

const PERMISSIONS: { value: Permission; label: string; description: string }[] = [
  { value: "read", label: "Somente leitura", description: "Pode visualizar o dashboard." },
  { value: "edit", label: "Pode editar", description: "Também pode ajustar a aparência dos gráficos." },
  { value: "full", label: "Acesso geral", description: "Pode atualizar a análise e editar a fonte de dados." },
];

const STATUS_LABEL = { pending: "Convite pendente", declined: "Convite recusado", accepted: "Acesso ativo" };

const permissionLabel = (permission: Permission) => PERMISSIONS.find((item) => item.value === permission)?.label;

export default function Collaborations() {
  const { user } = useAuth();

  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [sharedDashboards, setSharedDashboards] = useState<SharedDashboard[]>([]);
  const [collaborations, setCollaborations] = useState<Collaboration[]>([]);
  const [selectedDashboardId, setSelectedDashboardId] = useState("");
  const [query, setQuery] = useState("");
  const [selectedUser, setSelectedUser] = useState<PublicUser | null>(null);
  const [searching, setSearching] = useState(false);
  const [notFound, setNotFound] = useState(false);
  const [permission, setPermission] = useState<Permission>("read");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    const [owned, shared, all] = await Promise.all([getDashboards(), getSharedDashboards(), getCollaborations()]);
    const requested = new URLSearchParams(window.location.search).get("dashboard_id");
    setDashboards(owned);
    setSharedDashboards(shared);
    setCollaborations(all);
    setSelectedDashboardId((current) => current || requested || String(owned[0]?.id ?? ""));
  }, []);

  useEffect(() => {
    load()
      .catch((err) => toast.error(errorMessage(err, "Erro ao carregar colaborações.")))
      .finally(() => setLoading(false));
  }, [load]);

  // the user types an exact username; look it up shortly after the typing stops
  useEffect(() => {
    const username = query.trim().replace(/^@/, "");
    if (username.length < 3 || selectedUser) return;

    const timeout = window.setTimeout(() => {
      setSearching(true);
      setNotFound(false);
      lookupUser(username)
        .then((found) => {
          setSelectedUser(found);
          setNotFound(found === null);
        })
        .catch((err) => toast.error(errorMessage(err, "Erro ao buscar usuário.")))
        .finally(() => setSearching(false));
    }, 350);

    return () => window.clearTimeout(timeout);
  }, [query, selectedUser]);

  const invitations = collaborations.filter((item) => item.collaborator?.user_id === user?.user_id && item.status === "pending");
  const people = collaborations.filter((item) => item.owner?.user_id === user?.user_id && String(item.dashboard_id) === selectedDashboardId);

  async function refresh(message: string) {
    await load();
    emit("collaborations-updated");
    toast.success(message);
  }

  async function run(action: () => Promise<unknown>, message: string) {
    try {
      await action();
      await refresh(message);
    } catch (err) {
      toast.error(errorMessage(err, "Não foi possível concluir a ação."));
    }
  }

  async function handleShare(event: FormEvent) {
    event.preventDefault();
    if (!selectedDashboardId || !selectedUser) return;

    setSaving(true);
    await run(() => shareDashboard(Number(selectedDashboardId), selectedUser.user_id, permission), "Convite enviado com sucesso.");
    setQuery("");
    setSelectedUser(null);
    setSaving(false);
  }

  function resetSearch() {
    setSelectedUser(null);
    setQuery("");
    setNotFound(false);
    setSearching(false);
  }

  const permissionSelect = (value: Permission, onChange: (value: Permission) => void) => (
    <Select value={value} onValueChange={(next) => onChange(next as Permission)}>
      <SelectTrigger className="w-44">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectGroup>
          {PERMISSIONS.map((option) => (
            <SelectItem key={option.value} value={option.value}>
              {option.label}
            </SelectItem>
          ))}
        </SelectGroup>
      </SelectContent>
    </Select>
  );

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <Reveal>
        <Card className="glass relative overflow-hidden">
          <div className="from-primary/15 pointer-events-none absolute inset-0 bg-gradient-to-r to-transparent" />
          <CardHeader className="relative">
            <Badge variant="secondary" className="w-fit gap-1.5">
              <UsersRound /> Colaborações
            </Badge>
            <CardTitle className="text-2xl sm:text-3xl">Compartilhe análises com sua equipe</CardTitle>
            <CardDescription>Convide pessoas pelo nome de usuário ou crie um link, e escolha exatamente o que elas podem fazer.</CardDescription>
          </CardHeader>
        </Card>
      </Reveal>

      {loading ? (
        <Loading label="Carregando colaborações" />
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          <Reveal delay={0.1}>
            <Card className="glass h-full">
              <CardHeader>
                <CardTitle>Novo convite</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleShare}>
                  <FieldGroup>
                    <Field>
                      <FieldLabel>Dashboard</FieldLabel>
                      <Select value={selectedDashboardId} onValueChange={setSelectedDashboardId}>
                        <SelectTrigger className="w-full">
                          <SelectValue placeholder="Selecione um dashboard" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectGroup>
                            {dashboards.map((dashboard) => (
                              <SelectItem key={dashboard.id} value={String(dashboard.id)}>
                                {dashboard.title}
                              </SelectItem>
                            ))}
                          </SelectGroup>
                        </SelectContent>
                      </Select>
                    </Field>

                    <Field>
                      <FieldLabel htmlFor="lookup">Nome de usuário</FieldLabel>
                      <InputGroup>
                        <InputGroupAddon>
                          <Search />
                        </InputGroupAddon>
                        <InputGroupInput
                          id="lookup"
                          value={query}
                          onChange={(event) => {
                            setQuery(event.target.value);
                            setSelectedUser(null);
                            setNotFound(false);
                          }}
                          placeholder="@usuario"
                        />
                      </InputGroup>
                      {searching && <p className="text-muted-foreground text-sm">Buscando perfil...</p>}
                      {notFound && !searching && <p className="text-muted-foreground text-sm">Nenhum perfil encontrado.</p>}
                    </Field>

                    {selectedUser && (
                      <div className="bg-primary/10 flex items-center gap-3 rounded-xl border p-3">
                        <ProfileAvatar image={selectedUser.profile_image} name={selectedUser.name} size="large" />
                        <span className="flex min-w-0 flex-1 flex-col">
                          <strong className="truncate">{selectedUser.name}</strong>
                          <small className="text-muted-foreground">@{selectedUser.username}</small>
                        </span>
                        <UiButton type="button" variant="ghost" size="sm" onClick={resetSearch}>
                          Trocar
                        </UiButton>
                      </div>
                    )}

                    <Field>
                      <FieldLabel>Permissão</FieldLabel>
                      <div className="grid gap-2 sm:grid-cols-3">
                        {PERMISSIONS.map((item) => (
                          <button
                            type="button"
                            key={item.value}
                            onClick={() => setPermission(item.value)}
                            className={cn("hover:bg-accent flex flex-col gap-0.5 rounded-xl border p-3 text-left transition-all", permission === item.value && "border-primary bg-primary/10 ring-primary/40 ring-2")}
                          >
                            <strong className="text-sm">{item.label}</strong>
                            <small className="text-muted-foreground text-xs">{item.description}</small>
                          </button>
                        ))}
                      </div>
                    </Field>

                    <Button type="submit" loading={saving} disabled={!selectedUser || !selectedDashboardId}>
                      {!saving && <Share2 data-icon="inline-start" />}
                      {saving ? "Enviando..." : "Enviar convite"}
                    </Button>
                  </FieldGroup>
                </form>
              </CardContent>
            </Card>
          </Reveal>

          <Reveal delay={0.15}>
            <Card className="glass h-full">
              <CardHeader>
                <CardTitle>Convites recebidos</CardTitle>
                <CardDescription>Aceite para ver o dashboard na barra lateral.</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-2">
                {invitations.length === 0 ? (
                  <Empty className="p-6">
                    <EmptyHeader>
                      <EmptyTitle>Nenhum convite pendente</EmptyTitle>
                      <EmptyDescription>Quando alguém compartilhar um dashboard com você, ele aparece aqui.</EmptyDescription>
                    </EmptyHeader>
                  </Empty>
                ) : (
                  invitations.map((invitation) => (
                    <div className="flex items-center gap-3 rounded-xl border p-3" key={invitation.id}>
                      <ProfileAvatar image={invitation.owner?.profile_image} name={invitation.owner?.name ?? ""} />
                      <span className="flex min-w-0 flex-1 flex-col">
                        <strong className="truncate text-sm">{invitation.dashboard_title}</strong>
                        <small className="text-muted-foreground">Convite de @{invitation.owner?.username}</small>
                      </span>
                      <UiButton size="icon" onClick={() => run(() => respondInvitation(invitation.id, "accepted"), "Convite aceito.")} title="Aceitar" aria-label="Aceitar">
                        <Check />
                      </UiButton>
                      <UiButton size="icon" variant="outline" onClick={() => run(() => respondInvitation(invitation.id, "declined"), "Convite recusado.")} title="Recusar" aria-label="Recusar">
                        <X />
                      </UiButton>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </Reveal>
        </div>
      )}

      <Reveal delay={0.18}>
        <ShareLinkCard dashboardId={selectedDashboardId ? Number(selectedDashboardId) : null} />
      </Reveal>

      <Reveal delay={0.2}>
        <Card className="glass">
          <CardHeader>
            <CardTitle>Pessoas com acesso</CardTitle>
            <CardDescription>Do dashboard selecionado acima.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {people.length === 0 ? (
              <p className="text-muted-foreground text-sm">Esse dashboard ainda não foi compartilhado.</p>
            ) : (
              people.map((item) => (
                <div className="flex flex-wrap items-center gap-3 rounded-xl border p-3" key={item.id}>
                  <ProfileAvatar image={item.collaborator?.profile_image} name={item.collaborator?.name ?? ""} />
                  <span className="flex min-w-0 flex-1 flex-col">
                    <strong className="truncate text-sm">@{item.collaborator?.username}</strong>
                    <small className="text-muted-foreground">{item.collaborator?.name}</small>
                  </span>
                  <Badge variant={item.status === "accepted" ? "default" : "outline"}>{STATUS_LABEL[item.status]}</Badge>
                  {permissionSelect(item.permission, (next) => void run(() => updateCollaboration(item.id, next), "Permissão atualizada."))}
                  <UiButton variant="ghost" size="icon" className="text-destructive" onClick={() => run(() => deleteCollaboration(item.id), "Acesso removido.")} aria-label="Remover acesso">
                    <Trash2 />
                  </UiButton>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </Reveal>

      <Reveal delay={0.25}>
        <Card className="glass">
          <CardHeader>
            <CardTitle>Compartilhados comigo</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {sharedDashboards.length === 0 ? (
              <p className="text-muted-foreground text-sm">Nenhum dashboard compartilhado com você ainda.</p>
            ) : (
              sharedDashboards.map((dashboard) => (
                <div className="flex items-center gap-3 rounded-xl border p-3" key={dashboard.id}>
                  <ProfileAvatar image={null} name={dashboard.creator_username} />
                  <span className="flex min-w-0 flex-1 flex-col">
                    <strong className="truncate text-sm">{dashboard.title}</strong>
                    <small className="text-muted-foreground">Criado por @{dashboard.creator_username}</small>
                  </span>
                  <Badge variant="secondary">{permissionLabel(dashboard.permission)}</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </Reveal>
    </div>
  );
}
