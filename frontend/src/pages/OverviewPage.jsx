import { useEffect, useState, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  ClipboardCheck,
  Clock,
  Cpu,
  Database,
  FileBarChart2,
  Hash,
  Layers,
  MessageSquareCode,
  Server,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import MetricCard from '../components/common/MetricCard'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import LoadingState from '../components/common/LoadingState'
import ErrorState from '../components/common/ErrorState'
import {
  fetchSystemMetrics,
  fetchSystemSummary,
} from '../api/llmguardApi'

const MODULE_SHORTCUTS = [
  {
    title: 'AI Playground',
    description: 'Run Gemini prompts with multi-turn context & telemetry.',
    path: '/playground',
    icon: Sparkles,
    accent: 'purple',
  },
  {
    title: 'LLM Evaluation',
    description: 'Score Faithfulness, Relevance & Hallucination via DeepEval.',
    path: '/evaluation',
    icon: ClipboardCheck,
    accent: 'blue',
  },
  {
    title: 'Safety Guardrails',
    description: 'Scan for injections, jailbreaks, toxicity & PII redaction.',
    path: '/guardrails',
    icon: ShieldCheck,
    accent: 'purple',
  },
  {
    title: 'Observability',
    description: 'Inspect latency, token usage & Langfuse Cloud traces.',
    path: '/observability',
    icon: Activity,
    accent: 'blue',
  },
  {
    title: 'Reports & History',
    description: 'Browse persisted runs and export structured reports.',
    path: '/reports',
    icon: FileBarChart2,
    accent: 'blue',
  },
]

const ARCHITECTURAL_SUBSYSTEMS = [
  {
    name: 'Google Gemini Inference',
    tag: 'LLM Provider',
    description:
      'Executes multi-turn prompts via the official google-genai SDK with token and latency capture.',
    accent: 'purple',
  },
  {
    name: 'DeepEval Scoring Suite',
    tag: 'Quality Evaluation',
    description:
      'Computes Faithfulness, Answer Relevance, and Hallucination Rate with per-case explanations.',
    accent: 'blue',
  },
  {
    name: 'Guardrails AI Pipeline',
    tag: 'Safety Enforcement',
    description:
      'Screens incoming prompts and outgoing completions for prompt injection, jailbreaks, toxicity, and PII.',
    accent: 'purple',
  },
  {
    name: 'Langfuse Cloud Telemetry',
    tag: 'Open Observability',
    description:
      'Captures span-level latency, token consumption, guardrail outcomes, and evaluation scores.',
    accent: 'blue',
  },
]

const SUBSYSTEM_ICONS = {
  sqlite: Database,
  gemini: BrainCircuit,
  deepeval: ClipboardCheck,
  guardrails: ShieldCheck,
  langfuse: Activity,
}

function mapSubsystemBadge(sub) {
  if (!sub) return { label: 'Disconnected', variant: 'error' }
  if (sub.ready) return { label: 'Connected', variant: 'success' }
  if (sub.status === 'auth_failed' || sub.status === 'unreachable') {
    return { label: 'Auth / Network Error', variant: 'error' }
  }
  if (
    sub.status === 'awaiting_api_key' ||
    sub.status === 'awaiting_credentials' ||
    sub.status === 'not_configured'
  ) {
    return { label: 'Awaiting Credentials', variant: 'warning' }
  }
  return { label: 'Pending Phase', variant: 'neutral' }
}

export default function OverviewPage({ isRefreshing, refreshTick, backendHealth }) {
  const [metrics, setMetrics] = useState(null)
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [metricsData, summaryData] = await Promise.all([
        fetchSystemMetrics(),
        fetchSystemSummary(),
      ])
      setMetrics(metricsData)
      setSummary(summaryData)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadDashboard()
  }, [loadDashboard, refreshTick])

  if (loading || isRefreshing) {
    return (
      <LoadingState
        title="Loading Overview Dashboard..."
        description="Fetching real-time system metrics and subsystem health from FastAPI."
      />
    )
  }

  const subsystemsObj = backendHealth?.data?.subsystems || {}
  const subsystemList = [
    {
      key: 'backend',
      name: 'FastAPI Backend Server',
      role: 'REST API & Pipeline Orchestrator',
      icon: Server,
      badge:
        backendHealth?.status === 'connected'
          ? { label: 'Connected', variant: 'success' }
          : backendHealth?.status === 'degraded'
          ? { label: 'Degraded', variant: 'warning' }
          : { label: 'Disconnected', variant: 'error' },
    },
    ...Object.entries(subsystemsObj).map(([key, sub]) => ({
      key,
      name: sub.name,
      role: sub.detail,
      icon: SUBSYSTEM_ICONS[key] || Server,
      badge: mapSubsystemBadge(sub),
    })),
  ]

  const totalRequests = metrics?.total_requests ?? 0
  const avgLatency =
    metrics?.avg_latency_ms != null ? `${metrics.avg_latency_ms} ms` : '— ms'
  const promptTokens = metrics?.prompt_tokens ?? 0
  const completionTokens = metrics?.completion_tokens ?? 0

  return (
    <div className="space-y-6">
      {error && (
        <ErrorState
          title="Unable to reach FastAPI Backend"
          message={error}
          onRetry={loadDashboard}
          retryLabel="Retry Connection"
        />
      )}

      {/* LLMGuard Introduction Banner */}
      <section className="relative overflow-hidden rounded-2xl border border-purple-200/80 bg-gradient-to-r from-purple-600 via-indigo-600 to-blue-600 p-6 text-white shadow-sm sm:p-8">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold backdrop-blur-xs">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>LLMGuard · AI Evaluation &amp; Safety Monitoring Platform</span>
            </div>
            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
              Automated Guardrails, DeepEval Scoring &amp; Langfuse Observability
            </h2>
            <p className="text-sm leading-relaxed text-purple-100">
              Monitor your Google Gemini LLM pipeline end-to-end. Run live multi-turn chats,
              persist telemetry in SQLite, evaluate outputs with DeepEval, and enforce safety
              guardrails from one unified workspace.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Link
              to="/playground"
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-purple-700 shadow-xs transition hover:bg-purple-50"
            >
              <Sparkles className="h-4 w-4" />
              <span>Open AI Playground</span>
            </Link>
            <Link
              to="/evaluation"
              className="inline-flex items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white backdrop-blur-xs transition hover:bg-white/20"
            >
              <ClipboardCheck className="h-4 w-4" />
              <span>LLM Evaluation</span>
            </Link>
          </div>
        </div>
      </section>

      {/* Primary KPI Metric Cards (Real SQLite Metrics) */}
      <section aria-label="Key telemetry metrics">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            title="Total LLM Requests"
            value={String(totalRequests)}
            subtitle={`${metrics?.completed_requests ?? 0} completed · ${metrics?.error_requests ?? 0} errors`}
            icon={MessageSquareCode}
            accent="purple"
            badgeLabel="SQLite Live"
            badgeVariant="purple"
          />
          <MetricCard
            title="Average Latency"
            value={avgLatency}
            subtitle="End-to-end response timing"
            icon={Clock}
            accent="blue"
            badgeLabel={metrics?.avg_latency_ms != null ? 'Measured' : 'No Runs'}
            badgeVariant={metrics?.avg_latency_ms != null ? 'info' : 'neutral'}
          />
          <MetricCard
            title="Prompt Tokens"
            value={String(promptTokens)}
            subtitle="Cumulative input tokens"
            icon={Hash}
            accent="purple"
            badgeLabel="Gemini Usage"
            badgeVariant="purple"
          />
          <MetricCard
            title="Completion Tokens"
            value={String(completionTokens)}
            subtitle="Cumulative output tokens"
            icon={Cpu}
            accent="blue"
            badgeLabel="Gemini Usage"
            badgeVariant="info"
          />
        </div>
      </section>

      {/* Navigation Shortcuts to All Modules */}
      <section className="space-y-3">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
          Module Shortcuts
        </h3>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {MODULE_SHORTCUTS.map((mod) => {
            const Icon = mod.icon
            const isPurple = mod.accent === 'purple'
            return (
              <Link
                key={mod.path}
                to={mod.path}
                className="group flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs transition hover:-translate-y-0.5 hover:border-purple-300 hover:shadow-sm"
              >
                <div>
                  <div
                    className={`inline-flex h-9 w-9 items-center justify-center rounded-xl border ${
                      isPurple
                        ? 'border-purple-100 bg-purple-50 text-purple-600'
                        : 'border-blue-100 bg-blue-50 text-blue-600'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </div>
                  <h4 className="mt-3 text-sm font-semibold text-slate-900 group-hover:text-purple-700">
                    {mod.title}
                  </h4>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500">
                    {mod.description}
                  </p>
                </div>

                <div className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-purple-600">
                  <span>Open module</span>
                  <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
                </div>
              </Link>
            )
          })}
        </div>
      </section>

      {/* DeepEval Summary & Guardrails AI Summary */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-blue-100 bg-blue-50 text-blue-600">
                <ClipboardCheck className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  DeepEval Evaluation Summary
                </h3>
                <p className="text-xs text-slate-500">
                  Faithfulness, Answer Relevance &amp; Hallucination Rate
                </p>
              </div>
            </div>
            <StatusBadge
              label={`${summary?.total_evaluations ?? 0} Runs`}
              variant="info"
            />
          </div>

          <div className="mt-5 grid grid-cols-3 gap-3">
            {[
              {
                label: 'Faithfulness',
                value:
                  metrics?.avg_faithfulness != null
                    ? `${Math.round(metrics.avg_faithfulness * 100)}%`
                    : '—',
              },
              {
                label: 'Answer Relevance',
                value:
                  metrics?.avg_answer_relevance != null
                    ? `${Math.round(metrics.avg_answer_relevance * 100)}%`
                    : '—',
              },
              {
                label: 'Hallucination Rate',
                value:
                  metrics?.avg_hallucination_rate != null
                    ? `${Math.round(metrics.avg_hallucination_rate * 100)}%`
                    : '—',
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-center"
              >
                <p className="text-[11px] font-medium text-slate-500">{item.label}</p>
                <p className="mt-1 text-lg font-bold text-slate-900">{item.value}</p>
              </div>
            ))}
          </div>

          {(summary?.total_evaluations ?? 0) === 0 && (
            <div className="mt-4">
              <EmptyState
                icon={ClipboardCheck}
                title="No evaluation runs recorded yet"
                description="Generate a response in the AI Playground and click 'Evaluate in DeepEval' to prepare a test case."
                badgeLabel="0 Evaluation Records"
                action={
                  <Link
                    to="/evaluation"
                    className="inline-flex items-center gap-1.5 rounded-xl bg-purple-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-purple-700"
                  >
                    <span>Go to LLM Evaluation</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                }
              />
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-purple-100 bg-purple-50 text-purple-600">
                <ShieldAlert className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Guardrails AI Safety Summary
                </h3>
                <p className="text-xs text-slate-500">
                  Prompt Injection, Jailbreak, Toxicity &amp; PII Redaction
                </p>
              </div>
            </div>
            <StatusBadge
              label={`${summary?.total_guardrail_checks ?? 0} Scans`}
              variant="purple"
            />
          </div>

          <div className="mt-5 grid grid-cols-3 gap-3">
            {[
              { label: 'Total Scans', value: String(summary?.total_guardrail_checks ?? 0) },
              { label: 'Blocked Requests', value: String(metrics?.blocked_requests ?? 0) },
              {
                label: 'Block Rate',
                value:
                  metrics?.guardrail_block_rate != null
                    ? `${metrics.guardrail_block_rate}%`
                    : '—',
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-center"
              >
                <p className="text-[11px] font-medium text-slate-500">{item.label}</p>
                <p className="mt-1 text-lg font-bold text-slate-900">{item.value}</p>
              </div>
            ))}
          </div>

          {(summary?.total_guardrail_checks ?? 0) === 0 && (
            <div className="mt-4">
              <EmptyState
                icon={ShieldCheck}
                title="No guardrail events logged yet"
                description="Safety Guardrails AI scanner integration will log injection, toxicity, and PII redactions here."
                badgeLabel="0 Guardrail Events"
                action={
                  <Link
                    to="/guardrails"
                    className="inline-flex items-center gap-1.5 rounded-xl bg-purple-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-purple-700"
                  >
                    <span>Go to Safety Guardrails</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                }
              />
            </div>
          )}
        </div>
      </section>

      {/* System Subsystems & Connectivity Status */}
      <section className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs xl:col-span-7">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                System Subsystems &amp; Connectivity Status
              </h3>
              <p className="text-xs text-slate-500">
                Live health telemetry from <code className="font-mono">GET /api/health</code>
              </p>
            </div>
            <StatusBadge
              label={backendHealth?.status === 'connected' ? 'API Live' : 'Check API'}
              variant={backendHealth?.status === 'connected' ? 'success' : 'warning'}
            />
          </div>

          <div className="mt-4 divide-y divide-slate-100">
            {subsystemList.map((sub) => {
              const Icon = sub.icon
              return (
                <div
                  key={sub.key}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  <div className="flex items-center gap-3">
                    <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-slate-600">
                      <Icon className="h-4 w-4" />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-slate-900">{sub.name}</p>
                      <p className="text-xs text-slate-500">{sub.role}</p>
                    </div>
                  </div>
                  <StatusBadge label={sub.badge.label} variant={sub.badge.variant} />
                </div>
              )
            })}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs xl:col-span-5">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-purple-600" />
            <h3 className="text-base font-semibold text-slate-900">
              Integrated Architectural Subsystems
            </h3>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Core open-source and cloud components powering the LLMGuard stack.
          </p>

          <div className="mt-4 space-y-3">
            {ARCHITECTURAL_SUBSYSTEMS.map((item) => (
              <div
                key={item.name}
                className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-slate-900">{item.name}</h4>
                  <StatusBadge
                    label={item.tag}
                    variant={item.accent === 'purple' ? 'purple' : 'info'}
                    showDot={false}
                  />
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  )
}
