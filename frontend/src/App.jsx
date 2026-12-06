import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Navbar } from './components/Navbar';
import { useModelStatus } from './hooks/useModelStatus';
import { ChatPage } from './pages/ChatPage';
import { CacheDashboardPage } from './pages/CacheDashboardPage';
import { AnalyticsPage } from './pages/AnalyticsPage';

export function App() {
  const { modelStatus, healthData, healthError, refreshStatus } = useModelStatus();
  const configuredModel = healthData?.ollama?.configured_model || 'llama3.2:1b';

  return (
    <BrowserRouter>
      <div className="min-h-screen flex flex-col text-slate-100">
        <Navbar
          modelStatus={modelStatus}
          configuredModel={configuredModel}
          onRefreshStatus={refreshStatus}
        />
        <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-5">
          <ErrorBoundary>
            <Routes>
              <Route
                path="/"
                element={
                  <ChatPage
                    modelStatus={modelStatus}
                    configuredModel={configuredModel}
                    onRefreshStatus={refreshStatus}
                  />
                }
              />
              <Route
                path="/cache-dashboard"
                element={
                  <CacheDashboardPage
                    healthData={healthData}
                    healthError={healthError}
                    onRefreshStatus={refreshStatus}
                  />
                }
              />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </ErrorBoundary>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
