import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import AuthLayout from "@/components/AuthLayout";
import Button from "@/components/Button";
import FormMessage from "@/components/FormMessage";
import Input from "@/components/Input";
import PasswordField from "@/components/PasswordField";
import { FieldGroup } from "@/components/ui/field";

import { resetPassword } from "../api/auth";
import { getResetEmail, removeResetEmail } from "../utils/registerFlow";
import { errorMessage } from "../utils/errors";

function validateForm(code: string, password: string): string | null {
  if (!code.trim()) return "Digite o código.";
  if (code.trim().length !== 6) return "O código precisa ter 6 dígitos.";
  if (!password) return "Digite a nova senha.";
  if (password.length < 8) return "A senha precisa ter no mínimo 8 caracteres.";
  if (!/[A-Z]/.test(password)) return "A senha precisa ter uma letra maiúscula.";
  if (!/[a-z]/.test(password)) return "A senha precisa ter uma letra minúscula.";
  if (!/[0-9]/.test(password)) return "A senha precisa ter pelo menos um número.";
  return null;
}

export default function ForgotPasswordCode() {
  const navigate = useNavigate();

  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleUpdatePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    const formError = validateForm(code, password);
    if (formError) return setError(formError);

    setLoading(true);
    try {
      const email = getResetEmail();
      if (!email) throw new Error("Email de recuperação não encontrado.");

      await resetPassword(email, code.trim(), password);

      removeResetEmail();
      setSuccess("Senha atualizada com sucesso.");
      setTimeout(() => navigate("/"), 1200);
    } catch (err) {
      setError(errorMessage(err, "Erro ao atualizar senha."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout title="Nova senha" subtitle="Digite o código recebido e escolha sua nova senha.">
      <form onSubmit={handleUpdatePassword}>
        <FieldGroup>
          <Input label="Código" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} placeholder="000000" className="text-center text-xl tracking-[0.5em]" autoFocus />
          <PasswordField label="Nova senha" value={password} onChange={setPassword} placeholder="Digite a nova senha" />

          <FormMessage error={error} success={success} />

          <Button type="submit" size="lg" loading={loading}>
            {loading ? "Atualizando..." : "Atualizar senha"}
          </Button>
        </FieldGroup>
      </form>
    </AuthLayout>
  );
}
