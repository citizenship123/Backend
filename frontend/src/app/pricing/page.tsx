'use client';

import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  BadgeCheck,
  CalendarClock,
  Check,
  CreditCard,
  Crown,
  ExternalLink,
  Gauge,
  Loader2,
  PartyPopper,
  Receipt,
  X,
} from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import {
  Badge,
  Card,
  PrimaryButton,
  SecondaryButton,
  Skeleton,
} from '@/components/ui';
import { api, PaymentRecord, Subscription, Usage } from '@/lib/api';

interface PaymentConfig {
  publishable_key: string | null;
  premium_price_id: string | null;
  payments_enabled: boolean;
  currency: string;
}

const FREE_FEATURES = [
  '3 quiz sessions / day',
  'Up to 5 documents',
  'AI companion chat',
  'Telegram reminders',
];

const PREMIUM_FEATURES = [
  'Unlimited quiz sessions',
  'Unlimited document uploads',
  'Full learning plan generator',
  'Knowledge gaps reports',
  'Priority response speed',
];

function formatMoney(amount: number, currency?: string | null) {
  const code = (currency || 'usd').toUpperCase();
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: code,
    }).format(amount);
  } catch {
    return `$${amount.toFixed(2)}`;
  }
}

function formatDate(value?: string | null) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

function statusTone(status: string): 'success' | 'warning' | 'danger' | 'default' {
  const s = status.toLowerCase();
  if (['active', 'trialing', 'succeeded', 'paid', 'completed'].includes(s)) return 'success';
  if (['past_due', 'pending', 'processing', 'incomplete'].includes(s)) return 'warning';
  if (['canceled', 'cancelled', 'failed', 'unpaid'].includes(s)) return 'danger';
  return 'default';
}

function ProgressBar({ value, max }: { value: number; max: number }) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
  const nearLimit = pct >= 80;
  return (
    <div className="h-2 w-full rounded-full bg-muted">
      <div
        className={`h-2 rounded-full transition-all ${nearLimit ? 'bg-amber-500' : 'bg-primary'}`}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}

export default function PricingPage() {
  const [loading, setLoading] = useState(true);
  const [config, setConfig] = useState<PaymentConfig | null>(null);
  const [subscription, setSubscription] = useState<Subscription | null>(null);
  const [usage, setUsage] = useState<Usage | null>(null);
  const [history, setHistory] = useState<PaymentRecord[]>([]);
  const [banner, setBanner] = useState<'success' | 'cancelled' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [checkingOut, setCheckingOut] = useState(false);
  const [portalLoading, setPortalLoading] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [cancelLoading, setCancelLoading] = useState(false);
  const [resumeLoading, setResumeLoading] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const checkout = params.get('checkout');
    if (checkout === 'success') setBanner('success');
    else if (checkout === 'cancelled') setBanner('cancelled');

    let cancelled = false;
    (async () => {
      const [configRes, subRes, usageRes, historyRes] = await Promise.allSettled([
        api.getPaymentConfig(),
        api.getSubscription(),
        api.getUsage(),
        api.getBillingHistory(),
      ]);
      if (cancelled) return;

      if (configRes.status === 'fulfilled') setConfig(configRes.value);
      if (subRes.status === 'fulfilled') setSubscription(subRes.value);
      if (usageRes.status === 'fulfilled') setUsage(usageRes.value);
      if (historyRes.status === 'fulfilled') setHistory(historyRes.value || []);

      if (configRes.status === 'rejected' && subRes.status === 'rejected') {
        setError('Could not load billing information. Please try again in a moment.');
      }
      setLoading(false);
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const isPremium = subscription?.is_premium ?? usage?.is_premium ?? false;
  const paymentsEnabled = config?.payments_enabled ?? false;
  const hasSubscription = !!subscription && subscription.status !== 'inactive';

  const premiumPrice =
    subscription && subscription.status === 'active' && subscription.amount > 0
      ? `${formatMoney(subscription.amount, subscription.currency)}/${subscription.interval || 'mo'}`
      : '$9/mo';

  const upgrade = async () => {
    setActionError(null);
    setCheckingOut(true);
    try {
      const { checkout_url } = await api.createCheckoutSession();
      window.location.href = checkout_url;
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Could not start checkout.');
      setCheckingOut(false);
    }
  };

  const manageBilling = async () => {
    setActionError(null);
    setPortalLoading(true);
    try {
      const { portal_url } = await api.openBillingPortal();
      window.location.href = portal_url;
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Could not open the billing portal.');
      setPortalLoading(false);
    }
  };

  const cancelSub = async () => {
    setActionError(null);
    setCancelLoading(true);
    try {
      const updated = await api.cancelSubscription();
      setSubscription(updated);
      setConfirmCancel(false);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Could not cancel the subscription.');
    } finally {
      setCancelLoading(false);
    }
  };

  const resumeSub = async () => {
    setActionError(null);
    setResumeLoading(true);
    try {
      const updated = await api.resumeSubscription();
      setSubscription(updated);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Could not resume the subscription.');
    } finally {
      setResumeLoading(false);
    }
  };

  if (loading) {
    return (
      <AppShell title="Plans & Billing">
        <div className="mx-auto max-w-4xl space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            <Skeleton className="h-72" />
            <Skeleton className="h-72" />
          </div>
          <Skeleton className="h-40" />
          <Skeleton className="h-32" />
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell title="Plans & Billing">
      <div className="mx-auto max-w-4xl space-y-6">
        {banner === 'success' && (
          <div className="flex items-start justify-between gap-3 rounded-xl border border-teal-500/30 bg-teal-500/15 p-4">
            <div className="flex items-start gap-3">
              <PartyPopper className="mt-0.5 h-5 w-5 shrink-0 text-teal-700 dark:text-teal-300" aria-hidden />
              <div>
                <p className="text-sm font-semibold text-teal-700 dark:text-teal-300">
                  Welcome to Premium!
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  Your account upgrades within a few seconds.
                </p>
              </div>
            </div>
            <button
              onClick={() => setBanner(null)}
              className="rounded-lg p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
              aria-label="Dismiss"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {banner === 'cancelled' && (
          <div className="flex items-start justify-between gap-3 rounded-xl border bg-muted/50 p-4">
            <p className="text-sm text-muted-foreground">
              Checkout was cancelled. No charges were made — you can upgrade whenever you are
              ready.
            </p>
            <button
              onClick={() => setBanner(null)}
              className="rounded-lg p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
              aria-label="Dismiss"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {error && (
          <div className="flex items-start gap-3 rounded-xl border border-destructive/30 bg-destructive/10 p-4">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" aria-hidden />
            <p className="text-sm text-destructive">{error}</p>
          </div>
        )}

        {actionError && (
          <div className="flex items-start justify-between gap-3 rounded-xl border border-destructive/30 bg-destructive/10 p-4">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" aria-hidden />
              <p className="text-sm text-destructive">{actionError}</p>
            </div>
            <button
              onClick={() => setActionError(null)}
              className="rounded-lg p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
              aria-label="Dismiss"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Plan cards */}
        <div className="grid gap-4 sm:grid-cols-2">
          {/* Free */}
          <Card className="flex flex-col p-6">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="font-serif text-lg font-medium">Free</h2>
                <p className="mt-1 font-serif text-3xl font-semibold tracking-tight tabular-nums">
                  $0
                  <span className="text-sm font-normal text-muted-foreground">/mo</span>
                </p>
              </div>
              {!isPremium && <Badge tone="info">Current plan</Badge>}
            </div>
            <ul className="mt-5 flex-1 space-y-2.5">
              {FREE_FEATURES.map((f) => (
                <li key={f} className="flex items-start gap-2 text-sm">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden />
                  <span>{f}</span>
                </li>
              ))}
            </ul>
            <p className="mt-6 text-xs text-muted-foreground">
              Perfect for trying out Ilm AI with your first study materials.
            </p>
          </Card>

          {/* Premium */}
          <Card className="relative flex flex-col p-6 ring-2 ring-primary">
            <span className="absolute -top-3 left-1/2 -translate-x-1/2">
              <Badge tone="info">Most popular</Badge>
            </span>
            <div className="flex items-start justify-between">
              <div>
                <h2 className="flex items-center gap-2 font-serif text-lg font-medium">
                  <Crown className="h-5 w-5 text-amber-500" aria-hidden />
                  Premium
                </h2>
                <p className="mt-1 font-serif text-3xl font-semibold tracking-tight tabular-nums">
                  {premiumPrice.split('/')[0]}
                  <span className="text-sm font-normal text-muted-foreground">
                    /{premiumPrice.split('/')[1] || 'mo'}
                  </span>
                </p>
              </div>
              {isPremium && <Badge tone="success">Current plan</Badge>}
            </div>
            <ul className="mt-5 flex-1 space-y-2.5">
              {PREMIUM_FEATURES.map((f) => (
                <li key={f} className="flex items-start gap-2 text-sm">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden />
                  <span>{f}</span>
                </li>
              ))}
            </ul>
            <div className="mt-6">
              {isPremium ? (
                <div className="flex items-center gap-2 text-sm font-medium text-teal-700 dark:text-teal-300">
                  <BadgeCheck className="h-4 w-4" aria-hidden />
                  You are on Premium
                </div>
              ) : paymentsEnabled ? (
                <PrimaryButton onClick={upgrade} disabled={checkingOut} className="w-full">
                  {checkingOut ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                      Redirecting to checkout…
                    </>
                  ) : (
                    <>
                      <Crown className="h-4 w-4" aria-hidden />
                      Upgrade to Premium
                    </>
                  )}
                </PrimaryButton>
              ) : (
                <div className="space-y-2">
                  <PrimaryButton disabled className="w-full">
                    <Crown className="h-4 w-4" aria-hidden />
                    Upgrade to Premium
                  </PrimaryButton>
                  <p className="text-center text-xs text-muted-foreground">
                    Payments are not configured yet
                  </p>
                </div>
              )}
            </div>
          </Card>
        </div>

        {/* Subscription details */}
        {hasSubscription && subscription && (
          <Card className="p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="flex items-center gap-2 font-serif text-lg font-medium">
                <CreditCard className="h-4 w-4 text-primary" aria-hidden />
                Your subscription
              </h2>
              <Badge tone={statusTone(subscription.status)}>
                <span className="capitalize">{subscription.status}</span>
              </Badge>
            </div>

            <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-3">
              <div>
                <dt className="text-muted-foreground">Billing</dt>
                <dd className="mt-0.5 font-medium tabular-nums">
                  {subscription.amount > 0
                    ? `${formatMoney(subscription.amount, subscription.currency)} / ${
                        subscription.interval || 'month'
                      }`
                    : '—'}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">
                  {subscription.cancel_at_period_end ? 'Ends on' : 'Renews on'}
                </dt>
                <dd className="mt-0.5 font-medium">
                  {formatDate(subscription.current_period_end)}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Days until renewal</dt>
                <dd className="mt-0.5 flex items-center gap-1.5 font-medium tabular-nums">
                  <CalendarClock className="h-4 w-4 text-muted-foreground" aria-hidden />
                  {subscription.days_until_renewal ?? '—'}
                </dd>
              </div>
            </dl>

            {subscription.cancel_at_period_end && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/30 bg-amber-500/15 p-3">
                <p className="flex items-center gap-2 text-sm text-amber-600 dark:text-amber-400">
                  <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden />
                  Your subscription ends on {formatDate(subscription.current_period_end)}.
                </p>
                <PrimaryButton onClick={resumeSub} disabled={resumeLoading}>
                  {resumeLoading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
                  Resume subscription
                </PrimaryButton>
              </div>
            )}

            <div className="mt-5 flex flex-wrap items-center gap-2 border-t pt-4">
              <SecondaryButton onClick={manageBilling} disabled={portalLoading}>
                {portalLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                ) : (
                  <ExternalLink className="h-4 w-4" aria-hidden />
                )}
                Manage billing
              </SecondaryButton>

              {!subscription.cancel_at_period_end &&
                (confirmCancel ? (
                  <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-muted/50 px-3 py-2">
                    <span className="text-sm text-muted-foreground">
                      Are you sure? You keep Premium until the end of the billing period.
                    </span>
                    <button
                      onClick={cancelSub}
                      disabled={cancelLoading}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-destructive/10 px-3 py-1.5 text-sm font-medium text-destructive transition hover:bg-destructive/20 disabled:opacity-50"
                    >
                      {cancelLoading && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />}
                      Yes, cancel
                    </button>
                    <button
                      onClick={() => setConfirmCancel(false)}
                      disabled={cancelLoading}
                      className="rounded-lg px-3 py-1.5 text-sm font-medium transition hover:bg-muted disabled:opacity-50"
                    >
                      Keep
                    </button>
                  </div>
                ) : (
                  <SecondaryButton onClick={() => setConfirmCancel(true)}>
                    Cancel subscription
                  </SecondaryButton>
                ))}
            </div>
          </Card>
        )}

        {/* Usage */}
        {usage && (
          <Card className="p-6">
            <h2 className="flex items-center gap-2 font-serif text-lg font-medium">
              <Gauge className="h-4 w-4 text-primary" aria-hidden />
              Usage today
            </h2>
            <div className="mt-4 grid gap-5 sm:grid-cols-2">
              <div>
                <div className="mb-1.5 flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">Quiz sessions</span>
                  <span className="font-medium">
                    {usage.quizzes_today}
                    {usage.quiz_daily_limit != null ? ` / ${usage.quiz_daily_limit}` : ''}
                  </span>
                </div>
                {usage.quiz_daily_limit != null ? (
                  <ProgressBar value={usage.quizzes_today} max={usage.quiz_daily_limit} />
                ) : (
                  <p className="text-xs text-muted-foreground">Unlimited on your plan</p>
                )}
              </div>
              <div>
                <div className="mb-1.5 flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">Documents</span>
                  <span className="font-medium">
                    {usage.documents_count}
                    {usage.document_limit != null ? ` / ${usage.document_limit}` : ''}
                  </span>
                </div>
                {usage.document_limit != null ? (
                  <ProgressBar value={usage.documents_count} max={usage.document_limit} />
                ) : (
                  <p className="text-xs text-muted-foreground">Unlimited on your plan</p>
                )}
              </div>
            </div>
          </Card>
        )}

        {/* Billing history */}
        <Card className="p-6">
          <h2 className="flex items-center gap-2 font-serif text-lg font-medium">
            <Receipt className="h-4 w-4 text-primary" aria-hidden />
            Billing history
          </h2>
          {history.length === 0 ? (
            <p className="mt-4 rounded-lg border border-dashed bg-muted/30 px-4 py-8 text-center text-sm text-muted-foreground">
              No payments yet
            </p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[520px] text-sm">
                <thead>
                  <tr className="border-b text-left text-xs uppercase tracking-wide text-muted-foreground">
                    <th className="pb-2 pr-4 font-medium">Date</th>
                    <th className="pb-2 pr-4 font-medium">Description</th>
                    <th className="pb-2 pr-4 font-medium">Amount</th>
                    <th className="pb-2 pr-4 font-medium">Status</th>
                    <th className="pb-2 font-medium">Receipt</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((p) => (
                    <tr key={p.id} className="border-b last:border-b-0">
                      <td className="py-3 pr-4 whitespace-nowrap text-muted-foreground">
                        {formatDate(p.paid_at || p.created_at)}
                      </td>
                      <td className="py-3 pr-4">
                        {p.description || (p.payment_type === 'subscription' ? 'Premium subscription' : 'Payment')}
                      </td>
                      <td className="py-3 pr-4 whitespace-nowrap font-medium tabular-nums">
                        {formatMoney(p.amount, p.currency)}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge tone={statusTone(p.status)}>
                          <span className="capitalize">{p.status}</span>
                        </Badge>
                      </td>
                      <td className="py-3">
                        {p.receipt_url ? (
                          <a
                            href={p.receipt_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                          >
                            View
                            <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                          </a>
                        ) : (
                          <span className="text-muted-foreground">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
