import { useId, useState, type ComponentProps } from "react";
import { Eye, EyeOff } from "lucide-react";

import { Field, FieldLabel } from "@/components/ui/field";
import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupInput } from "@/components/ui/input-group";

interface PasswordFieldProps extends Omit<ComponentProps<typeof InputGroupInput>, "onChange" | "type"> {
  label: string;
  value: string;
  onChange: (value: string) => void;
}

export default function PasswordField({ label, value, onChange, ...rest }: PasswordFieldProps) {
  const id = useId();
  const [visible, setVisible] = useState(false);

  return (
    <Field>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <InputGroup>
        <InputGroupInput id={id} type={visible ? "text" : "password"} value={value} onChange={(event) => onChange(event.target.value)} {...rest} />
        <InputGroupAddon align="inline-end">
          <InputGroupButton size="icon-xs" onClick={() => setVisible((prev) => !prev)} aria-label={visible ? "Ocultar senha" : "Mostrar senha"}>
            {visible ? <EyeOff /> : <Eye />}
          </InputGroupButton>
        </InputGroupAddon>
      </InputGroup>
    </Field>
  );
}
