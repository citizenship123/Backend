'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  ArrowRight,
  ArrowUpRight,
  BookOpenCheck,
  Check,
  FileText,
  MessageCircle,
  Smartphone,
  Sparkles,
} from 'lucide-react';
import { AppLogo } from '@/components/logo';
import { useI18n } from '@/components/i18n-provider';
import { LanguageToggle } from '@/components/language-toggle';
import { ThemeToggle } from '@/components/theme-toggle';
import { api } from '@/lib/api';
import styles from './landing.module.css';

const AUDIENCES = ['student', 'researcher'] as const;
type Audience = (typeof AUDIENCES)[number];

const PROCESS_STEPS = ['upload', 'verify', 'repeat'] as const;
const TOOL_ITEMS = ['citations', 'quiz', 'gaps', 'plan', 'group', 'telegram'] as const;
type ToolItem = (typeof TOOL_ITEMS)[number];

/** Public product page. The sample interaction never sends demo content to the API. */
export default function LandingPage() {
  const router = useRouter();
  const { t } = useI18n();
  const [audience, setAudience] = useState<Audience>('student');
  const [showQuiz, setShowQuiz] = useState(false);
  const [showSource, setShowSource] = useState(false);
  const [quizAnswer, setQuizAnswer] = useState<'correct' | 'wrong' | null>(null);
  const [activeTool, setActiveTool] = useState<ToolItem>('citations');

  useEffect(() => {
    if (api.getToken()) {
      router.replace('/dashboard');
      return;
    }
    api.wakeBackend();
  }, [router]);

  const selectAudience = (next: Audience) => {
    setAudience(next);
    setShowQuiz(false);
    setShowSource(false);
    setQuizAnswer(null);
  };

  const sample = (field: string) => t(`landing.sample.${audience}.${field}`);

  return (
    <main className={styles.page}>
      <div className={styles.blueWorld}>
        <header className={styles.nav}>
          <Link href="/" className={styles.wordmark} aria-label="Ilm AI">
            <AppLogo size={38} />
            <span>Ilm <strong>AI</strong></span>
          </Link>
          <nav className={styles.navLinks} aria-label={t('landing.nav.label')}>
            <a href="#how">{t('landing.nav.how')}</a>
            <a href="#tools">{t('landing.nav.tools')}</a>
            <a href="#community">{t('landing.feature.groups.title')}</a>
          </nav>
          <div className={styles.navActions}>
            <LanguageToggle />
            <ThemeToggle />
            <Link href="/login" className={styles.navSignIn}>
              {t('auth.login.submit')}
            </Link>
            <Link href="/register" className={styles.navCta}>
              {t('auth.register.submit')} <ArrowRight aria-hidden="true" />
            </Link>
          </div>
        </header>

        <section className={styles.hero} aria-labelledby="landing-title">
          <div className={styles.heroCopy}>
            <p className={styles.heroKicker}><span />{t('landing.hero.kicker')}</p>
            <h1 id="landing-title">
              {t('landing.hero.line1')}<br />
              {t('landing.hero.line2')}<br />
              <em>{t('landing.hero.line3')}</em>
            </h1>
            <p className={styles.heroDescription}>{t('landing.hero.copy')}</p>
            <div className={styles.heroActions}>
              <a href="#demo" className={styles.heroButton}>
                {t('landing.hero.explore')} <ArrowUpRight aria-hidden="true" />
              </a>
              <span>{t('landing.hero.exampleHint')}</span>
              <a href="/download/ilm-ai.apk" download className={styles.androidButton}>
                <Smartphone aria-hidden="true" />
                <span>
                  <strong>{t('landing.hero.android')}</strong>
                  <small>{t('landing.hero.androidSize')}</small>
                </span>
              </a>
            </div>
            <div className={styles.audienceLine} aria-label={t('landing.audience.label')}>
              {AUDIENCES.map((item) => <span key={item}>{t(`landing.audience.${item}`)}</span>)}
            </div>
          </div>

          <div id="demo" className={styles.demoArea} aria-label={t('landing.demo.label')}>
            <div className={styles.demoOrbit} aria-hidden="true" />
            <div className={styles.demoCard}>
              <div className={styles.demoHeader}>
                <div className={styles.assistantIdentity}>
                  <AppLogo size={40} />
                  <div>
                    <strong>{t('landing.demo.assistant')}</strong>
                    <span>{t('landing.demo.subtitle')}</span>
                  </div>
                </div>
                <span className={styles.readyStatus}><span />{t('landing.demo.status')}</span>
              </div>

              <div className={styles.audienceTabs} role="group" aria-label={t('landing.audience.label')}>
                {AUDIENCES.map((item) => (
                  <button
                    key={item}
                    type="button"
                    aria-pressed={audience === item}
                    onClick={() => selectAudience(item)}
                  >
                    {t(`landing.audience.${item}`)}
                  </button>
                ))}
              </div>

              <div className={styles.demoBody} aria-live="polite">
                <div className={styles.documentChip}>
                  <span className={styles.documentIcon}><FileText aria-hidden="true" /></span>
                  <div><strong>{sample('document')}</strong><span>{t('landing.demo.selectedSource')}</span></div>
                  <Check aria-hidden="true" className={styles.documentCheck} />
                </div>

                {!showQuiz ? (
                  <>
                    <div className={styles.userQuestion}>
                      <small>{t('landing.demo.youAsked')}</small>
                      <p>{sample('question')}</p>
                    </div>
                    <div className={styles.aiAnswer}>
                      <div className={styles.aiLabel}><Sparkles aria-hidden="true" /> Ilm AI</div>
                      <p>{sample('answer')}</p>
                      <button
                        type="button"
                        className={styles.sourceButton}
                        aria-expanded={showSource}
                        aria-controls="landing-source-excerpt"
                        onClick={() => setShowSource((current) => !current)}
                      >
                        <FileText aria-hidden="true" /> {sample('source')}
                        <ArrowUpRight aria-hidden="true" />
                      </button>
                    </div>
                    {showSource && (
                      <div id="landing-source-excerpt" className={styles.sourceExcerpt}>
                        <strong>{t('landing.demo.fromSource')}</strong>
                        <p>{sample('excerpt')}</p>
                        <small>{sample('document')} · {sample('source')}</small>
                      </div>
                    )}
                  </>
                ) : (
                  <div className={styles.quizView}>
                    <div className={styles.quizTop}>
                      <span>{t('landing.demo.quickPractice')}</span>
                      <button type="button" onClick={() => { setShowQuiz(false); setQuizAnswer(null); }}>
                        {t('landing.demo.backToAnswer')}
                      </button>
                    </div>
                    <h2>{sample('quizQuestion')}</h2>
                    <div className={styles.quizChoices}>
                      {(['wrong', 'correct'] as const).map((choice) => (
                        <button
                          key={choice}
                          type="button"
                          data-result={quizAnswer === choice ? choice : undefined}
                          aria-pressed={quizAnswer === choice}
                          onClick={() => setQuizAnswer(choice)}
                        >
                          {sample(choice === 'correct' ? 'quizCorrect' : 'quizWrong')}
                        </button>
                      ))}
                    </div>
                    <p role="status">
                      {quizAnswer === null
                        ? t('landing.demo.chooseAnswer')
                        : t(`landing.demo.feedback.${quizAnswer}`)}
                    </p>
                  </div>
                )}
              </div>

              <div className={styles.demoFooter}>
                <button type="button" onClick={() => { setShowQuiz(true); setShowSource(false); setQuizAnswer(null); }}>
                  {t('landing.demo.turnIntoQuiz')} <ArrowRight aria-hidden="true" />
                </button>
                <span>{t('landing.demo.loop')}</span>
              </div>
            </div>
          </div>
        </section>
      </div>

      <section id="how" className={styles.howSection} aria-labelledby="how-title">
        <div className={styles.howCopy}>
          <span className={styles.sectionTag}>{t('landing.how.kicker')}</span>
          <h2 id="how-title">{t('landing.how.title')}</h2>
          <p>{t('landing.how.copy')}</p>
        </div>
        <div className={styles.howSteps}>
          {PROCESS_STEPS.map((step, index) => (
            <article key={step}>
              <span>{String(index + 1).padStart(2, '0')}</span>
              <h3>{t(`landing.process.${step}.title`)}</h3>
              <p>{t(`landing.process.${step}.copy`)}</p>
            </article>
          ))}
        </div>
      </section>

      <section id="tools" className={styles.toolsSection} aria-labelledby="tools-title">
        <div className={styles.toolsIntro}>
          <span className={styles.sectionTag}>{t('landing.tools.kicker')}</span>
          <h2 id="tools-title">{t('landing.tools.title')}</h2>
          <p>{t('landing.footer.copy')}</p>
        </div>
        <div className={styles.toolExplorer}>
          <div className={styles.toolList} role="group" aria-label={t('landing.nav.tools')}>
            {TOOL_ITEMS.map((tool) => (
              <button key={tool} type="button" aria-pressed={activeTool === tool} onClick={() => setActiveTool(tool)}>
                {t(`landing.tool.${tool}.title`)} <ArrowRight aria-hidden="true" />
              </button>
            ))}
          </div>
          <div className={styles.toolDetail} aria-live="polite">
            <span className={styles.toolIcon}>{activeTool === 'group' ? <MessageCircle aria-hidden="true" /> : <BookOpenCheck aria-hidden="true" />}</span>
            <h3>{t(`landing.tool.${activeTool}.title`)}</h3>
            <p>{t(`landing.tool.${activeTool}.copy`)}</p>
          </div>
        </div>
      </section>

      <section id="community" className={styles.communitySection} aria-labelledby="community-title">
        <div>
          <span className={styles.sectionTag}>{t('landing.community.kicker')}</span>
          <h2 id="community-title">{t('landing.feature.groups.title')}</h2>
          <p>{t('landing.feature.groups.copy')}</p>
          <p>{t('landing.feature.ai.copy')}</p>
        </div>
        <div className={styles.groupPreview}>
          <div className={styles.groupHeader}><span>OS</span><div><strong>Operating Systems</strong><small>{t('landing.mode.group.title')}</small></div></div>
          <div className={styles.groupQuestion}><strong>#ilmai</strong><p>{t('landing.demo.question')}</p></div>
          <div className={styles.groupAnswer}><strong>Ilm AI</strong><p>{t('landing.demo.answer')}</p><small>{t('landing.demo.source')}</small></div>
        </div>
      </section>

      <section className={styles.ctaSection} aria-labelledby="cta-title">
        <div><h2 id="cta-title">{t('landing.cta.title')}</h2><p>{t('landing.cta.copy')}</p></div>
        <div><span>{t('landing.cta.fact')}</span><Link href="/register">{t('auth.register.submit')} <ArrowRight aria-hidden="true" /></Link></div>
      </section>

      <footer className={styles.footer}>
        <div className={styles.footerBrand}><AppLogo size={36} /><strong>Ilm AI</strong><p>{t('landing.footer.copy')}</p></div>
        <nav aria-label={t('landing.nav.label')}><a href="#how">{t('landing.nav.how')}</a><a href="#tools">{t('landing.nav.tools')}</a><Link href="/login">{t('auth.login.submit')}</Link><Link href="/privacy">{t('auth.privacy')}</Link></nav>
      </footer>
    </main>
  );
}
