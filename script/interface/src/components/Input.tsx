import type { InputHTMLAttributes } from "react";

interface InputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "className"> {
  label: string;
}

export default function Input({ label, type = "text", ...rest }: InputProps) {
  return (
    <div className="input-group">
      <label>{label}</label>
      <input type={type} {...rest} />
    </div>
  );
}
