import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import Loading from "./Loading";

export default function PrivateRoute({ children }: { children: ReactNode }) {
  const { status } = useAuth();

  if (status === "loading") return <Loading label="Carregando..." overlay />;
  if (status === "anonymous") return <Navigate to="/" replace />;
  return children;
}
