import { useState } from "react";
import { api } from "../../api";
import { ROLE, fmtAgo, fmtDateTime } from "../../format";
import { attempt, useStore } from "../../store";
import type { ApiKeyInfo, Role, User } from "../../types";
import { Badge, Button, Confirm, Empty, Field, Modal, Select, TextInput, useLoad } from "../../ui";

export function UsersSection() {
  const me = useStore((s) => s.user);
  const { data: users, error, reload } = useLoad(() => api.users(), []);
  const [creating, setCreating] = useState(false);
  const [resetting, setResetting] = useState<User | null>(null);
  const [removing, setRemoving] = useState<User | null>(null);

  const patch = async (u: User, body: Parameters<typeof api.updateUser>[1], ok: string) => {
    await attempt(() => api.updateUser(u.id!, body), ok);
    reload();
  };

  return (
    <div className="settings-form">
      <header className="settings-head">
        <h2>Kullanıcılar</h2>
        <p>
          Herkes kendi hesabıyla girer; yapılan her işlem denetim kaydına adıyla yazılır. İzleyici yalnız görür,
          operatör robotu sürer ve incelemeyi işler, yönetici ayarları ve kullanıcıları yönetir.
        </p>
        <Button variant="primary" icon="plus" onClick={() => setCreating(true)}>
          Kullanıcı ekle
        </Button>
      </header>
      {error && <p className="error">Kullanıcılar alınamadı: {error}</p>}
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">Kullanıcı</th>
              <th scope="col">Rol</th>
              <th scope="col">Durum</th>
              <th scope="col">Son giriş</th>
              <th scope="col">
                <span className="sr-only">İşlemler</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {users?.map((u) => {
              const self = u.id === me?.id;
              return (
                <tr key={u.id}>
                  <td>
                    <b>{u.full_name || u.username}</b>
                    <small className="muted cell-note">
                      <code>{u.username}</code>
                      {self && " · siz"}
                    </small>
                  </td>
                  <td>
                    <Select
                      aria-label={`${u.username} rolü`}
                      value={u.role}
                      disabled={self}
                      onChange={(e) => patch(u, { role: e.target.value as Role }, "Rol güncellendi")}
                    >
                      {(Object.keys(ROLE) as Role[]).map((r) => (
                        <option key={r} value={r}>
                          {ROLE[r].label}
                        </option>
                      ))}
                    </Select>
                  </td>
                  <td>
                    {!u.is_active ? (
                      <Badge tone="bad">Devre dışı</Badge>
                    ) : u.must_change_password ? (
                      <Badge tone="warn">Geçici parola</Badge>
                    ) : (
                      <Badge tone="ok">Etkin</Badge>
                    )}
                  </td>
                  <td className="muted">
                    {u.last_login_at ? fmtAgo(u.last_login_at) : "Hiç girmedi"}
                    {(u.sessions ?? 0) > 0 && <> · {u.sessions} oturum</>}
                  </td>
                  <td className="row-actions">
                    <Button size="sm" onClick={() => setResetting(u)}>
                      Parola ver
                    </Button>
                    {!self && (
                      <>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => patch(u, { is_active: !u.is_active }, u.is_active ? "Hesap devre dışı bırakıldı" : "Hesap etkinleştirildi")}
                        >
                          {u.is_active ? "Devre dışı bırak" : "Etkinleştir"}
                        </Button>
                        <Button size="sm" variant="ghost" icon="trash" aria-label={`${u.username} hesabını sil`} onClick={() => setRemoving(u)} />
                      </>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {creating && <UserDialog onClose={() => setCreating(false)} onDone={reload} />}
      {resetting && <PasswordDialog user={resetting} onClose={() => setResetting(null)} onDone={reload} />}
      {removing && (
        <Confirm
          title={`${removing.username} hesabını sil`}
          confirmLabel="Hesabı sil"
          danger
          onClose={() => setRemoving(null)}
          onConfirm={async () => {
            await attempt(() => api.deleteUser(removing.id!), "Hesap silindi");
            reload();
          }}
        >
          <p>
            Hesap ve açık oturumları silinir. Denetim kaydındaki eski işlemleri adıyla kalır. Yalnız erişimi kesmek
            istiyorsanız silmek yerine devre dışı bırakın.
          </p>
        </Confirm>
      )}
    </div>
  );
}

function UserDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<Role>("operator");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.createUser({ username: username.trim().toLowerCase(), full_name: fullName.trim(), role, password });
      useStore.getState().toast("ok", "Kullanıcı eklendi");
      onDone();
      onClose();
    } catch (e) {
      const text = (e as Error).message;
      setError(text.includes("pattern") ? "Kullanıcı adı 3–32 karakter; küçük harf, rakam, nokta, tire." : text);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal
      title="Kullanıcı ekle"
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Vazgeç
          </Button>
          <Button variant="primary" busy={busy} disabled={!username || !password} onClick={submit}>
            Kullanıcıyı ekle
          </Button>
        </>
      }
    >
      <div className="form">
        <Field label="Ad soyad" wide>
          {(id) => <TextInput id={id} value={fullName} autoFocus onChange={(e) => setFullName(e.target.value)} />}
        </Field>
        <Field label="Kullanıcı adı" hint="Küçük harf, rakam, nokta ya da tire" wide>
          {(id) => <TextInput id={id} value={username} autoCapitalize="none" spellCheck={false} autoComplete="off" onChange={(e) => setUsername(e.target.value)} />}
        </Field>
        <Field label="Rol" hint={ROLE[role].hint} wide>
          {(id) => (
            <Select id={id} value={role} onChange={(e) => setRole(e.target.value as Role)}>
              {(Object.keys(ROLE) as Role[]).map((r) => (
                <option key={r} value={r}>
                  {ROLE[r].label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="Geçici parola" hint="Kullanıcı ilk girişte kendi parolasını belirlemek zorundadır." wide error={error}>
          {(id) => <TextInput id={id} value={password} autoComplete="new-password" spellCheck={false} onChange={(e) => setPassword(e.target.value)} />}
        </Field>
      </div>
    </Modal>
  );
}

function PasswordDialog({ user, onClose, onDone }: { user: User; onClose: () => void; onDone: () => void }) {
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <Modal
      title={`${user.username}: yeni parola`}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Vazgeç
          </Button>
          <Button
            variant="primary"
            busy={busy}
            disabled={!password}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api.resetUserPassword(user.id!, password);
                useStore.getState().toast("ok", "Parola verildi; kullanıcının açık oturumları kapatıldı");
                onDone();
                onClose();
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            Parolayı ver
          </Button>
        </>
      }
    >
      <Field label="Geçici parola" hint="Kullanıcı ilk girişte değiştirmek zorundadır. Parolayı kendisine güvenli bir yoldan iletin." wide error={error}>
        {(id) => <TextInput id={id} value={password} autoFocus autoComplete="new-password" spellCheck={false} onChange={(e) => setPassword(e.target.value)} />}
      </Field>
    </Modal>
  );
}

export function ApiKeysSection() {
  const { data: keys, reload } = useLoad(() => api.apiKeys(), []);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [role, setRole] = useState<"viewer" | "operator">("operator");
  const [created, setCreated] = useState<ApiKeyInfo | null>(null);
  const [busy, setBusy] = useState(false);

  return (
    <div className="settings-form">
      <header className="settings-head">
        <h2>API anahtarları</h2>
        <p>
          WMS aktarımı ya da betikler gibi insan olmayan istemciler için. İstekte <code>X-API-Key</code> başlığıyla
          gönderilir. Anahtar yalnız oluşturulduğu anda gösterilir.
        </p>
        <Button variant="primary" icon="key" onClick={() => (setCreating(true), setCreated(null), setName(""))}>
          Anahtar oluştur
        </Button>
      </header>
      {keys && keys.length === 0 ? (
        <Empty title="Henüz API anahtarı yok." />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Ad</th>
                <th scope="col">Anahtar</th>
                <th scope="col">Yetki</th>
                <th scope="col">Oluşturan</th>
                <th scope="col">Son kullanım</th>
                <th scope="col">
                  <span className="sr-only">İşlemler</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {keys?.map((k) => (
                <tr key={k.id} className={k.revoked_at ? "is-muted" : undefined}>
                  <td>
                    <b>{k.name}</b>
                  </td>
                  <td>
                    <code>{k.prefix}…</code>
                  </td>
                  <td>{ROLE[k.role].label}</td>
                  <td className="muted">
                    {k.created_by} · {fmtDateTime(k.created_at)}
                  </td>
                  <td className="muted">{k.last_used_at ? fmtAgo(k.last_used_at) : "Hiç"}</td>
                  <td className="row-actions">
                    {k.revoked_at ? (
                      <Badge>İptal edildi</Badge>
                    ) : (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={async () => {
                          await attempt(() => api.revokeApiKey(k.id), "Anahtar iptal edildi");
                          reload();
                        }}
                      >
                        İptal et
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {creating && (
        <Modal
          title={created ? "Anahtar oluşturuldu" : "API anahtarı oluştur"}
          onClose={() => setCreating(false)}
          footer={
            created ? (
              <Button variant="primary" onClick={() => setCreating(false)}>
                Kaydettim, kapat
              </Button>
            ) : (
              <>
                <Button variant="ghost" onClick={() => setCreating(false)}>
                  Vazgeç
                </Button>
                <Button
                  variant="primary"
                  busy={busy}
                  disabled={name.trim().length < 2}
                  onClick={async () => {
                    setBusy(true);
                    const key = await attempt(() => api.createApiKey(name.trim(), role));
                    setBusy(false);
                    if (key) {
                      setCreated(key);
                      reload();
                    }
                  }}
                >
                  Oluştur
                </Button>
              </>
            )
          }
        >
          {created ? (
            <>
              <p>Anahtarı şimdi kopyalayıp güvenli bir yere kaydedin. Bu pencere kapandıktan sonra bir daha gösterilmez.</p>
              <p className="secret">
                <code>{created.key}</code>
                <Button size="sm" onClick={() => navigator.clipboard?.writeText(created.key ?? "").then(() => useStore.getState().toast("ok", "Kopyalandı"))}>
                  Kopyala
                </Button>
              </p>
            </>
          ) : (
            <div className="form">
              <Field label="Ad" hint="Anahtarı kimin ya da neyin kullandığı, ör. “WMS gece aktarımı”" wide>
                {(id) => <TextInput id={id} value={name} autoFocus maxLength={64} onChange={(e) => setName(e.target.value)} />}
              </Field>
              <Field label="Yetki" wide>
                {(id) => (
                  <Select id={id} value={role} onChange={(e) => setRole(e.target.value as "viewer" | "operator")}>
                    <option value="operator">Operatör: tarama ve görüntü gönderebilir</option>
                    <option value="viewer">İzleyici: yalnız okur</option>
                  </Select>
                )}
              </Field>
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
