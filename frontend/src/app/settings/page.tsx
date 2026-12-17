'use client';

import { FormEvent, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Check, LogOut, Send } from 'lucide-react';
import { AppShell, USER_UPDATED_EVENT } from '@/components/app-shell';
import { useI18n } from '@/components/i18n-provider';
import { Theme, useTheme } from '@/components/theme-toggle';
import { Card, PrimaryButton, SecondaryButton, Skeleton } from '@/components/ui';
import { api, User } from '@/lib/api';
import { Language, LANGUAGES } from '@/lib/i18n';
import { errorMessage } from '@/lib/utils';

const FIELD =
  'mt-1 w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none ring-primary/40 focus:ring-2 disabled:opacity-60';
const MIN_PASSWORD_LENGTH = 8;

/** Account and app preferences for the signed-in user. */
export default function SettingsPage() {
  const router = useRouter();
  const { t, language, setLanguage } = useI18n();
  const [theme, setTheme] = useTheme();

  const [user, setUser] = useState<User | null>(null);
  const [loadError, setLoadError] = useState('');

  const [name, setName] = useState('');
  const [savingName, setSavingName] = useState(false);
  const [nameSaved, setNameSaved] = useState(false);
  const [accountError, setAccountError] = useState('');

  const [preferenceError, setPreferenceError] = useState('');

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [changingPassword, setChangingPassword] = useState(false);
  const [passwordError, setPasswordError] = useState('');

  useEffect(() => {
    api
      .restoreSession()
      .then((authenticated) => {
        if (!authenticated) {
          router.push('/login');
          return null;
        }
        return api.getCurrentUser();
      })
      .then((me) => {
        if (!me) return;
        setUser(me);
        setName(me.full_name ?? '');
      })
      .catch((err: unknown) => setLoadError(errorMessage(err, t('settings.loadFailed'))));
    // Loaded once; a language switch must not refetch the account.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router]);

  const nameChanged = !!user && name.trim() !== (user.full_name ?? '');

  const saveName = async (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim() || !nameChanged) return;
    setSavingName(true);
    setAccountError('');
    setNameSaved(false);
    try {
      setUser(await api.updateProfile({ full_name: name.trim() }));
      setNameSaved(true);
      window.dispatchEvent(new Event(USER_UPDATED_EVENT));
    } catch (err) {
      setAccountError(errorMessage(err, t('settings.saveFailed')));
    } finally {
      setSavingName(false);
    }
  };

  // The interface switches at once; the account copy is what other devices and
  // the Telegram bot use.
  const chooseLanguage = async (next: Language) => {
    setLanguage(next);
    setPreferenceError('');
    try {
      setUser(await api.updateProfile({ preferred_language: next }));
    } catch (err) {
      setPreferenceError(errorMessage(err, t('settings.saveFailed')));
    }
  };

  const changePassword = async (event: FormEvent) => {
    event.preventDefault();
    if (newPassword !== confirmPassword) {
      setPasswordError(t('settings.passwordMismatch'));
      return;
    }
    setChangingPassword(true);
    setPasswordError('');
    try {
      await api.changePassword(currentPassword, newPassword);
      // The server has revoked every session, this one included.
      api.setToken(null);
      window.location.href = '/login';
    } catch (err) {
      setPasswordError(errorMessage(err, t('settings.passwordFailed')));
      setChangingPassword(false);
    }
  };

  return (
    <AppShell title={t('settings.title')}>
      <div className="mx-auto max-w-2xl space-y-6">
        {loadError && (
          <Card className="border-red-500/30 p-4">
            <p className="text-sm text-red-600 dark:text-red-400" role="alert">
              {loadError}
            </p>
          </Card>
        )}

        {!user && !loadError && <Skeleton className="h-48" />}

        {user && (
          <>
            <Card className="p-5 sm:p-6">
              <h2 className="font-serif text-lg font-medium">{t('settings.account')}</h2>
              <form className="mt-4 space-y-4" onSubmit={saveName}>
                <label className="block text-sm font-medium">
                  {t('settings.name')}
                  <input
                    className={FIELD}
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    maxLength={255}
                    autoComplete="name"
                    required
                    disabled={savingName}
                  />
                </label>
                <label className="block text-sm font-medium">
                  {t('settings.email')}
                  <input className={FIELD} value={user.email} readOnly disabled />
                  <span className="mt-1 block text-xs font-normal text-muted-foreground">
                    {t('settings.emailHint')}
                  </span>
                </label>
                {accountError && (
                  <p className="text-sm text-red-600 dark:text-red-400" role="alert">
                    {accountError}
                  </p>
                )}
                <div className="flex items-center gap-3">
                  <PrimaryButton type="submit" disabled={savingName || !name.trim() || !nameChanged}>
                    {t('settings.save')}
                  </PrimaryButton>
                  {nameSaved && !nameChanged && (
                    <span
                      className="flex items-center gap-1 text-sm text-muted-foreground"
                      role="status"
                    >
                      <Check className="h-4 w-4" />
                      {t('settings.saved')}
                    </span>
                  )}
                </div>
              </form>
            </Card>

            <Card className="p-5 sm:p-6">
              <h2 className="font-serif text-lg font-medium">{t('settings.preferences')}</h2>
              <label className="mt-4 block text-sm font-medium">
                {t('settings.language')}
                <select
                  className={FIELD}
                  value={language}
                  onChange={(event) => void chooseLanguage(event.target.value as Language)}
                >
                  {(Object.keys(LANGUAGES) as Language[]).map((code) => (
                    <option key={code} value={code}>
                      {LANGUAGES[code]}
                    </option>
                  ))}
                </select>
                <span className="mt-1 block text-xs font-normal text-muted-foreground">
                  {t('settings.languageHint')}
                </span>
              </label>
              <label className="mt-4 block text-sm font-medium">
                {t('settings.theme')}
                <select
                  className={FIELD}
                  value={theme}
                  onChange={(event) => setTheme(event.target.value as Theme)}
                >
                  <option value="light">{t('settings.themeLight')}</option>
                  <option value="dark">{t('settings.themeDark')}</option>
                </select>
              </label>
              {preferenceError && (
                <p className="mt-3 text-sm text-red-600 dark:text-red-400" role="alert">
                  {preferenceError}
                </p>
              )}
            </Card>

            <Card className="p-5 sm:p-6">
              <h2 className="font-serif text-lg font-medium">{t('settings.security')}</h2>
              {user.has_password ? (
                <form className="mt-4 space-y-4" onSubmit={changePassword}>
                  <label className="block text-sm font-medium">
                    {t('settings.currentPassword')}
                    <input
                      className={FIELD}
                      type="password"
                      autoComplete="current-password"
                      value={currentPassword}
                      onChange={(event) => setCurrentPassword(event.target.value)}
                      required
                      disabled={changingPassword}
                    />
                  </label>
                  <label className="block text-sm font-medium">
                    {t('settings.newPassword')}
                    <input
                      className={FIELD}
                      type="password"
                      autoComplete="new-password"
                      value={newPassword}
                      onChange={(event) => setNewPassword(event.target.value)}
                      minLength={MIN_PASSWORD_LENGTH}
                      maxLength={72}
                      required
                      disabled={changingPassword}
                    />
                    <span className="mt-1 block text-xs font-normal text-muted-foreground">
                      {t('settings.passwordRule')}
                    </span>
                  </label>
                  <label className="block text-sm font-medium">
                    {t('settings.confirmPassword')}
                    <input
                      className={FIELD}
                      type="password"
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(event) => setConfirmPassword(event.target.value)}
                      minLength={MIN_PASSWORD_LENGTH}
                      maxLength={72}
                      required
                      disabled={changingPassword}
                    />
                  </label>
                  {passwordError && (
                    <p className="text-sm text-red-600 dark:text-red-400" role="alert">
                      {passwordError}
                    </p>
                  )}
                  <p className="text-xs text-muted-foreground">
                    {t('settings.passwordChangedHint')}
                  </p>
                  <PrimaryButton
                    type="submit"
                    disabled={
                      changingPassword || !currentPassword || !newPassword || !confirmPassword
                    }
                  >
                    {t('settings.changePassword')}
                  </PrimaryButton>
                </form>
              ) : (
                <p className="mt-3 text-sm text-muted-foreground">{t('settings.noPassword')}</p>
              )}

              <div className="mt-6 border-t pt-5">
                <h3 className="text-sm font-medium">{t('settings.sessions')}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{t('settings.sessionsHint')}</p>
                <SecondaryButton className="mt-3" onClick={() => void api.logout()}>
                  <LogOut className="h-4 w-4" />
                  {t('settings.signOut')}
                </SecondaryButton>
              </div>
            </Card>

            <Card className="p-5 sm:p-6">
              <h2 className="font-serif text-lg font-medium">{t('settings.connections')}</h2>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                <p className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Send className="h-4 w-4 shrink-0" aria-hidden />
                  {t('settings.telegramHint')}
                </p>
                <Link
                  href="/settings/telegram"
                  className="inline-flex h-10 items-center rounded-lg border bg-background px-4 text-sm font-semibold transition hover:bg-accent"
                >
                  {t('settings.manage')}
                </Link>
              </div>
            </Card>
          </>
        )}
      </div>
    </AppShell>
  );
}
