{
  "design_system": {
    "name": "Corbel (mono) — compact unified admin",
    "non_negotiables": [
      "KEEP existing Corbel tokens and mono palette (cb[data-palette=mono]) — no new colored themes.",
      "KEEP Manrope (Cyrillic) as primary font.",
      "KEEP glass panes on soft mesh background; keep pill tabs + floating dock navigation.",
      "Do NOT break existing functionality or existing data-testids. Add new data-testid only where missing (kebab-case, role-based).",
      "Animations: tasteful entrance effects, <= 400ms for page-level; respect prefers-reduced-motion.",
      "Implementation note: project uses .js/.jsx shadcn components; guidelines below assume React JS/JSX usage (not TSX)."
    ]
  },

  "design_tokens": {
    "css_custom_properties": {
      "scope": "Prefer adding these as additional tokens in frontend/src/styles/corbel.css under the mono palette section (do not replace existing tokens).",
      "tokens": {
        "--cb-radius-pane": "22px",
        "--cb-radius-card": "18px",
        "--cb-radius-control": "14px",
        "--cb-radius-pill": "999px",

        "--cb-space-1": "4px",
        "--cb-space-2": "8px",
        "--cb-space-3": "12px",
        "--cb-space-4": "16px",
        "--cb-space-5": "20px",
        "--cb-space-6": "24px",

        "--cb-row-h": "36px",
        "--cb-row-h-compact": "32px",
        "--cb-input-h": "38px",
        "--cb-btn-h": "38px",

        "--cb-ease-out": "cubic-bezier(0.16, 1, 0.3, 1)",
        "--cb-ease-back": "cubic-bezier(0.22, 1, 0.36, 1)",
        "--cb-dur-1": "120ms",
        "--cb-dur-2": "180ms",
        "--cb-dur-3": "260ms",
        "--cb-dur-4": "360ms"
      }
    },
    "typography": {
      "font_family": {
        "ui": "Manrope, ui-sans-serif, system-ui",
        "numbers": "inherit (tabular-nums already set in .cb)",
        "code": "ui-monospace, SFMono-Regular, Menlo, monospace (use existing .cb-code)"
      },
      "scale": {
        "page_title_h1": "text-[22px] sm:text-[24px] lg:text-[28px] font-semibold tracking-[-0.025em] leading-[1.08]",
        "section_title_h2": "text-[15.5px] font-bold tracking-[-0.015em]",
        "section_hint": "text-[12.5px] leading-snug (cb-muted)",
        "body": "text-[13.5px] leading-[1.45]",
        "small": "text-[12.5px]",
        "micro": "text-[11.5px] uppercase tracking-[0.08em] (use .cb-eyebrow)"
      },
      "rules": [
        "Default body stays 13.5–14px for density; avoid 16px body in admin tables/forms.",
        "Use tabular numbers for KPI, sums, durations (already enabled via font-variant-numeric: tabular-nums).",
        "Never center-align long text blocks; keep left alignment for scanning."
      ]
    },
    "shadows_and_borders": {
      "pane": "Use existing .cb-pane (glass + rim + shadow).",
      "float_surface": "Use existing .cb-float for sheets, sticky bars, and table containers.",
      "hairlines": "Use var(--cb-line) for separators; var(--cb-line-2) for control outlines."
    }
  },

  "layout_and_grid": {
    "page_shell": {
      "desktop": {
        "pattern": "Header row (title + actions) then content grid; avoid full-width single column on 1920px.",
        "grid": "Use 12-col mental model; implement with Tailwind: 'grid gap-3 lg:gap-4 xl:grid-cols-12'.",
        "recommended_spans": {
          "primary": "xl:col-span-8",
          "secondary": "xl:col-span-4"
        }
      },
      "mobile": {
        "pattern": "Single column; convert tables to card rows; keep dock bottom.",
        "spacing": "Use gap-3 and p-3/p-4; avoid p-6 on mobile."
      }
    },
    "pane_padding": {
      "default": "p-4 (already in Pane component)",
      "dense": "p-3 for table-heavy panes; keep header spacing consistent",
      "pane_header": "mb-3; actions gap-2"
    },
    "section_grouping_for_long_forms": {
      "pattern": "Split into sections (each in Pane) with a left label rail on desktop.",
      "desktop_recipe": "Use 'lg:grid lg:grid-cols-[260px_minmax(0,1fr)] lg:gap-4' where left column is a sticky mini-TOC or section description.",
      "field_grid": "Inside a section: 'grid gap-3 sm:grid-cols-2' and use Field wide=true for long inputs.",
      "sticky_save": "Use existing <SaveBar/>; keep it above dock: bottom-[88px] on mobile, bottom-4 on desktop (already implemented)."
    }
  },

  "components": {
    "component_path": {
      "shadcn_primary": [
        "/app/frontend/src/components/ui/button.jsx",
        "/app/frontend/src/components/ui/input.jsx",
        "/app/frontend/src/components/ui/textarea.jsx",
        "/app/frontend/src/components/ui/select.jsx",
        "/app/frontend/src/components/ui/sheet.jsx",
        "/app/frontend/src/components/ui/dialog.jsx",
        "/app/frontend/src/components/ui/table.jsx",
        "/app/frontend/src/components/ui/tabs.jsx",
        "/app/frontend/src/components/ui/scroll-area.jsx",
        "/app/frontend/src/components/ui/calendar.jsx",
        "/app/frontend/src/components/ui/badge.jsx",
        "/app/frontend/src/components/ui/separator.jsx",
        "/app/frontend/src/components/ui/sonner.jsx"
      ],
      "corbel_primitives": [
        "/app/frontend/src/styles/corbel.css",
        "/app/frontend/src/components/corbel/ui.tsx (reference for motion + patterns; implement equivalents in JS where needed)"
      ]
    },

    "buttons": {
      "style": "Professional / Minimalist hybrid (mono): pill radius, compact height, crisp ink primary.",
      "variants": {
        "primary": "Use Corbel Btn variant='ink' (cb-btn-ink).",
        "secondary": "Use Corbel Btn default (glass).",
        "ghost": "Use Corbel Btn variant='ghost'."
      },
      "micro_interactions": {
        "hover": "Background-color only (no transform). Use existing cb-btn:hover; optionally add subtle highlight: 'box-shadow: inset 0 0 0 1px var(--cb-line-2)' remains.",
        "press": "Add per-button active state (do NOT use transition: all): 'active:translate-y-[0.5px]' ONLY if reducedMotion is false; otherwise omit.",
        "focus": "Rely on .cb :focus-visible outline; ensure icon-only buttons have aria-label."
      },
      "data_testid": [
        "All primary actions: data-testid='bookings-edit-save-button', 'dialogs-pause-ai-button', etc.",
        "Icon-only: 'sheet-close' already exists; follow same pattern."
      ]
    },

    "inputs_and_forms": {
      "control_density": {
        "input": "Use .cb-input (height ~40). For compact pages, allow a 'cb-input cb-input-compact' class (new) with height 38 and radius 14.",
        "textarea": "Use .cb-textarea; default min-height 72; for templates page use min-height 96 and line-height 1.55."
      },
      "form_layout_patterns": {
        "standard_section": "PaneHead (title + hint + right actions) then a 2-col grid of Field components.",
        "label_alignment": "On desktop for very long forms: use 'lg:grid lg:grid-cols-[220px_minmax(0,1fr)]' per row: left label+hint, right control group.",
        "inline_help": "Use cb-faint text-[12px] under control; keep to 1–2 lines."
      },
      "validation": {
        "error_text": "text-[12.5px] font-semibold text-[var(--cb-down)]",
        "error_ring": "On invalid: 'shadow-[inset_0_0_0_1.5px_var(--cb-down)]' (avoid red gradients).",
        "success": "Use cb-up tone chip or subtle text; avoid green fills in mono palette."
      },
      "data_testid": [
        "Every input/select/textarea: data-testid='club-settings-name-input', 'booking-edit-client-phone-input', etc.",
        "Error blocks: data-testid='booking-edit-validation-error'."
      ]
    },

    "tables_and_density": {
      "goal": "Make tables readable but compact; keep row hover and sticky headers where needed.",
      "table_container": "Wrap tables in cb-float + cb-scroll; add 'rounded-[18px] overflow-hidden' so header + rows feel like one surface.",
      "header": "Use existing .cb-table th (uppercase micro). Consider sticky header: 'sticky top-0 bg-[var(--cb-float)] backdrop-blur-[2px]'.",
      "row": {
        "height": "Target 36px (cb-row-h).",
        "padding": "td: py-2.5 px-3 (already ~9px 12px). For dense mode: py-2 px-3.",
        "hover": "Use existing .cb-row:hover background var(--cb-surface-2).",
        "zebra": "Optional for long tables: 'odd:bg-transparent even:bg-[color-mix(in_srgb,var(--cb-well)_70%,transparent)]' (keep subtle)."
      },
      "cell_patterns": {
        "numeric": "Right align sums/durations: 'text-right tabular-nums'.",
        "secondary": "Use cb-muted text-[12.5px] for sublines (e.g., source, contact).",
        "status": "Use Chip component tones (mono-safe)."
      },
      "mobile_table_fallback": {
        "pattern": "Replace table with card rows: each booking row becomes a cb-float rounded-[18px] p-3 grid gap-1.5.",
        "cta": "Row tap opens edit sheet; show 2 quick actions as icon buttons on the right.",
        "data_testid": "booking-row-card-<id>"
      }
    },

    "status_chips": {
      "use": "Use Corbel Chip + BOOKING_STATUS mapping; keep consistent across Dashboard, Dialogs, Bookings.",
      "sizes": "Default chip height 24; for dense tables allow 'h-[22px] px-2.5 text-[11px]'.",
      "mapping": {
        "pending": "tone warn",
        "confirmed": "tone up",
        "cancelled": "tone down",
        "completed": "tone sea"
      },
      "data_testid": "booking-status-chip"
    },

    "heatmap": {
      "legibility": {
        "cell": "Use .cb-heatcell (height 26, radius 7). For mobile reduce to height 22 and radius 6.",
        "grid": "24 columns must scroll on mobile: wrap in 'overflow-x-auto cb-noscroll' and add a subtle fade mask using .cb-fade-x.",
        "labels": "Hour labels: text-[11.5px] cb-faint; keep every 2 hours on mobile to reduce clutter.",
        "contrast": "Use mono heat tokens already defined: --cb-heat-0..4; ensure text overlays only on heat-4 (white text)."
      },
      "interaction": {
        "hover": "On desktop: show tooltip (shadcn Tooltip) with hour + category + occupancy; data-testid='heatmap-cell-tooltip'.",
        "click": "Click cell filters table below; animate filter chip appearance (opacity only)."
      }
    },

    "dialogs_layout": {
      "split_view": {
        "desktop": "Keep 3-pane: list (w-[300px]) + thread + right collapsibles. Ensure each pane uses cb-pane with consistent padding.",
        "mobile": "Use Tabs: 'Список' / 'Диалог' / 'Детали' (shadcn Tabs) to avoid overlap; preserve existing functionality."
      },
      "thread": {
        "bubbles": "Use existing .cb-bubble in/out/human; keep max-width 80%.",
        "composer": "Sticky bottom composer inside cb-float; keep buttons compact (cb-btn-sm).",
        "ai_controls": "Pause/Take/Return buttons grouped; add subtle divider (Separator)."
      }
    },

    "booking_edit_sheet": {
      "component": "Use existing Corbel Sheet pattern (or shadcn Sheet if already used elsewhere) — keep header sticky.",
      "layout": {
        "sections": [
          {
            "title": "Основное",
            "fields": ["Категория", "Количество мест", "Статус"]
          },
          {
            "title": "Время",
            "fields": ["Дата (Calendar popover)", "Начало", "Длительность"]
          },
          {
            "title": "Клиент",
            "fields": ["Имя", "Контакт (тел/ник)"]
          },
          {
            "title": "Дополнительно",
            "fields": ["Заметка", "Уведомить клиента (Switch)"]
          }
        ],
        "grid_recipe": "Inside sheet body: 'grid gap-3'; each section is a 'cb-pane p-3' (nested) OR a 'div rounded-[18px] bg-[var(--cb-surface-2)] p-3 shadow-[inset_0_0_0_1px_var(--cb-line)]'.",
        "footer": "Sticky footer with actions: 'Отменить' (ghost) + 'Сохранить' (ink). Add 'data-testid=booking-edit-save-button'."
      },
      "quick_actions": {
        "pattern": "In sheet header right: icon buttons for 'Copy link', 'Cancel booking', 'Mark completed' (only if allowed).",
        "safety": "Destructive actions must open AlertDialog confirmation (shadcn alert-dialog).",
        "data_testid": ["booking-edit-cancel-button", "booking-edit-complete-button"]
      }
    },

    "empty_states": {
      "component": "Use Corbel <Empty/> pattern (already exists).",
      "copy_tone": "Russian, calm, actionable. One sentence + one CTA.",
      "examples": {
        "bookings": {
          "title": "Брони не найдены",
          "hint": "Попробуйте изменить дату или фильтры.",
          "cta": "Сбросить фильтры"
        },
        "knowledge_base": {
          "title": "Пока нет статей",
          "hint": "Добавьте первую статью — AI будет отвечать точнее.",
          "cta": "Создать статью"
        }
      }
    }
  },

  "motion": {
    "principles": [
      "Animate only opacity/transform; never animate layout properties (width/height/margin).",
      "Keep page-level entrance <= 360–400ms; component-level hovers <= 180ms.",
      "Respect prefers-reduced-motion: disable y/scale movement; keep instant or minimal opacity."
    ],
    "page_entrance_recipe": {
      "use": "Wrap each page root in a motion.div with a consistent variant; stagger only for lists/tiles.",
      "variants": {
        "page": {
          "initial": "{ opacity: 0, y: 10 }",
          "animate": "{ opacity: 1, y: 0 }",
          "transition": "{ duration: 0.36, ease: [0.16, 1, 0.3, 1] }"
        },
        "list": {
          "container": "{ show: { transition: { staggerChildren: 0.04, delayChildren: 0.04 } } }",
          "item": "{ hidden: { opacity: 0, y: 8 }, show: { opacity: 1, y: 0, transition: { duration: 0.26, ease: [0.16, 1, 0.3, 1] } } }"
        }
      },
      "reduced_motion": "If reduced motion: use only opacity with duration 0–0.12s; no y/scale."
    },
    "micro_interactions": {
      "row_hover": "Keep existing .cb-row:hover; optionally add cursor pointer for clickable rows.",
      "chip_appear": "When status changes, animate chip opacity 0->1 (120ms) only.",
      "sheet_open": "Keep existing slide-in (x) but reduce duration to 0.4–0.5s max; ensure overlay fades in 180ms."
    }
  },

  "accessibility": {
    "rules": [
      "All icon-only buttons must have aria-label.",
      "Focus-visible must remain high contrast; rely on .cb :focus-visible outline.",
      "Hit targets: minimum 40px for primary actions; for dense icon buttons allow 36px with 8px padding.",
      "Reduced motion: honor prefers-reduced-motion (already partially handled in corbel.css)."
    ]
  },

  "image_urls": {
    "policy": "No new imagery required; Corbel mesh background is CSS-based. If you add illustrations for empty states, use monochrome line icons from lucide-react (already installed) instead of images.",
    "categories": []
  },

  "instructions_to_main_agent": [
    "Do NOT change palette away from cb[data-palette=mono]. If any page uses ocean/sage, keep but default to mono per user choice.",
    "Unify spacing: prefer gap-3/gap-4, p-3/p-4; avoid mixed paddings across pages.",
    "Standardize headers: use PaneHead everywhere; title text-[15.5px] bold; hint text-[12.5px] cb-muted.",
    "Tables: wrap in cb-float, use sticky header, keep row hover; on mobile switch to card rows.",
    "Bookings: implement row-click -> edit sheet; add quick actions + confirmation dialogs; ensure every interactive element has data-testid.",
    "Settings pages: break long forms into multiple Panes with section titles; use SaveBar consistently; consider left rail on desktop.",
    "Add a single page entrance motion wrapper per route; stagger only for KPI tiles/lists; keep <=400ms and reduced-motion safe.",
    "Do not add universal transitions (no 'transition-all')."
  ],

  "general_ui_ux_design_guidelines": "    - You must **not** apply universal transition. Eg: `transition: all`. This results in breaking transforms. Always add transitions for specific interactive elements like button, input excluding transforms\n    - You must **not** center align the app container, ie do not add `.App { text-align: center; }` in the css file. This disrupts the human natural reading flow of text\n   - NEVER: use AI assistant Emoji characters like`🤖🧠💭💡🔮🎯📚🎭🎬🎪🎉🎊🎁🎀🎂🍰🎈🎨🎰💰💵💳🏦💎🪙💸🤑📊📈📉💹🔢🏆🥇 etc for icons. Always use **FontAwesome cdn** or **lucid-react** library already installed in the package.json\n\n **GRADIENT RESTRICTION RULE**\nNEVER use dark/saturated gradient combos (e.g., purple/pink) on any UI element.  Prohibited gradients: blue-500 to purple 600, purple 500 to pink-500, green-500 to blue-500, red to pink etc\nNEVER use dark gradients for logo, testimonial, footer etc\nNEVER let gradients cover more than 20% of the viewport.\nNEVER apply gradients to text-heavy content or reading areas.\nNEVER use gradients on small UI elements (<100px width).\nNEVER stack multiple gradient layers in the same viewport.\n\n**ENFORCEMENT RULE:**\n    • Id gradient area exceeds 20% of viewport OR affects readability, **THEN** use solid colors\n\n**How and where to use:**\n   • Section backgrounds (not content backgrounds)\n   • Hero section header content. Eg: dark to light to dark color\n   • Decorative overlays and accent elements only\n   • Hero section with 2-3 mild color\n   • Gradients creation can be done for any angle say horizontal, vertical or diagonal\n\n- For AI chat, voice application, **do not use purple color. Use color like light green, ocean blue, peach orange etc**\n\n</Font Guidelines>\n\n- Every interaction needs micro-animations - hover states, transitions, parallax effects, and entrance animations. Static = dead. \n   \n- Use 2-3x more spacing than feels comfortable. Cramped designs look cheap.\n\n- Subtle grain textures, noise overlays, custom cursors, selection states, and loading animations: separates good from extraordinary.\n   \n- Before generating UI, infer the visual style from the problem statement (palette, contrast, mood, motion) and immediately instantiate it by setting global design tokens (primary, secondary/accent, background, foreground, ring, state colors), rather than relying on any library defaults. Don't make the background dark as a default step, always understand problem first and define colors accordingly\n    Eg: - if it implies playful/energetic, choose a colorful scheme\n           - if it implies monochrome/minimal, choose a black–white/neutral scheme\n\n**Component Reuse:**\n\t- Prioritize using pre-existing components from src/components/ui when applicable\n\t- Create new components that match the style and conventions of existing components when needed\n\t- Examine existing components to understand the project's component patterns before creating new ones\n\n**IMPORTANT**: Do not use HTML based component like dropdown, calendar, toast etc. You **MUST** always use `/app/frontend/src/components/ui/ ` only as a primary components as these are modern and stylish component\n\n**Best Practices:**\n\t- Use Shadcn/UI as the primary component library for consistency and accessibility\n\t- Import path: ./components/[component-name]\n\n**Export Conventions:**\n\t- Components MUST use named exports (export const ComponentName = ...)\n\t- Pages MUST use default exports (export default function PageName() {...})\n\n**Toasts:**\n  - Use `sonner` for toasts\"\n  - Sonner component are located in `/app/src/components/ui/sonner.tsx`\n\nUse 2–4 color gradients, subtle textures/noise overlays, or CSS-based noise to avoid flat visuals."
}
