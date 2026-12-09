import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { ShieldAlert } from "lucide-react";

import AuthLayout from "@/components/AuthLayout";
import Button from "@/components/Button";
import FormMessage from "@/components/FormMessage";
import GoogleButton from "@/components/GoogleButton";
import Input from "@/components/Input";
import PasswordField from "@/components/PasswordField";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

import { isAdminSignupOpen } from "../api/admin";
import { sendCreateCode } from "../api/auth";
import { saveRegisterData, setAdminSignup } from "../utils/registerFlow";
import { errorMessage } from "../utils/errors";

interface RegisterForm {
  name: string;
  username: string;
  email: string;
  age: string;
  gender: string;
  password: string;
}

function validateForm(form: RegisterForm): string | null {
  const { password } = form;

  if (!form.name.trim()) return "Digite seu nome.";
  if (!/^[a-zA-Z0-9_]{3,30}$/.test(form.username.trim())) {
    return "O nome de usuário deve ter entre 3 e 30 caracteres e usar apenas letras, números ou _.";
  }
  if (!form.email.trim()) return "Digite seu email.";
  if (!form.email.trim().endsWith("@gmail.com")) return "O email precisa terminar com @gmail.com.";
  if (!form.age || Number(form.age) <= 0) return "Digite uma idade válida.";
  if (!form.gender) return "Selecione seu gênero.";
  if (!password) return "Digite uma senha.";
  if (password.length < 8) return "A senha precisa ter no mínimo 8 caracteres.";
  if (!/[A-Z]/.test(password)) return "A senha precisa ter pelo menos uma letra maiúscula.";
  if (!/[a-z]/.test(password)) return "A senha precisa ter pelo menos uma letra minúscula.";
  if (!/[0-9]/.test(password)) return "A senha precisa ter pelo menos um número.";
  return null;
}

export default function Register({ admin = false }: { admin?: boolean }) {
  const navigate = useNavigate();

  const [form, setForm] = useState<RegisterForm>({ name: "", username: "", email: "", age: "", gender: "", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  // on /register/admin: null while checking, false when an administrator already exists
  const [adminOpen, setAdminOpen] = useState<boolean | null>(admin ? null : true);

  useEffect(() => {
    if (!admin) return;
    isAdminSignupOpen()
      .then(setAdminOpen)
      .catch(() => setAdminOpen(true)); // the server decides again when the account is made
  }, [admin]);

  function updateField(field: keyof RegisterForm, value: string) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleNext(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    const formError = validateForm(form);
    if (formError) return setError(formError);

    setLoading(true);
    try {
      const email = form.email.trim().toLowerCase();
      // 409 here means the email already has an account.
      await sendCreateCode(email);

      setAdminSignup(admin);
      saveRegisterData({
        name: form.name.trim(),
        username: form.username.trim().toLowerCase(),
        email,
        age: Number(form.age),
        gender: form.gender,
        password: form.password,
      });
      navigate("/register-code");
    } catch (err) {
      setError(errorMessage(err, "Erro ao iniciar cadastro."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout title={admin ? "Criar dono" : "Criar conta"} subtitle={admin ? "Esta conta será a dona da plataforma, acima dos administradores." : "Preencha seus dados para começar."} footer={<Link to="/" className="text-muted-foreground hover:text-primary text-sm underline-offset-4 hover:underline">Já tenho conta</Link>}>
      {adminOpen === false ? (
        <Alert variant="destructive">
          <ShieldAlert />
          <AlertTitle>Já existe um dono</AlertTitle>
          <AlertDescription>Esta página só cria o primeiro dono da plataforma. Peça ao dono para mudar o seu cargo no painel.</AlertDescription>
        </Alert>
      ) : (
      <form onSubmit={handleNext}>
        <FieldGroup>
          <Input label="Nome" value={form.name} onChange={(e) => updateField("name", e.target.value)} placeholder="Digite seu nome" />
          <Input label="E-mail" type="email" value={form.email} onChange={(e) => updateField("email", e.target.value)} placeholder="exemplo@gmail.com" />
          <Input label="Nome de usuário" value={form.username} onChange={(e) => updateField("username", e.target.value)} placeholder="Ex: brayan_dev" />

          <div className="grid gap-5 sm:grid-cols-2">
            <Input label="Idade" type="number" value={form.age} onChange={(e) => updateField("age", e.target.value)} placeholder="Sua idade" />

            <Field>
              <FieldLabel>Gênero</FieldLabel>
              <Select value={form.gender} onValueChange={(value) => updateField("gender", value)}>
                <SelectTrigger className="w-full">
                  <SelectValue placeholder="Selecione" />
                </SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    <SelectItem value="MASCULINO">Masculino</SelectItem>
                    <SelectItem value="FEMININO">Feminino</SelectItem>
                    <SelectItem value="PREFIRO NÃO DIZER">Prefiro não dizer</SelectItem>
                  </SelectGroup>
                </SelectContent>
              </Select>
            </Field>
          </div>

          <PasswordField label="Senha" value={form.password} onChange={(value) => updateField("password", value)} placeholder="Crie sua senha" />

          <FormMessage error={error} />

          <Button type="submit" size="lg" loading={loading}>
            {loading ? "Enviando..." : "Prosseguir"}
          </Button>
        </FieldGroup>
      </form>
      )}

      {adminOpen !== false && <GoogleButton onError={setError} intent={admin ? "owner" : "register"} />}
    </AuthLayout>
  );
}
