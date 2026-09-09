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
  Send,
  Users,
  X,
} from 'lucide-react';
import { ThemeToggle } from '@/components/theme-toggle';
import { LanguageToggle } from '@/components/language-toggle';
import { useI18n } from '@/components/i18n-provider';
import { AppLogo } from '@/components/logo';
import { api, User } from '@/lib/api';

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
      { href: '/settings/telegram', labelKey: 'nav.telegram', icon: Send },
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
      <span className="font-serif text-lg font-semibold tracking-tight text-foreground">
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
    if (!api.getToken()) {
      router.push('/login');
      return;
    }
    api
      .getCurrentUser()
      .then(setUser)
      .catch(() => router.push('/login'));
  }, [router]);

  const nav = (
    <nav className="flex flex-1 flex-col gap-1">
      {NAV_GROUPS.map((group, gi) => (
        <div key={group.labelKey ?? gi} className={gi > 0 ? 'mt-4' : ''}>
          {group.labelKey && (
            <p className="px-3 pb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground/60">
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
                  className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    active
                      ? 'bg-primary/10 text-primary'
                      : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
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
    <div className="mt-auto border-t pt-4">
      <div className="flex items-center gap-3 px-1">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground">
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
    <div className="min-h-screen bg-background">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r bg-card/50 px-4 py-5 backdrop-blur lg:flex">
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
      <header className="sticky top-0 z-30 flex items-center justify-between border-b bg-background/80 px-4 py-3 backdrop-blur lg:hidden">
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
          <div className="absolute inset-y-0 left-0 flex w-72 flex-col bg-card px-4 py-5 shadow-xl">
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
      <main className="pb-20 lg:pb-0 lg:pl-64">
        {(title || actions) && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-4 sm:px-6 lg:px-8">
            <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{title}</h1>
            {actions && <div className="flex items-center gap-2">{actions}</div>}
          </div>
        )}
        <div className={noPadding ? '' : 'px-4 py-6 sm:px-6 lg:px-8'}>{children}</div>
      </main>

      {/* Mobile bottom nav */}
      <nav className="fixed inset-x-0 bottom-0 z-30 flex justify-around border-t bg-background/90 py-1.5 backdrop-blur lg:hidden">
        {MOBILE_NAV.map(({ href, labelKey, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <Link
              key={href}
              href={href}
              className={`flex flex-col items-center gap-0.5 rounded-lg px-3 py-1 text-[11px] font-medium ${
                active ? 'text-primary' : 'text-muted-foreground'
              }`}
            >
              <Icon className="h-5 w-5" />
              {t(labelKey)}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
