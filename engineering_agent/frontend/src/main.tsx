/**
 * Electron renderer entry.
 *
 * The original codebase shipped two builds (Desktop + Web). The Web build
 * was dropped in P1; this entry now loads the single benchmark page
 * directly.
 */

import React from 'react';
import ReactDOM from 'react-dom/client';

// Tailwind + global styles (still served from frontend/app/globals.css).
// If you have customised the path, update this import to match.
import '../app/globals.css';

import './i18n/config';
import App from './App';

// Force light mode / English on startup (theme + i18n options are a TODO).
document.documentElement.classList.remove('dark');
try {
  localStorage.setItem('app-appearance', 'light');
  localStorage.setItem('app-language', 'en');
} catch {
  // Safari private mode / Electron sandbox edge cases — fall through.
}

const root = document.getElementById('root');
if (!root) {
  throw new Error('Missing #root element in index.html');
}

ReactDOM.createRoot(root).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
