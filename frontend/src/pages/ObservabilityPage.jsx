import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Clock,
  Cloud,
  CloudOff,
  Cpu,
  Database,
  ExternalLink,
  Eye,
  RefreshCw,
  Search,
  ShieldAlert,
  X,
} from 'lucide-react'
import MetricCard from '../components/common/MetricCard'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import LoadingState from '../components/common/LoadingState'
import ErrorState from '../components/common/ErrorState'
import {
  fetchObservabilityHealth,
  fetchObservabilitySummary,
  fetchObservabilityTraces,
} from '../api/llmguardApi'

const STATUS_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'success', label: 'Success' },
  { id: 'blocked', label: 'Blocked' },
  { id: 'error', label: 'Error' },
  { id: 'sanitized', label: 'Sanitized' },
]

function traceStatusVariant(status) {
  if (status === 'success') return 'success'
  if (status === 'sanitized') return 'info'
  if (status === 'blocked') return 'warning'
  return 'error'
}

function syncBadge(syncStatus) {
  if (syncStatus === 'synced') {
    return { label: 'Synced to Langfuse', variant: 'success' }
  }
  if (syncStatus === 'sync_failed') {
    return { label: 'Sync Failed (Local Saved)', variant: 'error' }
  }
  return { label: 'Local SQLite Only', variant: 'neutral' }
}

function connectionBadge(health) {
  if (!health) return { label: 'Checking...', variant: 'info' }
  if (health.langfuse_verified) return { label: 'Connected (Verified)', variant: 'success' }
  if (health.status === 'auth_failed' || health.status === 'unreachable') {
    return { label: 'Verification Failed', variant: 'error' }
  }
  return { label: 'Local Fallback (Not Configured)', variant: 'warning' }
}

export default function ObservabilityPage({ isRefreshing, refreshTick }) {
  const [health, setHealth] = useState(null)
  const [summary, setSummary] = useState(null)
  const [traces, setTraces] = useState([])
  const [tracesTotal, setTracesTotal] = useState(0)

  const [loading, setLoading] = useState(true)
  const [verifying, setVerifying] = useState(false)
  const [tracesLoading, setTracesLoading] = useState(false)
  const [error, setError] = useState(null)

  const [statusFilter, setStatusFilter] = useState('all')
  const [syncFilter, setSyncFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedTrace, setSelectedTrace] = useState(null)

  const loadOverview = useCallback(async (forceVerify = false) => {
    if (forceVerify) {
      setVerifying(true)
    } else {
      setLoading(true)
    }
    setError(null)
    try {
      const [healthData, summaryData] = await Promise.all([
        fetchObservabilityHealth(forceVerify),
        fetchObservabilitySummary(),
      ])
      setHealth(healthData)
      setSummary(summaryData)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
      setVerifying(false)
    }
  }, [])

  const loadTraces = useCallback(async () => {
    setTracesLoading(true)
    try {
      const data = await fetchObservabilityTraces({
        status: statusFilter,
        syncStatus: syncFilter,
        search: searchQuery,
        limit: 50,
      })
      setTraces(data?.items || [])
      setTracesTotal(data?.total || 0)
    } catch {
      setTraces([])
    } finally {
      setTracesLoading(false)
    }
  }, [statusFilter, syncFilter, searchQuery])

  useEffect(() => {
    loadOverview(false)
  }, [loadOverview, refreshTick])

  useEffect(() => {
    loadTraces()
  }, [loadTraces, refreshTick])

  if (loading || isRefreshing) {
    return (
      <LoadingState
        title="Loading Observability & Tracing..."
        description="Checking Langfuse Cloud verification status and local SQLite trace telemetry."
      />
    )
  }

  const connBadge = connectionBadge(health)
  const trends = summary?.latency_trends || []
  const maxTrendMs = Math.max(
    1,
    ...trends.map((t) => Number(t.total_latency_ms || 0))
  )
  const tokenDist = summary?.token_distribution || []
  const totalTokens = summary?.total_tokens ?? 0
  const promptTokens = summary?.total_prompt_tokens ?? 0
  const completionTokens = summary?.total_completion_tokens ?? 0

  return (
    <div className="space-y-6">
      {error && (
        <ErrorState
          title="Unable to load Observability telemetry"
          message={error}
          onRetry={() => loadOverview(false)}
        />
      )}

      {/* Langfuse Cloud Connection Status Banner */}
      <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3.5">
            <div
              className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${
                health?.langfuse_verified
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-600'
                  : 'border-amber-200 bg-amber-50 text-amber-600'
              }`}
            >
              {health?.langfuse_verified ? (
                <Cloud className="h-5 w-5" />
              ) : (
                <CloudOff className="h-5 w-5" />
              )}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="text-base font-bold text-slate-900">
                  Langfuse Open Observability
                </h2>
                <StatusBadge label={connBadge.label} variant={connBadge.variant} />
              </div>
              <p className="mt-1 text-xs text-slate-600">
                {health?.detail || 'Checking Langfuse Cloud status...'}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-400">
                Base URL:{' '}
                <code className="font-mono">
                  {health?.langfuse_base_url || 'https://cloud.langfuse.com'}
                </code>{' '}
                · Local SQLite fallback active ({summary?.langfuse_synced_traces ?? 0} synced ·{' '}
                {summary?.local_only_traces ?? 0} local-only)
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => loadOverview(true)}
              disabled={verifying}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60 cursor-pointer"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${verifying ? 'animate-spin text-purple-600' : ''}`}
              />
              <span>{verifying ? 'Verifying...' : 'Verify Langfuse'}</span>
            </button>

            <a
              href={health?.langfuse_base_url || 'https://cloud.langfuse.com'}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-blue-50 px-3.5 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-100"
            >
              <span>Open Langfuse Cloud</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>
      </section>

      {/* Top KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Total Recorded Traces"
          value={String(summary?.total_traces ?? 0)}
          subtitle={`${summary?.langfuse_synced_traces ?? 0} Langfuse synced · ${summary?.local_only_traces ?? 0} local`}
          icon={Activity}
          accent="blue"
          badgeLabel="SQLite + Cloud"
          badgeVariant="info"
        />
        <MetricCard
          title="Average Latency"
          value={
            summary?.avg_total_latency_ms != null
              ? `${summary.avg_total_latency_ms} ms`
              : '— ms'
          }
          subtitle={
            summary?.avg_llm_latency_ms != null
              ? `Avg Gemini LLM: ${summary.avg_llm_latency_ms} ms`
              : 'No trace timings yet'
          }
          icon={Clock}
          accent="purple"
          badgeLabel={summary?.avg_total_latency_ms != null ? 'Measured' : 'No Data'}
          badgeVariant={summary?.avg_total_latency_ms != null ? 'purple' : 'neutral'}
        />
        <MetricCard
          title="Total Tokens Consumed"
          value={String(totalTokens)}
          subtitle={`Prompt: ${promptTokens} · Completion: ${completionTokens}`}
          icon={Cpu}
          accent="blue"
          badgeLabel="Token Usage"
          badgeVariant="info"
        />
        <MetricCard
          title="Error & Block Rate"
          value={
            summary?.error_and_block_rate != null
              ? `${summary.error_and_block_rate}%`
              : '— %'
          }
          subtitle={`${summary?.blocked_traces ?? 0} blocked · ${summary?.error_traces ?? 0} errors`}
          icon={ShieldAlert}
          accent="amber"
          badgeLabel={
            summary?.error_and_block_rate != null ? 'Real Rate' : 'No Data'
          }
          badgeVariant={summary?.error_and_block_rate != null ? 'warning' : 'neutral'}
        />
      </div>

      {/* Trends & Token Distribution */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Request Activity & Latency Trends */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Request Activity &amp; Latency Trends
              </h3>
              <p className="text-xs text-slate-500">
                Recent trace latencies (Gemini LLM vs. Guardrails overhead)
              </p>
            </div>
            <StatusBadge label={`Last ${trends.length} Traces`} variant="info" />
          </div>

          <div className="mt-5">
            {trends.length === 0 ? (
              <EmptyState
                icon={BarChart3}
                title="No latency trend data yet"
                description="Run prompts, evaluations, or guardrail checks to visualize real latency trends."
                badgeLabel="0 Traces"
              />
            ) : (
              <div className="space-y-2.5 max-h-[260px] overflow-y-auto pr-1">
                {trends.map((pt) => {
                  const totalPct = Math.max(
                    4,
                    Math.round((pt.total_latency_ms / maxTrendMs) * 100)
                  )
                  const llmShare =
                    pt.total_latency_ms > 0
                      ? Math.round((pt.llm_latency_ms / pt.total_latency_ms) * 100)
                      : 0
                  return (
                    <div key={pt.trace_id} className="space-y-1">
                      <div className="flex items-center justify-between text-[11px] text-slate-600">
                        <span className="font-medium text-slate-800">
                          {pt.operation} ·{' '}
                          <code className="font-mono text-slate-500">
                            {pt.trace_id.slice(0, 8)}
                          </code>
                        </span>
                        <span className="font-semibold text-slate-700">
                          {pt.total_latency_ms} ms
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="flex h-full overflow-hidden rounded-full bg-purple-600"
                          style={{ width: `${totalPct}%` }}
                        >
                          <div
                            className="h-full bg-blue-600"
                            style={{ width: `${llmShare}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  )
                })}
                <div className="flex items-center gap-4 pt-2 text-[11px] text-slate-500">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full bg-blue-600" />
                    LLM Latency
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full bg-purple-600" />
                    Guardrails / Pipeline Overhead
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Token Consumption Distribution */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Token Consumption Distribution
              </h3>
              <p className="text-xs text-slate-500">
                Prompt vs. completion tokens and per-model consumption
              </p>
            </div>
            <StatusBadge label={`${totalTokens} Total`} variant="purple" />
          </div>

          <div className="mt-5">
            {totalTokens === 0 && tokenDist.length === 0 ? (
              <EmptyState
                icon={Cpu}
                title="No token consumption recorded yet"
                description="Execute Gemini chat requests in the AI Playground to track input and output tokens."
                badgeLabel="0 Tokens"
              />
            ) : (
              <div className="space-y-4">
                <div className="space-y-1.5">
                  <div className="flex justify-between text-xs font-medium text-slate-700">
                    <span>Prompt Tokens ({promptTokens})</span>
                    <span>Completion Tokens ({completionTokens})</span>
                  </div>
                  <div className="flex h-3 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="bg-purple-600"
                      style={{
                        width: `${
                          totalTokens > 0
                            ? Math.round((promptTokens / totalTokens) * 100)
                            : 0
                        }%`,
                      }}
                    />
                    <div
                      className="bg-blue-500"
                      style={{
                        width: `${
                          totalTokens > 0
                            ? Math.round((completionTokens / totalTokens) * 100)
                            : 0
                        }%`,
                      }}
                    />
                  </div>
                </div>

                <div className="space-y-2">
                  {tokenDist.map((row) => (
                    <div
                      key={row.model_name}
                      className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-slate-800">{row.model_name}</p>
                        <p className="text-[11px] text-slate-500">
                          {row.trace_count} trace(s) · In: {row.prompt_tokens} · Out:{' '}
                          {row.completion_tokens}
                        </p>
                      </div>
                      <StatusBadge
                        label={`${row.total_tokens} tokens`}
                        variant="info"
                        showDot={false}
                      />
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Live Trace Explorer */}
      <section className="space-y-4 rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              Live Trace Explorer ({tracesTotal})
            </h3>
            <p className="text-xs text-slate-500">
              Distinguishes verified Langfuse Cloud traces from local SQLite fallback traces
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {STATUS_FILTERS.map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setStatusFilter(f.id)}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                  statusFilter === f.id
                    ? 'bg-purple-600 text-white shadow-2xs'
                    : 'border border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100'
                }`}
              >
                {f.label}
              </button>
            ))}

            <select
              value={syncFilter}
              onChange={(e) => setSyncFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700 focus:border-purple-500 focus:outline-none"
            >
              <option value="all">All Sync States</option>
              <option value="synced">Synced to Langfuse</option>
              <option value="local_only">Local SQLite Only</option>
              <option value="sync_failed">Sync Failed</option>
            </select>

            <div className="relative">
              <Search className="pointer-events-none absolute top-2.5 left-3 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search Trace ID, model, operation..."
                className="rounded-xl border border-slate-200 bg-slate-50 py-1.5 pr-3 pl-8 text-xs text-slate-900 placeholder:text-slate-400 focus:border-purple-500 focus:bg-white focus:outline-none"
              />
            </div>
          </div>
        </div>

        {tracesLoading ? (
          <LoadingState compact title="Loading Execution Traces..." />
        ) : traces.length === 0 ? (
          <EmptyState
            icon={Database}
            title="No matching execution traces"
            description="Run prompts in AI Playground, evaluations in DeepEval, or scans in Safety Guardrails to inspect live traces."
            badgeLabel="0 Traces"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2.5 pr-4 font-semibold">Trace ID</th>
                  <th className="py-2.5 pr-4 font-semibold">Timestamp</th>
                  <th className="py-2.5 pr-4 font-semibold">Operation</th>
                  <th className="py-2.5 pr-4 font-semibold">Model</th>
                  <th className="py-2.5 pr-4 font-semibold">Latency</th>
                  <th className="py-2.5 pr-4 font-semibold">Tokens</th>
                  <th className="py-2.5 pr-4 font-semibold">Status</th>
                  <th className="py-2.5 pr-4 font-semibold">Sync Status</th>
                  <th className="py-2.5 font-semibold">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {traces.map((tr) => {
                  const sBadge = syncBadge(tr.sync_status)
                  return (
                    <tr key={tr.id} className="hover:bg-slate-50/70">
                      <td
                        className="py-3 pr-4 font-mono text-[11px] text-slate-700"
                        title={tr.trace_id}
                      >
                        {tr.trace_id.slice(0, 12)}...
                      </td>
                      <td className="py-3 pr-4 whitespace-nowrap text-slate-500">
                        {new Date(tr.created_at).toLocaleString()}
                      </td>
                      <td className="py-3 pr-4 font-medium text-slate-800">
                        {tr.operation}
                      </td>
                      <td className="py-3 pr-4 text-slate-700">{tr.model_name}</td>
                      <td className="py-3 pr-4 whitespace-nowrap">
                        {tr.total_latency_ms} ms
                      </td>
                      <td className="py-3 pr-4 whitespace-nowrap">
                        {tr.total_tokens}
                      </td>
                      <td className="py-3 pr-4">
                        <StatusBadge
                          label={tr.status}
                          variant={traceStatusVariant(tr.status)}
                        />
                      </td>
                      <td className="py-3 pr-4">
                        <div className="flex items-center gap-1.5">
                          <StatusBadge
                            label={sBadge.label}
                            variant={sBadge.variant}
                          />
                          {tr.langfuse_synced && tr.langfuse_url && (
                            <a
                              href={tr.langfuse_url}
                              target="_blank"
                              rel="noreferrer"
                              title="View in Langfuse Cloud"
                              className="text-blue-600 hover:text-blue-700"
                            >
                              <ExternalLink className="h-3.5 w-3.5" />
                            </a>
                          )}
                        </div>
                      </td>
                      <td className="py-3">
                        <button
                          type="button"
                          onClick={() => setSelectedTrace(tr)}
                          className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700 hover:bg-blue-100 cursor-pointer"
                        >
                          <Eye className="h-3 w-3" />
                          <span>Inspect</span>
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Trace Detail Inspection Modal */}
      {selectedTrace && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 pb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Trace Inspection
                </h3>
                <p className="text-xs text-slate-500">
                  Trace ID: <code className="font-mono">{selectedTrace.trace_id}</code>
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedTrace(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-4 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge
                  label={`Status: ${selectedTrace.status}`}
                  variant={traceStatusVariant(selectedTrace.status)}
                />
                <StatusBadge
                  label={`Operation: ${selectedTrace.operation}`}
                  variant="purple"
                  showDot={false}
                />
                <StatusBadge
                  label={syncBadge(selectedTrace.sync_status).label}
                  variant={syncBadge(selectedTrace.sync_status).variant}
                />
                {selectedTrace.langfuse_synced && selectedTrace.langfuse_url && (
                  <a
                    href={selectedTrace.langfuse_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 font-semibold text-blue-700 hover:bg-blue-100"
                  >
                    <span>Open in Langfuse</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>

              {selectedTrace.sync_error && (
                <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-amber-800">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                  <div>
                    <p className="font-semibold">Cloud Sync Fallback Notice</p>
                    <p className="mt-0.5">{selectedTrace.sync_error}</p>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="text-slate-500">Input Guardrail</p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {selectedTrace.input_guardrail_ms} ms
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="text-slate-500">Gemini LLM</p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {selectedTrace.llm_latency_ms} ms
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="text-slate-500">Output Guardrail</p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {selectedTrace.output_guardrail_ms} ms
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="text-slate-500">Total Latency</p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {selectedTrace.total_latency_ms} ms
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="text-slate-500">Prompt Tokens</p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {selectedTrace.prompt_tokens}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="text-slate-500">Completion Tokens</p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {selectedTrace.completion_tokens}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="text-slate-500">Total Tokens</p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {selectedTrace.total_tokens}
                  </p>
                </div>
              </div>

              <div>
                <p className="font-semibold text-slate-700">Trace Metadata</p>
                <pre className="mt-1.5 overflow-x-auto rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-[11px] text-slate-800">
                  {JSON.stringify(selectedTrace.metadata || {}, null, 2)}
                </pre>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
