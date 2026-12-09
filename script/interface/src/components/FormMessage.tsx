import { AlertCircle, CheckCircle2 } from "lucide-react";

import { Alert, AlertDescription } from "@/components/ui/alert";

interface FormMessageProps {
  error?: string;
  success?: string;
}

/** The error or success line under a form. */
export default function FormMessage({ error, success }: FormMessageProps) {
  const text = error || success;
  if (!text) return null;

  return (
    <Alert variant={error ? "destructive" : "default"}>
      {error ? <AlertCircle /> : <CheckCircle2 />}
      <AlertDescription>{text}</AlertDescription>
    </Alert>
  );
}
