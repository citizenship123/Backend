'use client';

import { useEffect, useState } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, Check, FileText, MessageSquareText } from 'lucide-react';
import { useI18n } from '@/components/i18n-provider';
import { LanguageToggle } from '@/components/language-toggle';
import { ThemeToggle } from '@/components/theme-toggle';
import { api } from '@/lib/api';
import styles from './landing.module.css';

const DEMO_MODES = ['answer', 'quiz', 'plan', 'group'] as const;
type DemoMode = (typeof DEMO_MODES)[number];

const PROCESS_STEPS = ['upload', 'ask', 'verify', 'repeat'] as const;

const TOOL_TILES = [
  { id: 'citations', size: 'wide' },
  { id: 'quiz', size: 'small' },
  { id: 'gaps', size: 'small' },
  { id: 'plan', size: 'tall' },
  { id: 'group', size: 'wide' },
  { id: 'telegram', size: 'small' },
] as const;

/** Public product page. Signed-in visitors still go directly to their dashboard. */
export default function LandingPage() {
  const router = useRouter();
  const { t } = useI18n();
  const [activeMode, setActiveMode] = useState<DemoMode>('answer');

  useEffect(() => {
    if (api.getToken()) {
      router.replace('/dashboard');
      return;
    }
    api.wakeBackend();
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
          <h1 id="landing-title" className={styles.heroTitle}>
            <span>{t('landing.hero.line1')}</span>
            <span>{t('landing.hero.line2')}</span>
          </h1>
          <p>{t('landing.hero.copy')}</p>
          <Link href="/register" className={styles.primaryButton}>
            {t('auth.register.submit')}
            <ArrowRight aria-hidden="true" />
          </Link>
        </div>

        <div className={styles.heroStage} aria-label={t('landing.demo.label')}>
          <div className={styles.answerPanel} data-ui>
            <div className={styles.documentRow}>
              <span className={styles.documentIcon}><FileText aria-hidden="true" /></span>
              <div>
                <strong>{t('landing.demo.document')}</strong>
                <span>{t('landing.demo.ready')}</span>
              </div>
              <span className={styles.readyMark}><Check aria-hidden="true" /></span>
            </div>
            <div className={styles.questionBubble}>{t('landing.demo.question')}</div>
            <div className={styles.answerBlock}>
              <span className={styles.answerName}>Ilm AI</span>
              <p>{t('landing.demo.answer')}</p>
              <button type="button" className={styles.sourceButton}>
                {t('landing.demo.source')}
              </button>
            </div>
          </div>
        </div>
      </section>

      <section className={`${styles.modeSection} ${styles[`mode_${activeMode}`]}`} aria-labelledby="mode-title">
        <div className={styles.modeIntro}>
          <h2 id="mode-title">{t('landing.mode.title')}</h2>
          <p>{t('landing.mode.copy')}</p>
        </div>

        <div className={styles.modeControl} data-ui>
          <div className={styles.modeTabs} role="tablist" aria-label={t('landing.mode.tabs')}>
            {DEMO_MODES.map((mode) => (
              <button
                key={mode}
                type="button"
                role="tab"
                aria-selected={activeMode === mode}
                aria-controls="mode-preview"
                onClick={() => setActiveMode(mode)}
              >
                {t(`landing.mode.${mode}`)}
              </button>
            ))}
          </div>

          <div id="mode-preview" className={styles.modePreview} role="tabpanel" aria-live="polite">
            <span>{t(`landing.mode.${activeMode}`)}</span>
            <strong>{t(`landing.mode.${activeMode}.title`)}</strong>
            <p>{t(`landing.mode.${activeMode}.copy`)}</p>
          </div>
        </div>
      </section>

      <section id="how" className={styles.processSection} aria-labelledby="process-title">
        <h2 id="process-title">{t('landing.process.title')}</h2>
        <div className={styles.processBar} data-ui>
          {PROCESS_STEPS.map((step) => (
            <article key={step}>
              <strong>{t(`landing.process.${step}.title`)}</strong>
              <p>{t(`landing.process.${step}.copy`)}</p>
            </article>
          ))}
        </div>
      </section>

      <section id="tools" className={styles.toolsSection} aria-labelledby="tools-title">
        <div className={styles.toolsBoard}>
          <div className={styles.toolsHeading}>
            <h2 id="tools-title">{t('landing.tools.title')}</h2>
          </div>
          {TOOL_TILES.map(({ id, size }) => (
            <article key={id} className={`${styles.toolTile} ${styles[`tool_${id}`]} ${styles[`tile_${size}`]}`} data-ui>
              <div className={styles.toolVisual} aria-hidden="true">
                {id === 'citations' && <><span>312</span><i>{t('landing.demo.source')}</i></>}
                {id === 'quiz' && <><b>A</b><b className={styles.selectedChoice}>B</b><b>C</b></>}
                {id === 'gaps' && <><span>62%</span><i /></>}
                {id === 'plan' && <><span /><span /><span /></>}
                {id === 'group' && <><MessageSquareText /><b>#ilmai</b></>}
                {id === 'telegram' && <><span>08:30</span><i>{t('landing.tool.telegram.ping')}</i></>}
              </div>
              <div className={styles.toolCaption}>
                <h3>{t(`landing.tool.${id}.title`)}</h3>
                <p>{t(`landing.tool.${id}.copy`)}</p>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className={styles.ctaSection} aria-labelledby="cta-title">
        <div className={styles.ctaMotif} aria-hidden="true">
          <span /><span />
          <b>ILM AI</b>
        </div>
        <div className={styles.ctaCopy}>
          <h2 id="cta-title">{t('landing.cta.title')}</h2>
          <p>{t('landing.cta.copy')}</p>
          <strong>{t('landing.cta.fact')}</strong>
          <Link href="/register" className={styles.primaryButton}>
            {t('auth.register.submit')}
            <ArrowRight aria-hidden="true" />
          </Link>
        </div>
      </section>

      <footer className={styles.footer}>
        <div className={styles.footerMark} aria-hidden="true">
          <span>I</span><span>L</span><span>M</span><span>AI</span>
        </div>
        <div className={styles.footerBottom}>
          <div>
            <strong>Ilm AI</strong>
            <p>{t('landing.footer.copy')}</p>
          </div>
          <div className={styles.footerLinks}>
            <Link href="/login">{t('auth.login.submit')}</Link>
            <Link href="/register">{t('auth.register.submit')}</Link>
            <Link href="/privacy">{t('auth.privacy')}</Link>
          </div>
        </div>
      </footer>
    </main>
  );
}
