import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";

interface PasswordFieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
}

export default function PasswordField({ label, value, onChange, placeholder }: PasswordFieldProps) {
  const [visible, setVisible] = useState(false);

  return (
    <label className="settings-label settings-dp-field">
      {label}
      <div className="password-row settings-dp-password-row">
        <input type={visible ? "text" : "password"} value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} />

        <button type="button" onClick={() => setVisible((prev) => !prev)} aria-label={visible ? "Ocultar senha" : "Mostrar senha"}>
          {visible ? <EyeOff size={17} /> : <Eye size={17} />}
          <span>{visible ? "Ocultar" : "Mostrar"}</span>
        </button>
      </div>
    </label>
  );
}
