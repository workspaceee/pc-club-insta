import { Field, FormSection, Loading, Pane, PaneHead, SaveBar, SecretField, SwitchRow, Btn, Chip } from "@/components/corbel/ui";
import { useSettingsForm } from "@/lib/useSettingsForm";
import { errText, useApi, useGet } from "@/lib/api";
import { formatMoney } from "@/lib/money";
import React, { useState } from "react";
import { toast } from "sonner";
import { BellRing, Brain, Coins, Bot, Building2, CalendarCheck, Cpu, Gauge, Hand, KeyRound, ListChecks, MapPin, MessageCircleQuestion, MessagesSquare, Puzzle, ShieldAlert, Sparkles, TimerReset } from "lucide-react";

import { tx } from "@/lib/i18n";
const T = (p: { v: string; on: (v: string) => void; rows?: number; testId?: string; ph?: string }) => <textarea className="cb-textarea" rows={p.rows || 3} value={p.v || ""} placeholder={p.ph} onChange={(e) => p.on(e.target.value)} data-testid={p.testId} />;
const I = (p: { v: any; on: (v: string) => void; testId?: string; type?: string; ph?: string }) => <input className="cb-input" type={p.type || "text"} value={p.v ?? ""} placeholder={p.ph} onChange={(e) => p.on(e.target.value)} data-testid={p.testId} />;

export function BusinessPage() {
  const f = useSettingsForm<any>("/settings/business", "s-business");
  if (!f.form) return <Loading rows={6} />;
  const b = f.form;
  const fld = (k: string, label: string, area = false, hint?: string, ph?: string) => (
    <Field label={label} wide={area} hint={hint}>{area ? <T v={b[k]} on={(v) => f.set({ [k]: v })} testId={`biz-${k}`} rows={3} ph={ph} /> : <I v={b[k]} on={(v) => f.set({ [k]: v })} testId={`biz-${k}`} ph={ph} />}</Field>
  );
  return (
    <div className="grid gap-3" data-testid="business-page">
      {b.is_sample && (
        <Pane className="flex flex-wrap items-center justify-between gap-2 !py-3">
          <span className="flex items-center gap-2 text-[13px]"><Chip tone="warn">{tx("Демо-данные")}</Chip>{tx("Замените пример своими данными — AI отвечает только по ним.")}</span>
        </Pane>
      )}
      <FormSection icon={<Building2 />} title={tx("О клубе")} hint={tx("Как клуб представляется клиентам. AI использует только эти данные.")} testId="biz-section-main">
        {fld("club_name", tx("Название клуба"))}{fld("business_name", tx("Юридическое название"))}
        {fld("description", tx("Описание"), true)}
      </FormSection>
      <CurrencySection b={b} set={f.set} />
      <FormSection icon={<MapPin />} title={tx("Контакты")} hint={tx("Адрес и связь — AI назовёт их по запросу клиента")} delay={0.04} testId="biz-section-contacts">
        {fld("address", tx("Адрес"))}{fld("phone", tx("Телефон"))}{fld("email", "Email")}{fld("website", tx("Сайт"))}{fld("instagram_handle", "Instagram")}
      </FormSection>
      <FormSection icon={<Puzzle />} title={tx("Услуги и зоны")} hint={tx("Что есть в клубе. Цены — в «Тарифах», места — в «Бронировании»")} delay={0.08} testId="biz-section-services">
        {fld("services", tx("Услуги"), true)}{fld("zones", tx("Игровые зоны и оборудование"), true)}
      </FormSection>
      <FormSection icon={<ListChecks />} title={tx("Дополнительно")} hint={tx("Особые дни, правила и всё, что стоит знать клиенту")} delay={0.12} testId="biz-section-extra">
        {fld("hours_note", tx("Примечание к графику"), true, tx("Часы работы по дням задаются в «Бронировании». Здесь — праздники, особые дни."))}
        {fld("extra_info", tx("Дополнительная информация"), true)}
      </FormSection>
      <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />
    </div>
  );
}

function CurrencySection({ b, set }: { b: any; set: (p: any) => void }) {
  const list = useGet<{ code: string; symbol: string; name: string; position: "before" | "after" }[]>(["currencies"], "/settings/currencies");
  const code = b.currency_code || "RUB";
  const pick = (c: string) => {
    const cur = list.data?.find((x) => x.code === c);
    set(cur ? { currency_code: c, currency: cur.symbol, currency_position: cur.position } : { currency_code: c });
  };
  return (
    <FormSection icon={<Coins />} title={tx("Валюта и цены")} hint={tx("В этой валюте AI называет цены, считает стоимость броней и показывает суммы в панели")} delay={0.02} testId="biz-section-currency">
      <Field label={tx("Валюта")}>
        <select className="cb-input cb-select" value={code} onChange={(e) => pick(e.target.value)} data-testid="biz-currency-code">
          {(list.data || []).map((c) => <option key={c.code} value={c.code}>{c.code} · {c.name} ({c.symbol})</option>)}
          <option value="CUSTOM">{tx("Своя валюта…")}</option>
        </select>
      </Field>
      <Field label={tx("Символ")} hint={tx("Как валюта пишется в ответах клиенту")}><I v={b.currency} on={(v) => set({ currency: v })} testId="biz-currency" ph="₽" /></Field>
      <Field label={tx("Положение символа")}>
        <div className="cb-seg" role="radiogroup" aria-label={tx("Положение символа")}>
          {([["after", "1 500 " + (b.currency || "₽")], ["before", (b.currency || "₽") + "1 500"]] as const).map(([k, l]) => (
            <button key={k} type="button" role="radio" aria-checked={(b.currency_position || "after") === k} className={`cb-seg-item ${(b.currency_position || "after") === k ? "is-on" : ""}`} onClick={() => set({ currency_position: k })} data-testid={`biz-currency-pos-${k}`}>{l}</button>
          ))}
        </div>
      </Field>
      <Field label={tx("Копейки / центы")}>
        <div className="cb-seg" role="radiogroup" aria-label={tx("Копейки")}>
          {([[0, tx("Целые суммы")], [2, tx("Два знака")]] as const).map(([k, l]) => (
            <button key={k} type="button" role="radio" aria-checked={(b.price_decimals || 0) === k} className={`cb-seg-item ${(b.price_decimals || 0) === k ? "is-on" : ""}`} onClick={() => set({ price_decimals: k })} data-testid={`biz-currency-dec-${k}`}>{l}</button>
          ))}
        </div>
      </Field>
      <div className="col-span-full flex flex-wrap items-center gap-2 rounded-[14px] bg-[var(--cb-surface-2)] px-3.5 py-2.5 text-[13px] shadow-[inset_0_0_0_1px_var(--cb-line)]" data-testid="biz-currency-preview">
        <span className="cb-faint">{tx("Так увидит клиент:")}</span>
        <b>{tx("VIP × 2 на 3 ч — ориентировочно {0}", [formatMoney(1500, b)])}</b>
        <span className="cb-faint">{tx("· {0} за час", [formatMoney(b.price_decimals >= 2 ? 250.5 : 250, b)])}</span>
      </div>
    </FormSection>
  );
}

export function AIPage() {
  const f = useSettingsForm<any>("/settings/ai", "s-ai");
  const api = useApi();
  const [key, setKey] = useState("");
  const [test, setTest] = useState<any>(null);
  const [testing, setTesting] = useState(false);
  if (!f.form) return <Loading rows={6} />;
  const a = f.form;
  const llm = a.llm;
  const setL = (p: any) => f.set({ llm: { ...llm, ...p } });
  const dirty = f.dirty || !!key;
  const save = () => f.save((x) => ({ ...x, llm: { ...x.llm, api_key: key || undefined } })).then(() => setKey(""));
  const runTest = async () => { setTesting(true); try { setTest((await api.post("/settings/ai/test")).data); } catch (e) { toast.error(errText(e)); } finally { setTesting(false); } };
  const models = a.suggested_models?.[llm.provider] || [];
  return (
    <div className="grid gap-3" data-testid="ai-page">
      <div className="grid items-start gap-3 xl:grid-cols-2">
        <Pane><PaneHead icon={<Bot />} title={tx("Роль и манера общения")} hint={tx("Администратор, а не собеседник: вежливо, кратко, по делу")} />
          <div className="grid gap-3">
            <Field label={tx("Имя AI-менеджера")}><I v={a.manager_name} on={(v) => f.set({ manager_name: v })} testId="ai-manager-name" /></Field>
            <Field label={tx("Инструкции и роль")}><T v={a.role_instructions} on={(v) => f.set({ role_instructions: v })} rows={4} testId="ai-role" /></Field>
            <Field label={tx("Стиль")}><T v={a.style} on={(v) => f.set({ style: v })} testId="ai-style" /></Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={tx("Краткость")}><select className="cb-input cb-select" value={a.brevity} onChange={(e) => f.set({ brevity: e.target.value })} data-testid="ai-brevity"><option value="short">{tx("Коротко (1–3 предложения)")}</option><option value="medium">{tx("Подробнее (до 5)")}</option></select></Field>
              <Field label={tx("Язык ответа")}><select className="cb-input cb-select" value={a.reply_language} onChange={(e) => f.set({ reply_language: e.target.value })} data-testid="ai-language"><option value="auto">{tx("Как у клиента")}</option><option value="русский">{tx("Всегда русский")}</option><option value="English">Always English</option></select></Field>
            </div>
          </div>
        </Pane>
        <div className="grid content-start gap-3">
          <Pane delay={0.04}><PaneHead icon={<Sparkles />} title={tx("Поведение")} hint={tx("Главные выключатели AI")} />
            <div className="grid gap-2">
              <SwitchRow title={tx("Автоответы включены")} hint={tx("Выключите, чтобы AI не отвечал никому")} on={a.auto_reply_enabled} onChange={(v) => f.set({ auto_reply_enabled: v })} testId="ai-auto-reply" />
              <SwitchRow title={tx("Приветствие в первом ответе")} hint={tx("Шаблон — в «Ответах и сценариях»")} on={a.greet_first_message} onChange={(v) => f.set({ greet_first_message: v })} testId="ai-greet" />
              <SwitchRow title={tx("Предлагать дополнительные услуги")} hint={tx("Ненавязчиво и только из данных клуба")} on={a.upsell_enabled} onChange={(v) => f.set({ upsell_enabled: v })} testId="ai-upsell" />
              {a.upsell_enabled && <Field label={tx("Правила предложений")}><T v={a.upsell_rules} on={(v) => f.set({ upsell_rules: v })} testId="ai-upsell-rules" /></Field>}
            </div>
          </Pane>
          <Pane delay={0.08}><PaneHead icon={<Cpu />} title={tx("Модель и ключ")} hint={tx("Провайдер, модель и ключ меняются без правки кода")} />
            <div className="grid gap-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label={tx("Провайдер")}><select className="cb-input cb-select" value={llm.provider} data-testid="llm-provider" onChange={(e) => setL({ provider: e.target.value, model: e.target.value === "openrouter" ? "anthropic/claude-sonnet-4.5" : "claude-sonnet-5-5" })}>
                  <option value="emergent">Emergent — Claude</option><option value="openrouter">{tx("OpenRouter (ваш ключ)")}</option></select></Field>
                <Field label={tx("Модель")} hint={tx("Из списка или свой ID")}>
                  <input className="cb-input" list="models" value={llm.model} onChange={(e) => setL({ model: e.target.value })} data-testid="llm-model" />
                  <datalist id="models">{models.map((m: string) => <option key={m} value={m} />)}</datalist>
                </Field>
              </div>
              {llm.provider === "openrouter" && <Field label={tx("Адрес API")}><I v={llm.base_url} on={(v) => setL({ base_url: v })} /></Field>}
              <SecretField label={llm.provider === "openrouter" ? tx("Ключ OpenRouter") : tx("Ключ Emergent (необязательно)")} view={llm.api_key} value={key} onChange={setKey} testId="llm-key"
                hint={llm.api_key?.set ? tx("Сохранён: {0}", [llm.api_key.masked]) : llm.uses_platform_key ? tx("Сейчас используется ключ из окружения сервера.") : tx("Ключ не задан — AI не сможет отвечать.")} />
              {llm.api_key?.set && <Btn size="sm" variant="ghost" className="justify-self-start" onClick={() => f.save((x) => ({ ...x, llm: { ...x.llm, clear_api_key: true } }))} testId="llm-clear-key"><KeyRound size={14} />{tx("Удалить сохранённый ключ")}</Btn>}
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label={tx("Сообщений истории в контексте")}><I type="number" v={a.history_messages} on={(v) => f.set({ history_messages: Number(v) })} testId="ai-history" /></Field>
                <Field label={tx("Фрагментов базы знаний")}><I type="number" v={a.knowledge_top_k} on={(v) => f.set({ knowledge_top_k: Number(v) })} testId="ai-topk" /></Field>
              </div>
              <div className="flex flex-wrap items-center gap-3"><Btn size="sm" onClick={runTest} loading={testing} testId="llm-test-btn">{tx("Проверить подключение")}</Btn>
                {test && (test.ok ? <Chip tone="up" dot testId="llm-test-result">{tx("Работает · {0} с", [(test.latency_ms / 1000).toFixed(1)])}</Chip> : <Chip tone="down" dot testId="llm-test-result">{test.error || tx("Неожиданный ответ")}</Chip>)}</div>
              <p className="cb-faint text-[12px]">{tx("Перед проверкой сохраните изменения. Ключи хранятся зашифрованными и не возвращаются в браузер.")}</p>
            </div>
          </Pane>
        </div>
      </div>
      <SaveBar dirty={dirty} saving={f.saving} onSave={save} onReset={() => { f.reset(); setKey(""); }} savedAt={f.savedAt} />
    </div>
  );
}

type Tpl = [string, string, string];
const TPL_GROUPS: { title: string; hint: string; icon: React.ReactNode; items: Tpl[] }[] = [
  { title: tx("Общение"), hint: tx("Приветствие, передача менеджеру и вложения"), icon: <MessagesSquare />, items: [
    ["greeting", tx("Приветствие"), "{manager_name}, {club_name}"],
    ["handoff", tx("Передача менеджеру"), tx("Отправляется клиенту при любой передаче")],
    ["handoff_group", tx("Передача: компания от 5 человек"), tx("Вместо общего текста передачи, когда компания большая")],
    ["handoff_event", tx("Передача: праздник или мероприятие"), tx("Дни рождения, турниры, вечеринки")],
    ["attachment", tx("Вложение без текста"), ""],
  ] },
  { title: tx("Уточнения"), hint: tx("Вопросы, когда для брони чего-то не хватает"), icon: <MessageCircleQuestion />, items: [
    ["clarify_category", tx("Категория"), "{categories}"], ["clarify_quantity", tx("Количество"), ""],
    ["clarify_date", tx("Дата"), ""], ["clarify_time", tx("Время"), ""], ["clarify_duration", tx("Длительность"), ""],
  ] },
  { title: tx("Бронирование"), hint: tx("Подтверждение, отказ и изменения брони из панели"), icon: <CalendarCheck />, items: [
    ["booking_confirmed", tx("Бронь подтверждена сразу (без администратора)"), "{category} {quantity} {date} {start} {end} {total_row} {total_line}"],
    ["booking_pending", tx("Заявка принята, ждёт администратора"), "{category} {quantity} {date} {start} {end} {total_row} {total_line}"],
    ["booking_staff_confirmed", tx("Подпись к чеку (пусто — клиент получает только картинку чека)"), "{category} {quantity} {date} {start} {end} {code}"],
    ["booking_staff_cancelled", tx("Администратор отклонил заявку"), "{category} {quantity} {date} {start} {end}"],
    ["booking_unavailable", tx("Недостаточно мест"), "{free} {alternatives} {category} {date} {start} {end}"],
    ["booking_invalid", tx("Бронь невозможна"), "{reason}"],
    ["booking_changed", tx("Бронь изменена менеджером"), "{category} {quantity} {date} {start} {end}"],
    ["booking_cancelled", tx("Бронь отменена менеджером"), "{category} {quantity} {date} {start}"],
  ] },
  { title: tx("Своя бронь клиента"), hint: tx("Отмена, перенос и детали брони из чата — по правилам «Мозга администратора»"), icon: <Brain />, items: [
    ["booking_info", tx("Детали брони"), "{bookings}"], ["booking_none", tx("Броней нет"), ""], ["booking_which", tx("Какую бронь?"), "{bookings}"],
    ["cancel_ok", tx("Бронь отменена клиентом"), "{category} {quantity} {date} {start}"],
    ["modify_ok", tx("Бронь изменена клиентом"), "{category} {quantity} {date} {start} {end} {total_line}"],
    ["modify_unavailable", tx("Изменить не получилось — нет мест"), "{free} {alternatives} {category} {quantity} {date} {start} {end}"],
    ["modify_nothing", tx("Что изменить?"), ""],
  ] },
  { title: tx("Вопросы и общение"), hint: tx("Свободные места, расчёт стоимости, «спасибо», не по теме, грубость"), icon: <MessagesSquare />, items: [
    ["availability", tx("Свободные места"), "{when} {free}"], ["availability_closed", tx("Клуб закрыт в это время"), "{when} {hours}"],
    ["price_quote", tx("Расчёт стоимости"), "{category} {quantity} {hours} {total}"],
    ["thanks", tx("Спасибо / прощание"), ""], ["thanks_booking", tx("Спасибо, если есть бронь"), "{date} {start} {category}"],
    ["offtopic", tx("Не по теме"), ""], ["abuse", tx("Грубость (первый раз)"), ""],
  ] },
  { title: tx("Опоздания и напоминания"), hint: tx("«Опаздываю» и напоминание перед визитом"), icon: <BellRing />, items: [
    ["reminder", tx("Напоминание о брони"), "{date} {start} {end} {category} {quantity}"],
    ["late_ask", tx("Опоздание: уточнить на сколько"), "{category} {quantity} {start}"],
    ["late_ok", tx("Опоздание в пределах ожидания"), "{eta} {hold_until} {category} {quantity}"],
    ["late_shifted", tx("Опоздание: начало сдвинуто"), "{start} {end} {category} {quantity}"],
  ] },
];

export function TemplatesPage() {
  const f = useSettingsForm<any>("/settings/templates", "s-templates");
  if (!f.form) return <Loading rows={6} />;
  return (
    <div className="grid gap-3" data-testid="templates-page">
      <p className="cb-muted px-1 text-[12.5px]">{tx("Фиксированные формулировки, которые отправляет система. В фигурных скобках — подстановки. Ответы на типовые вопросы — в «Базе знаний».")}</p>
      {TPL_GROUPS.map((g, gi) => (
        <FormSection key={g.title} icon={g.icon} title={g.title} hint={g.hint} delay={gi * 0.04} testId={`tpl-group-${gi}`}>
          {g.items.map(([k, label, hint]) => (
            <Field key={k} label={label} hint={!hint ? undefined : hint.includes("{") ? <>{tx("Подстановки:")} <span className="cb-code">{hint}</span></> : hint}><T v={f.form[k]} on={(v) => f.set({ [k]: v })} testId={`tpl-${k}`} /></Field>
          ))}
        </FormSection>
      ))}
      <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />
    </div>
  );
}

const HANDOFF: [string, string, string][] = [
  ["complaint", tx("Жалобы и конфликты"), tx("Включая требования исключений из правил")], ["human_request", tx("Просьба позвать человека"), ""],
  ["unknown", tx("Нет подтверждённого ответа"), tx("Информации нет в базе или она не подтверждена")], ["ambiguous", tx("Запрос неясен после уточнений"), ""],
  ["api_error", tx("Ошибки AI, Instagram или базы"), tx("Когда действие нельзя безопасно завершить")], ["attachment", tx("Вложения без текста"), tx("Иначе клиенту уходит шаблон «Вложение»")],
];

export function RiskPage() {
  const f = useSettingsForm<any>("/settings/risk", "s-risk");
  if (!f.form) return <Loading rows={6} />;
  const r = f.form;
  const list = (k: string) => (r[k] || []).join("\n");
  const setList = (k: string, v: string) => f.set({ [k]: v.split("\n").map((s) => s.trim()).filter(Boolean) });
  return (
    <div className="grid gap-3" data-testid="risk-page">
      <div className="grid items-start gap-3 xl:grid-cols-2">
        <Pane><PaneHead icon={<Gauge />} title={tx("Уверенность и обязательная передача")} hint={tx("Оценка модели учитывается вместе с источниками и жёсткими правилами — правила важнее")} />
          <div className="grid gap-2">
            <Field label={tx("Порог уверенности: {0}%", [Math.round(r.confidence_threshold * 100)])} hint={tx("Ниже порога AI уточняет или передаёт диалог менеджеру")}>
              <input type="range" min={0.3} max={0.95} step={0.05} value={r.confidence_threshold} onChange={(e) => f.set({ confidence_threshold: Number(e.target.value) })} data-testid="risk-threshold" className="accent-[var(--cb-text)]" />
            </Field>
            {HANDOFF.map(([k, t, h]) => <SwitchRow key={k} title={t} hint={h} on={!!r.handoff_on?.[k]} onChange={(v) => f.set({ handoff_on: { ...r.handoff_on, [k]: v } })} testId={`risk-${k}`} />)}
          </div>
        </Pane>
        <div className="grid content-start gap-3">
          <Pane delay={0.04}><PaneHead icon={<TimerReset />} title={tx("Ручной режим и возврат к AI")} hint={tx("Как AI и сотрудники делят один диалог")} />
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={tx("Максимум уточнений подряд")} hint={tx("Ответ по делу сбрасывает счётчик")}><I type="number" v={r.max_clarifications} on={(v) => f.set({ max_clarifications: Number(v) })} testId="risk-max-clarify" /></Field>
              <Field label={tx("Вернуть диалог AI, если менеджер молчит, ч")} hint={tx("Клиент пишет снова, сотрудники молчат — AI продолжит. 0 — никогда")}><I type="number" v={r.auto_resume_hours} on={(v) => f.set({ auto_resume_hours: Number(v) })} testId="risk-auto-resume" /></Field>
            </div>
            <div className="mt-2 grid gap-2">
              <SwitchRow title={tx("Уведомлять менеджера в Telegram")} hint={tx("Получатель задаётся в «Интеграции → Telegram»")} on={r.telegram_notify} onChange={(v) => f.set({ telegram_notify: v })} testId="risk-telegram" />
              <SwitchRow title={tx("Пауза AI, если сотрудник ответил в Instagram")} hint={tx("Чтобы AI и сотрудник не отвечали одновременно")} on={r.pause_on_manual_reply} onChange={(v) => f.set({ pause_on_manual_reply: v })} testId="risk-pause-manual" />
            </div>
          </Pane>
          <Pane delay={0.08}><PaneHead icon={<Hand />} title={tx("Темы и слова обязательной передачи")} hint={tx("По одной на строку. Совпадение → сразу менеджеру, без вызова AI")} />
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={tx("Темы")}><T v={list("forced_topics")} on={(v) => setList("forced_topics", v)} rows={5} testId="risk-topics" /></Field>
              <Field label={tx("Ключевые фразы")}><T v={list("forced_keywords")} on={(v) => setList("forced_keywords", v)} rows={5} testId="risk-keywords" /></Field>
            </div>
          </Pane>
          <Pane delay={0.12}><PaneHead icon={<ShieldAlert />} title={tx("Лимиты бронирования")} hint={tx("Крупная бронь сверх лимита уходит менеджеру")} />
            <div className="grid gap-3 sm:grid-cols-3">
              <Field label={tx("Мест, макс.")}><I type="number" v={r.max_quantity} on={(v) => f.set({ max_quantity: Number(v) })} testId="risk-max-qty" /></Field>
              <Field label={tx("Длительность, мин")}><I type="number" v={r.max_duration_minutes} on={(v) => f.set({ max_duration_minutes: Number(v) })} testId="risk-max-dur" /></Field>
              <Field label={tx("Сумма, макс.")}><I type="number" v={r.max_total} on={(v) => f.set({ max_total: Number(v) })} testId="risk-max-total" /></Field>
            </div>
          </Pane>
        </div>
      </div>
      <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />
    </div>
  );
}
