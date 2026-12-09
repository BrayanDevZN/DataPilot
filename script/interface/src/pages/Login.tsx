import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BarChart3, BrainCircuit, ShieldCheck } from "lucide-react";

import Input from "../components/Input";
import Button from "../components/Button";

import { login, sendAuth2Code } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { errorMessage } from "../utils/errors";

export default function Login() {
  const navigate = useNavigate();
  const { status, setUser } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [awaitingCode, setAwaitingCode] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (status === "authenticated") navigate("/home");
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
      navigate("/home");
    } catch (err) {
      setError(errorMessage(err, "Erro ao fazer login."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-screen">
      <section className="login-left">
        <div className="brand login-brand">
          <img src="/favicon.svg" alt="Logo DataPilot AI" className="login-brand-logo" />

          <h1>
            DataPilot <span>AI</span>
          </h1>
        </div>

        <div className="hero-text">
          <h2>
            Gestão financeira <br />
            inteligente com <span>IA</span>
          </h2>

          <p>Envie planilhas, acompanhe dashboards e receba insights práticos para tomar decisões melhores.</p>
        </div>

        <div className="feature-list">
          <div className="feature-item">
            <div>
              <BarChart3 size={24} />
            </div>

            <span>
              <strong>Visualização financeira completa</strong>
              Gere análises, gráficos e relatórios de forma simples.
            </span>
          </div>

          <div className="feature-item">
            <div>
              <BrainCircuit size={24} />
            </div>

            <span>
              <strong>Copiloto financeiro com IA</strong>
              Receba respostas inteligentes a partir dos seus dados.
            </span>
          </div>

          <div className="feature-item">
            <div>
              <ShieldCheck size={24} />
            </div>

            <span>
              <strong>Segurança e privacidade</strong>
              Acesso protegido sem alterar sua estrutura de autenticação.
            </span>
          </div>
        </div>
      </section>

      <section className="login-right">
        <form className="login-card" onSubmit={handleLogin}>
          <h2>Bem-vindo de volta!</h2>
          <p>Faça login para acessar sua conta.</p>

          <Input
            label="E-mail"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="seu@email.com"
            autoComplete="email"
            disabled={awaitingCode}
          />

          <div className="input-group">
            <label>Senha</label>

            <div className="password-field">
              <input
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Digite sua senha"
                autoComplete="current-password"
                disabled={awaitingCode}
              />

              <button type="button" onClick={() => setShowPassword((prev) => !prev)}>
                {showPassword ? "Ocultar" : "Mostrar"}
              </button>
            </div>
          </div>

          {awaitingCode && (
            <Input
              label="Código de autenticação"
              inputMode="numeric"
              maxLength={6}
              value={code}
              onChange={(event) => setCode(event.target.value)}
              placeholder="Código enviado para seu e-mail"
              autoComplete="one-time-code"
            />
          )}

          <div className="login-options">
            <label>
              <input type="checkbox" defaultChecked />
              Lembrar de mim
            </label>

            <Link to="/forgot-password">Esqueci minha senha</Link>
          </div>

          {error && <p className="error-message">{error}</p>}

          <Button type="submit" disabled={loading}>
            {loading ? "Entrando..." : awaitingCode ? "Confirmar código" : "Entrar"}
          </Button>

          <div className="divider">
            <span>ou</span>
          </div>

          <p className="create-account">
            Ainda não tem uma conta? <Link to="/register">Criar conta</Link>
          </p>
        </form>

        <div className="secure-text">
          <strong>Seus dados protegidos com segurança</strong>
          <p>Utilizamos autenticação para proteger suas informações.</p>
        </div>
      </section>
    </main>
  );
}
