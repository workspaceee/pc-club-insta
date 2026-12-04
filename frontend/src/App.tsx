import React from "react";
import BrainPage from "@/pages/BrainPage";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Show as ClerkShow, SignIn, SignUp, SignOutButton, useUser } from "@clerk/react";
import { Toaster } from "sonner";
import ClerkAuthProvider from "@/components/auth/ClerkAuthProvider";
import Shell, { AuthFrame } from "@/components/layout/Shell";
import { Loading } from "@/components/corbel/ui";
import { useGet } from "@/lib/api";
import "@/styles/corbel.css";
import "@/App.css";
import Dashboard from "@/pages/Dashboard";
import Conversations from "@/pages/Conversations";
import TestChat from "@/pages/TestChat";
import Bookings from "@/pages/Bookings";
import { BusinessPage, AIPage, TemplatesPage, RiskPage } from "@/pages/SettingsPages";
import Knowledge from "@/pages/Knowledge";
import { TariffsPage, BookingSettingsPage } from "@/pages/CatalogPages";
import { InstagramPage, TelegramPage } from "@/pages/Integrations";
import { AuditPage, UsersPage } from "@/pages/Journal";

import { tx } from "@/lib/i18n";
const Show = ClerkShow as any;

function Pending() {
  const { user } = useUser();
  return (
    <AuthFrame>
      <div className="cb-pane max-w-md p-7 text-center" data-testid="pending-access">
        <h2 className="mb-2 text-[22px] font-semibold tracking-[-0.02em]">{tx("Доступ ожидает подтверждения")}</h2>
        <p className="cb-muted mb-5 text-[14px]">{tx("Аккаунт {0} создан. Администратор клуба должен выдать вам роль в разделе «Доступ к панели».", [user?.primaryEmailAddress?.emailAddress])}</p>
        <SignOutButton><button className="cb-btn cb-btn-ink" data-testid="signout-btn">{tx("Выйти")}</button></SignOutButton>
      </div>
    </AuthFrame>
  );
}

/** Admin-only page: managers are sent back to the dashboard. */
function AdminRoute({ admin, children }: { admin: boolean; children: React.ReactElement }) {
  return admin ? children : <Navigate to="/" replace />;
}

function Panel() {
  const me = useGet<any>(["me"], "/me");
  if (me.isLoading) return <Loading />;
  if (me.error) return <div className="p-6">{tx("Не удалось загрузить профиль. Обновите страницу.")}</div>;
  const role = me.data.role;
  if (role === "pending") return <Pending />;
  const admin = role === "admin";
  return (
    <Shell role={role}>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/conversations" element={<Conversations />} />
        <Route path="/conversations/:id" element={<Conversations />} />
        <Route path="/test-chat" element={<TestChat />} />
        <Route path="/bookings" element={<Bookings />} />
        <Route path="/settings/business" element={<AdminRoute admin={admin}><BusinessPage /></AdminRoute>} />
        <Route path="/settings/ai" element={<AdminRoute admin={admin}><AIPage /></AdminRoute>} />
        <Route path="/settings/brain" element={<AdminRoute admin={admin}><BrainPage /></AdminRoute>} />
        <Route path="/settings/knowledge" element={<AdminRoute admin={admin}><Knowledge /></AdminRoute>} />
        <Route path="/settings/templates" element={<AdminRoute admin={admin}><TemplatesPage /></AdminRoute>} />
        <Route path="/settings/tariffs" element={<AdminRoute admin={admin}><TariffsPage /></AdminRoute>} />
        <Route path="/settings/booking" element={<AdminRoute admin={admin}><BookingSettingsPage /></AdminRoute>} />
        <Route path="/settings/risk" element={<AdminRoute admin={admin}><RiskPage /></AdminRoute>} />
        <Route path="/settings/instagram" element={<AdminRoute admin={admin}><InstagramPage /></AdminRoute>} />
        <Route path="/settings/telegram" element={<AdminRoute admin={admin}><TelegramPage /></AdminRoute>} />
        <Route path="/audit" element={<AdminRoute admin={admin}><AuditPage /></AdminRoute>} />
        <Route path="/users" element={<AdminRoute admin={admin}><UsersPage /></AdminRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Shell>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ClerkAuthProvider>
        <Toaster position="top-right" richColors />
        <Routes>
          <Route path="/sign-in/*" element={<AuthFrame><SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" withSignUp /></AuthFrame>} />
          <Route path="/sign-up/*" element={<AuthFrame><SignUp routing="path" path="/sign-up" signInUrl="/sign-in" /></AuthFrame>} />
          <Route path="/*" element={<>
            <Show when="signed-in"><Panel /></Show>
            <Show when="signed-out"><Navigate to="/sign-in" replace /></Show>
          </>} />
        </Routes>
      </ClerkAuthProvider>
    </BrowserRouter>
  );
}
