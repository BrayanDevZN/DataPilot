import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import AuthLayout from "@/components/AuthLayout";
import Button from "@/components/Button";
import FormMessage from "@/components/FormMessage";
import Input from "@/components/Input";
import { FieldGroup } from "@/components/ui/field";

import { createFirstAdmin } from "../api/admin";
import { createUser } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { getRegisterData, isAdminSignup, removeRegisterData, setAdminSignup } from "../utils/registerFlow";
import { errorMessage } from "../utils/errors";

export default function RegisterCode() {
  const navigate = useNavigate();
  const { setUser } = useAuth();

  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const registerData = getRegisterData();
      if (!registerData) throw new Error("Dados de cadastro não encontrados.");

      // Creating the account also logs the user in (the backend sets the session cookies).
      const admin = isAdminSignup();
      const payload = { ...registerData, code: code.trim() };
      const response = admin ? await createFirstAdmin(payload) : await createUser(payload);
      if (!response.user) throw new Error("Código inválido.");

      setUser(response.user);
      removeRegisterData();
      setAdminSignup(false);
      navigate("/profile-photo-setup");
    } catch (err) {
      setError(errorMessage(err, "Erro ao criar conta."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout title={isAdminSignup() ? "Confirmar dono" : "Confirmar cadastro"} subtitle="Digite o código de 6 dígitos enviado para seu email.">
      <form onSubmit={handleCreate}>
        <FieldGroup>
          <Input label="Código" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} placeholder="000000" className="text-center text-xl tracking-[0.5em]" autoFocus />

          <FormMessage error={error} />

          <Button type="submit" size="lg" loading={loading}>
            {loading ? "Criando conta..." : "Criar conta"}
          </Button>
        </FieldGroup>
      </form>
    </AuthLayout>
  );
}
