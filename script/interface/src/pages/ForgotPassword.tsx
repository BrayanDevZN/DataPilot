import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import AuthLayout from "../components/AuthLayout";
import Input from "../components/Input";
import Button from "../components/Button";

import { sendPasswordCode } from "../api/auth";
import { saveResetEmail } from "../utils/registerFlow";
import { errorMessage } from "../utils/errors";

export default function ForgotPassword() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleNext(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    const cleanEmail = email.trim().toLowerCase();
    if (!cleanEmail) return setError("Digite seu e-mail.");
    if (!cleanEmail.endsWith("@gmail.com")) return setError("O e-mail precisa terminar com @gmail.com.");

    setLoading(true);
    try {
      // 404 here means there is no account with this email.
      await sendPasswordCode(cleanEmail);
      saveResetEmail(cleanEmail);
      navigate("/forgot-password-code");
    } catch (err) {
      setError(errorMessage(err, "Erro ao verificar conta."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout title="Recuperar senha" subtitle="Digite seu e-mail para receber o código de recuperação.">
      <form className="forgot-form" onSubmit={handleNext}>
        <Input
          label="E-mail"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="exemplo@gmail.com"
        />

        {error && <p className="error-message">{error}</p>}

        <Button type="submit" disabled={loading}>
          {loading ? "Verificando..." : "Prosseguir"}
        </Button>

        <div className="auth-links">
          <Link to="/">Voltar ao login</Link>
        </div>
      </form>
    </AuthLayout>
  );
}
