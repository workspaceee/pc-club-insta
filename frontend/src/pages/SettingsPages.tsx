import { Field, Loading, Pane, PaneHead, SaveBar, SecretField, SwitchRow, Btn, Chip } from "@/components/corbel/ui";
import { useSettingsForm } from "@/lib/useSettingsForm";
import { errText, useApi } from "@/lib/api";
import { useState } from "react";
import { toast } from "sonner";

const T = (p: { v: string; on: (v: string) => void; rows?: number; testId?: string; ph?: string }) => <textarea className="cb-textarea" rows={p.rows || 3} value={p.v || ""} placeholder={p.ph} onChange={(e) => p.on(e.target.value)} data-testid={p.testId} />;
const I = (p: { v: any; on: (v: string) => void; testId?: string; type?: string; ph?: string }) => <input className="cb-input" type={p.type || "text"} value={p.v ?? ""} placeholder={p.ph} onChange={(e) => p.on(e.target.value)} data-testid={p.testId} />;

export function BusinessPage() {
  const f = useSettingsForm<any>("/settings/business", "s-business");
  if (!f.form) return <Loading />;
  const b = f.form;
  const fld = (k: string, label: string, area = false, hint?: string) => (
    <Field label={label} wide={area} hint={hint}>{area ? <T v={b[k]} on={(v) => f.set({ [k]: v })} testId={`biz-${k}`} rows={3} /> : <I v={b[k]} on={(v) => f.set({ [k]: v })} testId={`biz-${k}`} />}</Field>
  );
  return (
    <div className="grid gap-3" data-testid="business-page">
      <Pane><PaneHead title="Профиль клуба" hint="AI использует только эти данные — всё, чего здесь нет, он передаёт менеджеру" right={b.is_sample ? <Chip tone="warn">Демо-данные</Chip> : null} />
        <div className="grid gap-3 sm:grid-cols-2">
          {fld("club_name", "Название клуба")}{fld("business_name", "Юридическое название")}
          {fld("description", "Описание", true)}
          {fld("address", "Адрес")}{fld("phone", "Телефон")}{fld("email", "Email")}{fld("website", "Сайт")}{fld("instagram_handle", "Instagram")}{fld("currency", "Валюта", false, "Например: ₽, ₸, $")}
          {fld("hours_note", "Примечание к графику", true, "Часы работы по дням задаются в «Бронирование». Здесь — праздники, особые дни.")}
          {fld("services", "Услуги", true)}{fld("zones", "Игровые зоны и оборудование", true)}{fld("extra_info", "Дополнительная информация", true)}
        </div>
      </Pane>
      <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />
    </div>
  );
}

export function AIPage() {
  const f = useSettingsForm<any>("/settings/ai", "s-ai");
  const api = useApi();
  const [key, setKey] = useState("");
  const [test, setTest] = useState<any>(null);
  const [testing, setTesting] = useState(false);
  if (!f.form) return <Loading />;
  const a = f.form;
  const llm = a.llm;
  const setL = (p: any) => f.set({ llm: { ...llm, ...p } });
  const dirty = f.dirty || !!key;
  const save = () => f.save((x) => ({ ...x, llm: { ...x.llm, api_key: key || undefined } })).then(() => setKey(""));
  const runTest = async () => { setTesting(true); try { setTest((await api.post("/settings/ai/test")).data); } catch (e) { toast.error(errText(e)); } finally { setTesting(false); } };
  const models = a.suggested_models?.[llm.provider] || [];
  return (
    <div className="grid gap-3" data-testid="ai-page">
      <div className="grid gap-3 xl:grid-cols-2">
        <Pane><PaneHead title="Роль и манера общения" hint="Администратор, а не собеседник: вежливо, кратко, по делу" />
          <div className="grid gap-3">
            <Field label="Имя AI-менеджера"><I v={a.manager_name} on={(v) => f.set({ manager_name: v })} testId="ai-manager-name" /></Field>
            <Field label="Инструкции и роль"><T v={a.role_instructions} on={(v) => f.set({ role_instructions: v })} rows={4} testId="ai-role" /></Field>
            <Field label="Стиль"><T v={a.style} on={(v) => f.set({ style: v })} testId="ai-style" /></Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Краткость"><select className="cb-input cb-select" value={a.brevity} onChange={(e) => f.set({ brevity: e.target.value })} data-testid="ai-brevity"><option value="short">Коротко (1–3 предложения)</option><option value="medium">Подробнее (до 5)</option></select></Field>
              <Field label="Язык ответа"><select className="cb-input cb-select" value={a.reply_language} onChange={(e) => f.set({ reply_language: e.target.value })}><option value="auto">Как у клиента</option><option value="русский">Всегда русский</option><option value="English">Always English</option></select></Field>
            </div>
            <SwitchRow title="Предлагать дополнительные услуги" hint="Ненавязчиво и только из данных клуба" on={a.upsell_enabled} onChange={(v) => f.set({ upsell_enabled: v })} testId="ai-upsell" />
            {a.upsell_enabled && <Field label="Правила предложений"><T v={a.upsell_rules} on={(v) => f.set({ upsell_rules: v })} /></Field>}
            <SwitchRow title="Приветствие в первом ответе" hint="Шаблон — в «Ответах и сценариях»" on={a.greet_first_message} onChange={(v) => f.set({ greet_first_message: v })} />
            <SwitchRow title="Автоответы включены" hint="Главный выключатель: выключите, чтобы AI не отвечал никому" on={a.auto_reply_enabled} onChange={(v) => f.set({ auto_reply_enabled: v })} testId="ai-auto-reply" />
          </div>
        </Pane>
        <Pane delay={0.05}><PaneHead title="Модель и ключ" hint="Провайдер, модель и ключ меняются без правки кода" />
          <div className="grid gap-3">
            <Field label="Провайдер"><select className="cb-input cb-select" value={llm.provider} data-testid="llm-provider" onChange={(e) => setL({ provider: e.target.value, model: e.target.value === "openrouter" ? "anthropic/claude-sonnet-4.5" : "claude-sonnet-5-5" })}>
              <option value="emergent">Emergent (универсальный ключ) — Claude</option><option value="openrouter">OpenRouter (ваш ключ)</option></select></Field>
            <Field label="Модель" hint="Можно выбрать из списка или вписать свой ID">
              <input className="cb-input" list="models" value={llm.model} onChange={(e) => setL({ model: e.target.value })} data-testid="llm-model" />
              <datalist id="models">{models.map((m: string) => <option key={m} value={m} />)}</datalist>
            </Field>
            {llm.provider === "openrouter" && <Field label="Адрес API"><I v={llm.base_url} on={(v) => setL({ base_url: v })} /></Field>}
            <SecretField label={llm.provider === "openrouter" ? "Ключ OpenRouter" : "Ключ Emergent (необязательно)"} view={llm.api_key} value={key} onChange={setKey} testId="llm-key"
              hint={llm.api_key?.set ? `Сохранён: ${llm.api_key.masked}` : llm.uses_platform_key ? "Сейчас используется ключ из окружения сервера (EMERGENT_LLM_KEY)." : "Ключ не задан — AI не сможет отвечать."} />
            {llm.api_key?.set && <Btn size="sm" variant="ghost" onClick={() => f.save((x) => ({ ...x, llm: { ...x.llm, clear_api_key: true } }))} testId="llm-clear-key">Удалить сохранённый ключ</Btn>}
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Сообщений истории в контексте"><I type="number" v={a.history_messages} on={(v) => f.set({ history_messages: Number(v) })} /></Field>
              <Field label="Фрагментов базы знаний"><I type="number" v={a.knowledge_top_k} on={(v) => f.set({ knowledge_top_k: Number(v) })} /></Field>
            </div>
            <div className="flex flex-wrap items-center gap-3"><Btn onClick={runTest} loading={testing} testId="llm-test-btn">Проверить подключение</Btn>
              {test && (test.ok ? <Chip tone="up" dot testId="llm-test-result">Работает · {(test.latency_ms / 1000).toFixed(1)} с</Chip> : <Chip tone="down" dot testId="llm-test-result">{test.error || "Неожиданный ответ"}</Chip>)}</div>
            <p className="cb-faint text-[12px]">Перед проверкой сохраните изменения. Ключи хранятся зашифрованными и не возвращаются в браузер.</p>
          </div>
        </Pane>
      </div>
      <SaveBar dirty={dirty} saving={f.saving} onSave={save} onReset={() => { f.reset(); setKey(""); }} savedAt={f.savedAt} />
    </div>
  );
}

const TPL: [string, string, string][] = [
  ["greeting", "Приветствие", "{manager_name}, {club_name}"],
  ["handoff", "Передача менеджеру", "Отправляется клиенту при любой передаче"],
  ["clarify_category", "Уточнение: категория", "{categories}"], ["clarify_quantity", "Уточнение: количество", ""],
  ["clarify_date", "Уточнение: дата", ""], ["clarify_time", "Уточнение: время", ""], ["clarify_duration", "Уточнение: длительность", ""],
  ["booking_confirmed", "Бронь подтверждена", "{category} {quantity} {date} {start} {end} {total_line}"], ["booking_pending", "Бронь ожидает подтверждения", "{category} {quantity} {date} {start} {end}"],
  ["booking_unavailable", "Недостаточно мест", "{free} {alternatives} {category} {date} {start} {end}"], ["booking_invalid", "Бронь невозможна", "{reason}"],
  ["attachment", "Вложение без текста", ""],
  ["reminder", "Напоминание о брони", "{date} {start} {end} {category} {quantity}"],
  ["late_ask", "Опоздание: уточнить на сколько", "{category} {quantity} {start}"],
  ["late_ok", "Опоздание в пределах ожидания", "{eta} {hold_until} {category} {quantity}"],
  ["late_shifted", "Опоздание: начало сдвинуто", "{start} {end} {category} {quantity}"],
];

export function TemplatesPage() {
  const f = useSettingsForm<any>("/settings/templates", "s-templates");
  if (!f.form) return <Loading />;
  return (
    <div className="grid gap-3" data-testid="templates-page">
      <Pane><PaneHead title="Ответы и сценарии" hint="Фиксированные формулировки, которые отправляет система. В фигурных скобках — подстановки. Ответы на типовые вопросы — в «Базе знаний» (FAQ)." />
        <div className="grid gap-3 lg:grid-cols-2">
          {TPL.map(([k, label, hint]) => <Field key={k} label={label} hint={hint}><T v={f.form[k]} on={(v) => f.set({ [k]: v })} testId={`tpl-${k}`} /></Field>)}
        </div>
      </Pane>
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
  if (!f.form) return <Loading />;
  const r = f.form;
  const list = (k: string) => (r[k] || []).join("\n");
  const setList = (k: string, v: string) => f.set({ [k]: v.split("\n").map((s) => s.trim()).filter(Boolean) });
  return (
    <div className="grid gap-3" data-testid="risk-page">
      <div className="grid gap-3 xl:grid-cols-2">
        <Pane><PaneHead title="Уверенность и обязательная передача" hint="Оценка модели учитывается вместе с источниками и жёсткими правилами — правила важнее" />
          <div className="grid gap-3">
            <Field label={`Порог уверенности: ${Math.round(r.confidence_threshold * 100)}%`} hint="Ниже порога AI уточняет или передаёт диалог менеджеру">
              <input type="range" min={0.3} max={0.95} step={0.05} value={r.confidence_threshold} onChange={(e) => f.set({ confidence_threshold: Number(e.target.value) })} data-testid="risk-threshold" className="accent-[var(--cb-text)]" />
            </Field>
            {HANDOFF.map(([k, t, h]) => <SwitchRow key={k} title={t} hint={h} on={!!r.handoff_on?.[k]} onChange={(v) => f.set({ handoff_on: { ...r.handoff_on, [k]: v } })} testId={`risk-${k}`} />)}
            <Field label="Максимум уточнений подряд" hint="Считаются только вопросы без продвижения: если клиент отвечает по делу, счётчик сбрасывается"><I type="number" v={r.max_clarifications} on={(v) => f.set({ max_clarifications: Number(v) })} /></Field>
            <Field label="Вернуть диалог AI, если менеджер молчит, ч" hint="Клиент написал снова, а сотрудники не отвечали столько часов — AI продолжит сам. 0 — никогда"><I type="number" v={r.auto_resume_hours} on={(v) => f.set({ auto_resume_hours: Number(v) })} testId="risk-auto-resume" /></Field>
          </div>
        </Pane>
        <div className="grid content-start gap-3">
          <Pane delay={0.05}><PaneHead title="Темы и слова обязательной передачи" hint="По одной на строку. Совпадение в сообщении → сразу менеджеру, без вызова AI" />
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Темы"><T v={list("forced_topics")} on={(v) => setList("forced_topics", v)} rows={6} testId="risk-topics" /></Field>
              <Field label="Ключевые фразы"><T v={list("forced_keywords")} on={(v) => setList("forced_keywords", v)} rows={6} testId="risk-keywords" /></Field>
            </div>
          </Pane>
          <Pane delay={0.1}><PaneHead title="Лимиты бронирования" hint="Крупная бронь сверх лимита уходит менеджеру" />
            <div className="grid gap-3 sm:grid-cols-3">
              <Field label="Мест, макс."><I type="number" v={r.max_quantity} on={(v) => f.set({ max_quantity: Number(v) })} testId="risk-max-qty" /></Field>
              <Field label="Длительность, мин"><I type="number" v={r.max_duration_minutes} on={(v) => f.set({ max_duration_minutes: Number(v) })} /></Field>
              <Field label="Сумма, макс."><I type="number" v={r.max_total} on={(v) => f.set({ max_total: Number(v) })} /></Field>
            </div>
          </Pane>
          <Pane delay={0.15}><PaneHead title="Уведомления и ручной режим" />
            <div className="grid gap-3">
              <SwitchRow title="Уведомлять менеджера в Telegram" hint="Получатель задаётся в «Интеграции → Telegram»" on={r.telegram_notify} onChange={(v) => f.set({ telegram_notify: v })} />
              <SwitchRow title="Пауза AI, если сотрудник ответил в Instagram" hint="Чтобы AI и сотрудник не отвечали одновременно" on={r.pause_on_manual_reply} onChange={(v) => f.set({ pause_on_manual_reply: v })} />
            </div>
          </Pane>
        </div>
      </div>
      <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />
    </div>
  );
}
