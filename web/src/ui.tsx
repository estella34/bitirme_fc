/**
 * Ortak arayüz parçaları: simge, düğme, alan, anahtar, sekme, pencere, bildirim.
 * Bağımlılık yok; simgeler satır içi SVG'dir (internetsiz depo ağında da çalışsın).
 */
import {
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
} from "react";
import { useStore } from "./store";

// --- simgeler ---------------------------------------------------------------------------

const PATHS = {
  overview: "M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-4H4zM14 8h6V4h-6z",
  twin: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5",
  drive: "M12 21a9 9 0 100-18 9 9 0 000 18zM12 14.5a2.5 2.5 0 100-5 2.5 2.5 0 000 5zM12 3v6.5M4.2 15.5l5.6-2.3M19.8 15.5l-5.6-2.3",
  scans: "M8 6h12M8 12h12M8 18h12M3.5 6l1 1 1.8-2M3.5 12l1 1 1.8-2M3.5 18l1 1 1.8-2",
  review: "M12 9v4.5M12 17h.01M10.3 3.9L2.6 17.5A2 2 0 004.3 20.5h15.4a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z",
  stock: "M3 9l9-5 9 5v8l-9 5-9-5zM3 9l9 5 9-5M12 14v8M7.5 6.5l9 5",
  camera: "M4 8h3l1.5-2.5h7L17 8h3a1 1 0 011 1v9a1 1 0 01-1 1H4a1 1 0 01-1-1V9a1 1 0 011-1zM12 16.5a3.2 3.2 0 100-6.4 3.2 3.2 0 000 6.4z",
  video: "M4 7h11v10H4zM15 10.500l5-3v9l-5-3z",
  devices: "M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4",
  settings:
    "M12 15.2a3.2 3.2 0 100-6.4 3.2 3.2 0 000 6.4zM19.4 13.5l1.6 1.2-1.8 3.1-1.9-.7a7.6 7.6 0 01-1.9 1.1l-.3 2H11l-.3-2a7.6 7.6 0 01-1.9-1.1l-1.9.7-1.8-3.1 1.6-1.2a7.5 7.5 0 010-3L5.1 9.300 6.900 6.200l1.900.700a7.600 7.600 0 011.900-1.100l.300-2h4.100l.300 2a7.600 7.600 0 011.900 1.100l1.900-.700 1.800 3.100-1.600 1.200a7.500 7.500 0 010 3z",
  decode: "M4 8V5a1 1 0 011-1h3M16 4h3a1 1 0 011 1v3M20 16v3a1 1 0 01-1 1h-3M8 20H5a1 1 0 01-1-1v-3M8 9h3v3H8zM14 9h2M14 12h2v3h-2zM8 15h3",
  user: "M12 12a4 4 0 100-8 4 4 0 000 8zM4.500 20.500a7.500 7.500 0 0115 0",
  logout: "M10 4H6a1 1 0 00-1 1v14a1 1 0 001 1h4M15 16l4-4-4-4M19 12H10",
  sun: "M12 16.200a4.200 4.200 0 100-8.400 4.200 4.200 0 000 8.400zM12 2.500v2.200M12 19.300v2.200M2.500 12h2.200M19.300 12h2.200M5.300 5.300l1.600 1.600M17.100 17.100l1.600 1.600M5.300 18.700l1.600-1.600M17.100 6.900l1.600-1.600",
  moon: "M20 14.600A8.200 8.200 0 019.400 4a8.200 8.200 0 1010.600 10.600z",
  plus: "M12 5v14M5 12h14",
  trash: "M5 7h14M10 7V4.500h4V7M7 7l.800 12a1 1 0 001 1h6.400a1 1 0 001-1L17 7M10 11v5.500M14 11v5.500",
  download: "M12 4v11M7.500 11l4.500 4.500L16.500 11M5 19.500h14",
  upload: "M12 15.500v-11M7.500 9L12 4.500 16.500 9M5 19.500h14",
  refresh: "M20 12a8 8 0 01-14.300 4.900M4 12a8 8 0 0114.300-4.900M18.500 3.500v4h-4M5.500 20.500v-4h4",
  play: "M7 4.500v15l12-7.500z",
  pause: "M8 5v14M16 5v14",
  stop: "M6 6h12v12H6z",
  check: "M5 12.500l4.500 4.500L19 7.500",
  close: "M6 6l12 12M18 6L6 18",
  search: "M11 18a7 7 0 100-14 7 7 0 000 14zM20 20l-4-4",
  key: "M14.500 13a4.500 4.500 0 10-4-2.500L3 18v3h3.500v-2.500H9V16h2.200l1.300-1.300",
  shield: "M12 3l7.500 3v5.500c0 4.500-3.200 8-7.500 9.500-4.300-1.500-7.500-5-7.500-9.500V6z",
  chevron: "M9 6l6 6-6 6",
  back: "M15 6l-6 6 6 6",
  bolt: "M13 3L5 13.500h6L10 21l8.500-11h-6z",
  target: "M12 20.500a8.500 8.500 0 100-17 8.500 8.500 0 000 17zM12 15a3 3 0 100-6 3 3 0 000 6zM12 1.500v4M12 18.500v4M1.500 12h4M18.500 12h4",
  layout: "M4 4h16v16H4zM4 10h16M10 10v10",
  history: "M4.500 12a7.500 7.500 0 107.500-7.500A7.600 7.600 0 005.500 8M4 4v4h4M12 8v4.500l3 1.800",
  server: "M4 5h16v6H4zM4 13h16v6H4zM7.500 8h.010M7.500 16h.010",
  gamepad: "M7 8h10a4 4 0 014 4v2.500a2.500 2.500 0 01-4.600 1.300L15.500 14h-7l-.900 1.800A2.500 2.500 0 013 14.500V12a4 4 0 014-4zM8 10.500v3M6.500 12h3M15.500 11h.010M17.500 13h.010",
  radar: "M12 20.500a8.500 8.500 0 118.500-8.500M12 16a4 4 0 114-4M12 12l6.500-6.500",
  depth: "M3 7l9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4",
  users: "M9 11.500a3.500 3.500 0 100-7 3.500 3.500 0 000 7zM2.500 19.500a6.500 6.500 0 0113 0M16 4.800a3.500 3.500 0 010 6.400M18 14.300a6.500 6.500 0 013.500 5.200",
  wall: "M3 5h18v14H3zM3 10h18M3 15h18M8 5v5M15 5v5M11.500 10v5M6 15v4M17 15v4",
  info: "M12 20.500a8.500 8.500 0 100-17 8.500 8.500 0 000 17zM12 11v5.500M12 7.800h.010",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" width={size} height={size} aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}

/** "Göz": hem raf gözü (dikmeler + kirişler) hem de bakan göz. */
export function Logo({ size = 32 }: { size?: number }) {
  return (
    <svg className="logo" viewBox="0 0 32 32" width={size} height={size} aria-hidden="true">
      <path className="upright" d="M6 4v24M26 4v24" />
      <path className="beam" d="M6 8.5h20M6 23.5h20" />
      <path className="eye" d="M9.5 16c2.8-4 10.2-4 13 0-2.800 4-10.200 4-13 0z" />
      <circle className="pupil" cx="16" cy="16" r="2.300" />
    </svg>
  );
}

// --- düğme ------------------------------------------------------------------------------

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "primary" | "ghost" | "danger";
  size?: "md" | "sm";
  icon?: IconName;
  busy?: boolean;
}

export function Button({ variant = "default", size = "md", icon, busy, children, className, disabled, ...rest }: ButtonProps) {
  const cls = ["btn", variant !== "default" && `btn-${variant}`, size === "sm" && "sm", className]
    .filter(Boolean)
    .join(" ");
  return (
    <button type="button" className={cls} disabled={disabled || busy} aria-busy={busy || undefined} {...rest}>
      {icon && <Icon name={icon} size={size === "sm" ? 15 : 17} />}
      {children}
    </button>
  );
}

// --- form alanları ------------------------------------------------------------------------

export function Field({
  label,
  hint,
  error,
  children,
  wide,
}: {
  label: string;
  hint?: ReactNode;
  error?: string | null;
  children: (id: string) => ReactNode;
  wide?: boolean;
}) {
  const id = useId();
  return (
    <div className={`fld${wide ? " fld-wide" : ""}${error ? " has-error" : ""}`}>
      <label htmlFor={id}>{label}</label>
      {children(id)}
      {error ? <p className="fld-error">{error}</p> : hint ? <p className="fld-hint">{hint}</p> : null}
    </div>
  );
}

export function TextInput(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input className="input" {...props} />;
}

export function NumberInput({
  value,
  onChange,
  unit,
  ...rest
}: Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange"> & {
  value: number;
  onChange: (v: number) => void;
  unit?: string;
}) {
  // Yazarken ara değerlere ("0,", "-") izin ver; geçerli sayı olunca yukarı bildir.
  const [text, setText] = useState(String(value));
  const last = useRef(value);
  useEffect(() => {
    if (value !== last.current) {
      last.current = value;
      setText(String(value));
    }
  }, [value]);
  return (
    <span className="input-unit">
      <input
        className="input"
        inputMode="decimal"
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          const v = Number(e.target.value.replace(",", "."));
          if (e.target.value.trim() !== "" && Number.isFinite(v)) {
            last.current = v;
            onChange(v);
          }
        }}
        onBlur={() => setText(String(last.current))}
        {...rest}
      />
      {unit && <span className="unit">{unit}</span>}
    </span>
  );
}

export function Select({ children, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className="input select" {...rest}>
      {children}
    </select>
  );
}

export function Switch({
  checked,
  onChange,
  label,
  hint,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
  hint?: ReactNode;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <div className="switch-row">
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        className="switch"
        disabled={disabled}
        onClick={() => onChange(!checked)}
      >
        <i />
      </button>
      <div>
        <label htmlFor={id}>{label}</label>
        {hint && <p className="fld-hint">{hint}</p>}
      </div>
    </div>
  );
}

// --- yapı taşları -------------------------------------------------------------------------

export function PageHead({ title, lead, actions }: { title: string; lead?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="page-head">
      <div>
        <h1>{title}</h1>
        {lead && <p>{lead}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  );
}

export function Card({
  title,
  aside,
  children,
  className,
}: {
  title?: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card-box${className ? ` ${className}` : ""}`}>
      {(title || aside) && (
        <header className="card-head">
          {title && <h2>{title}</h2>}
          {aside}
        </header>
      )}
      {children}
    </section>
  );
}

export function Badge({ tone = "neutral", children }: { tone?: "neutral" | "ok" | "warn" | "bad" | "info" | "sim"; children: ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

/** Raf adres etiketi görünümünde kod (sarı zemin, koyu yazı): gerçek depodaki kiriş etiketi gibi. */
export function LocTag({ code, onClick }: { code: string; onClick?: () => void }) {
  return onClick ? (
    <button type="button" className="loctag" onClick={onClick} title="Dijital ikizde göster">
      {code}
    </button>
  ) : (
    <span className="loctag">{code}</span>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty-state">
      <p>{title}</p>
      {children && <div className="muted">{children}</div>}
    </div>
  );
}

export function Tabs<T extends string>({
  value,
  onChange,
  items,
  label,
}: {
  value: T;
  onChange: (v: T) => void;
  items: { id: T; label: ReactNode }[];
  label: string;
}) {
  return (
    <div className="seg seg-inline" role="tablist" aria-label={label}>
      {items.map((it) => (
        <button key={it.id} type="button" role="tab" aria-selected={value === it.id} aria-pressed={value === it.id} onClick={() => onChange(it.id)}>
          {it.label}
        </button>
      ))}
    </div>
  );
}

// --- pencere ------------------------------------------------------------------------------

export function Modal({
  title,
  onClose,
  children,
  footer,
  wide,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (el && !el.open) el.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      className={`modal${wide ? " modal-wide" : ""}`}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => e.target === ref.current && onClose()}
    >
      <header className="modal-head">
        <h2>{title}</h2>
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Kapat">
          <Icon name="close" />
        </button>
      </header>
      <div className="modal-body">{children}</div>
      {footer && <footer className="modal-foot">{footer}</footer>}
    </dialog>
  );
}

export function Confirm({
  title,
  children,
  confirmLabel,
  danger,
  onConfirm,
  onClose,
}: {
  title: string;
  children: ReactNode;
  confirmLabel: string;
  danger?: boolean;
  onConfirm: () => Promise<void> | void;
  onClose: () => void;
}) {
  const [busy, setBusy] = useState(false);
  return (
    <Modal
      title={title}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Vazgeç
          </Button>
          <Button
            variant={danger ? "danger" : "primary"}
            busy={busy}
            onClick={async () => {
              setBusy(true);
              try {
                await onConfirm();
                onClose();
              } finally {
                setBusy(false);
              }
            }}
          >
            {confirmLabel}
          </Button>
        </>
      }
    >
      {children}
    </Modal>
  );
}

// --- bildirimler --------------------------------------------------------------------------

export function Toasts() {
  const toasts = useStore((s) => s.toasts);
  const dismiss = useStore((s) => s.dismissToast);
  return (
    <div className="toasts" role="status" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={`toast toast-${t.kind}`}>
          <Icon name={t.kind === "ok" ? "check" : t.kind === "error" ? "review" : "info"} size={16} />
          <span>{t.text}</span>
          <button type="button" onClick={() => dismiss(t.id)} aria-label="Bildirimi kapat">
            <Icon name="close" size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}

/** Veriyi yükler; `deps` değişince ya da `reload()` çağrılınca yeniden çeker. */
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[]): { data: T | null; error: string | null; reload: () => void; loading: boolean } {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setLoading(true);
    fn()
      .then((d) => alive && (setData(d), setError(null)))
      .catch((e) => alive && setError((e as Error).message))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { data, error, loading, reload: () => setTick((t) => t + 1) };
}

/** Belirli aralıkla yeniden çalıştırır (sayfa görünürken). */
export function useInterval(fn: () => void, ms: number): void {
  const ref = useRef(fn);
  ref.current = fn;
  useEffect(() => {
    const t = window.setInterval(() => !document.hidden && ref.current(), ms);
    return () => window.clearInterval(t);
  }, [ms]);
}
