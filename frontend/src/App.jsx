import { useState, useCallback, useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import DashboardLayout from './components/layout/DashboardLayout'
import OverviewPage from './pages/OverviewPage'
import PlaygroundPage from './pages/PlaygroundPage'
import EvaluationPage from './pages/EvaluationPage'
import GuardrailsPage from './pages/GuardrailsPage'
import ObservabilityPage from './pages/ObservabilityPage'
import ReportsPage from './pages/ReportsPage'
import { fetchHealth } from './api/llmguardApi'

export default function App() {
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [refreshTick, setRefreshTick] = useState(0)
  const [lastRefreshed, setLastRefreshed] = useState(null)
  const [backendHealth, setBackendHealth] = useState({
    status: 'checking',
    data: null,
    error: null,
  })

  const checkHealth = useCallback(async () => {
    try {
      const data = await fetchHealth()
      setBackendHealth({
        status: data?.status === 'ok' ? 'connected' : 'degraded',
        data,
        error: null,
      })
    } catch (err) {
      setBackendHealth({
        status: 'disconnected',
        data: null,
        error: err.message,
      })
    }
  }, [])

  useEffect(() => {
    checkHealth().then(() => {
      setLastRefreshed(new Date().toLocaleTimeString())
    })
  }, [checkHealth])

  const handleRefresh = useCallback(async () => {
    setIsRefreshing(true)
    await checkHealth()
    setRefreshTick((t) => t + 1)
    setLastRefreshed(new Date().toLocaleTimeString())
    setIsRefreshing(false)
  }, [checkHealth])

  return (
    <BrowserRouter>
      <DashboardLayout
        onRefresh={handleRefresh}
        isRefreshing={isRefreshing}
        lastRefreshed={lastRefreshed}
        backendHealth={backendHealth}
      >
        <Routes>
          <Route
            path="/"
            element={
              <OverviewPage
                isRefreshing={isRefreshing}
                refreshTick={refreshTick}
                backendHealth={backendHealth}
              />
            }
          />
          <Route
            path="/playground"
            element={
              <PlaygroundPage
                isRefreshing={isRefreshing}
                refreshTick={refreshTick}
                backendHealth={backendHealth}
              />
            }
          />
          <Route
            path="/evaluation"
            element={
              <EvaluationPage
                isRefreshing={isRefreshing}
                refreshTick={refreshTick}
              />
            }
          />
          <Route
            path="/guardrails"
            element={
              <GuardrailsPage
                isRefreshing={isRefreshing}
                refreshTick={refreshTick}
              />
            }
          />
          <Route
            path="/observability"
            element={
              <ObservabilityPage
                isRefreshing={isRefreshing}
                refreshTick={refreshTick}
              />
            }
          />
          <Route
            path="/reports"
            element={
              <ReportsPage
                isRefreshing={isRefreshing}
                refreshTick={refreshTick}
              />
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </DashboardLayout>
    </BrowserRouter>
  )
}
