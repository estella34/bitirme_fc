import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useStore } from "../store";
import { Button, Field, Logo, TextInput } from "../ui";

/** Giriş, ilk kurulum ve zorunlu parola değişikliği: üçü de aynı sahnede. */
export function LoginPage() {
  const phase = useStore((s) => s.auth);
  const status = useStore((s) => s.authStatus);
  const error = useStore((s) => s.error);

  return (
    <div className="login">
      <RackArt />
      <main className="login-panel">
        <div className="login-brand">
          <Logo size={44} />
          <div>
            <strong>{status?.site_name ?? "DepoGöz"}</strong>
            {status?.organization && <span>{status.organization}</span>}
          </div>
        </div>

        {error ? (
          <div className="login-card">
            <h1>Sunucuya ulaşılamıyor</h1>
            <p className="muted">{error}. Bağlantı gelince bu sayfa kendiliğinden açılır.</p>
          </div>
        ) : phase === "loading" ? (
          <div className="login-card">
            <p className="muted">Bağlanıyor…</p>
          </div>
        ) : phase === "setup" ? (
          <SetupForm />
        ) : phase === "password" ? (
          <ForcedPasswordForm />
        ) : (
          <LoginForm />
        )}

        <footer className="login-foot">
          {status && <span>Sürüm {status.version}</span>}
          {status?.simulation && <span>Simülasyon kipi: sanal robot ve kameralar</span>}
        </footer>
      </main>
    </div>
  );
}

function LoginForm() {
  const signedIn = useStore((s) => s.signedIn);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signedIn(await api.login(username, password));
    } catch (err) {
      setError((err as Error).message);
      setPassword("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="login-card" onSubmit={submit}>
      <h1>Oturum aç</h1>
      <Field label="Kullanıcı adı" wide>
        {(id) => (
          <TextInput
            id={id}
            value={username}
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            autoFocus
            required
            onChange={(e) => setUsername(e.target.value)}
          />
        )}
      </Field>
      <Field label="Parola" wide error={error}>
        {(id) => (
          <TextInput
            id={id}
            type="password"
            value={password}
            autoComplete="current-password"
            required
            onChange={(e) => setPassword(e.target.value)}
          />
        )}
      </Field>
      <Button variant="primary" type="submit" busy={busy} className="login-submit">
        Oturum aç
      </Button>
      <p className="login-note">Hesabınız yoksa ya da parolanızı unuttuysanız sistem yöneticinize başvurun.</p>
    </form>
  );
}

function SetupForm() {
  const signedIn = useStore((s) => s.signedIn);
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (password !== again) return setError("Parolalar eşleşmiyor.");
    setBusy(true);
    setError(null);
    try {
      const user = await api.setup({ username: username.trim().toLowerCase(), full_name: fullName.trim(), password });
      useStore.setState((s) => ({ authStatus: s.authStatus && { ...s.authStatus, setup_required: false } }));
      await signedIn(user);
    } catch (err) {
      const text = (err as Error).message;
      setError(text.includes("pattern") ? "Kullanıcı adı 3–32 karakter; küçük harf, rakam, nokta, tire." : text);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="login-card" onSubmit={submit}>
      <h1>İlk kurulum</h1>
      <p className="muted">
        Bu sistemde henüz kullanıcı yok. İlk yönetici hesabını oluşturun; diğer kullanıcıları sonra Ayarlar →
        Kullanıcılar bölümünden eklersiniz.
      </p>
      <Field label="Ad soyad" wide>
        {(id) => <TextInput id={id} value={fullName} autoComplete="name" autoFocus onChange={(e) => setFullName(e.target.value)} />}
      </Field>
      <Field label="Kullanıcı adı" hint="Küçük harf, rakam, nokta ya da tire; en az 3 karakter" wide>
        {(id) => (
          <TextInput
            id={id}
            value={username}
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            required
            onChange={(e) => setUsername(e.target.value)}
          />
        )}
      </Field>
      <Field label="Parola" hint="En az 8 karakter" wide>
        {(id) => (
          <TextInput id={id} type="password" value={password} autoComplete="new-password" required onChange={(e) => setPassword(e.target.value)} />
        )}
      </Field>
      <Field label="Parola (yeniden)" wide error={error}>
        {(id) => (
          <TextInput id={id} type="password" value={again} autoComplete="new-password" required onChange={(e) => setAgain(e.target.value)} />
        )}
      </Field>
      <Button variant="primary" type="submit" busy={busy} className="login-submit">
        Yönetici hesabını oluştur
      </Button>
    </form>
  );
}

function ForcedPasswordForm() {
  const user = useStore((s) => s.user);
  const signedIn = useStore((s) => s.signedIn);
  const signOut = useStore((s) => s.signOut);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (next !== again) return setError("Yeni parolalar eşleşmiyor.");
    setBusy(true);
    setError(null);
    try {
      await signedIn(await api.changePassword(current, next));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="login-card" onSubmit={submit}>
      <h1>Yeni parola belirleyin</h1>
      <p className="muted">
        Merhaba {user?.full_name || user?.username}. Size geçici bir parola verildi; devam etmeden önce kendi
        parolanızı belirleyin.
      </p>
      <Field label="Geçici parola" wide>
        {(id) => (
          <TextInput id={id} type="password" value={current} autoComplete="current-password" autoFocus required onChange={(e) => setCurrent(e.target.value)} />
        )}
      </Field>
      <Field label="Yeni parola" hint="En az 8 karakter" wide>
        {(id) => (
          <TextInput id={id} type="password" value={next} autoComplete="new-password" required onChange={(e) => setNext(e.target.value)} />
        )}
      </Field>
      <Field label="Yeni parola (yeniden)" wide error={error}>
        {(id) => (
          <TextInput id={id} type="password" value={again} autoComplete="new-password" required onChange={(e) => setAgain(e.target.value)} />
        )}
      </Field>
      <Button variant="primary" type="submit" busy={busy} className="login-submit">
        Parolayı kaydet ve devam et
      </Button>
      <button type="button" className="link" onClick={signOut}>
        Başka hesapla oturum aç
      </button>
    </form>
  );
}

// Raf: 5 açıklık × 4 seviye. Her gözde 0–3 koli; bir göz "çelişki" (kırmızı çerçeve), biri boş.
const BAYS = 5;
const LEVELS = 4;
const BOXES = [
  [2, 3, 1, 2, 3],
  [3, 0, 2, 3, 1],
  [1, 2, 3, 2, 2],
  [3, 2, 1, 0, 3],
];

/** Giriş ekranının sol yarısı: taranan bir raf. Tarama ışığı rafın önünden geçer. */
function RackArt() {
  const W = 720;
  const H = 820;
  const x0 = 70;
  const y0 = 120;
  const bw = (W - 2 * x0) / BAYS;
  const lh = (H - y0 - 90) / LEVELS;
  return (
    <aside className="login-art" aria-hidden="true">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice">
        {BOXES.map((row, level) =>
          row.map((n, bay) => {
            const bx = x0 + bay * bw;
            const by = y0 + level * lh;
            const flagged = level === 1 && bay === 3;
            return (
              <g key={`${level}-${bay}`}>
                {Array.from({ length: n }, (_, i) => {
                  const w = (bw - 34) / 3;
                  const h = lh * (0.5 + ((level * 7 + bay * 3 + i * 5) % 4) * 0.07);
                  const x = bx + 14 + i * (w + 3);
                  const y = by + lh - 16 - h;
                  return (
                    <g key={i}>
                      <rect className={flagged && i === n - 1 ? "art-box art-box-bad" : "art-box"} x={x} y={y} width={w} height={h} />
                      <rect className="art-label" x={x + w * 0.22} y={y + h * 0.3} width={w * 0.56} height={h * 0.28} />
                    </g>
                  );
                })}
                {flagged && <rect className="art-flag" x={bx + 6} y={by + 8} width={bw - 12} height={lh - 20} />}
                <rect className="art-tag" x={bx + bw / 2 - 20} y={by + lh - 13} width={40} height={10} />
              </g>
            );
          }),
        )}
        {Array.from({ length: LEVELS + 1 }, (_, i) => (
          <rect key={`b${i}`} className="art-beam" x={x0 - 8} y={y0 + i * lh - 16} width={W - 2 * x0 + 16} height={14} />
        ))}
        {Array.from({ length: BAYS + 1 }, (_, i) => (
          <g key={`u${i}`}>
            <rect className="art-upright" x={x0 + i * bw - 8} y={y0 - 50} width={16} height={H - y0 - 10} />
            {Array.from({ length: 22 }, (_, k) => (
              <rect key={k} className="art-hole" x={x0 + i * bw - 2.5} y={y0 - 38 + k * 32} width={5} height={11} rx={2} />
            ))}
          </g>
        ))}
        <rect className="art-floor" x={0} y={H - 44} width={W} height={44} />
        <rect className="art-line" x={0} y={H - 44} width={W} height={7} />
        <rect className="art-scan" x={-80} y={y0 - 50} width={90} height={H - y0 + 6} />
      </svg>
      <div className="login-pitch">
        <h2>Rafta ne varsa, kayıtta o olsun.</h2>
        <p>
          Robot rafları kameralarıyla tarar, koli etiketlerini okur ve stok kaydıyla uyuşmayan her gözü size
          gösterir.
        </p>
      </div>
    </aside>
  );
}
