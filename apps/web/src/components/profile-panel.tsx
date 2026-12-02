"use client";

import { API_PATHS, type CurrentUser, type Me } from "@crm/contracts";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { type ChangeEvent, type FormEvent, useRef, useState } from "react";

import { Avatar, AvatarsProvider } from "@/components/avatar";
import { callApi } from "@/lib/api-client";
import { toAvatar } from "@/lib/avatar-image";

const ERROR_KEYS = [
  "invalid_display_name",
  "invalid_login",
  "login_taken",
  "wrong_password",
  "invalid_password",
  "invalid_avatar",
  "throttled",
  "validation_error",
  "passwords_differ",
  "unavailable",
] as const;
type ErrorKey = (typeof ERROR_KEYS)[number];
type Section = "account" | "password" | "avatar";

function toErrorKey(code: string): ErrorKey {
  return (ERROR_KEYS as readonly string[]).includes(code) ? (code as ErrorKey) : "unavailable";
}

const fieldClass =
  "h-10 w-full rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const buttonClass =
  "inline-flex h-10 items-center gap-2 rounded-lg border border-border px-4 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";
const primaryClass =
  "inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";
const cardClass = "flex flex-col gap-4 rounded-2xl border border-border p-4";
const labelClass = "flex flex-col gap-1 text-sm font-medium";

/**
 * One's own account: the picture, the name and the login, the password. Each
 * part is saved on its own. A new login and a new password ask for the current
 * password again.
 */
export function ProfilePanel({ initial }: { initial: CurrentUser }) {
  const t = useTranslations("profile");
  const router = useRouter();
  const [user, setUser] = useState(initial);
  const [login, setLogin] = useState(initial.crm_login);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<{ section: Section; error: ErrorKey } | null>(null);
  const [saved, setSaved] = useState<Section | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const loginChanged = login.trim().toLowerCase() !== user.crm_login;

  async function run(section: Section, action: () => Promise<ErrorKey | null>) {
    setBusy(true);
    setFailure(null);
    setSaved(null);
    try {
      const error = await action();
      if (error) {
        setFailure({ section, error });
      } else {
        setSaved(section);
        // The menu shows the name and the picture too.
        router.refresh();
      }
    } finally {
      setBusy(false);
    }
  }

  function accept(me: Me) {
    setUser(me.user);
    setLogin(me.user.crm_login);
  }

  function saveAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    void run("account", async () => {
      const result = await callApi<Me>(API_PATHS.me, {
        method: "PATCH",
        body: {
          display_name: String(data.get("display_name") ?? ""),
          ...(loginChanged
            ? {
                crm_login: String(data.get("crm_login") ?? ""),
                current_password: String(data.get("current_password") ?? ""),
              }
            : {}),
        },
      });
      if (!result.ok) {
        return toErrorKey(result.code);
      }
      accept(result.data);
      return null;
    });
  }

  function savePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const next = String(data.get("new_password") ?? "");
    void run("password", async () => {
      if (next !== String(data.get("repeat_password") ?? "")) {
        return "passwords_differ";
      }
      const result = await callApi<undefined>(API_PATHS.myPassword, {
        method: "POST",
        body: { current_password: String(data.get("current_password") ?? ""), new_password: next },
      });
      if (!result.ok) {
        return toErrorKey(result.code);
      }
      form.reset();
      return null;
    });
  }

  function choosePicture(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file) {
      return;
    }
    void run("avatar", async () => {
      let image: string;
      try {
        image = await toAvatar(file);
      } catch {
        return "invalid_avatar";
      }
      const result = await callApi<Me>(API_PATHS.myAvatar, { method: "POST", body: { image } });
      if (!result.ok) {
        return toErrorKey(result.code);
      }
      accept(result.data);
      return null;
    });
  }

  function removePicture() {
    void run("avatar", async () => {
      const result = await callApi<Me>(API_PATHS.myAvatar, { method: "DELETE" });
      if (!result.ok) {
        return toErrorKey(result.code);
      }
      accept(result.data);
      return null;
    });
  }

  function notes(section: Section) {
    return (
      <>
        {failure?.section === section ? (
          <p role="alert" className="rounded-lg border border-danger px-3 py-2 text-sm text-danger">
            {t(`errors.${failure.error}`)}
          </p>
        ) : null}
        {saved === section ? (
          <p role="status" className="rounded-lg border border-border bg-surface px-3 py-2 text-sm">
            {t(`saved.${section}`)}
          </p>
        ) : null}
      </>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <section aria-labelledby="profile-avatar" className={cardClass}>
        <h2 id="profile-avatar" className="text-lg font-semibold">
          {t("avatar.title")}
        </h2>
        <div className="flex flex-wrap items-center gap-4">
          {/* The picture just saved, without waiting for the page to be read again. */}
          <AvatarsProvider
            versions={user.avatar_version === null ? {} : { [user.id]: user.avatar_version }}
          >
            <Avatar name={user.display_name} userId={user.id} className="size-20 text-2xl" />
          </AvatarsProvider>
          <div className="flex flex-wrap gap-2">
            <input
              ref={fileRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              aria-label={t("avatar.file")}
              onChange={choosePicture}
              className="sr-only"
            />
            <button
              type="button"
              disabled={busy}
              onClick={() => fileRef.current?.click()}
              className={primaryClass}
            >
              {t(user.avatar_version === null ? "avatar.upload" : "avatar.replace")}
            </button>
            {user.avatar_version === null ? null : (
              <button type="button" disabled={busy} onClick={removePicture} className={buttonClass}>
                {t("avatar.remove")}
              </button>
            )}
          </div>
        </div>
        <p className="text-sm text-muted-foreground">{t("avatar.hint")}</p>
        {notes("avatar")}
      </section>

      <form onSubmit={saveAccount} aria-labelledby="profile-account" className={cardClass}>
        <h2 id="profile-account" className="text-lg font-semibold">
          {t("account.title")}
        </h2>
        <label className={labelClass}>
          {t("account.name")}
          <input
            name="display_name"
            required
            maxLength={150}
            defaultValue={user.display_name}
            autoComplete="name"
            className={fieldClass}
          />
        </label>
        <label className={labelClass}>
          {t("account.login")}
          <input
            name="crm_login"
            required
            minLength={3}
            maxLength={64}
            value={login}
            onChange={(event) => setLogin(event.currentTarget.value)}
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            aria-describedby="profile-login-hint"
            className={fieldClass}
          />
        </label>
        <p id="profile-login-hint" className="-mt-2 text-xs text-muted-foreground">
          {t("account.loginHint")}
        </p>
        {loginChanged ? (
          <label className={labelClass}>
            {t("account.currentPassword")}
            <input
              type="password"
              name="current_password"
              required
              autoComplete="current-password"
              className={fieldClass}
            />
          </label>
        ) : null}
        {notes("account")}
        <div>
          <button type="submit" disabled={busy} className={primaryClass}>
            {t("save")}
          </button>
        </div>
      </form>

      <form onSubmit={savePassword} aria-labelledby="profile-password" className={cardClass}>
        <h2 id="profile-password" className="text-lg font-semibold">
          {t("password.title")}
        </h2>
        <label className={labelClass}>
          {t("password.current")}
          <input
            type="password"
            name="current_password"
            required
            autoComplete="current-password"
            className={fieldClass}
          />
        </label>
        <label className={labelClass}>
          {t("password.new")}
          <input
            type="password"
            name="new_password"
            required
            minLength={12}
            maxLength={128}
            autoComplete="new-password"
            aria-describedby="profile-password-hint"
            className={fieldClass}
          />
        </label>
        <p id="profile-password-hint" className="-mt-2 text-xs text-muted-foreground">
          {t("password.hint")}
        </p>
        <label className={labelClass}>
          {t("password.repeat")}
          <input
            type="password"
            name="repeat_password"
            required
            autoComplete="new-password"
            className={fieldClass}
          />
        </label>
        {notes("password")}
        <div>
          <button type="submit" disabled={busy} className={primaryClass}>
            {t("password.submit")}
          </button>
        </div>
      </form>
    </div>
  );
}
