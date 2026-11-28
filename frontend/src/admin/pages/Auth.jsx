import { useState } from "react";
import { Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { Button, Input, PageHead, useToast } from "../../components/ui";
import { post } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useSite } from "../../lib/site";

export function StaffLogin() {
  const { user, setUser } = useAuth();
  const { business } = useSite();
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const [f, setF] = useState({ username: "", password: "", otp: "" });
  const [need2fa, setNeed2fa] = useState(false);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  if (user && !user.is_customer) return <Navigate to={sp.get("next") || "/admin"} replace />;
  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const u = await post("/auth/login/", f);
      setUser(u);
      nav(sp.get("next") || "/admin");
    } catch (ex) {
      if (ex.data?.needs_2fa) setNeed2fa(true);
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="center-page">
      <form className="card auth-card stack" onSubmit={submit}>
        <div className="logo"><span className="mark">G</span><span className="grad-text">{business.shop_name || "GameWala"}</span></div>
        <div>
          <h2>Staff login</h2>
          <p className="muted small">Use your username, email or mobile number.</p>
        </div>
        {err && <div className="alert bad small" role="alert">{err}</div>}
        <Input label="Username / email / mobile" autoComplete="username" value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} required autoFocus />
        <Input label="Password" type="password" autoComplete="current-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} required />
        {need2fa && <Input label="6-digit code from authenticator app" inputMode="numeric" value={f.otp} onChange={(e) => setF({ ...f, otp: e.target.value })} autoFocus />}
        <Button variant="primary" size="lg" type="submit" loading={busy}>Log in</Button>
        <a href="/" className="small muted center">← Back to store</a>
      </form>
    </div>
  );
}

export function Profile() {
  const { user, refresh } = useAuth();
  const toast = useToast();
  const [sp] = useSearchParams();
  const [p, setP] = useState({ old_password: "", new_password: "", again: "" });
  const [twofa, setTwofa] = useState(null);
  const [code, setCode] = useState("");
  const change = async () => {
    if (p.new_password !== p.again) return toast("New passwords do not match", "bad");
    try {
      await post("/auth/change-password/", p);
      toast("Password changed");
      setP({ old_password: "", new_password: "", again: "" });
      refresh();
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  return (
    <div style={{ maxWidth: 720 }}>
      <PageHead title="Password & security" />
      {sp.get("force") && <div className="alert warn mb">Please set a new password before continuing.</div>}
      <div className="card stack">
        <h3>Change password</h3>
        <Input label="Current password" type="password" value={p.old_password} onChange={(e) => setP({ ...p, old_password: e.target.value })} />
        <div className="grid g2">
          <Input label="New password" type="password" hint="At least 8 characters, not only numbers" value={p.new_password} onChange={(e) => setP({ ...p, new_password: e.target.value })} />
          <Input label="Repeat new password" type="password" value={p.again} onChange={(e) => setP({ ...p, again: e.target.value })} />
        </div>
        <div><Button variant="primary" onClick={change}>Update password</Button></div>
      </div>
      {user?.is_super_admin && (
        <div className="card stack mt">
          <h3>Two-factor authentication (Super Admin)</h3>
          {user.totp_enabled ? (
            <>
              <div className="alert ok">2FA is ON. You will need the authenticator code at login.</div>
              <Input label="Confirm with your password to turn off" type="password" value={code} onChange={(e) => setCode(e.target.value)} />
              <div><Button variant="danger" onClick={async () => { try { await post("/auth/2fa/disable/", { password: code }); toast("2FA turned off"); refresh(); } catch (e) { toast(e.message, "bad"); } }}>Turn off 2FA</Button></div>
            </>
          ) : twofa ? (
            <>
              <p className="muted">Add this key in Google Authenticator / Microsoft Authenticator (Enter a setup key), then type the 6-digit code.</p>
              <div className="mono card" style={{ wordBreak: "break-all" }}>{twofa.secret}</div>
              <Input label="6-digit code" value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" />
              <div><Button variant="primary" onClick={async () => { try { await post("/auth/2fa/enable/", { code }); toast("2FA enabled"); setTwofa(null); setCode(""); refresh(); } catch (e) { toast(e.message, "bad"); } }}>Enable</Button></div>
            </>
          ) : (
            <div><Button onClick={async () => setTwofa(await post("/auth/2fa/setup/"))}>Set up 2FA</Button></div>
          )}
        </div>
      )}
    </div>
  );
}
