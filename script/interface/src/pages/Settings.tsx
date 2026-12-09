import { useState, type ChangeEvent, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, CheckCircle2, LockKeyhole, Mail, Pencil, ShieldAlert, ShieldCheck, Trash2, UserPen, UserRound } from "lucide-react";

import AppLayout from "../components/AppLayout";
import PasswordField from "../components/PasswordField";
import ProfileAvatar from "../components/ProfileAvatar";
import { deleteMe, login, updateMe, type UserChanges } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { errorMessage } from "../utils/errors";
import { validatePassword } from "../utils/password";
import { fileToProfileImage } from "../utils/profileImage";

type Busy = "name" | "username" | "photo" | "password" | "delete" | null;

export default function Settings() {
  const navigate = useNavigate();
  const { user, setUser, signOut } = useAuth();

  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [deletePassword, setDeletePassword] = useState("");

  const [showPasswordWarning, setShowPasswordWarning] = useState(false);
  const [showDeleteWarning, setShowDeleteWarning] = useState(false);
  const [showDeletePasswordModal, setShowDeletePasswordModal] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState<Busy>(null);

  const currentName = user?.name || "Não informado";
  const currentUsername = user?.username || "";
  const profileImage = user?.profile_image || "";

  function fail(message: string) {
    setError(message);
    setSuccess("");
  }

  /** Runs a change on the account; `onDone` gets the updated user. */
  async function change(kind: Exclude<Busy, null>, changes: UserChanges, done: string, failure: string, clear?: () => void) {
    setBusy(kind);
    setError("");
    setSuccess("");
    try {
      setUser(await updateMe(changes));
      clear?.();
      setSuccess(done);
    } catch (err) {
      setError(errorMessage(err, failure));
    } finally {
      setBusy(null);
    }
  }

  /** The backend only checks the session on these routes, so the password is confirmed by logging in with it. */
  async function confirmPassword(password: string): Promise<boolean> {
    if (!user) return false;
    try {
      await login(user.username, password);
      return true;
    } catch {
      return false;
    }
  }

  function handleUpdateName(event: FormEvent) {
    event.preventDefault();
    const clean = name.trim();
    if (!clean) return fail("Digite um nome válido.");
    if (clean === currentName) return fail("O novo nome precisa ser diferente do nome atual.");
    void change("name", { name: clean }, "Nome atualizado com sucesso.", "Erro ao atualizar nome.", () => setName(""));
  }

  function handleUpdateUsername(event: FormEvent) {
    event.preventDefault();
    const clean = username.trim().toLowerCase();
    if (!/^[a-zA-Z0-9_]{3,30}$/.test(clean)) return fail("Use de 3 a 30 caracteres: letras, números ou _.");
    if (clean === currentUsername) return fail("O novo nome de usuário precisa ser diferente do atual.");
    void change("username", { username: clean }, "Nome de usuário atualizado com sucesso.", "Esse nome de usuário já está em uso.", () => setUsername(""));
  }

  async function handleProfileImageChange(event: ChangeEvent<HTMLInputElement>) {
    const input = event.target;
    try {
      const image = await fileToProfileImage(input.files?.[0]);
      await change("photo", { profile_image: image }, "Foto de perfil atualizada com sucesso.", "Erro ao atualizar foto.");
    } catch (err) {
      fail(errorMessage(err, "Erro ao atualizar foto."));
    } finally {
      input.value = "";
    }
  }

  function handlePasswordSubmit(event: FormEvent) {
    event.preventDefault();
    if (!currentPassword.trim()) return fail("Digite sua senha atual.");
    const problem = validatePassword(newPassword);
    if (problem) return fail(problem);
    if (newPassword === currentPassword) return fail("A nova senha não pode ser igual à senha atual.");
    setError("");
    setSuccess("");
    setShowPasswordWarning(true);
  }

  async function confirmUpdatePassword() {
    setShowPasswordWarning(false);
    setBusy("password");
    try {
      if (!(await confirmPassword(currentPassword))) return fail("Senha atual incorreta.");
      await updateMe({ password: newPassword });
      setSuccess("Senha atualizada com sucesso. Faça login novamente.");
      setCurrentPassword("");
      setNewPassword("");
      window.setTimeout(async () => {
        await signOut();
        navigate("/");
      }, 1200);
    } catch (err) {
      fail(errorMessage(err, "Erro ao atualizar senha."));
    } finally {
      setBusy(null);
    }
  }

  function cancelDelete() {
    if (busy === "delete") return;
    setShowDeleteWarning(false);
    setShowDeletePasswordModal(false);
    setDeletePassword("");
  }

  async function confirmDeleteAccount(event: FormEvent) {
    event.preventDefault();
    if (!deletePassword.trim()) return fail("Digite sua senha para confirmar.");

    setBusy("delete");
    setError("");
    setSuccess("");
    try {
      if (!(await confirmPassword(deletePassword))) return fail("Senha incorreta.");
      await deleteMe();
      await signOut();
      navigate("/");
    } catch (err) {
      fail(errorMessage(err, "Erro ao deletar conta."));
    } finally {
      setBusy(null);
    }
  }

  const passwordChecks = [
    { label: "Mínimo de 8 caracteres", active: newPassword.length >= 8 },
    { label: "Uma letra maiúscula", active: /[A-Z]/.test(newPassword) },
    { label: "Uma letra minúscula", active: /[a-z]/.test(newPassword) },
    { label: "Um número", active: /[0-9]/.test(newPassword) },
  ];

  const photoEditor = (size: number) => (
    <div className="profile-photo-editor">
      <ProfileAvatar image={profileImage} name={currentName} size="large" />

      <label className="profile-photo-edit-button" title="Alterar foto de perfil">
        <Pencil size={size} />
        <input type="file" accept="image/*" onChange={handleProfileImageChange} disabled={busy === "photo"} />
      </label>
    </div>
  );

  return (
    <AppLayout>
      <main className="settings-page settings-datapilot-page">
        <section className="settings-dp-hero">
          <div>
            <span className="settings-dp-kicker">DataPilot AI</span>
            <h1>Configurações</h1>
            <p>Gerencie os dados do perfil, senha de acesso e segurança da sua conta.</p>
          </div>
        </section>

        {(error || success) && (
          <div className={`settings-dp-alert ${error ? "settings-dp-alert-error" : "settings-dp-alert-success"}`}>
            {error ? <AlertCircle size={18} /> : <CheckCircle2 size={18} />}
            <span>{error || success}</span>
          </div>
        )}

        <section className="settings-dp-grid">
          <div className="settings-dp-main">
            <section className="settings-dp-card settings-profile-photo-card">
              <header className="settings-dp-card-header">
                <span className="settings-dp-icon-box settings-dp-icon-blue">
                  <UserRound size={22} />
                </span>

                <div>
                  <h2>Foto de perfil</h2>
                  <p>Escolha a imagem que representa você na plataforma.</p>
                </div>
              </header>

              <div className="settings-profile-photo-row">
                {photoEditor(16)}

                <div>
                  <strong>{busy === "photo" ? "Atualizando foto..." : "Sua foto de perfil"}</strong>
                  <p>Formatos de imagem comuns, com até 5 MB.</p>
                </div>
              </div>
            </section>

            <form className="settings-dp-card" onSubmit={handleUpdateName}>
              <header className="settings-dp-card-header">
                <span className="settings-dp-icon-box settings-dp-icon-blue">
                  <UserPen size={22} />
                </span>

                <div>
                  <h2>Perfil</h2>
                  <p>Atualize o nome exibido na sua conta.</p>
                </div>
              </header>

              <div className="settings-dp-current-box">
                <span>Nome atual</span>
                <strong>{currentName}</strong>
              </div>

              <label className="settings-label settings-dp-field">
                Novo nome
                <input value={name} onChange={(event) => setName(event.target.value)} placeholder="Digite seu novo nome" />
              </label>

              <div className="settings-dp-actions">
                <button type="submit" className="settings-dp-primary-button" disabled={busy === "name"}>
                  {busy === "name" ? "Atualizando..." : "Atualizar nome"}
                </button>
              </div>
            </form>

            <form className="settings-dp-card" onSubmit={handleUpdateUsername}>
              <header className="settings-dp-card-header">
                <span className="settings-dp-icon-box settings-dp-icon-navy">
                  <UserRound size={22} />
                </span>

                <div>
                  <h2>Nome de usuário</h2>
                  <p>Seu identificador único dentro da plataforma.</p>
                </div>
              </header>

              <div className="settings-dp-current-box">
                <span>Nome de usuário atual</span>
                <strong>@{currentUsername || "usuario"}</strong>
              </div>

              <label className="settings-label settings-dp-field">
                Novo nome de usuário
                <input value={username} onChange={(event) => setUsername(event.target.value)} placeholder="Ex: brayan_dev" />
              </label>

              <div className="settings-dp-actions">
                <button type="submit" className="settings-dp-primary-button" disabled={busy === "username"}>
                  {busy === "username" ? "Atualizando..." : "Atualizar nome de usuário"}
                </button>
              </div>
            </form>

            <form className="settings-dp-card" onSubmit={handlePasswordSubmit}>
              <header className="settings-dp-card-header">
                <span className="settings-dp-icon-box settings-dp-icon-navy">
                  <LockKeyhole size={22} />
                </span>

                <div>
                  <h2>Alterar senha</h2>
                  <p>Escolha uma senha forte para proteger o acesso ao sistema.</p>
                </div>
              </header>

              <div className="settings-dp-password-rules">
                {passwordChecks.map((check) => (
                  <span key={check.label} className={check.active ? "is-valid" : ""}>
                    <CheckCircle2 size={14} />
                    {check.label}
                  </span>
                ))}
              </div>

              <PasswordField label="Senha atual" value={currentPassword} onChange={setCurrentPassword} placeholder="Digite sua senha atual" />
              <PasswordField label="Nova senha" value={newPassword} onChange={setNewPassword} placeholder="Digite a nova senha" />

              <div className="settings-dp-actions settings-dp-actions-between">
                <Link className="settings-dp-recover-link" to="/settings/recover-password">
                  <Mail size={16} />
                  Recuperar por email
                </Link>

                <button type="submit" className="settings-dp-primary-button" disabled={busy === "password"}>
                  {busy === "password" ? "Atualizando..." : "Atualizar senha"}
                </button>
              </div>
            </form>

            <section className="settings-dp-card settings-dp-danger-card">
              <header className="settings-dp-card-header">
                <span className="settings-dp-icon-box settings-dp-icon-danger">
                  <ShieldAlert size={22} />
                </span>

                <div>
                  <h2>Excluir conta</h2>
                  <p>Essa ação remove sua conta e seus dados permanentemente.</p>
                </div>
              </header>

              <div className="settings-dp-danger-row">
                <div>
                  <strong>Zona de risco</strong>
                  <span>Depois de deletar a conta, não será possível recuperar as informações.</span>
                </div>

                <button
                  type="button"
                  className="settings-dp-danger-button"
                  onClick={() => {
                    setError("");
                    setSuccess("");
                    setShowDeleteWarning(true);
                  }}
                >
                  <Trash2 size={17} />
                  Deletar conta
                </button>
              </div>
            </section>
          </div>

          <aside className="settings-dp-side">
            <section className="settings-dp-card settings-dp-account-card">
              {photoEditor(15)}

              <h3>{currentName}</h3>
              <p>@{currentUsername || "usuario"}</p>

              <div className="settings-dp-status-list">
                <span>
                  <CheckCircle2 size={15} />
                  Conta ativa
                </span>
                <span>
                  <ShieldCheck size={15} />
                  {user?.auth2 ? "Verificação em duas etapas" : "Segurança padrão"}
                </span>
              </div>
            </section>
          </aside>
        </section>
      </main>

      {showPasswordWarning && (
        <div className="modal-overlay">
          <div className="delete-modal-card">
            <div className="modal-icon">
              <LockKeyhole size={22} />
            </div>
            <h2>Atualizar senha</h2>

            <p>Ao atualizar sua senha, você será deslogado automaticamente e precisará entrar novamente.</p>

            <div className="delete-modal-actions">
              <button type="button" className="modal-cancel" onClick={() => setShowPasswordWarning(false)}>
                Cancelar
              </button>

              <button type="button" className="modal-confirm" onClick={confirmUpdatePassword}>
                Continuar
              </button>
            </div>
          </div>
        </div>
      )}

      {showDeleteWarning && (
        <div className="modal-overlay">
          <div className="delete-modal-card">
            <div className="modal-icon modal-icon-danger">
              <Trash2 size={22} />
            </div>
            <h2>Deletar conta</h2>

            <p>Essa ação vai apagar sua conta e seus dados. Depois disso, não dá para recuperar.</p>

            <div className="delete-modal-actions">
              <button type="button" className="modal-cancel" onClick={cancelDelete}>
                Cancelar
              </button>

              <button
                type="button"
                className="delete-confirm-button"
                onClick={() => {
                  setShowDeleteWarning(false);
                  setShowDeletePasswordModal(true);
                }}
              >
                Continuar
              </button>
            </div>
          </div>
        </div>
      )}

      {showDeletePasswordModal && (
        <div className="modal-overlay">
          <form className="delete-modal-card" onSubmit={confirmDeleteAccount}>
            <div className="modal-icon modal-icon-danger">
              <ShieldAlert size={22} />
            </div>
            <h2>Confirmar senha</h2>

            <p>Digite sua senha atual para confirmar a exclusão da conta.</p>

            <PasswordField label="Senha" value={deletePassword} onChange={setDeletePassword} placeholder="Digite sua senha" />

            <div className="delete-modal-actions">
              <button type="button" className="modal-cancel" onClick={cancelDelete} disabled={busy === "delete"}>
                Cancelar
              </button>

              <button type="submit" className="delete-confirm-button" disabled={busy === "delete"}>
                {busy === "delete" ? "Deletando..." : "Deletar conta"}
              </button>
            </div>
          </form>
        </div>
      )}
    </AppLayout>
  );
}
