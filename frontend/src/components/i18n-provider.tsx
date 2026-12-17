'use client';

import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import {
  DEFAULT_LANGUAGE,
  formatDate as formatDateIn,
  isLanguage,
  Language,
  LANGUAGE_STORAGE_KEY,
  translate,
  TranslateVars,
} from '@/lib/i18n';

interface I18nValue {
  language: Language;
  setLanguage: (language: Language) => void;
  t: (key: string, vars?: TranslateVars) => string;
  formatDate: (value: string | Date) => string;
}

const I18nContext = createContext<I18nValue | null>(null);

/** Best guess before anything is stored: the browser's own language. */
function detectLanguage(): Language {
  if (typeof navigator === 'undefined') return DEFAULT_LANGUAGE;
  for (const tag of navigator.languages ?? [navigator.language]) {
    const base = tag?.split('-')[0];
    if (isLanguage(base)) return base;
  }
  return DEFAULT_LANGUAGE;
}

export function I18nProvider({ children }: { children: ReactNode }) {
  // Start on the default so the server-rendered HTML and the first client
  // render agree; the stored choice is applied in the effect below, the same
  // way the theme is handled.
  const [language, setLanguageState] = useState<Language>(DEFAULT_LANGUAGE);

  useEffect(() => {
    let next: Language = DEFAULT_LANGUAGE;
    try {
      const stored = window.localStorage.getItem(LANGUAGE_STORAGE_KEY);
      next = isLanguage(stored) ? stored : detectLanguage();
    } catch {
      next = detectLanguage();
    }
    setLanguageState(next);
    document.documentElement.lang = next;
  }, []);

  const setLanguage = useCallback((next: Language) => {
    setLanguageState(next);
    document.documentElement.lang = next;
    try {
      window.localStorage.setItem(LANGUAGE_STORAGE_KEY, next);
    } catch {
      // Private browsing can refuse storage; the choice still applies for
      // this session.
    }
  }, []);

  const value = useMemo<I18nValue>(
    () => ({
      language,
      setLanguage,
      t: (key, vars) => translate(language, key, vars),
      formatDate: (v) => formatDateIn(language, v),
    }),
    [language, setLanguage]
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

/**
 * Translations for the current language.
 *
 * Falls back to English outside a provider so a component can never crash for
 * want of context — useful for pages rendered before the shell mounts.
 */
export function useI18n(): I18nValue {
  const context = useContext(I18nContext);
  if (context) return context;
  return {
    language: DEFAULT_LANGUAGE,
    setLanguage: () => {},
    t: (key, vars) => translate(DEFAULT_LANGUAGE, key, vars),
    formatDate: (v) => formatDateIn(DEFAULT_LANGUAGE, v),
  };
}
