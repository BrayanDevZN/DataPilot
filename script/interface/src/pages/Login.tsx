import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { LogIn, ShieldCheck } from "lucide-react";

import AuthLayout from "@/components/AuthLayout";
import Button from "@/components/Button";
import FormMessage from "@/components/FormMessage";
import GoogleButton from "@/components/GoogleButton";
import Input from "@/components/Input";
import PasswordField from "@/components/PasswordField";
import { FieldGroup } from "@/components/ui/field";
import { Separator } from "@/components/ui/separator";

import { login, sendAuth2Code } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { takeDestination } from "../utils/afterLogin";
import { errorMessage } from "../utils/errors";

export default function Login() {
  const navigate = useNavigate();
  const { status, setUser } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [awaitingCode, setAwaitingCode] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (status === "authenticated") navigate(takeDestination());
  }, [status, navigate]);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    if (!email.trim()) return setError("Digite seu e-mail.");
    if (!password.trim()) return setError("Digite sua senha.");
    if (awaitingCode && code.trim().length !== 6) return setError("O código precisa ter 6 dígitos.");

    setLoading(true);
    try {
      const response = await login(email.trim().toLowerCase(), password, awaitingCode ? code.trim() : undefined);

      if (response.auth2_required) {
        await sendAuth2Code();
        setAwaitingCode(true);
        setCode("");
        return;
      }
      if (!response.authenticated || !response.user) throw new Error("E-mail ou senha inválidos.");

      setUser(response.user);
      navigate(takeDestination());
    } catch (err) {
      setError(errorMessage(err, "Erro ao fazer login."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="Bem-vindo de volta"
      subtitle="Entre para acessar seus dashboards."
      footer={
        <p className="text-muted-foreground flex items-center gap-2 text-xs">
          <ShieldCheck className="size-4" /> Seus dados protegidos com autenticação segura.
        </p>
      }
    >
      <form onSubmit={handleLogin}>
        <FieldGroup>
          <Input label="E-mail" type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="seu@gmail.com" autoComplete="email" disabled={awaitingCode} />
          <PasswordField label="Senha" value={password} onChange={setPassword} placeholder="Digite sua senha" autoComplete="current-password" disabled={awaitingCode} />

          {awaitingCode && (
            <Input
              label="Código de autenticação"
              inputMode="numeric"
              maxLength={6}
              value={code}
              onChange={(event) => setCode(event.target.value)}
              placeholder="Código enviado para seu e-mail"
              autoComplete="one-time-code"
              autoFocus
            />
          )}

          <FormMessage error={error} />

          <Button type="submit" size="lg" loading={loading}>
            {!loading && <LogIn data-icon="inline-start" />}
            {loading ? "Entrando..." : awaitingCode ? "Confirmar código" : "Entrar"}
          </Button>

          <Link to="/forgot-password" className="text-muted-foreground hover:text-primary text-center text-sm underline-offset-4 hover:underline">
            Esqueci minha senha
          </Link>
        </FieldGroup>
      </form>

      {!awaitingCode && <GoogleButton onError={setError} />}

      <Separator />

      <p className="text-muted-foreground text-center text-sm">
        Ainda não tem conta?{" "}
        <Link to="/register" className="text-primary font-medium underline-offset-4 hover:underline">
          Criar conta
        </Link>
      </p>
    </AuthLayout>
  );
}
