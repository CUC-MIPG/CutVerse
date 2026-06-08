/**
 * Root React component for the osworld-bench-win frontend.
 *
 * Single page: the BenchmarkRunner. Auth / project selection / multi-page
 * routing was removed in P1/P4.
 */

import React from 'react';
import BenchmarkRunnerPage from './pages/BenchmarkRunnerPage';

export default function App() {
  return <BenchmarkRunnerPage />;
}
