import type { ComponentProps } from "react";
import { useId } from "react";

import { Field, FieldLabel } from "@/components/ui/field";
import { Input as UiInput } from "@/components/ui/input";

interface InputProps extends ComponentProps<typeof UiInput> {
  label: string;
}

export default function Input({ label, id, ...rest }: InputProps) {
  const generated = useId();
  const inputId = id ?? generated;

  return (
    <Field>
      <FieldLabel htmlFor={inputId}>{label}</FieldLabel>
      <UiInput id={inputId} {...rest} />
    </Field>
  );
}
