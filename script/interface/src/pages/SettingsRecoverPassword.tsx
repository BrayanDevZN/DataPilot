import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import AppLayout from "../components/AppLayout";
import Button from "../components/Button";
import PasswordField from "../components/PasswordField";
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
    <AppLayout>
      <main className="settings-page">
        <section className="settings-card">
          <div className="settings-header">
            <h1>Recuperar senha</h1>
            <p>Receba um código no email da sua conta para criar uma nova senha.</p>
          </div>

          {error && <p className="error-message">{error}</p>}
          {success && <p className="success-message">{success}</p>}
          {emailMessage && <p className="success-message">{emailMessage}</p>}

          <div className="settings-section">
            <div>
              <h2>Enviar código</h2>
              <p>O código será enviado para o email cadastrado na sua conta.</p>
            </div>

            <Button type="button" onClick={handleSendCode} disabled={loadingCode || !user}>
              {loadingCode ? "Enviando..." : "Enviar código"}
            </Button>
          </div>

          <form className="settings-section" onSubmit={handleSubmit}>
            <div>
              <h2>Nova senha</h2>
              <p>Digite o código recebido e escolha uma nova senha.</p>

              <ul className="password-rules">
                <li>Mínimo de 8 caracteres</li>
                <li>Pelo menos uma letra maiúscula</li>
                <li>Pelo menos uma letra minúscula</li>
                <li>Pelo menos um número</li>
              </ul>
            </div>

            <label className="settings-label">
              Código
              <input value={code} onChange={(event) => setCode(event.target.value)} placeholder="Digite o código" inputMode="numeric" maxLength={6} />
            </label>

            <PasswordField label="Nova senha" value={password} onChange={setPassword} placeholder="Digite a nova senha" />

            <Button type="submit" disabled={loadingUpdate}>
              {loadingUpdate ? "Atualizando..." : "Atualizar senha"}
            </Button>
          </form>
        </section>
      </main>

      {showLogoutWarning && (
        <div className="modal-overlay">
          <div className="delete-modal-card">
            <h2>Atualizar senha</h2>

            <p>Ao atualizar sua senha, você será deslogado automaticamente e precisará entrar novamente.</p>

            <div className="delete-modal-actions">
              <button type="button" className="modal-cancel" onClick={() => setShowLogoutWarning(false)}>
                Cancelar
              </button>

              <button type="button" className="modal-confirm" onClick={confirmUpdatePassword}>
                Continuar
              </button>
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
}
