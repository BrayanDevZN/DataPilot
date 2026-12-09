import type { ComponentProps } from "react";

import { Button as UiButton } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";

interface ButtonProps extends ComponentProps<typeof UiButton> {
  loading?: boolean;
}

/** The shadcn button with a `loading` state (spinner + disabled). */
export default function Button({ loading = false, disabled, children, ...props }: ButtonProps) {
  return (
    <UiButton disabled={disabled || loading} {...props}>
      {loading && <Spinner data-icon="inline-start" />}
      {children}
    </UiButton>
  );
}
