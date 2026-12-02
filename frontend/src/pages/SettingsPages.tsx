import { Field, FormSection, Loading, Pane, PaneHead, SaveBar, SecretField, SwitchRow, Btn, Chip } from "@/components/corbel/ui";
import { useSettingsForm } from "@/lib/useSettingsForm";
import { errText, useApi, useGet } from "@/lib/api";
import { formatMoney } from "@/lib/money";
import React, { useState } from "react";
import { toast } from "sonner";
import { BellRing, Brain, Coins, Bot, Building2, CalendarCheck, Cpu, Gauge, Hand, KeyRound, ListChecks, MapPin, MessageCircleQuestion, MessagesSquare, Puzzle, ShieldAlert, Sparkles, TimerReset } from "lucide-react";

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
          <span className="flex items-center gap-2 text-[13px]"><Chip tone="warn">Демо-данные</Chip>Замените пример своими данными — AI отвечает только по ним.</span>
        </Pane>
      )}
      <FormSection icon={<Building2 />} title="О клубе" hint="Как клуб представляется клиентам. AI использует только эти данные." testId="biz-section-main">
        {fld("club_name", "Название клуба")}{fld("business_name", "Юридическое название")}
        {fld("description", "Описание", true)}
      </FormSection>
      <CurrencySection b={b} set={f.set} />
      <FormSection icon={<MapPin />} title="Контакты" hint="Адрес и связь — AI назовёт их по запросу клиента" delay={0.04} testId="biz-section-contacts">
        {fld("address", "Адрес")}{fld("phone", "Телефон")}{fld("email", "Email")}{fld("website", "Сайт")}{fld("instagram_handle", "Instagram")}
      </FormSection>
      <FormSection icon={<Puzzle />} title="Услуги и зоны" hint="Что есть в клубе. Цены — в «Тарифах», места — в «Бронировании»" delay={0.08} testId="biz-section-services">
        {fld("services", "Услуги", true)}{fld("zones", "Игровые зоны и оборудование", true)}
      </FormSection>
      <FormSection icon={<ListChecks />} title="Дополнительно" hint="Особые дни, правила и всё, что стоит знать клиенту" delay={0.12} testId="biz-section-extra">
        {fld("hours_note", "Примечание к графику", true, "Часы работы по дням задаются в «Бронировании». Здесь — праздники, особые дни.")}
        {fld("extra_info", "Дополнительная информация", true)}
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
    <FormSection icon={<Coins />} title="Валюта и цены" hint="В этой валюте AI называет цены, считает стоимость броней и показывает суммы в панели" delay={0.02} testId="biz-section-currency">
      <Field label="Валюта">
        <select className="cb-input cb-select" value={code} onChange={(e) => pick(e.target.value)} data-testid="biz-currency-code">
          {(list.data || []).map((c) => <option key={c.code} value={c.code}>{c.code} · {c.name} ({c.symbol})</option>)}
          <option value="CUSTOM">Своя валюта…</option>
        </select>
      </Field>
      <Field label="Символ" hint="Как валюта пишется в ответах клиенту"><I v={b.currency} on={(v) => set({ currency: v })} testId="biz-currency" ph="₽" /></Field>
      <Field label="Положение символа">
        <div className="cb-seg" role="radiogroup" aria-label="Положение символа">
          {([["after", "1 500 " + (b.currency || "₽")], ["before", (b.currency || "₽") + "1 500"]] as const).map(([k, l]) => (
            <button key={k} type="button" role="radio" aria-checked={(b.currency_position || "after") === k} className={`cb-seg-item ${(b.currency_position || "after") === k ? "is-on" : ""}`} onClick={() => set({ currency_position: k })} data-testid={`biz-currency-pos-${k}`}>{l}</button>
          ))}
        </div>
      </Field>
      <Field label="Копейки / центы">
        <div className="cb-seg" role="radiogroup" aria-label="Копейки">
          {([[0, "Целые суммы"], [2, "Два знака"]] as const).map(([k, l]) => (
            <button key={k} type="button" role="radio" aria-checked={(b.price_decimals || 0) === k} className={`cb-seg-item ${(b.price_decimals || 0) === k ? "is-on" : ""}`} onClick={() => set({ price_decimals: k })} data-testid={`biz-currency-dec-${k}`}>{l}</button>
          ))}
        </div>
      </Field>
      <div className="col-span-full flex flex-wrap items-center gap-2 rounded-[14px] bg-[var(--cb-surface-2)] px-3.5 py-2.5 text-[13px] shadow-[inset_0_0_0_1px_var(--cb-line)]" data-testid="biz-currency-preview">
        <span className="cb-faint">Так увидит клиент:</span>
        <b>VIP × 2 на 3 ч — ориентировочно {formatMoney(1500, b)}</b>
        <span className="cb-faint">· {formatMoney(b.price_decimals >= 2 ? 250.5 : 250, b)} за час</span>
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
        <Pane><PaneHead icon={<Bot />} title="Роль и манера общения" hint="Администратор, а не собеседник: вежливо, кратко, по делу" />
          <div className="grid gap-3">
            <Field label="Имя AI-менеджера"><I v={a.manager_name} on={(v) => f.set({ manager_name: v })} testId="ai-manager-name" /></Field>
            <Field label="Инструкции и роль"><T v={a.role_instructions} on={(v) => f.set({ role_instructions: v })} rows={4} testId="ai-role" /></Field>
            <Field label="Стиль"><T v={a.style} on={(v) => f.set({ style: v })} testId="ai-style" /></Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Краткость"><select className="cb-input cb-select" value={a.brevity} onChange={(e) => f.set({ brevity: e.target.value })} data-testid="ai-brevity"><option value="short">Коротко (1–3 предложения)</option><option value="medium">Подробнее (до 5)</option></select></Field>
              <Field label="Язык ответа"><select className="cb-input cb-select" value={a.reply_language} onChange={(e) => f.set({ reply_language: e.target.value })} data-testid="ai-language"><option value="auto">Как у клиента</option><option value="русский">Всегда русский</option><option value="English">Always English</option></select></Field>
            </div>
          </div>
        </Pane>
        <div className="grid content-start gap-3">
          <Pane delay={0.04}><PaneHead icon={<Sparkles />} title="Поведение" hint="Главные выключатели AI" />
            <div className="grid gap-2">
              <SwitchRow title="Автоответы включены" hint="Выключите, чтобы AI не отвечал никому" on={a.auto_reply_enabled} onChange={(v) => f.set({ auto_reply_enabled: v })} testId="ai-auto-reply" />
              <SwitchRow title="Приветствие в первом ответе" hint="Шаблон — в «Ответах и сценариях»" on={a.greet_first_message} onChange={(v) => f.set({ greet_first_message: v })} testId="ai-greet" />
              <SwitchRow title="Предлагать дополнительные услуги" hint="Ненавязчиво и только из данных клуба" on={a.upsell_enabled} onChange={(v) => f.set({ upsell_enabled: v })} testId="ai-upsell" />
              {a.upsell_enabled && <Field label="Правила предложений"><T v={a.upsell_rules} on={(v) => f.set({ upsell_rules: v })} testId="ai-upsell-rules" /></Field>}
            </div>
          </Pane>
          <Pane delay={0.08}><PaneHead icon={<Cpu />} title="Модель и ключ" hint="Провайдер, модель и ключ меняются без правки кода" />
            <div className="grid gap-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Провайдер"><select className="cb-input cb-select" value={llm.provider} data-testid="llm-provider" onChange={(e) => setL({ provider: e.target.value, model: e.target.value === "openrouter" ? "anthropic/claude-sonnet-4.5" : "claude-sonnet-5-5" })}>
                  <option value="emergent">Emergent — Claude</option><option value="openrouter">OpenRouter (ваш ключ)</option></select></Field>
                <Field label="Модель" hint="Из списка или свой ID">
                  <input className="cb-input" list="models" value={llm.model} onChange={(e) => setL({ model: e.target.value })} data-testid="llm-model" />
                  <datalist id="models">{models.map((m: string) => <option key={m} value={m} />)}</datalist>
                </Field>
              </div>
              {llm.provider === "openrouter" && <Field label="Адрес API"><I v={llm.base_url} on={(v) => setL({ base_url: v })} /></Field>}
              <SecretField label={llm.provider === "openrouter" ? "Ключ OpenRouter" : "Ключ Emergent (необязательно)"} view={llm.api_key} value={key} onChange={setKey} testId="llm-key"
                hint={llm.api_key?.set ? `Сохранён: ${llm.api_key.masked}` : llm.uses_platform_key ? "Сейчас используется ключ из окружения сервера." : "Ключ не задан — AI не сможет отвечать."} />
              {llm.api_key?.set && <Btn size="sm" variant="ghost" className="justify-self-start" onClick={() => f.save((x) => ({ ...x, llm: { ...x.llm, clear_api_key: true } }))} testId="llm-clear-key"><KeyRound size={14} />Удалить сохранённый ключ</Btn>}
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Сообщений истории в контексте"><I type="number" v={a.history_messages} on={(v) => f.set({ history_messages: Number(v) })} testId="ai-history" /></Field>
                <Field label="Фрагментов базы знаний"><I type="number" v={a.knowledge_top_k} on={(v) => f.set({ knowledge_top_k: Number(v) })} testId="ai-topk" /></Field>
              </div>
              <div className="flex flex-wrap items-center gap-3"><Btn size="sm" onClick={runTest} loading={testing} testId="llm-test-btn">Проверить подключение</Btn>
                {test && (test.ok ? <Chip tone="up" dot testId="llm-test-result">Работает · {(test.latency_ms / 1000).toFixed(1)} с</Chip> : <Chip tone="down" dot testId="llm-test-result">{test.error || "Неожиданный ответ"}</Chip>)}</div>
              <p className="cb-faint text-[12px]">Перед проверкой сохраните изменения. Ключи хранятся зашифрованными и не возвращаются в браузер.</p>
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
  { title: "Общение", hint: "Приветствие, передача менеджеру и вложения", icon: <MessagesSquare />, items: [
    ["greeting", "Приветствие", "{manager_name}, {club_name}"],
    ["handoff", "Передача менеджеру", "Отправляется клиенту при любой передаче"],
    ["attachment", "Вложение без текста", ""],
  ] },
  { title: "Уточнения", hint: "Вопросы, когда для брони чего-то не хватает", icon: <MessageCircleQuestion />, items: [
    ["clarify_category", "Категория", "{categories}"], ["clarify_quantity", "Количество", ""],
    ["clarify_date", "Дата", ""], ["clarify_time", "Время", ""], ["clarify_duration", "Длительность", ""],
  ] },
  { title: "Бронирование", hint: "Подтверждение, отказ и изменения брони из панели", icon: <CalendarCheck />, items: [
    ["booking_confirmed", "Бронь подтверждена", "{category} {quantity} {date} {start} {end} {total_line}"],
    ["booking_pending", "Бронь ожидает подтверждения", "{category} {quantity} {date} {start} {end}"],
    ["booking_unavailable", "Недостаточно мест", "{free} {alternatives} {category} {date} {start} {end}"],
    ["booking_invalid", "Бронь невозможна", "{reason}"],
    ["booking_changed", "Бронь изменена менеджером", "{category} {quantity} {date} {start} {end}"],
    ["booking_cancelled", "Бронь отменена менеджером", "{category} {quantity} {date} {start}"],
  ] },
  { title: "Своя бронь клиента", hint: "Отмена, перенос и детали брони из чата — по правилам «Мозга администратора»", icon: <Brain />, items: [
    ["booking_info", "Детали брони", "{bookings}"], ["booking_none", "Броней нет", ""], ["booking_which", "Какую бронь?", "{bookings}"],
    ["cancel_ok", "Бронь отменена клиентом", "{category} {quantity} {date} {start}"],
    ["modify_ok", "Бронь изменена клиентом", "{category} {quantity} {date} {start} {end} {total_line}"],
    ["modify_unavailable", "Изменить не получилось — нет мест", "{free} {alternatives} {category} {quantity} {date} {start} {end}"],
    ["modify_nothing", "Что изменить?", ""],
  ] },
  { title: "Вопросы и общение", hint: "Свободные места, расчёт стоимости, «спасибо», не по теме, грубость", icon: <MessagesSquare />, items: [
    ["availability", "Свободные места", "{when} {free}"], ["availability_closed", "Клуб закрыт в это время", "{when} {hours}"],
    ["price_quote", "Расчёт стоимости", "{category} {quantity} {hours} {total}"],
    ["thanks", "Спасибо / прощание", ""], ["thanks_booking", "Спасибо, если есть бронь", "{date} {start} {category}"],
    ["offtopic", "Не по теме", ""], ["abuse", "Грубость (первый раз)", ""],
  ] },
  { title: "Опоздания и напоминания", hint: "«Опаздываю» и напоминание перед визитом", icon: <BellRing />, items: [
    ["reminder", "Напоминание о брони", "{date} {start} {end} {category} {quantity}"],
    ["late_ask", "Опоздание: уточнить на сколько", "{category} {quantity} {start}"],
    ["late_ok", "Опоздание в пределах ожидания", "{eta} {hold_until} {category} {quantity}"],
    ["late_shifted", "Опоздание: начало сдвинуто", "{start} {end} {category} {quantity}"],
  ] },
];

export function TemplatesPage() {
  const f = useSettingsForm<any>("/settings/templates", "s-templates");
  if (!f.form) return <Loading rows={6} />;
  return (
    <div className="grid gap-3" data-testid="templates-page">
      <p className="cb-muted px-1 text-[12.5px]">Фиксированные формулировки, которые отправляет система. В фигурных скобках — подстановки. Ответы на типовые вопросы — в «Базе знаний».</p>
      {TPL_GROUPS.map((g, gi) => (
        <FormSection key={g.title} icon={g.icon} title={g.title} hint={g.hint} delay={gi * 0.04} testId={`tpl-group-${gi}`}>
          {g.items.map(([k, label, hint]) => (
            <Field key={k} label={label} hint={!hint ? undefined : hint.includes("{") ? <>Подстановки: <span className="cb-code">{hint}</span></> : hint}><T v={f.form[k]} on={(v) => f.set({ [k]: v })} testId={`tpl-${k}`} /></Field>
          ))}
        </FormSection>
      ))}
      <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />
    </div>
  );
}

const HANDOFF: [string, string, string][] = [
  ["complaint", "Жалобы и конфликты", "Включая требования исключений из правил"], ["human_request", "Просьба позвать человека", ""],
  ["unknown", "Нет подтверждённого ответа", "Информации нет в базе или она не подтверждена"], ["ambiguous", "Запрос неясен после уточнений", ""],
  ["api_error", "Ошибки AI, Instagram или базы", "Когда действие нельзя безопасно завершить"], ["attachment", "Вложения без текста", "Иначе клиенту уходит шаблон «Вложение»"],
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
        <Pane><PaneHead icon={<Gauge />} title="Уверенность и обязательная передача" hint="Оценка модели учитывается вместе с источниками и жёсткими правилами — правила важнее" />
          <div className="grid gap-2">
            <Field label={`Порог уверенности: ${Math.round(r.confidence_threshold * 100)}%`} hint="Ниже порога AI уточняет или передаёт диалог менеджеру">
              <input type="range" min={0.3} max={0.95} step={0.05} value={r.confidence_threshold} onChange={(e) => f.set({ confidence_threshold: Number(e.target.value) })} data-testid="risk-threshold" className="accent-[var(--cb-text)]" />
            </Field>
            {HANDOFF.map(([k, t, h]) => <SwitchRow key={k} title={t} hint={h} on={!!r.handoff_on?.[k]} onChange={(v) => f.set({ handoff_on: { ...r.handoff_on, [k]: v } })} testId={`risk-${k}`} />)}
          </div>
        </Pane>
        <div className="grid content-start gap-3">
          <Pane delay={0.04}><PaneHead icon={<TimerReset />} title="Ручной режим и возврат к AI" hint="Как AI и сотрудники делят один диалог" />
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Максимум уточнений подряд" hint="Ответ по делу сбрасывает счётчик"><I type="number" v={r.max_clarifications} on={(v) => f.set({ max_clarifications: Number(v) })} testId="risk-max-clarify" /></Field>
              <Field label="Вернуть диалог AI, если менеджер молчит, ч" hint="Клиент пишет снова, сотрудники молчат — AI продолжит. 0 — никогда"><I type="number" v={r.auto_resume_hours} on={(v) => f.set({ auto_resume_hours: Number(v) })} testId="risk-auto-resume" /></Field>
            </div>
            <div className="mt-2 grid gap-2">
              <SwitchRow title="Уведомлять менеджера в Telegram" hint="Получатель задаётся в «Интеграции → Telegram»" on={r.telegram_notify} onChange={(v) => f.set({ telegram_notify: v })} testId="risk-telegram" />
              <SwitchRow title="Пауза AI, если сотрудник ответил в Instagram" hint="Чтобы AI и сотрудник не отвечали одновременно" on={r.pause_on_manual_reply} onChange={(v) => f.set({ pause_on_manual_reply: v })} testId="risk-pause-manual" />
            </div>
          </Pane>
          <Pane delay={0.08}><PaneHead icon={<Hand />} title="Темы и слова обязательной передачи" hint="По одной на строку. Совпадение → сразу менеджеру, без вызова AI" />
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Темы"><T v={list("forced_topics")} on={(v) => setList("forced_topics", v)} rows={5} testId="risk-topics" /></Field>
              <Field label="Ключевые фразы"><T v={list("forced_keywords")} on={(v) => setList("forced_keywords", v)} rows={5} testId="risk-keywords" /></Field>
            </div>
          </Pane>
          <Pane delay={0.12}><PaneHead icon={<ShieldAlert />} title="Лимиты бронирования" hint="Крупная бронь сверх лимита уходит менеджеру" />
            <div className="grid gap-3 sm:grid-cols-3">
              <Field label="Мест, макс."><I type="number" v={r.max_quantity} on={(v) => f.set({ max_quantity: Number(v) })} testId="risk-max-qty" /></Field>
              <Field label="Длительность, мин"><I type="number" v={r.max_duration_minutes} on={(v) => f.set({ max_duration_minutes: Number(v) })} testId="risk-max-dur" /></Field>
              <Field label="Сумма, макс."><I type="number" v={r.max_total} on={(v) => f.set({ max_total: Number(v) })} testId="risk-max-total" /></Field>
            </div>
          </Pane>
        </div>
      </div>
      <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />
    </div>
  );
}
