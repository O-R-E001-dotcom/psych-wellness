import { useCallback, useEffect, useMemo, useState } from "react";
import {
  DEFAULT_DICTIONARY,
  DICTIONARIES,
  LOCALES,
  STORAGE_KEY,
  detectLocale,
} from "./config";
import { I18nContext } from "./context";

export function I18nProvider({ children }) {
  const [locale, setLocaleState] = useState(detectLocale);

  const setLocale = useCallback((next) => {
    const code = DICTIONARIES[next] ? next : "en-NG";
    setLocaleState(code);
    try {
      localStorage.setItem(STORAGE_KEY, code);
    } catch {
      // ignore storage failures
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const t = useCallback(
    (key, fallback) => {
      const dict = DICTIONARIES[locale] || DEFAULT_DICTIONARY;
      return dict[key] || DEFAULT_DICTIONARY[key] || fallback || key;
    },
    [locale],
  );

  const value = useMemo(
    () => ({
      locale,
      setLocale,
      t,
      locales: LOCALES,
      speechLang: (LOCALES.find((l) => l.code === locale) || LOCALES[0]).speech,
    }),
    [locale, setLocale, t],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}
