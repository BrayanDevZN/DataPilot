import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { rememberDestination } from "../utils/afterLogin";
import Loading from "./Loading";

export default function PrivateRoute({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") return <Loading label="Carregando..." overlay />;
  if (status === "anonymous") {
    rememberDestination(location.pathname + location.search);
    return <Navigate to="/" replace />;
  }
  return children;
}
