import { ReactNode, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClerkProvider as ClerkProviderBase } from "@clerk/react";
const ClerkProvider = ClerkProviderBase as any;
import { enUS, ruRU } from "@clerk/localizations";

import { LANG, tx } from "@/lib/i18n";
const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const appearance = {
  variables: { colorPrimary: "#121212", colorForeground: "#121212", fontFamily: "Manrope, Urbanist, 'Segoe UI', sans-serif", borderRadius: "14px" },
};

// Starts Clerk from the backend's runtime config, so deploy's live keys need no rebuild.
export default function ClerkAuthProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const [config, setConfig] = useState<any>(null);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const load = async (attempt = 0) => {
      try {
        const cfg = await (await fetch(`${BACKEND_URL}/api/clerk/config`)).json();
        if (cfg.enabled) return cancelled || setConfig(cfg);
      } catch {}
      if (cancelled) return;
      if (attempt >= 20) return setUnavailable(true);
      setTimeout(() => load(attempt + 1), 1500);
    };
    load();
    return () => { cancelled = true; };
  }, []);

  if (unavailable) return <p style={{ padding: 24 }}>{tx("Вход временно недоступен. Обновите страницу.")}</p>;
  if (!config) return null;
  return (
    <ClerkProvider
      publishableKey={config.publishable_key}
      proxyUrl={config.proxy_url || undefined}
      appearance={appearance}
      localization={LANG === "en" ? enUS : ruRU}
      routerPush={(to: string) => navigate(to)}
      routerReplace={(to: string) => navigate(to, { replace: true })}
      signInUrl="/sign-in"
      signUpUrl="/sign-up"
      signInFallbackRedirectUrl="/"
      signUpFallbackRedirectUrl="/"
      afterSignOutUrl="/"
    >
      {children}
    </ClerkProvider>
  );
}
