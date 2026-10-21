'use client';

import { useEffect, useState, type CSSProperties } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  ArrowRight,
  Check,
  FileText,
  MessageCircle,
  Mic,
  Send,
} from 'lucide-react';
import { useI18n } from '@/components/i18n-provider';
import { LanguageToggle } from '@/components/language-toggle';
import { ThemeToggle } from '@/components/theme-toggle';
import { api } from '@/lib/api';
import styles from './landing.module.css';

const DEMO_MODES = ['answer', 'quiz', 'plan', 'group'] as const;
type DemoMode = (typeof DEMO_MODES)[number];

const PROCESS_STEPS = ['upload', 'ask', 'verify', 'repeat'] as const;
const TOOL_ITEMS = ['citations', 'quiz', 'gaps', 'plan', 'group', 'telegram'] as const;

/** Public Ilm AI product page. Signed-in visitors still go directly to their dashboard. */
export default function LandingPage() {
  const router = useRouter();
  const { t } = useI18n();
  const [activeMode, setActiveMode] = useState<DemoMode>('answer');
  const [activeTool, setActiveTool] = useState<(typeof TOOL_ITEMS)[number]>('citations');

  useEffect(() => {
    if (api.getToken()) {
      router.replace('/dashboard');
      return;
    }
    api.wakeBackend();

    const root = document.documentElement;
    const revealItems = document.querySelectorAll<HTMLElement>('[data-landing-reveal]');
    root.classList.add('landing-motion');

    if (!('IntersectionObserver' in window)) {
      revealItems.forEach((item) => { item.dataset.visible = 'true'; });
      return () => root.classList.remove('landing-motion');
    }

    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        (entry.target as HTMLElement).dataset.visible = 'true';
        observer.unobserve(entry.target);
      });
    }, { rootMargin: '0px 0px -10% 0px', threshold: 0.08 });

    revealItems.forEach((item) => observer.observe(item));
    return () => {
      observer.disconnect();
      root.classList.remove('landing-motion');
    };
  }, [router]);

  return (
    <main className={styles.page}>
      <header className={styles.nav}>
        <Link href="/" className={styles.wordmark} aria-label="Ilm AI">
          <Image src="/logo.webp" alt="" width={42} height={42} priority />
          <span>Ilm AI</span>
        </Link>

        <nav className={styles.navLinks} aria-label={t('landing.nav.label')}>
          <a href="#how">{t('landing.nav.how')}</a>
          <a href="#tools">{t('landing.nav.tools')}</a>
          <Link href="/login">{t('auth.login.submit')}</Link>
        </nav>

        <div className={styles.navActions}>
          <LanguageToggle />
          <ThemeToggle />
          <Link href="/register" className={styles.navCta}>
            {t('auth.register.submit')}
          </Link>
        </div>
      </header>

      <section className={styles.hero} aria-labelledby="landing-title">
        <div className={styles.heroCopy}>
          <h1 id="landing-title">
            <span>{t('landing.hero.line1')}</span>
            <span>{t('landing.hero.line2')}</span>
          </h1>
          <p>{t('landing.hero.copy')}</p>
          <div className={styles.heroActions}>
            <Link href="/register" className={styles.primaryButton}>
              {t('auth.register.submit')}
              <ArrowRight aria-hidden="true" />
            </Link>
            <a href="#how" className={styles.textLink}>
              {t('landing.nav.how')}
              <ArrowRight aria-hidden="true" />
            </a>
          </div>
        </div>

        <div className={styles.productStage} data-ui aria-label={t('landing.demo.label')}>
          <div className={styles.productRail}>
            <div className={styles.railBrand}>
              <Image src="/logo.webp" alt="" width={28} height={28} />
              <strong>Ilm AI</strong>
            </div>
            <div className={styles.documentRow}>
              <FileText aria-hidden="true" />
              <span>{t('landing.demo.document')}</span>
              <Check aria-hidden="true" />
            </div>
            <div className={styles.modeRail} role="tablist" aria-label={t('landing.mode.tabs')}>
              {DEMO_MODES.map((mode) => (
                <button
                  key={mode}
                  type="button"
                  role="tab"
                  aria-selected={activeMode === mode}
                  aria-controls="landing-demo-panel"
                  onClick={() => setActiveMode(mode)}
                >
                  {t(`landing.mode.${mode}`)}
                </button>
              ))}
            </div>
          </div>

          <div id="landing-demo-panel" className={styles.productMain} role="tabpanel" aria-live="polite">
            <div className={styles.productTopbar}>
              <div>
                <strong>{t(`landing.mode.${activeMode}.title`)}</strong>
                <span>{t('landing.demo.ready')}</span>
              </div>
              <span className={styles.onlineDot} aria-label={t('landing.demo.ready')} />
            </div>

            <div key={activeMode} className={styles.demoConversation}>
              <div className={styles.userQuestion}>
                <span>{t(`landing.mode.${activeMode}`)}</span>
                <p>{activeMode === 'answer' ? t('landing.demo.question') : t(`landing.mode.${activeMode}.copy`)}</p>
              </div>
              <div className={styles.aiAnswer}>
                <div className={styles.aiMark}>AI</div>
                <div>
                  <strong>Ilm AI</strong>
                  <p>{activeMode === 'answer' ? t('landing.demo.answer') : t(`landing.mode.${activeMode}.title`)}</p>
                  <button type="button" className={styles.sourceButton}>
                    <FileText aria-hidden="true" />
                    {t('landing.demo.source')}
                    <ArrowRight aria-hidden="true" />
                  </button>
                </div>
              </div>
            </div>

            <div className={styles.askBar}>
              <Mic aria-hidden="true" />
              <span>{t('landing.process.ask.copy')}</span>
              <button type="button" aria-label={t('landing.process.ask.title')}>
                <Send aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>

        <div className={styles.heroFacts} aria-label={t('landing.tools.title')}>
          <span>{t('landing.chip.cited')}</span>
          <span>{t('landing.chip.quizzes')}</span>
          <span>{t('landing.chip.plans')}</span>
          <span>{t('landing.chip.telegram')}</span>
        </div>
      </section>

      <section id="how" className={styles.processSection} aria-labelledby="process-title">
        <div className={styles.sectionIntro} data-landing-reveal>
          <h2 id="process-title">{t('landing.process.title')}</h2>
          <p>{t('landing.mode.copy')}</p>
        </div>

        <div className={styles.processTrack}>
          {PROCESS_STEPS.map((step, index) => (
            <article
              key={step}
              data-landing-reveal
              style={{ '--step-index': index } as CSSProperties}
            >
              <div className={styles.stepMarker}><span /></div>
              <h3>{t(`landing.process.${step}.title`)}</h3>
              <p>{t(`landing.process.${step}.copy`)}</p>
            </article>
          ))}
        </div>

        <div className={styles.sourceProof} data-ui data-landing-reveal>
          <div className={styles.sourceDocument}>
            <div className={styles.documentTitle}>
              <FileText aria-hidden="true" />
              <div>
                <strong>{t('landing.demo.document')}</strong>
                <span>{t('landing.demo.ready')}</span>
              </div>
              <Check aria-hidden="true" />
            </div>
            <div className={styles.documentText}>
              <span />
              <span />
              <span className={styles.highlightLine} />
              <span />
              <span />
            </div>
          </div>
          <div className={styles.citationAnswer}>
            <MessageCircle aria-hidden="true" />
            <div>
              <strong>{t('landing.demo.answer')}</strong>
              <button type="button">{t('landing.demo.source')}</button>
            </div>
          </div>
        </div>
      </section>

      <section id="tools" className={styles.toolsSection} aria-labelledby="tools-title">
        <div className={styles.sectionIntro} data-landing-reveal>
          <h2 id="tools-title">{t('landing.tools.title')}</h2>
          <p>{t('landing.footer.copy')}</p>
        </div>

        <div className={styles.toolExplorer} data-ui data-landing-reveal>
          <div className={styles.toolList} aria-label={t('landing.nav.tools')}>
            {TOOL_ITEMS.map((tool) => (
              <button
                key={tool}
                type="button"
                aria-pressed={activeTool === tool}
                onClick={() => setActiveTool(tool)}
                onPointerEnter={() => setActiveTool(tool)}
              >
                <span>{t(`landing.tool.${tool}.title`)}</span>
                <ArrowRight aria-hidden="true" />
              </button>
            ))}
          </div>

          <div className={styles.toolDetail} aria-live="polite">
            <div key={activeTool}>
              <span>{t('landing.demo.document')}</span>
              <h3>{t(`landing.tool.${activeTool}.title`)}</h3>
              <p>{t(`landing.tool.${activeTool}.copy`)}</p>
              <div className={styles.toolResult}>
                <Check aria-hidden="true" />
                <span>{activeTool === 'telegram' ? t('landing.tool.telegram.ping') : t(`landing.tool.${activeTool}.title`)}</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className={styles.communitySection} aria-labelledby="community-title">
        <div className={styles.communityCopy} data-landing-reveal>
          <h2 id="community-title">{t('landing.feature.groups.title')}</h2>
          <p>{t('landing.feature.groups.copy')}</p>
          <p>{t('landing.feature.ai.copy')}</p>
        </div>

        <div className={styles.groupThread} data-ui data-landing-reveal>
          <div className={styles.threadTopbar}>
            <div className={styles.avatar}>OS</div>
            <div>
              <strong>Operating Systems</strong>
              <span>{t('landing.mode.group.title')}</span>
            </div>
          </div>
          <div className={styles.threadMessage}>
            <span>#ilmai</span>
            <p>{t('landing.demo.question')}</p>
          </div>
          <div className={styles.threadAnswer}>
            <strong>Ilm AI</strong>
            <p>{t('landing.demo.answer')}</p>
            <span>{t('landing.demo.source')}</span>
          </div>
        </div>
      </section>

      <section className={styles.ctaSection} aria-labelledby="cta-title">
        <div data-landing-reveal>
          <h2 id="cta-title">{t('landing.cta.title')}</h2>
          <p>{t('landing.cta.copy')}</p>
        </div>
        <div className={styles.ctaAction} data-landing-reveal>
          <strong>{t('landing.cta.fact')}</strong>
          <Link href="/register" className={styles.primaryButton}>
            {t('auth.register.submit')}
            <ArrowRight aria-hidden="true" />
          </Link>
        </div>
      </section>

      <footer className={styles.footer}>
        <div className={styles.footerBrand}>
          <strong>Ilm AI</strong>
          <p>{t('landing.footer.copy')}</p>
        </div>
        <div className={styles.footerLinks}>
          <a href="#how">{t('landing.nav.how')}</a>
          <a href="#tools">{t('landing.nav.tools')}</a>
          <Link href="/login">{t('auth.login.submit')}</Link>
          <Link href="/privacy">{t('auth.privacy')}</Link>
        </div>
        <Link href="/register" className={styles.footerCta}>
          {t('auth.register.submit')}
          <ArrowRight aria-hidden="true" />
        </Link>
        <div className={styles.footerMark} aria-hidden="true">ILM AI</div>
      </footer>
    </main>
  );
}
