import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

/**
 * Minimal i18n bootstrap for the benchmark frontend.
 *
 * The OSWorld-Win build does not yet ship translation bundles. The
 * VmInstallPanel uses a handful of strings through `useTranslation`; until
 * a real catalogue is added the configured `defaultValue` on each
 * `t(...)` call (or the key itself) is shown.
 */
i18n.use(initReactI18next).init({
  resources: {
    en: { translation: {} },
    zh: { translation: {} },
  },
  lng: 'en',
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
  returnEmptyString: false,
});

export default i18n;
