import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import { Separator } from "@/components/ui/separator";

import { GOOGLE_CLIENT_ID, loginWithGoogle } from "../api/google";
import { useAuth } from "../auth/AuthContext";
import { takeDestination } from "../utils/afterLogin";
import { errorMessage } from "../utils/errors";

const SCRIPT_URL = "https://accounts.google.com/gsi/client";

interface GoogleIdentity {
  accounts: {
    id: {
      initialize: (config: { client_id: string; callback: (response: { credential?: string }) => void }) => void;
      renderButton: (parent: HTMLElement, options: Record<string, string | number>) => void;
    };
  };
}

declare global {
  interface Window {
    google?: GoogleIdentity;
  }
}

let scriptLoading: Promise<void> | null = null;

function loadGoogleScript(): Promise<void> {
  if (window.google) return Promise.resolve();
  scriptLoading ??= new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => {
      scriptLoading = null;
      reject(new Error("Não foi possível carregar o login do Google."));
    };
    document.head.appendChild(script);
  });
  return scriptLoading;
}

interface GoogleButtonProps {
  onError: (message: string) => void;
  /** "register" warns when the e-mail already has an account instead of logging in. */
  intent?: "login" | "register" | "owner";
}

/** "Continue with Google": signs in, and makes the account if the e-mail has none yet. */
export default function GoogleButton({ onError, intent = "login" }: GoogleButtonProps) {
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const holder = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return;
    let cancelled = false;

    async function handleCredential(credential?: string) {
      if (!credential) return onError("O Google não enviou a credencial.");
      setBusy(true);
      try {
        const response = await loginWithGoogle(credential, intent);
        if (!response.authenticated || !response.user) throw new Error("Não foi possível entrar com o Google.");
        setUser(response.user);
        navigate(takeDestination());
      } catch (err) {
        onError(errorMessage(err, "Erro ao entrar com o Google."));
      } finally {
        setBusy(false);
      }
    }

    loadGoogleScript()
      .then(() => {
        if (cancelled || !holder.current || !window.google) return;
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: (response) => void handleCredential(response.credential),
        });
        window.google.accounts.id.renderButton(holder.current, {
          type: "standard",
          theme: "outline",
          size: "large",
          text: "continue_with",
          shape: "pill",
          width: 320,
          locale: "pt-BR",
        });
      })
      .catch((err) => onError(errorMessage(err, "Não foi possível carregar o login do Google.")));

    return () => {
      cancelled = true;
    };
  }, [navigate, onError, setUser, intent]);

  if (!GOOGLE_CLIENT_ID) return null;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-3">
        <Separator className="flex-1" />
        <span className="text-muted-foreground text-xs">ou</span>
        <Separator className="flex-1" />
      </div>
      <div ref={holder} className={`flex justify-center ${busy ? "pointer-events-none opacity-60" : ""}`} aria-busy={busy} />
    </div>
  );
}
