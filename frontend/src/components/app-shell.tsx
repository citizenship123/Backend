'use client';

import { ReactNode, useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  BarChart3,
  BookOpenCheck,
  Brain,
  Compass,
  CalendarDays,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Settings,
  Users,
  X,
} from 'lucide-react';
import { ThemeToggle } from '@/components/theme-toggle';
import { LanguageToggle } from '@/components/language-toggle';
import { useI18n } from '@/components/i18n-provider';
import { AppLogo } from '@/components/logo';
import { api, User } from '@/lib/api';

/** Dispatched on `window` after the signed-in user's profile changes. */
export const USER_UPDATED_EVENT = 'ilm-ai-user-updated';

// Grouped so the sidebar reads as a hierarchy instead of eight equal links:
// the daily drivers on top, the study loop in the middle, account last.
// Labels are translation keys, resolved at render time so switching language
// updates the nav without a reload.
const NAV_GROUPS: {
  labelKey?: string;
  items: { href: string; labelKey: string; icon: typeof LayoutDashboard }[];
}[] = [
  {
    items: [
      { href: '/workspaces/discover', labelKey: 'nav.hub', icon: Compass },
      { href: '/chat', labelKey: 'nav.companion', icon: MessageSquareText },
      { href: '/workspaces', labelKey: 'nav.workspaces', icon: Users },
    ],
  },
  {
    labelKey: 'nav.study',
    items: [
      { href: '/dashboard', labelKey: 'nav.dashboard', icon: LayoutDashboard },
      { href: '/documents', labelKey: 'nav.documents', icon: FileText },
      { href: '/quizzes/generate', labelKey: 'nav.quizzes', icon: BookOpenCheck },
      { href: '/learning-plans', labelKey: 'nav.learningPlan', icon: CalendarDays },
      { href: '/gaps', labelKey: 'nav.gaps', icon: Brain },
    ],
  },
  {
    labelKey: 'nav.account',
    items: [
      { href: '/profile', labelKey: 'nav.profile', icon: BarChart3 },
      { href: '/settings', labelKey: 'nav.settings', icon: Settings },
    ],
  },
];

const MOBILE_NAV = [
  { href: '/workspaces/discover', labelKey: 'nav.mobile.home', icon: Compass },
  { href: '/chat', labelKey: 'nav.mobile.chat', icon: MessageSquareText },
  { href: '/documents', labelKey: 'nav.mobile.docs', icon: FileText },
  { href: '/quizzes/generate', labelKey: 'nav.mobile.quiz', icon: BookOpenCheck },
  { href: '/workspaces', labelKey: 'nav.mobile.groups', icon: Users },
];

function isActive(pathname: string, href: string) {
  if (href === '/dashboard') return pathname === '/dashboard';
  if (href === '/workspaces' && pathname === '/workspaces/discover') return false;
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function Brand({ className = '' }: { className?: string }) {
  return (
    <Link href="/workspaces/discover" className={`flex items-center gap-2.5 ${className}`}>
      <AppLogo size={32} />
      <span className="text-lg font-bold tracking-[-0.035em] text-foreground">
        Ilm <span className="text-primary">AI</span>
      </span>
    </Link>
  );
}

export function AppShell({
  children,
  title,
  actions,
  noPadding = false,
}: {
  children: ReactNode;
  title?: string;
  actions?: ReactNode;
  noPadding?: boolean;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<User | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const { t } = useI18n();

  useEffect(() => {
    const loadUser = () =>
      api
        .getCurrentUser()
        .then(setUser)
        .catch(() => router.push('/login'));
    void loadUser();
    // The settings page announces profile edits so the name shown here follows.
    window.addEventListener(USER_UPDATED_EVENT, loadUser);
    return () => window.removeEventListener(USER_UPDATED_EVENT, loadUser);
  }, [router]);

  const nav = (
    <nav aria-label={t('shell.navigation')} className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto py-1">
      {NAV_GROUPS.map((group, gi) => (
        <div key={group.labelKey ?? gi} className={gi > 0 ? 'mt-4' : ''}>
          {group.labelKey && (
            <p className="px-3 pb-2 text-[11px] font-bold uppercase tracking-[0.12em] text-muted-foreground">
              {t(group.labelKey)}
            </p>
          )}
          <div className="flex flex-col gap-1">
            {group.items.map(({ href, labelKey, icon: Icon }) => {
              const active = isActive(pathname, href);
              return (
                <Link
                  key={href}
                  href={href}
                  onClick={() => setDrawerOpen(false)}
                  aria-current={active ? 'page' : undefined}
                  className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                    active
                      ? 'bg-primary text-primary-foreground shadow-sm'
                      : 'text-muted-foreground hover:bg-accent hover:text-foreground'
                  }`}
                >
                  <Icon className={`h-4 w-4 shrink-0 ${active ? '' : 'transition-colors group-hover:text-primary'}`} />
                  {t(labelKey)}
                </Link>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );

  const userFooter = (
    <div className="mt-4 shrink-0 border-t pt-4">
      <div className="flex items-center gap-3 px-1">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-primary to-cyan-500 text-sm font-semibold text-primary-foreground shadow-sm shadow-primary/25">
          {(user?.full_name || user?.email || '?').charAt(0).toUpperCase()}
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">
            {user?.full_name || t('shell.learner')}
          </p>
          <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
        </div>
        <button
          onClick={() => api.logout()}
          title={t('shell.logout')}
          className="rounded-lg p-2 text-muted-foreground hover:bg-muted hover:text-foreground"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-transparent">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r bg-card/90 px-4 py-5 shadow-sm backdrop-blur-xl lg:flex">
        <div className="mb-6 flex items-center justify-between">
          <Brand />
          <div className="flex items-center gap-1">
            <LanguageToggle />
            <ThemeToggle />
          </div>
        </div>
        {nav}
        {userFooter}
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b bg-background/90 px-4 py-3 backdrop-blur-xl lg:hidden">
        <Brand />
        <div className="flex items-center gap-1">
          <LanguageToggle />
          <ThemeToggle />
          <button
            onClick={() => setDrawerOpen(true)}
            className="rounded-lg p-2 text-muted-foreground hover:bg-muted"
            aria-label={t('shell.openMenu')}
          >
            <Menu className="h-5 w-5" />
          </button>
        </div>
      </header>

      {/* Mobile drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div
            className="absolute inset-0 bg-black/50 backdrop-blur-sm"
            onClick={() => setDrawerOpen(false)}
          />
          <div className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col border-r bg-card px-4 py-5 shadow-xl">
            <div className="mb-6 flex items-center justify-between">
              <Brand />
              <button
                onClick={() => setDrawerOpen(false)}
                className="rounded-lg p-2 text-muted-foreground hover:bg-muted"
                aria-label={t('shell.closeMenu')}
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {nav}
            {userFooter}
          </div>
        </div>
      )}

      {/* Main content */}
      <main className="min-h-screen pb-24 lg:pb-0 lg:pl-64">
        {(title || actions) && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-b bg-background/85 px-4 py-4 backdrop-blur-xl sm:px-6 lg:px-8">
            <h1 className="text-xl font-bold tracking-[-0.03em] sm:text-2xl">{title}</h1>
            {actions && <div className="flex items-center gap-2">{actions}</div>}
          </div>
        )}
        <div className={noPadding ? '' : 'px-4 py-6 sm:px-6 lg:px-8 lg:py-8'}>{children}</div>
      </main>

      {/* Mobile bottom nav */}
      <nav aria-label={t('shell.navigation')} className="fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-30 flex justify-around rounded-2xl border bg-card/95 px-1 py-1.5 shadow-lg backdrop-blur-xl lg:hidden">
        {MOBILE_NAV.map(({ href, labelKey, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? 'page' : undefined}
              className={`flex min-w-0 flex-1 flex-col items-center gap-0.5 rounded-xl px-1 py-1.5 text-[11px] font-medium transition-colors ${
                active ? 'bg-primary/10 text-primary' : 'text-muted-foreground hover:bg-muted'
              }`}
            >
              <Icon className="h-5 w-5" />
              <span className="w-full truncate text-center">{t(labelKey)}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
