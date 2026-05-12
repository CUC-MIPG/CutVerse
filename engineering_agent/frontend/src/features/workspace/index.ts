/**
 * workspace — VNC viewer & related VM hooks for the benchmark frontend.
 *
 * Previously this barrel re-exported File Explorer, Chat Panel, Workflow
 * Editor, etc. Those modules were removed in P1/P4; only the ScreenViewer
 * (VNC + VM auto-connect / install / shutdown) is kept.
 */

export { default as ScreenViewer } from './screen-viewer/ScreenViewer';
