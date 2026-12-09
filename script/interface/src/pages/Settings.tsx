import { useState, type ChangeEvent, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { CheckCircle2, LockKeyhole, Mail, Pencil, ShieldAlert, ShieldCheck, Trash2 } from "lucide-react";

import Button from "@/components/Button";
import ConfirmDialog from "@/components/ConfirmDialog";
import FormMessage from "@/components/FormMessage";
import { Reveal } from "@/components/motion/Reveal";
import PasswordField from "@/components/PasswordField";
import ProfileAvatar from "@/components/ProfileAvatar";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";
import { deleteMe, login, sendDeleteCode, updateMe, type UserChanges } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { errorMessage } from "../utils/errors";
import { validatePassword } from "../utils/password";
import { fileToProfileImage } from "../utils/profileImage";

type Busy = "name" | "username" | "photo" | "password" | "delete" | "auth2" | null;

export default function Settings() {
  const navigate = useNavigate();
  const { user, setUser, signOut } = useAuth();

  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteCode, setDeleteCode] = useState("");
  const [deleteCodeSent, setDeleteCodeSent] = useState("");

  const [showPasswordWarning, setShowPasswordWarning] = useState(false);
  const [showDeleteWarning, setShowDeleteWarning] = useState(false);
  const [showDeletePasswordModal, setShowDeletePasswordModal] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState<Busy>(null);

  const currentName = user?.name || "Não informado";
  const currentUsername = user?.username || "";
  const profileImage = user?.profile_image || "";
  // An account made with Google has no password: e-mail codes take its place.
  const usesEmailCode = user?.password_set === false;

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
    setDeleteCode("");
    setDeleteCodeSent("");
  }

  /** Google accounts confirm the deletion with a code sent to their e-mail. */
  async function handleSendDeleteCode() {
    setBusy("delete");
    setError("");
    try {
      const sent = await sendDeleteCode();
      setDeleteCodeSent(`Enviamos um código para ${sent.email}. Ele vale ${sent.expires_in} segundos.`);
    } catch (err) {
      setError(errorMessage(err, "Não foi possível enviar o código."));
    } finally {
      setBusy(null);
    }
  }

  async function confirmDeleteAccount(event: FormEvent) {
    event.preventDefault();
    if (usesEmailCode) {
      if (!/^\d{6}$/.test(deleteCode.trim())) return fail("Digite o código de 6 dígitos enviado para o seu e-mail.");
    } else if (!deletePassword.trim()) {
      return fail("Digite sua senha para confirmar.");
    }

    setBusy("delete");
    setError("");
    setSuccess("");
    try {
      if (usesEmailCode) {
        await deleteMe(deleteCode.trim());
      } else {
        if (!(await confirmPassword(deletePassword))) return fail("Senha incorreta.");
        await deleteMe();
      }
      await signOut();
      navigate("/");
    } catch (err) {
      fail(errorMessage(err, "Erro ao deletar conta."));
    } finally {
      setBusy(null);
    }
  }

  const passwordChecks = [
    { label: "8+ caracteres", active: newPassword.length >= 8 },
    { label: "Maiúscula", active: /[A-Z]/.test(newPassword) },
    { label: "Minúscula", active: /[a-z]/.test(newPassword) },
    { label: "Número", active: /[0-9]/.test(newPassword) },
  ];

  const hasMessage = error || success;

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-5">
      <Reveal>
        <Card className="glass">
          <CardContent className="flex flex-col items-center gap-5 sm:flex-row">
            <label className="group relative cursor-pointer" title="Alterar foto de perfil">
              <ProfileAvatar image={profileImage} name={currentName} size="xlarge" className="transition-transform group-hover:scale-105" />
              <span className="bg-primary text-primary-foreground absolute right-0 bottom-0 grid size-8 place-items-center rounded-full shadow-lg">
                <Pencil className="size-4" />
              </span>
              <input type="file" accept="image/*" onChange={handleProfileImageChange} disabled={busy === "photo"} className="sr-only" />
            </label>

            <div className="flex flex-col items-center gap-1 text-center sm:items-start sm:text-left">
              <h2 className="text-2xl font-bold">{currentName}</h2>
              <p className="text-muted-foreground">@{currentUsername || "usuario"}</p>
              <div className="mt-1 flex flex-wrap gap-2">
                <Badge variant="secondary" className="gap-1">
                  <CheckCircle2 /> Conta ativa
                </Badge>
                <Badge variant={user?.auth2 ? "default" : "outline"} className="gap-1">
                  <ShieldCheck /> {user?.auth2 ? "Verificação em duas etapas" : "Segurança padrão"}
                </Badge>
              </div>
              <p className="text-muted-foreground text-xs">{busy === "photo" ? "Atualizando foto..." : "Clique na foto para alterar (até 5 MB)."}</p>
            </div>
          </CardContent>
        </Card>
      </Reveal>

      {hasMessage && <FormMessage error={error} success={success} />}

      <Reveal delay={0.1}>
        <Tabs defaultValue="profile" className="gap-4">
          <TabsList className="w-full sm:w-fit">
            <TabsTrigger value="profile">Perfil</TabsTrigger>
            <TabsTrigger value="security">Segurança</TabsTrigger>
            <TabsTrigger value="danger">Zona de risco</TabsTrigger>
          </TabsList>

          <TabsContent value="profile" className="grid gap-4 md:grid-cols-2">
            <Card className="glass">
              <form onSubmit={handleUpdateName}>
                <CardHeader>
                  <CardTitle>Nome</CardTitle>
                  <CardDescription>Atual: {currentName}</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <Field>
                    <FieldLabel htmlFor="new-name">Novo nome</FieldLabel>
                    <Input id="new-name" value={name} onChange={(event) => setName(event.target.value)} placeholder="Digite seu novo nome" />
                  </Field>
                  <Button type="submit" loading={busy === "name"} className="self-end">
                    {busy === "name" ? "Atualizando..." : "Atualizar nome"}
                  </Button>
                </CardContent>
              </form>
            </Card>

            <Card className="glass">
              <form onSubmit={handleUpdateUsername}>
                <CardHeader>
                  <CardTitle>Nome de usuário</CardTitle>
                  <CardDescription>Atual: @{currentUsername || "usuario"}</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <Field>
                    <FieldLabel htmlFor="new-username">Novo nome de usuário</FieldLabel>
                    <Input id="new-username" value={username} onChange={(event) => setUsername(event.target.value)} placeholder="Ex: brayan_dev" />
                    <FieldDescription>Seu identificador único. É por ele que te convidam para dashboards.</FieldDescription>
                  </Field>
                  <Button type="submit" loading={busy === "username"} className="self-end">
                    {busy === "username" ? "Atualizando..." : "Atualizar usuário"}
                  </Button>
                </CardContent>
              </form>
            </Card>
          </TabsContent>

          <TabsContent value="security" className="grid gap-4 md:grid-cols-2">
            {usesEmailCode ? (
              <Card className="glass h-fit">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <LockKeyhole className="size-5" /> Senha
                  </CardTitle>
                  <CardDescription>
                    Você entrou com o Google e não tem uma senha. Para criar uma, enviamos um código para o seu e-mail.
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex justify-end">
                  <Link to="/settings/recover-password" className={buttonVariants()}>
                    <Mail data-icon="inline-start" /> Criar senha por e-mail
                  </Link>
                </CardContent>
              </Card>
            ) : (
            <Card className="glass">
              <form onSubmit={handlePasswordSubmit}>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <LockKeyhole className="size-5" /> Alterar senha
                  </CardTitle>
                  <CardDescription>Escolha uma senha forte para proteger sua conta.</CardDescription>
                </CardHeader>
                <CardContent>
                  <FieldGroup>
                    <div className="flex flex-wrap gap-1.5">
                      {passwordChecks.map((check) => (
                        <Badge key={check.label} variant={check.active ? "default" : "outline"} className={cn("gap-1 transition-all", check.active && "scale-105")}>
                          <CheckCircle2 /> {check.label}
                        </Badge>
                      ))}
                    </div>
                    <PasswordField label="Senha atual" value={currentPassword} onChange={setCurrentPassword} placeholder="Digite sua senha atual" />
                    <PasswordField label="Nova senha" value={newPassword} onChange={setNewPassword} placeholder="Digite a nova senha" />
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <Link className="text-muted-foreground hover:text-primary flex items-center gap-1.5 text-sm underline-offset-4 hover:underline" to="/settings/recover-password">
                        <Mail className="size-4" /> Recuperar por email
                      </Link>
                      <Button type="submit" loading={busy === "password"}>
                        {busy === "password" ? "Atualizando..." : "Atualizar senha"}
                      </Button>
                    </div>
                  </FieldGroup>
                </CardContent>
              </form>
            </Card>
            )}

            <Card className="glass h-fit">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <ShieldCheck className="size-5" /> Verificação em duas etapas
                </CardTitle>
                <CardDescription>Ao entrar, enviamos um código de 6 dígitos para o seu e-mail.</CardDescription>
              </CardHeader>
              <CardContent className="flex items-center justify-between gap-4">
                <span className="text-sm">{user?.auth2 ? "Ativada" : "Desativada"}</span>
                <Switch
                  checked={!!user?.auth2}
                  disabled={busy === "auth2"}
                  onCheckedChange={(checked) => void change("auth2", { auth2: checked }, checked ? "Verificação em duas etapas ativada." : "Verificação em duas etapas desativada.", "Erro ao alterar a verificação.")}
                  aria-label="Verificação em duas etapas"
                />
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="danger">
            <Card className="border-destructive/40 glass">
              <CardHeader>
                <CardTitle className="text-destructive flex items-center gap-2">
                  <ShieldAlert className="size-5" /> Excluir conta
                </CardTitle>
                <CardDescription>Essa ação remove sua conta e seus dados permanentemente.</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
                <p className="text-muted-foreground text-sm">Depois de deletar a conta, não será possível recuperar as informações.</p>
                <Button
                  variant="destructive"
                  onClick={() => {
                    setError("");
                    setSuccess("");
                    setShowDeleteWarning(true);
                  }}
                >
                  <Trash2 data-icon="inline-start" /> Deletar conta
                </Button>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </Reveal>

      <ConfirmDialog
        open={showPasswordWarning}
        title="Atualizar senha"
        description="Ao atualizar sua senha, você será deslogado automaticamente e precisará entrar novamente."
        confirmLabel="Continuar"
        onConfirm={confirmUpdatePassword}
        onCancel={() => setShowPasswordWarning(false)}
      />

      <ConfirmDialog
        open={showDeleteWarning}
        title="Deletar conta"
        description="Essa ação vai apagar sua conta e seus dados. Depois disso, não dá para recuperar."
        confirmLabel="Continuar"
        destructive
        onConfirm={() => {
          setShowDeleteWarning(false);
          setShowDeletePasswordModal(true);
        }}
        onCancel={cancelDelete}
      />

      <Dialog open={showDeletePasswordModal} onOpenChange={(open) => !open && cancelDelete()}>
        <DialogContent>
          <form onSubmit={confirmDeleteAccount} className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>{usesEmailCode ? "Confirmar por e-mail" : "Confirmar senha"}</DialogTitle>
              <DialogDescription>
                {usesEmailCode
                  ? "Como você entrou com o Google, vamos enviar um código para o seu e-mail para confirmar a exclusão da conta."
                  : "Digite sua senha atual para confirmar a exclusão da conta."}
              </DialogDescription>
            </DialogHeader>
            {usesEmailCode ? (
              <div className="flex flex-col gap-3">
                <Button type="button" variant="outline" onClick={() => void handleSendDeleteCode()} disabled={busy === "delete"}>
                  <Mail data-icon="inline-start" /> {deleteCodeSent ? "Enviar um novo código" : "Enviar código por e-mail"}
                </Button>
                {deleteCodeSent && <p className="text-muted-foreground text-sm">{deleteCodeSent}</p>}
                <Field>
                  <FieldLabel htmlFor="delete-code">Código de 6 dígitos</FieldLabel>
                  <Input id="delete-code" inputMode="numeric" maxLength={6} value={deleteCode} onChange={(event) => setDeleteCode(event.target.value)} placeholder="000000" autoComplete="one-time-code" />
                </Field>
              </div>
            ) : (
              <PasswordField label="Senha" value={deletePassword} onChange={setDeletePassword} placeholder="Digite sua senha" />
            )}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={cancelDelete} disabled={busy === "delete"}>
                Cancelar
              </Button>
              <Button type="submit" variant="destructive" loading={busy === "delete"}>
                {busy === "delete" ? "Deletando..." : "Deletar conta"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
