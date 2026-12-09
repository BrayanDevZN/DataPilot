import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { Toaster } from "@/components/ui/sonner";

import { AuthProvider } from "./auth/AuthContext";
import Loading from "./components/Loading";
import PrivateRoute from "./components/PrivateRoute";
import AppShell from "./components/layout/AppShell";

import Chat from "./pages/Chat";
import Admin from "./pages/Admin";
import Collaborations from "./pages/Collaborations";
import DataSources from "./pages/DataSources";
import ForgotPassword from "./pages/ForgotPassword";
import ForgotPasswordCode from "./pages/ForgotPasswordCode";
import Help from "./pages/Help";
import Home from "./pages/Home";
import JoinDashboard from "./pages/JoinDashboard";
import Login from "./pages/Login";
import ProfilePhotoSetup from "./pages/ProfilePhotoSetup";
import Register from "./pages/Register";
import RegisterCode from "./pages/RegisterCode";
import Settings from "./pages/Settings";
import SettingsRecoverPassword from "./pages/SettingsRecoverPassword";

const Dashboards = lazy(() => import("./pages/Dashboards"));

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/register/admin" element={<Register admin />} />
          <Route path="/register-code" element={<RegisterCode />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/forgot-password-code" element={<ForgotPasswordCode />} />

          <Route
            path="/profile-photo-setup"
            element={
              <PrivateRoute>
                <ProfilePhotoSetup />
              </PrivateRoute>
            }
          />

          <Route
            element={
              <PrivateRoute>
                <AppShell />
              </PrivateRoute>
            }
          >
            <Route path="/home" element={<Home />} />
            <Route
              path="/dashboards"
              element={
                <Suspense fallback={<Loading label="Carregando dashboard" />}>
                  <Dashboards />
                </Suspense>
              }
            />
            <Route path="/data-sources" element={<DataSources />} />
            <Route path="/collaborations" element={<Collaborations />} />
            <Route path="/admin" element={<Admin />} />
            <Route path="/join/:token" element={<JoinDashboard />} />
            <Route path="/chat" element={<Chat />} />
            <Route path="/chat/:conversationId" element={<Chat />} />
            <Route path="/help" element={<Help />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/settings/recover-password" element={<SettingsRecoverPassword />} />
          </Route>

          <Route path="*" element={<Navigate to="/home" replace />} />
        </Routes>

        <Toaster richColors position="top-right" />
      </AuthProvider>
    </BrowserRouter>
  );
}
