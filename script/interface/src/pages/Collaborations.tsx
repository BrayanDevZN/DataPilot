import { useCallback, useEffect, useState, type FormEvent } from "react";
import toast from "react-hot-toast";
import { Check, Search, Share2, Trash2, UsersRound, X } from "lucide-react";

import AppLayout from "../components/AppLayout";
import Loading from "../components/Loading";
import ProfileAvatar from "../components/ProfileAvatar";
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

  return (
    <AppLayout>
      <main className="collaborations-page">
        <section className="collaborations-hero">
          <div>
            <span>
              <UsersRound size={17} /> Colaborações
            </span>
            <h1>Compartilhe análises com sua equipe</h1>
            <p>Encontre pessoas pelo nome de usuário e escolha exatamente o que elas podem fazer.</p>
          </div>
          <Share2 size={42} />
        </section>

        {loading ? (
          <Loading label="Carregando colaborações" />
        ) : (
          <section className="collaborations-grid">
            <div className="collaboration-card">
              <h2>Novo convite</h2>
              <form onSubmit={handleShare}>
                <label>
                  Dashboard
                  <select value={selectedDashboardId} onChange={(event) => setSelectedDashboardId(event.target.value)}>
                    <option value="">Selecione um dashboard</option>
                    {dashboards.map((dashboard) => (
                      <option key={dashboard.id} value={dashboard.id}>
                        {dashboard.title}
                      </option>
                    ))}
                  </select>
                </label>

                <label>
                  Nome de usuário
                  <div className="collaboration-search">
                    <Search size={17} />
                    <input
                      value={query}
                      onChange={(event) => {
                        setQuery(event.target.value);
                        setSelectedUser(null);
                        setNotFound(false);
                      }}
                      placeholder="@usuario"
                    />
                  </div>
                </label>

                {searching && <p className="collaboration-empty">Buscando perfil...</p>}
                {notFound && !searching && <p className="collaboration-empty">Nenhum perfil encontrado.</p>}

                {selectedUser && (
                  <div className="selected-user-card">
                    <ProfileAvatar image={selectedUser.profile_image} name={selectedUser.name} size="large" />
                    <span>
                      <strong>{selectedUser.name}</strong>
                      <small>@{selectedUser.username}</small>
                    </span>
                    <button type="button" onClick={resetSearch}>
                      Trocar
                    </button>
                  </div>
                )}

                <div className="permission-grid">
                  {PERMISSIONS.map((item) => (
                    <button
                      type="button"
                      key={item.value}
                      className={`permission-button ${permission === item.value ? "is-active" : ""}`}
                      onClick={() => setPermission(item.value)}
                    >
                      <strong>{item.label}</strong>
                      <small>{item.description}</small>
                    </button>
                  ))}
                </div>

                <button className="collaboration-primary" disabled={saving || !selectedUser || !selectedDashboardId}>
                  <Share2 size={17} /> {saving ? "Enviando..." : "Enviar convite"}
                </button>
              </form>
            </div>

            <div className="collaboration-card">
              <h2>Convites recebidos</h2>
              {invitations.length === 0 ? (
                <p className="collaboration-empty">Nenhum convite pendente.</p>
              ) : (
                invitations.map((invitation) => (
                  <div className="collaborator-row" key={invitation.id}>
                    <ProfileAvatar image={invitation.owner?.profile_image} name={invitation.owner?.name ?? ""} />
                    <span>
                      <strong>{invitation.dashboard_title}</strong>
                      <small>Convite de @{invitation.owner?.username}</small>
                    </span>
                    <button
                      type="button"
                      className="invitation-accept"
                      onClick={() => run(() => respondInvitation(invitation.id, "accepted"), "Convite aceito.")}
                      title="Aceitar"
                    >
                      <Check size={17} />
                    </button>
                    <button type="button" onClick={() => run(() => respondInvitation(invitation.id, "declined"), "Convite recusado.")} title="Recusar">
                      <X size={17} />
                    </button>
                  </div>
                ))
              )}
            </div>
          </section>
        )}

        <section className="collaboration-card shared-overview">
          <h2>Pessoas com acesso</h2>
          {people.length === 0 ? (
            <p className="collaboration-empty">Esse dashboard ainda não foi compartilhado.</p>
          ) : (
            people.map((item) => (
              <div className="collaborator-row" key={item.id}>
                <ProfileAvatar image={item.collaborator?.profile_image} name={item.collaborator?.name ?? ""} />
                <span>
                  <strong>@{item.collaborator?.username}</strong>
                  <small>
                    {item.collaborator?.name} - {STATUS_LABEL[item.status]}
                  </small>
                </span>
                <select
                  value={item.permission}
                  onChange={(event) => run(() => updateCollaboration(item.id, event.target.value as Permission), "Permissão atualizada.")}
                >
                  {PERMISSIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                <button type="button" className="collaboration-delete-button" onClick={() => run(() => deleteCollaboration(item.id), "Acesso removido.")}>
                  <Trash2 size={17} />
                </button>
              </div>
            ))
          )}
        </section>

        <section className="collaboration-card shared-overview">
          <h2>Compartilhados comigo</h2>
          {sharedDashboards.length === 0 ? (
            <p className="collaboration-empty">Nenhum dashboard compartilhado com você ainda.</p>
          ) : (
            sharedDashboards.map((dashboard) => (
              <div className="collaborator-row" key={dashboard.id}>
                <ProfileAvatar image={null} name={dashboard.creator_username} />
                <span>
                  <strong>{dashboard.title}</strong>
                  <small>Criado por @{dashboard.creator_username}</small>
                </span>
                <em>{permissionLabel(dashboard.permission)}</em>
              </div>
            ))
          )}
        </section>
      </main>
    </AppLayout>
  );
}
