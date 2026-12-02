import { useRef, useState } from "react";
import { toast } from "sonner";
import { BookOpen, FileUp, Pencil, Plus, ScanSearch, Search, Trash2 } from "lucide-react";
import { Btn, Chip, Empty, Field, Loading, Pane, PaneHead, PillTabs, Sheet, Stagger, StaggerItem, Switch, confirmDialog } from "@/components/corbel/ui";
import { errText, fmtDateTime, useApi, useGet, useSend } from "@/lib/api";

import { tx } from "@/lib/i18n";
const KINDS: Record<string, string> = { faq: "FAQ", rules: tx("Правила"), info: tx("Информация"), document: tx("Документ"), promo: tx("Акция") };
const blank = { title: "", content: "", kind: "faq", tags: [], active: true };

export default function Knowledge() {
  const api = useApi();
  const [kind, setKind] = useState("all");
  const [qs, setQs] = useState("");
  const [edit, setEdit] = useState<any>(null);
  const [probe, setProbe] = useState("");
  const [hits, setHits] = useState<any[] | null>(null);
  const [uploading, setUploading] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const k = kind === "all" ? "" : kind;
  const list = useGet<any[]>(["knowledge", k, qs], `/knowledge?kind=${k}&q=${encodeURIComponent(qs)}`);
  const send = useSend([["knowledge"]]);
  const save = async () => {
    try {
      await send.mutateAsync(edit.id ? { method: "put", url: `/knowledge/${edit.id}`, data: edit } : { url: "/knowledge", data: edit });
      toast.success(tx("Материал сохранён и проиндексирован")); setEdit(null);
    } catch (e) { toast.error(errText(e)); }
  };
  const remove = async (it: any) => {
    if (!(await confirmDialog({ title: tx("Удалить «{0}»?", [it.title]), text: tx("AI перестанет использовать этот материал. Данные сохраняются в базе."), ok: tx("Удалить"), danger: true }))) return;
    try { await send.mutateAsync({ method: "delete", url: `/knowledge/${it.id}` }); toast.success(tx("Удалено")); } catch (e) { toast.error(errText(e)); }
  };
  const toggle = async (it: any) => { try { await send.mutateAsync({ method: "put", url: `/knowledge/${it.id}`, data: { ...it, active: !it.active } }); toast.success(it.active ? tx("Материал выключен — AI его не использует") : tx("Материал включён")); } catch (e) { toast.error(errText(e)); } };
  const upload = async (f?: File) => {
    if (!f) return;
    const fd = new FormData(); fd.append("file", f); fd.append("kind", "document");
    setUploading(true);
    try { const r = (await api.post("/knowledge/upload", fd)).data; toast.success(tx("Документ загружен: {0} фрагм.", [r.chunks])); list.refetch(); }
    catch (e) { toast.error(errText(e)); } finally { setUploading(false); if (file.current) file.current.value = ""; }
  };
  const test = async () => { try { setHits((await api.post("/knowledge/search", { query: probe, k: 5 })).data); } catch (e) { toast.error(errText(e)); } };
  return (
    <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1fr)_360px]" data-testid="knowledge-page">
      <Pane>
        <PaneHead icon={<BookOpen />} title={tx("Материалы")} hint={tx("AI отвечает только по активным материалам. Изменения применяются сразу.")}
          right={<>
            <input ref={file} type="file" accept=".txt,.md,.csv,.pdf,.docx" hidden onChange={(e) => upload(e.target.files?.[0])} data-testid="kb-file-input" />
            <Btn size="sm" onClick={() => file.current?.click()} loading={uploading} testId="kb-upload-btn"><FileUp size={14} />{tx("Загрузить файл")}</Btn>
            <Btn size="sm" variant="ink" onClick={() => setEdit({ ...blank })} testId="kb-add-btn"><Plus size={14} />{tx("Добавить")}</Btn>
          </>} />
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <PillTabs layoutId="kb-kind" variant="glass" label={tx("Тип")} value={kind} onSelect={setKind} items={[{ id: "all", label: tx("Все") }, ...Object.entries(KINDS).map(([id, label]) => ({ id, label }))]} />
          <label className="relative min-w-[200px] flex-1"><Search size={14} className="cb-faint pointer-events-none absolute left-3 top-1/2 -translate-y-1/2" /><input className="cb-input !h-9 !pl-8 text-[13px]" placeholder={tx("Поиск")} value={qs} onChange={(e) => setQs(e.target.value)} data-testid="kb-search" /></label>
        </div>
        {list.isLoading ? <Loading rows={4} /> : !list.data?.length ? <Empty icon={<BookOpen size={20} />} title={tx("Нет материалов")} hint={tx("Добавьте FAQ, правила или загрузите документ.")} /> : (
          <Stagger className="grid gap-2">
            {list.data.map((it) => (
              <StaggerItem key={it.id} className={`cb-card-row !flex !items-start !gap-3 !p-3 ${it.active ? "" : "opacity-60"}`} testId={`kb-item-${it.id}`}>
                <div className="min-w-0 flex-1">
                  <div className="mb-1 flex flex-wrap items-center gap-2"><b className="text-[14px]">{it.title}</b><Chip>{KINDS[it.kind] || it.kind}</Chip>{it.source === "upload" && <Chip tone="sea">{it.filename}</Chip>}</div>
                  <p className="cb-muted line-clamp-2 text-[13px]">{it.content}</p>
                  <p className="cb-faint mt-1 text-[11.5px]">{tx("{0} фрагм. · обновлено {1}", [it.chunks, fmtDateTime(it.updated_at)])}</p>
                </div>
                <div className="flex flex-none items-center gap-1.5">
                  <Switch on={it.active} onChange={() => toggle(it)} label={tx("Активен")} testId={`kb-active-${it.id}`} />
                  <Btn size="sm" variant="ghost" onClick={() => setEdit({ ...it })} testId={`kb-edit-${it.id}`} title={tx("Изменить")}><Pencil size={14} /></Btn>
                  <Btn size="sm" variant="ghost" onClick={() => remove(it)} testId={`kb-delete-${it.id}`} title={tx("Удалить")}><Trash2 size={14} /></Btn>
                </div>
              </StaggerItem>
            ))}
          </Stagger>
        )}
      </Pane>
      <Pane delay={0.05} className="content-start" testId="kb-probe">
        <PaneHead icon={<ScanSearch />} title={tx("Проверка поиска")} hint={tx("Что AI найдёт в базе по вопросу клиента")} />
        <form className="mb-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); test(); }}>
          <input className="cb-input" value={probe} onChange={(e) => setProbe(e.target.value)} placeholder={tx("Например: можно со своей едой?")} data-testid="kb-probe-input" />
          <Btn type="submit" variant="ink" testId="kb-probe-btn">{tx("Найти")}</Btn>
        </form>
        {hits && (hits.length === 0 ? <p className="cb-muted text-[13px]">{tx("Ничего не найдено — AI передаст такой вопрос менеджеру.")}</p> : (
          <ul className="grid gap-2">{hits.map((h: any, i: number) => (
            <li key={i} className="rounded-[14px] bg-[var(--cb-surface-2)] p-3 text-[12.5px]"><div className="mb-1 flex justify-between gap-2"><b>{h.title}</b><span className="cb-faint">{h.score != null ? h.score.toFixed(2) : ""}</span></div><p className="cb-muted line-clamp-3">{h.text}</p></li>
          ))}</ul>
        ))}
      </Pane>
      <Sheet open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? tx("Изменить материал") : tx("Новый материал")} testId="kb-sheet" width={560}>
        {edit && <>
          <Field label={tx("Тип")}><select className="cb-input cb-select" value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value })} data-testid="kb-kind">{Object.entries(KINDS).map(([k2, v]) => <option key={k2} value={k2}>{v}</option>)}</select></Field>
          <Field label={edit.kind === "faq" ? tx("Вопрос") : tx("Заголовок")}><input className="cb-input" value={edit.title} onChange={(e) => setEdit({ ...edit, title: e.target.value })} data-testid="kb-title" /></Field>
          <Field label={edit.kind === "faq" ? tx("Ответ") : tx("Текст")}><textarea className="cb-textarea" rows={10} value={edit.content} onChange={(e) => setEdit({ ...edit, content: e.target.value })} data-testid="kb-content" /></Field>
          <div className="flex items-center justify-between"><span className="cb-label">{tx("Активен — AI использует в ответах")}</span><Switch on={edit.active} onChange={(v) => setEdit({ ...edit, active: v })} label={tx("Активен")} /></div>
          <Btn variant="ink" className="justify-self-start" onClick={save} loading={send.isPending} testId="kb-save-btn">{tx("Сохранить")}</Btn>
        </>}
      </Sheet>
    </div>
  );
}
