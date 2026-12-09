import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { Mail } from "lucide-react";

import Button from "@/components/Button";
import ConfirmDialog from "@/components/ConfirmDialog";
import FormMessage from "@/components/FormMessage";
import Input from "@/components/Input";
import { Reveal } from "@/components/motion/Reveal";
import PasswordField from "@/components/PasswordField";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FieldGroup } from "@/components/ui/field";
import { Separator } from "@/components/ui/separator";
import { resetPassword, sendPasswordCode } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { errorMessage } from "../utils/errors";
import { validatePassword } from "../utils/password";

export default function SettingsRecoverPassword() {
  const navigate = useNavigate();
  const { user, signOut } = useAuth();

  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [emailMessage, setEmailMessage] = useState("");
  const [showLogoutWarning, setShowLogoutWarning] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loadingCode, setLoadingCode] = useState(false);
  const [loadingUpdate, setLoadingUpdate] = useState(false);

  async function handleSendCode() {
    if (!user) return;
    setError("");
    setSuccess("");
    setLoadingCode(true);

    try {
      const response = await sendPasswordCode(user.email);
      setEmailMessage(`Código enviado para o email ${response.email}. Ele vale ${response.expires_in} segundos.`);
      setSuccess("Verifique sua caixa de entrada.");
    } catch (err) {
      setError(errorMessage(err, "Erro ao enviar código."));
    } finally {
      setLoadingCode(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (!/^\d{6}$/.test(code.trim())) return setError("Digite o código de 6 dígitos recebido.");

    const passwordError = validatePassword(password);
    if (passwordError) return setError(passwordError);

    setShowLogoutWarning(true);
  }

  async function confirmUpdatePassword() {
    if (!user) return;
    setLoadingUpdate(true);
    setShowLogoutWarning(false);

    try {
      await resetPassword(user.email, code.trim(), password);
      setSuccess("Senha atualizada com sucesso. Faça login novamente.");
      window.setTimeout(async () => {
        await signOut();
        navigate("/");
      }, 1200);
    } catch (err) {
      setError(errorMessage(err, "Código inválido, expirado ou senha não atualizada."));
    } finally {
      setLoadingUpdate(false);
    }
  }

  return (
    <div className="mx-auto max-w-xl">
      <Reveal>
        <Card className="glass">
          <CardHeader>
            <CardTitle>Recuperar senha</CardTitle>
            <CardDescription>Receba um código no email da sua conta para criar uma nova senha.</CardDescription>
          </CardHeader>

          <CardContent className="flex flex-col gap-5">
            <FormMessage error={error} success={success || emailMessage} />

            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-muted-foreground text-sm">O código será enviado para {user?.email ?? "o email cadastrado"}.</p>
              <Button type="button" variant="outline" onClick={handleSendCode} loading={loadingCode} disabled={!user}>
                {!loadingCode && <Mail data-icon="inline-start" />}
                {loadingCode ? "Enviando..." : "Enviar código"}
              </Button>
            </div>

            <Separator />

            <form onSubmit={handleSubmit}>
              <FieldGroup>
                <Input label="Código" value={code} onChange={(event) => setCode(event.target.value)} placeholder="000000" inputMode="numeric" maxLength={6} className="text-center text-lg tracking-[0.4em]" />
                <PasswordField label="Nova senha" value={password} onChange={setPassword} placeholder="Mínimo 8 caracteres, maiúscula, minúscula e número" />
                <Button type="submit" loading={loadingUpdate}>
                  {loadingUpdate ? "Atualizando..." : "Atualizar senha"}
                </Button>
              </FieldGroup>
            </form>
          </CardContent>
        </Card>
      </Reveal>

      <ConfirmDialog
        open={showLogoutWarning}
        title="Atualizar senha"
        description="Ao atualizar sua senha, você será deslogado automaticamente e precisará entrar novamente."
        confirmLabel="Continuar"
        onConfirm={confirmUpdatePassword}
        onCancel={() => setShowLogoutWarning(false)}
      />
    </div>
  );
}
