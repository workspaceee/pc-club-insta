import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Bot, Check, Copy, ExternalLink, Instagram, KeyRound, Link2, Send, Webhook, X } from "lucide-react";
import { Btn, Chip, Field, Loading, Pane, PaneHead, SecretField, SwitchRow, Tile } from "@/components/corbel/ui";
import { errText, fmtDateTime, useApi, useGet } from "@/lib/api";
import { useQueryClient } from "@tanstack/react-query";

import { tx } from "@/lib/i18n";
function CopyRow({ label, value, testId }: { label: string; value: string; testId: string }) {
  return (
    <Field label={label}>
      <div className="flex gap-2"><code className="cb-code flex-1 !py-2.5" data-testid={testId}>{value}</code>
        <Btn size="sm" onClick={() => { navigator.clipboard?.writeText(value); toast.success(tx("Скопировано")); }} title={tx("Копировать")}><Copy size={14} /></Btn></div>
    </Field>
  );
}

const Mark = ({ ok, label }: { ok: boolean; label: string }) => (
  <li className="flex items-center gap-2 text-[13px]"><span className={`grid h-5 w-5 place-items-center rounded-full ${ok ? "bg-[var(--cb-up-soft)] text-[var(--cb-up)]" : "bg-[var(--cb-down-soft)] text-[var(--cb-down)]"}`}>{ok ? <Check size={12} /> : <X size={12} />}</span>{label}</li>
);

function evText(e: any): string {
  const m = e?.summary;
  if (!m || typeof m !== "object") return String(m || e?.kind || tx("событие"));
  if (m.rejected) return tx("Отклонено: {0}", [m.rejected]);
  const parts = [m.handled && tx("сообщений: {0}", [m.handled]), m.duplicates && tx("повторов: {0}", [m.duplicates]), m.echo && tx("наших: {0}", [m.echo]),
    m.ignored && tx("пропущено: {0}{1}", [m.ignored, m.other_account_ids?.length ? tx(" (другой аккаунт {0})", [m.other_account_ids[0]]) : ""])].filter(Boolean);
  return parts.length ? parts.join(" · ") : tx("событие без сообщений");
}

export function InstagramPage() {
  const api = useApi();
  const qc = useQueryClient();
  const [sp, setSp] = useSearchParams();
  const q = useGet<any>(["ig"], "/integrations/instagram");
  const events = useGet<any[]>(["ig-events"], "/integrations/instagram/events", { refetchInterval: 15000 });
  const [form, setForm] = useState({ app_id: "", config_id: "", app_secret: "", verify_token: "" });
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState("");
  const [check, setCheck] = useState<any>(null);
  useEffect(() => { if (q.data) setForm((f) => ({ ...f, app_id: q.data.app_id, config_id: q.data.config_id || "" })); }, [q.data]);
  useEffect(() => {
    const o = sp.get("oauth");
    if (o === "ok") toast.success(tx("Instagram подключён"));
    if (o === "error") toast.error(tx("Не удалось подключить: {0}", [sp.get("message") || tx("ошибка")]));
    if (o) setSp({}, { replace: true });
  }, [sp, setSp]);
  if (q.isLoading || !q.data) return <Loading />;
  const s = q.data;
  const run = async (name: string, fn: () => Promise<any>, ok?: string) => {
    setBusy(name);
    try { const r = await fn(); if (r?.data?.state || r?.data?.app_id !== undefined) qc.setQueryData(["ig"], r.data.state || r.data); if (ok) toast.success(ok); return r; }
    catch (e) { toast.error(errText(e)); } finally { setBusy(""); }
  };
  const save = () => run("save", () => api.put("/integrations/instagram", form), tx("Настройки приложения сохранены")).then(() => setForm({ app_id: form.app_id, config_id: form.config_id, app_secret: "", verify_token: "" }));
  const oauth = async () => { const r = await run("oauth", () => api.get("/integrations/instagram/oauth/start")); if (r?.data?.url) window.location.href = r.data.url; };
  const manual = () => run("token", () => api.post("/integrations/instagram/token", { access_token: token }), tx("Токен принят")).then(() => setToken(""));
  const doCheck = async () => { const r = await run("check", () => api.post("/integrations/instagram/check")); if (r) setCheck(r.data); };
  const disconnect = () => window.confirm(tx("Отключить Instagram? AI перестанет отвечать в Direct.")) && run("disc", () => api.post("/integrations/instagram/disconnect"), tx("Instagram отключён"));
  return (
    <div className="grid gap-3" data-testid="instagram-page">
      <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
        <Tile tone={s.connected ? "mint" : "coral"} testId="ig-status">
          <div className="mb-3 flex items-center gap-2"><Instagram size={20} /><b className="text-[16px]">Instagram Direct</b></div>
          <p className="text-[21px] font-semibold tracking-[-0.02em]">{s.connected ? `@${s.username}` : tx("Не подключён")}</p>
          <ul className="cb-muted mt-3 grid gap-1 text-[13px]">
            <li>{tx("Вебхук-подписка:")} <b>{s.subscribed ? tx("активна") : tx("нет")}</b></li>
            <li>{tx("Токен действует до:")} <b>{s.connected && !s.token_expires_at ? tx("бессрочный") : fmtDateTime(s.token_expires_at)}</b>{s.api_host && <> · API: <b>{s.api_host === "facebook" ? tx("единый вход") : tx("вход через Instagram")}</b></>}</li>
            <li>{tx("Последний вебхук:")} <b>{fmtDateTime(s.last_webhook_at)}</b> {tx("· последняя отправка:")} <b>{fmtDateTime(s.last_send_at)}</b></li>
            <li>Graph API: <b>{s.graph_version}</b></li>
          </ul>
          {s.last_error && <p className="mt-3 rounded-[12px] bg-[var(--cb-glass-2)] p-2.5 text-[12.5px] text-[var(--cb-down)]" data-testid="ig-last-error">{s.last_error}</p>}
          <div className="mt-4 flex flex-wrap gap-2">
            <Btn size="sm" onClick={doCheck} loading={busy === "check"} testId="ig-check-btn">{tx("Проверить подключение")}</Btn>
            {s.connected && <Btn size="sm" variant="ghost" onClick={disconnect} loading={busy === "disc"} testId="ig-disconnect-btn">{tx("Отключить")}</Btn>}
          </div>
          {check && <ul className="mt-3 grid gap-1.5" data-testid="ig-check-result"><Mark ok={check.checks.app_id} label="App ID" /><Mark ok={check.checks.app_secret} label="App Secret" /><Mark ok={check.checks.verify_token} label="Verify token" /><Mark ok={check.checks.token} label={tx("Токен доступа")} /><Mark ok={check.checks.subscribed} label={tx("Подписка на сообщения")} />{check.checks.app_webhook !== undefined && <Mark ok={check.checks.app_webhook} label={tx("Вебхук приложения (поле messages)")} />}{check.detail && <li className="text-[12px] text-[var(--cb-down)]">{check.detail}</li>}<li className="cb-faint text-[12px]">{tx("Получено вебхуков: {0}", [check.webhook_events])}</li></ul>}
        </Tile>
        <Pane>
          <PaneHead icon={<KeyRound />} title={tx("1. Приложение Meta")} hint={tx("developers.facebook.com → ваше приложение → Сценарии использования → Instagram → Настроить")} />
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={tx("ID приложения")} hint={tx("Единый вход: Настройки приложения → Основное → «ID приложения». Вход через Instagram: ID приложения Instagram")}><input className="cb-input" value={form.app_id} onChange={(e) => setForm({ ...form, app_id: e.target.value })} data-testid="ig-app-id" /></Field>
            <SecretField label={tx("Секрет приложения")} view={s.app_secret} value={form.app_secret} onChange={(v) => setForm({ ...form, app_secret: v })} testId="ig-app-secret" />
            <Field label={tx("ID конфигурации (единый вход)")} hint={tx("API setup with Unified login → «ID конфигурации». Оставьте пустым для входа через Instagram")}><input className="cb-input" value={form.config_id} onChange={(e) => setForm({ ...form, config_id: e.target.value })} data-testid="ig-config-id" /></Field>
            <SecretField label={tx("Verify token вебхука")} view={s.verify_token} value={form.verify_token} onChange={(v) => setForm({ ...form, verify_token: v })} testId="ig-verify-token" hint={tx("Придумайте любую строку и введите её также в настройках Webhooks в Meta")} />
          </div>
          <div className="mt-4 grid gap-3"><CopyRow label={tx("Callback URL вебхука (поле messages)")} value={s.webhook_url} testId="ig-webhook-url" /><CopyRow label="OAuth Redirect URI" value={s.redirect_uri} testId="ig-redirect-uri" /></div>
          <div className="mt-4 flex flex-wrap justify-end gap-2">
            {(s.app_secret.set || s.verify_token.set || s.app_id) && <Btn variant="ghost" onClick={() => window.confirm(tx("Удалить сохранённые App ID, App Secret и Verify token?")) && run("clear", () => api.put("/integrations/instagram", { app_id: "", config_id: "", clear_app_secret: true, clear_verify_token: true }), tx("Данные приложения удалены")).then(() => setForm({ app_id: "", config_id: "", app_secret: "", verify_token: "" }))} loading={busy === "clear"} testId="ig-clear-app-btn">{tx("Очистить данные приложения")}</Btn>}
            <Btn variant="ink" onClick={save} loading={busy === "save"} testId="ig-save-btn">{tx("Сохранить")}</Btn></div>
        </Pane>
      </div>
      <div className="grid items-start gap-3 xl:grid-cols-2">
        <Pane>
          <PaneHead icon={<Link2 />} title={tx("2. Подключить аккаунт")} hint={tx("Профессиональный аккаунт клуба (Бизнес или Автор)")} />
          <Btn variant="ink" onClick={oauth} loading={busy === "oauth"} testId="ig-oauth-btn"><ExternalLink size={15} />{s.config_id ? tx("Войти через Instagram или Facebook") : tx("Войти через Instagram")}</Btn>
          <p className="cb-faint mt-3 text-[12px]">{tx("Запрашиваемые разрешения: {0}", [s.scopes.join(", ")])}</p>
          <div className="mt-5 grid gap-2 border-t border-[var(--cb-line)] pt-4">
            <SecretField label={tx("Или вставьте токен из кабинета Meta («Сгенерируйте маркеры доступа» → «Сгенерировать маркер»)")} view={s.access_token} value={token} onChange={setToken} testId="ig-manual-token" />
            <div><Btn onClick={manual} disabled={!token} loading={busy === "token"} testId="ig-token-btn">{tx("Подключить по токену")}</Btn></div>
          </div>
          <div className="mt-4"><SwitchRow title={tx("Принимать сообщения из Instagram")} hint={tx("Выключите, чтобы временно игнорировать вебхуки")} on={s.enabled} onChange={(v) => run("en", () => api.put("/integrations/instagram", { enabled: v }))} testId="ig-enabled" /></div>
        </Pane>
        <Pane testId="ig-events">
          <PaneHead icon={<Webhook />} title={tx("Последние вебхуки")} hint={tx("Сырые события от Meta для диагностики")} />
          {!events.data?.length ? <p className="cb-muted text-[13px]">{tx("Событий пока не было. После подключения напишите в Direct клуба с другого аккаунта.")}</p> : (
            <ul className="grid gap-1.5 text-[12.5px]">{events.data.map((e: any, i: number) => (
              <li key={e.id || i} className="flex items-center justify-between gap-2 rounded-[12px] bg-[var(--cb-surface-2)] px-3 py-2"><span className="truncate">{evText(e)}</span><span className="flex flex-none items-center gap-2">{e.status && <Chip>{e.status}</Chip>}<span className="cb-faint">{fmtDateTime(e.received_at)}</span></span></li>
            ))}</ul>
          )}
        </Pane>
      </div>
    </div>
  );
}

export function TelegramPage() {
  const api = useApi();
  const qc = useQueryClient();
  const q = useGet<any>(["tg"], "/integrations/telegram");
  const [token, setToken] = useState("");
  const [chat, setChat] = useState<string | null>(null);
  const [chats, setChats] = useState<any[] | null>(null);
  const [busy, setBusy] = useState("");
  if (q.isLoading || !q.data) return <Loading />;
  const s = q.data;
  const chatId = chat ?? s.chat_id;
  const run = async (name: string, fn: () => Promise<any>, ok?: string) => {
    setBusy(name);
    try { const r = await fn(); if (r?.data?.bot_token) qc.setQueryData(["tg"], r.data); if (ok) toast.success(ok); return r; } catch (e) { toast.error(errText(e)); } finally { setBusy(""); }
  };
  const save = () => run("save", () => api.put("/integrations/telegram", { bot_token: token, chat_id: chatId }), tx("Сохранено")).then(() => { setToken(""); setChat(null); });
  const find = async () => { const r = await run("chats", () => api.get("/integrations/telegram/chats")); if (r) setChats(r.data); };
  const test = async () => { const r = await run("test", () => api.post("/integrations/telegram/test")); if (r) { r.data.ok ? toast.success(tx("Тестовое уведомление отправлено")) : toast.error(r.data.error); q.refetch(); } };
  const ready = s.bot_token.set && !!s.chat_id;
  return (
    <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]" data-testid="telegram-page">
      <Tile tone={ready ? "mint" : "coral"} testId="tg-status">
        <div className="mb-3 flex items-center gap-2"><Send size={19} /><b className="text-[16px]">{tx("Telegram для менеджера")}</b></div>
        <p className="text-[21px] font-semibold tracking-[-0.02em]">{ready ? (s.bot_username ? `@${s.bot_username}` : tx("Подключён")) : tx("Не настроен")}</p>
        <ul className="cb-muted mt-3 grid gap-1 text-[13px]"><li>{tx("Чат получателя:")} <b>{s.chat_id || "—"}</b></li><li>{tx("Последний тест:")} <b>{fmtDateTime(s.last_test_at)}</b></li>
          <li data-testid="tg-buttons-state">{tx("Кнопки Confirm / Cancel:")} <b className={s.buttons_ready ? "text-[var(--cb-up)]" : ""}>{s.buttons_ready ? tx("работают") : tx("не подключены — сохраните настройки")}</b></li></ul>
        <p className="cb-muted mt-3 text-[12.5px]">{tx("Бот присылает: каждую новую бронь от AI с кнопками ✅ Confirm / ❌ Cancel (после Confirm клиент получает чек в Direct) и каждую передачу диалога администратору.")}</p>
        {s.webhook_error && <p className="mt-3 rounded-[12px] bg-[var(--cb-glass-2)] p-2.5 text-[12.5px] text-[var(--cb-down)]" data-testid="tg-webhook-error">{s.webhook_error}</p>}
        {s.last_error && <p className="mt-3 rounded-[12px] bg-[var(--cb-glass-2)] p-2.5 text-[12.5px] text-[var(--cb-down)]" data-testid="tg-last-error">{s.last_error}</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <Btn size="sm" onClick={test} disabled={!ready} loading={busy === "test"} testId="tg-test-btn">{tx("Отправить тест")}</Btn>
          {s.bot_token.set && <Btn size="sm" variant="ghost" onClick={() => window.confirm(tx("Отключить Telegram-уведомления?")) && run("disc", () => api.post("/integrations/telegram/disconnect"), tx("Telegram отключён"))} testId="tg-disconnect-btn">{tx("Отключить")}</Btn>}
        </div>
      </Tile>
      <Pane>
        <PaneHead icon={<Bot />} title={tx("Настройка бота")} hint={tx("1) Создайте бота у @BotFather, вставьте токен и сохраните. 2) Напишите боту любое сообщение (или добавьте его в группу и напишите там). 3) Нажмите «Найти чаты», выберите чат и сохраните.")} />
        <div className="grid gap-3">
          <SecretField label={tx("Токен бота")} view={s.bot_token} value={token} onChange={setToken} testId="tg-token" />
          <Field label={tx("Chat ID менеджера или группы")}><div className="flex gap-2"><input className="cb-input" value={chatId} onChange={(e) => setChat(e.target.value)} data-testid="tg-chat-id" /><Btn onClick={find} disabled={!s.bot_token.set} loading={busy === "chats"} testId="tg-find-chats-btn">{tx("Найти чаты")}</Btn></div></Field>
          {chats && (chats.length === 0 ? <p className="cb-muted text-[13px]">{tx("Бот ещё не получал сообщений. Напишите ему и повторите.")}</p> : (
            <ul className="grid gap-1.5">{chats.map((c: any) => <li key={c.id}><button className="cb-row flex w-full items-center justify-between rounded-[12px] px-3 py-2 text-left text-[13px]" onClick={() => setChat(String(c.id))} data-testid={`tg-chat-${c.id}`}><span>{c.title || c.name || c.username || c.id}</span><span className="cb-faint">{c.type} · {c.id}</span></button></li>)}</ul>
          ))}
          {!s.bot_token.set && <p className="cb-faint text-[12px]">{tx("Сначала сохраните токен — потом можно найти чаты.")}</p>}
          <Field label={tx("Язык сообщений бота")} hint={tx("Кнопки всегда на английском")}>
            <select className="cb-input cb-select" value={s.language || "en"} onChange={(e) => run("lang", () => api.put("/integrations/telegram", { language: e.target.value }), tx("Сохранено"))} data-testid="tg-language">
              <option value="en">English</option><option value="ru">Русский</option>
            </select>
          </Field>
          <SwitchRow title={tx("Отправлять уведомления")} on={s.enabled} onChange={(v) => run("en", () => api.put("/integrations/telegram", { enabled: v }))} testId="tg-enabled" />
          <div className="flex justify-end"><Btn variant="ink" onClick={save} disabled={!token && chatId === s.chat_id} loading={busy === "save"} testId="tg-save-btn">{tx("Сохранить")}</Btn></div>
        </div>
      </Pane>
    </div>
  );
}
