import type { ReactNode } from "react";

interface ButtonProps {
  children: ReactNode;
  type?: "button" | "submit" | "reset";
  onClick?: () => void;
  disabled?: boolean;
}

export default function Button({ children, type = "button", onClick, disabled = false }: ButtonProps) {
  return (
    <button type={type} onClick={onClick} disabled={disabled} className="primary-button">
      {children}
    </button>
  );
}
