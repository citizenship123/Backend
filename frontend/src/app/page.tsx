'use client';

import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  ArrowRight,
  Check,
  FileText,
  MessageCircle,
} from 'lucide-react';
import { useI18n } from '@/components/i18n-provider';
import { LanguageToggle } from '@/components/language-toggle';
import { ThemeToggle } from '@/components/theme-toggle';
import { api } from '@/lib/api';
import styles from './landing.module.css';

const DEMO_MODES = ['answer', 'quiz', 'plan', 'group'] as const;
type DemoMode = (typeof DEMO_MODES)[number];

const PROCESS_STEPS = ['upload', 'ask', 'verify', 'repeat'] as const;
type ProcessStep = (typeof PROCESS_STEPS)[number];

const TOOL_ITEMS = ['citations', 'quiz', 'gaps', 'plan', 'group', 'telegram'] as const;
type ToolItem = (typeof TOOL_ITEMS)[number];

/** Public Ilm AI landing page. Authenticated visitors continue to the product. */
export default function LandingPage() {
  const router = useRouter();
  const { t } = useI18n();
  const [activeMode, setActiveMode] = useState<DemoMode>('answer');
  const [activeStepIndex, setActiveStepIndex] = useState(0);
  const [activeTool, setActiveTool] = useState<ToolItem>('citations');
  const modeRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const activeStep: ProcessStep = PROCESS_STEPS[activeStepIndex];

  useEffect(() => {
    if (api.getToken()) {
      router.replace('/dashboard');
      return;
    }
    api.wakeBackend();
  }, [router]);

  const handleModeKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIndex = index;
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') nextIndex = (index + 1) % DEMO_MODES.length;
    if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') nextIndex = (index - 1 + DEMO_MODES.length) % DEMO_MODES.length;
    if (event.key === 'Home') nextIndex = 0;
    if (event.key === 'End') nextIndex = DEMO_MODES.length - 1;
    if (nextIndex === index) return;

    event.preventDefault();
    setActiveMode(DEMO_MODES[nextIndex]);
    modeRefs.current[nextIndex]?.focus();
  };

  return (
    <main className={styles.page}>
      <header className={styles.nav}>
        <Link href="/" className={styles.wordmark} aria-label="Ilm AI">
          <Image src="/logo.webp" alt="" width={38} height={38} priority />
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
        <div className={styles.heroTop}>
          <div className={styles.heroCopy}>
            <h1 id="landing-title" className={styles.heroTitle}>
              <span><span>{t('landing.hero.line1')}</span></span>
              <span><span>{t('landing.hero.line2')}</span></span>
            </h1>

            <div className={styles.heroIntro}>
              <p>{t('landing.hero.copy')}</p>
              <Link href="/register" className={styles.primaryButton}>
                {t('auth.register.submit')}
                <ArrowRight aria-hidden="true" />
              </Link>
            </div>

            <div className={styles.heroSignals} aria-label={t('landing.tools.title')}>
              <span>{t('landing.tool.citations.title')}</span>
              <span>{t('landing.tool.quiz.title')}</span>
              <span>{t('landing.tool.plan.title')}</span>
            </div>
          </div>

          <div className={styles.heroVisual}>
            <Image
              src="/ilm-ai-learning.webp"
              alt="Ilm AI learning assistant with chat, quiz and progress tools"
              fill
              priority
              sizes="(max-width: 980px) 100vw, 56vw"
            />
          </div>
        </div>

        <div className={styles.sourceStage} data-mode={activeMode} data-ui aria-label={t('landing.demo.label')}>
          <div className={styles.modeDock} role="tablist" aria-label={t('landing.mode.tabs')}>
            {DEMO_MODES.map((mode, index) => (
              <button
                key={mode}
                ref={(element) => { modeRefs.current[index] = element; }}
                id={`living-source-tab-${mode}`}
                type="button"
                role="tab"
                aria-selected={activeMode === mode}
                aria-controls="living-source-result"
                tabIndex={activeMode === mode ? 0 : -1}
                onClick={() => setActiveMode(mode)}
                onKeyDown={(event) => handleModeKeyDown(event, index)}
              >
                <span>{t(`landing.mode.${mode}`)}</span>
              </button>
            ))}
          </div>

          <article id="living-source-document" className={styles.sourcePage}>
            <div className={styles.sourceMeta}>
              <span>{t('landing.demo.document')}</span>
              <span>7.4</span>
              <span>312</span>
            </div>
            <h2>Deadlocks</h2>
            <p className={styles.sourceLead}>
              <mark>{t('landing.demo.excerpt')}</mark>
              {' '}{t('landing.demo.excerptTail')}
            </p>
            <p className={styles.sourceBody}>{t('landing.demo.excerptBody')}</p>
            <div className={styles.marginNote} aria-hidden="true">
              <span />
              <p>{t('landing.demo.marginNote')}</p>
            </div>
          </article>

          <svg
            key={activeMode}
            className={styles.sourceConnection}
            viewBox="0 0 180 90"
            aria-hidden="true"
          >
            <path d="M4 72 C 58 72, 84 18, 176 18" />
            <circle cx="4" cy="72" r="4" />
            <circle cx="176" cy="18" r="4" />
          </svg>

          <aside
            id="living-source-result"
            className={styles.learningOutput}
            data-mode={activeMode}
            role="tabpanel"
            aria-labelledby={`living-source-tab-${activeMode}`}
            aria-live="polite"
          >
            <span className={styles.outputLabel}>{t(`landing.mode.${activeMode}`)}</span>
            <div key={activeMode} className={styles.outputContent}>
              <h2>{t(`landing.mode.${activeMode}.title`)}</h2>
              <p>{activeMode === 'answer' ? t('landing.demo.answer') : t(`landing.mode.${activeMode}.copy`)}</p>

              {activeMode === 'quiz' && (
                <div className={styles.quizLines} aria-label={t('landing.mode.quiz.title')}>
                  <span>A · Hold and wait</span>
                  <span>B · Preemption</span>
                  <span>C · Safe state</span>
                </div>
              )}

              {activeMode === 'plan' && (
                <ol className={styles.planLines}>
                  {PROCESS_STEPS.slice(1).map((step) => (
                    <li key={step}>{t(`landing.process.${step}.title`)}</li>
                  ))}
                </ol>
              )}

              {activeMode === 'group' && (
                <div className={styles.groupLine}>
                  <strong>#ilmai</strong>
                  <span>{t('landing.demo.question')}</span>
                </div>
              )}

              <a href="#living-source-document" className={styles.sourceLink}>
                <FileText aria-hidden="true" />
                {t('landing.demo.source')}
                <ArrowRight aria-hidden="true" />
              </a>
            </div>
          </aside>
        </div>
      </section>

      <section id="how" className={styles.processSection} aria-labelledby="process-title">
        <div className={styles.processHeading}>
          <h2 id="process-title">{t('landing.process.title')}</h2>
          <p>{t('landing.mode.copy')}</p>
        </div>

        <div className={styles.processExperience} data-ui>
          <div className={styles.processStatement} key={activeStep}>
            <span>{activeStepIndex + 1}</span>
            <h3>{t(`landing.process.${activeStep}.title`)}</h3>
            <p>{t(`landing.process.${activeStep}.copy`)}</p>
          </div>

          <div className={styles.processProof} key={`proof-${activeStep}`}>
            {activeStep === 'upload' && (
              <div className={styles.fileProof}>
                <FileText aria-hidden="true" />
                <div>
                  <strong>{t('landing.demo.document')}</strong>
                  <span>{t('landing.demo.ready')}</span>
                </div>
                <Check aria-hidden="true" />
              </div>
            )}
            {activeStep === 'ask' && (
              <div className={styles.questionProof}>
                <MessageCircle aria-hidden="true" />
                <p>{t('landing.demo.question')}</p>
              </div>
            )}
            {activeStep === 'verify' && (
              <div className={styles.citationProof}>
                <p>{t('landing.demo.answer')}</p>
                <strong>{t('landing.demo.source')}</strong>
              </div>
            )}
            {activeStep === 'repeat' && (
              <div className={styles.repeatProof}>
                <strong>{t('landing.tool.gaps.title')}</strong>
                <div><span /><span /><span /></div>
                <p>{t('landing.tool.gaps.copy')}</p>
              </div>
            )}
          </div>

          <div className={styles.rangeControl}>
            <input
              type="range"
              min="0"
              max={PROCESS_STEPS.length - 1}
              step="1"
              value={activeStepIndex}
              onChange={(event) => setActiveStepIndex(Number(event.target.value))}
              aria-label={t('landing.process.title')}
            />
            <div className={styles.rangeLabels}>
              {PROCESS_STEPS.map((step, index) => (
                <button
                  key={step}
                  type="button"
                  aria-pressed={activeStepIndex === index}
                  onClick={() => setActiveStepIndex(index)}
                >
                  {t(`landing.process.${step}.title`)}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section id="tools" className={styles.toolsSection} aria-labelledby="tools-title">
        <div className={styles.toolsHeading}>
          <h2 id="tools-title">{t('landing.tools.title')}</h2>
          <p>{t('landing.footer.copy')}</p>
        </div>

        <div className={styles.toolIndex} data-ui>
          <div className={styles.toolNames}>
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

          <div className={styles.toolReadout} aria-live="polite">
            <div key={activeTool}>
              <strong>{t(`landing.tool.${activeTool}.title`)}</strong>
              <p>{t(`landing.tool.${activeTool}.copy`)}</p>
            </div>
          </div>
        </div>
      </section>

      <section className={styles.communitySection} aria-labelledby="community-title">
        <div className={styles.communityCopy}>
          <h2 id="community-title">#ilmai</h2>
          <div>
            <p>{t('landing.feature.groups.copy')}</p>
            <p>{t('landing.feature.ai.copy')}</p>
          </div>
        </div>

        <div className={styles.conversation} data-ui>
          <div className={styles.questionMessage}>
            <span>OS group</span>
            <p><strong>#ilmai</strong> {t('landing.demo.question')}</p>
          </div>
          <div className={styles.answerMessage}>
            <span>Ilm AI</span>
            <p>{t('landing.demo.answer')}</p>
            <small>{t('landing.demo.source')}</small>
          </div>
        </div>
      </section>

      <section className={styles.ctaSection} aria-labelledby="cta-title">
        <h2 id="cta-title">{t('landing.cta.title')}</h2>
        <div className={styles.ctaCenter}>
          <p>{t('landing.cta.copy')}</p>
          <Link href="/register" className={styles.ctaButton}>
            {t('auth.register.submit')}
            <ArrowRight aria-hidden="true" />
          </Link>
        </div>
      </section>

      <footer className={styles.footer}>
        <div className={styles.footerTop}>
          <p>{t('landing.footer.copy')}</p>
          <div>
            <a href="#how">{t('landing.nav.how')}</a>
            <a href="#tools">{t('landing.nav.tools')}</a>
            <Link href="/login">{t('auth.login.submit')}</Link>
            <Link href="/privacy">{t('auth.privacy')}</Link>
          </div>
        </div>
        <div className={styles.footerMark} aria-hidden="true">ILM AI</div>
      </footer>
    </main>
  );
}
