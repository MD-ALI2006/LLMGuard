import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  Check,
  ClipboardCheck,
  Copy,
  Download,
  FileBarChart2,
  FileCode2,
  FileJson,
  FileSpreadsheet,
  FileText,
  Server,
  ShieldCheck,
} from 'lucide-react'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import LoadingState from '../components/common/LoadingState'
import ErrorState from '../components/common/ErrorState'
import { exportReportContent, fetchReport } from '../api/llmguardApi'

const REPORT_TYPES = [
  {
    id: 'system',
    title: 'System Summary Report',
    subtitle: 'Requests, latency, tokens & all subsystem summaries',
    icon: Server,
  },
  {
    id: 'evaluation',
    title: 'LLM Evaluation Report',
    subtitle: 'DeepEval faithfulness, relevance & hallucination cases',
    icon: ClipboardCheck,
  },
  {
    id: 'safety',
    title: 'Safety Audit Report',
    subtitle: 'Allowed, blocked, sanitized & security incidents',
    icon: ShieldCheck,
  },
  {
    id: 'observability',
    title: 'Observability Report',
    subtitle: 'Traces, tokens, Langfuse sync & local telemetry status',
    icon: Activity,
  },
]

const EXPORT_FORMATS = [
  { id: 'markdown', label: 'Markdown', icon: FileText },
  { id: 'json', label: 'JSON', icon: FileJson },
  { id: 'csv', label: 'CSV', icon: FileSpreadsheet },
]

function pct(val) {
  return val != null ? `${Math.round(val * 1000) / 10}%` : 'N/A'
}

export default function ReportsPage({ isRefreshing, refreshTick }) {
  const [reportType, setReportType] = useState('system')
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [viewMode, setViewMode] = useState('document') // 'document' | 'markdown' | 'json' | 'csv'
  const [rawPreview, setRawPreview] = useState('')
  const [rawLoading, setRawLoading] = useState(false)

  const [copiedKey, setCopiedKey] = useState(null)
  const [exportError, setExportError] = useState(null)

  const loadReport = useCallback(async () => {
    setLoading(true)
    setError(null)
    setExportError(null)
    try {
      const data = await fetchReport(reportType)
      setReport(data)
    } catch (err) {
      setError(err.message)
      setReport(null)
    } finally {
      setLoading(false)
    }
  }, [reportType])

  useEffect(() => {
    loadReport()
  }, [loadReport, refreshTick])

  useEffect(() => {
    if (viewMode === 'document') return
    let active = true
    setRawLoading(true)
    exportReportContent(reportType, viewMode)
      .then((res) => {
        if (active) setRawPreview(res.text)
      })
      .catch((err) => {
        if (active) setExportError(err.message)
      })
      .finally(() => {
        if (active) setRawLoading(false)
      })
    return () => {
      active = false
    }
  }, [reportType, viewMode, refreshTick])

  const handleCopy = async (format) => {
    setExportError(null)
    try {
      const { text } = await exportReportContent(reportType, format)
      await navigator.clipboard.writeText(text)
      setCopiedKey(format)
      setTimeout(() => {
        setCopiedKey((curr) => (curr === format ? null : curr))
      }, 2000)
    } catch (err) {
      setExportError(err.message)
    }
  }

  const handleDownload = async (format) => {
    setExportError(null)
    try {
      const { text, filename, mimeType } = await exportReportContent(
        reportType,
        format
      )
      const blob = new Blob([text], { type: `${mimeType};charset=utf-8` })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      setExportError(err.message)
    }
  }

  const activeMeta =
    REPORT_TYPES.find((r) => r.id === reportType) || REPORT_TYPES[0]

  return (
    <div className="space-y-6">
      {/* Report Type Selector */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {REPORT_TYPES.map((rt) => {
          const Icon = rt.icon
          const selected = reportType === rt.id
          return (
            <button
              key={rt.id}
              type="button"
              onClick={() => {
                setReportType(rt.id)
                setViewMode('document')
              }}
              className={`flex flex-col items-start rounded-2xl border p-4 text-left transition cursor-pointer ${
                selected
                  ? 'border-purple-500 bg-purple-50/70 shadow-xs'
                  : 'border-slate-200/80 bg-white hover:border-purple-300 hover:shadow-xs'
              }`}
            >
              <div
                className={`flex h-9 w-9 items-center justify-center rounded-xl border ${
                  selected
                    ? 'border-purple-200 bg-purple-600 text-white'
                    : 'border-slate-200 bg-slate-50 text-slate-600'
                }`}
              >
                <Icon className="h-4 w-4" />
              </div>
              <h3 className="mt-3 text-sm font-bold text-slate-900">{rt.title}</h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-500">
                {rt.subtitle}
              </p>
            </button>
          )
        })}
      </section>

      {error && (
        <ErrorState
          title="Unable to generate report"
          message={error}
          onRetry={loadReport}
        />
      )}

      {exportError && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          {exportError}
        </div>
      )}

      {/* Document Preview & Export Controls */}
      {loading || isRefreshing ? (
        <LoadingState
          title={`Generating ${activeMeta.title}...`}
          description="Aggregating real SQLite telemetry, evaluation, and safety records."
        />
      ) : report ? (
        <section className="rounded-2xl border border-slate-200/80 bg-white shadow-xs">
          {/* Document Header */}
          <div className="flex flex-col gap-4 border-b border-slate-200 p-6 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <FileBarChart2 className="h-5 w-5 text-purple-600" />
                <h2 className="text-lg font-bold text-slate-900">
                  {activeMeta.title}
                </h2>
                <StatusBadge
                  label={`Platform v${report.platform_version}`}
                  variant="purple"
                  showDot={false}
                />
              </div>
              <p className="text-xs text-slate-500">
                Generated At:{' '}
                <span className="font-medium text-slate-700">
                  {new Date(report.generated_at).toLocaleString()}
                </span>{' '}
                · Source: Live SQLite Database &amp; Connected Services
              </p>
            </div>

            {/* Export Controls (Copy + Download for Markdown, JSON, CSV) */}
            <div className="flex flex-wrap items-center gap-2">
              {EXPORT_FORMATS.map((fmt) => {
                const Icon = fmt.icon
                const isCopied = copiedKey === fmt.id
                return (
                  <div
                    key={fmt.id}
                    className="inline-flex items-center overflow-hidden rounded-xl border border-slate-200 bg-slate-50"
                  >
                    <button
                      type="button"
                      onClick={() => handleCopy(fmt.id)}
                      title={`Copy ${fmt.label}`}
                      className="inline-flex items-center gap-1.5 px-2.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
                    >
                      {isCopied ? (
                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                      ) : (
                        <Copy className="h-3.5 w-3.5 text-slate-500" />
                      )}
                      <span>{isCopied ? 'Copied' : fmt.label}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDownload(fmt.id)}
                      title={`Download ${fmt.label}`}
                      className="inline-flex items-center border-l border-slate-200 bg-white px-2.5 py-2 text-xs font-semibold text-purple-600 hover:bg-purple-50 cursor-pointer"
                    >
                      <Icon className="mr-1 h-3.5 w-3.5" />
                      <Download className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Document View Mode Switcher */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-slate-50/70 px-6 py-3">
            <span className="text-xs font-semibold text-slate-500">
              Document Preview Mode
            </span>
            <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1">
              {[
                { id: 'document', label: 'Formatted Document' },
                { id: 'markdown', label: 'Markdown Source' },
                { id: 'json', label: 'JSON Source' },
                { id: 'csv', label: 'CSV Source' },
              ].map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setViewMode(m.id)}
                  className={`rounded-lg px-3 py-1 text-xs font-semibold transition cursor-pointer ${
                    viewMode === m.id
                      ? 'bg-purple-600 text-white'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>

          {/* Report Body */}
          <div className="p-6">
            {viewMode !== 'document' ? (
              rawLoading ? (
                <LoadingState compact title={`Rendering ${viewMode.toUpperCase()}...`} />
              ) : (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600">
                      <FileCode2 className="h-3.5 w-3.5 text-purple-600" />
                      Live {viewMode.toUpperCase()} Export Preview
                    </span>
                  </div>
                  <pre className="max-h-[520px] overflow-auto rounded-xl border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-800">
                    {rawPreview}
                  </pre>
                </div>
              )
            ) : reportType === 'system' ? (
              <SystemReportBody report={report} />
            ) : reportType === 'evaluation' ? (
              <EvaluationReportBody report={report} />
            ) : reportType === 'safety' ? (
              <SafetyReportBody report={report} />
            ) : (
              <ObservabilityReportBody report={report} />
            )}
          </div>
        </section>
      ) : null}
    </div>
  )
}

function SummaryGrid({ items }) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {items.map((item) => (
        <div
          key={item.label}
          className="rounded-xl border border-slate-200 bg-slate-50 p-4"
        >
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            {item.label}
          </p>
          <p className="mt-1.5 text-lg font-bold text-slate-900">{item.value}</p>
          {item.sub && <p className="mt-0.5 text-[11px] text-slate-500">{item.sub}</p>}
        </div>
      ))}
    </div>
  )
}

function SystemReportBody({ report }) {
  const m = report.metrics
  const ev = report.evaluation_summary
  const gr = report.guardrails_summary
  const ob = report.observability_summary

  return (
    <div className="space-y-6">
      <div className="space-y-3">
        <h3 className="text-sm font-bold text-slate-900">1. LLM Request &amp; Token Metrics</h3>
        <SummaryGrid
          items={[
            { label: 'Total LLM Requests', value: String(m.total_requests) },
            {
              label: 'Success / Failed',
              value: `${m.completed_requests} / ${m.error_requests + m.blocked_requests}`,
              sub: `${m.blocked_requests} blocked · ${m.error_requests} errors`,
            },
            {
              label: 'Average Latency',
              value: m.avg_latency_ms != null ? `${m.avg_latency_ms} ms` : 'N/A',
            },
            {
              label: 'Token Consumption',
              value: String(m.total_tokens),
              sub: `In: ${m.prompt_tokens} · Out: ${m.completion_tokens}`,
            },
          ]}
        />
      </div>

      <div className="space-y-3">
        <h3 className="text-sm font-bold text-slate-900">2. Subsystem Summaries</h3>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-200 p-4 text-xs space-y-1.5">
            <p className="font-bold text-slate-900">Evaluation Summary (DeepEval)</p>
            <p className="text-slate-600">Total Runs: {ev.total_runs} ({ev.passed_runs} passed)</p>
            <p className="text-slate-600">Avg Faithfulness: {pct(ev.avg_faithfulness)}</p>
            <p className="text-slate-600">Avg Relevance: {pct(ev.avg_answer_relevance)}</p>
            <p className="text-slate-600">Hallucination Risk: {pct(ev.avg_hallucination_rate)}</p>
          </div>
          <div className="rounded-xl border border-slate-200 p-4 text-xs space-y-1.5">
            <p className="font-bold text-slate-900">Guardrails Summary</p>
            <p className="text-slate-600">Total Checks: {gr.total_checks}</p>
            <p className="text-slate-600">Accepted Prompts: {gr.accepted_prompts}</p>
            <p className="text-slate-600">Blocked Prompts: {gr.blocked_prompts}</p>
            <p className="text-slate-600">Sanitized Outputs: {gr.sanitized_outputs}</p>
          </div>
          <div className="rounded-xl border border-slate-200 p-4 text-xs space-y-1.5">
            <p className="font-bold text-slate-900">Observability Summary</p>
            <p className="text-slate-600">Total Traces: {ob.total_traces}</p>
            <p className="text-slate-600">Langfuse Synced: {ob.langfuse_synced_traces}</p>
            <p className="text-slate-600">Local-Only Traces: {ob.local_only_traces}</p>
            <p className="text-slate-600">Total Tokens: {ob.total_tokens}</p>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        <h3 className="text-sm font-bold text-slate-900">
          3. Recent LLM Interactions ({report.recent_interactions.length})
        </h3>
        {report.recent_interactions.length === 0 ? (
          <EmptyState
            title="No LLM interactions persisted yet"
            description="Run prompts in AI Playground to populate system interaction tables."
            badgeLabel="0 Records"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-4 font-semibold">Timestamp</th>
                  <th className="py-2 pr-4 font-semibold">Model</th>
                  <th className="py-2 pr-4 font-semibold">Status</th>
                  <th className="py-2 pr-4 font-semibold">Latency</th>
                  <th className="py-2 pr-4 font-semibold">Tokens</th>
                  <th className="py-2 font-semibold">Prompt</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.recent_interactions.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2.5 pr-4 whitespace-nowrap text-slate-500">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-4 font-medium">{item.model_name}</td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge
                        label={item.status}
                        variant={item.status === 'completed' ? 'success' : 'error'}
                      />
                    </td>
                    <td className="py-2.5 pr-4">{item.latency_ms} ms</td>
                    <td className="py-2.5 pr-4">{item.total_tokens}</td>
                    <td className="py-2.5 max-w-md truncate text-slate-600">
                      {item.prompt}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

function EvaluationReportBody({ report }) {
  const ev = report.summary
  return (
    <div className="space-y-6">
      <SummaryGrid
        items={[
          { label: 'Total Evaluations', value: String(ev.total_runs) },
          {
            label: 'Passed / Failed',
            value: `${ev.passed_runs} / ${ev.total_runs - ev.passed_runs}`,
            sub: ev.pass_rate != null ? `${ev.pass_rate}% pass rate` : 'No runs',
          },
          {
            label: 'Avg Faithfulness / Relevance',
            value: `${pct(ev.avg_faithfulness)} / ${pct(ev.avg_answer_relevance)}`,
          },
          {
            label: 'Hallucination Risk',
            value: pct(ev.avg_hallucination_rate),
            sub: `Judge: ${ev.judge_model}`,
          },
        ]}
      />

      <div className="space-y-3">
        <h3 className="text-sm font-bold text-slate-900">
          Recent Evaluation Cases ({report.records.length})
        </h3>
        {report.records.length === 0 ? (
          <EmptyState
            title="No evaluation records persisted yet"
            description="Run evaluations or the benchmark suite in LLM Evaluation to populate this report."
            badgeLabel="0 Records"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-4 font-semibold">Run Name</th>
                  <th className="py-2 pr-4 font-semibold">Category</th>
                  <th className="py-2 pr-4 font-semibold">Faithfulness</th>
                  <th className="py-2 pr-4 font-semibold">Relevance</th>
                  <th className="py-2 pr-4 font-semibold">Hallucination Risk</th>
                  <th className="py-2 font-semibold">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.records.map((rec) => (
                  <tr key={rec.id}>
                    <td className="py-2.5 pr-4 font-medium text-slate-900">
                      {rec.run_name}
                    </td>
                    <td className="py-2.5 pr-4">{rec.category}</td>
                    <td className="py-2.5 pr-4">{pct(rec.faithfulness_score)}</td>
                    <td className="py-2.5 pr-4">{pct(rec.answer_relevance_score)}</td>
                    <td className="py-2.5 pr-4">{pct(rec.hallucination_score)}</td>
                    <td className="py-2.5">
                      <StatusBadge
                        label={rec.passed ? 'Passed' : 'Failed'}
                        variant={rec.passed ? 'success' : 'error'}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

function SafetyReportBody({ report }) {
  const gr = report.summary
  return (
    <div className="space-y-6">
      <SummaryGrid
        items={[
          {
            label: 'Total Inspected',
            value: String(gr.total_checks),
            sub: `${gr.input_checks} inputs · ${gr.output_checks} outputs`,
          },
          {
            label: 'Allowed Requests',
            value: String(gr.action_breakdown?.allow ?? 0),
          },
          { label: 'Blocked Requests', value: String(gr.blocked_checks) },
          { label: 'Sanitized Outputs', value: String(gr.sanitized_outputs) },
        ]}
      />

      <div className="space-y-2">
        <h3 className="text-sm font-bold text-slate-900">Threat Categories</h3>
        {Object.keys(gr.threat_classification || {}).length === 0 ? (
          <p className="text-xs text-slate-500">No threat categories detected yet.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {Object.entries(gr.threat_classification).map(([cat, count]) => (
              <StatusBadge
                key={cat}
                label={`${cat}: ${count}`}
                variant="info"
                showDot={false}
              />
            ))}
          </div>
        )}
      </div>

      <div className="space-y-3">
        <h3 className="text-sm font-bold text-slate-900">
          Recent Security Incidents ({report.recent_incidents.length})
        </h3>
        {report.recent_incidents.length === 0 ? (
          <EmptyState
            title="No security incidents recorded"
            description="Blocked prompts, unsafe outputs, and PII redactions will appear in this audit table."
            badgeLabel="0 Incidents"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-4 font-semibold">Timestamp</th>
                  <th className="py-2 pr-4 font-semibold">Direction</th>
                  <th className="py-2 pr-4 font-semibold">Verdict</th>
                  <th className="py-2 pr-4 font-semibold">Category</th>
                  <th className="py-2 pr-4 font-semibold">Severity</th>
                  <th className="py-2 font-semibold">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.recent_incidents.map((inc) => (
                  <tr key={inc.id}>
                    <td className="py-2.5 pr-4 whitespace-nowrap text-slate-500">
                      {new Date(inc.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-4">{inc.direction}</td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge
                        label={inc.verdict}
                        variant={inc.verdict === 'BLOCK' ? 'error' : 'warning'}
                      />
                    </td>
                    <td className="py-2.5 pr-4">{inc.risk_category}</td>
                    <td className="py-2.5 pr-4">{inc.severity}</td>
                    <td className="py-2.5 max-w-md truncate text-slate-600">
                      {inc.reason}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

function ObservabilityReportBody({ report }) {
  const ob = report.summary
  const lf = report.langfuse_health

  return (
    <div className="space-y-6">
      <SummaryGrid
        items={[
          { label: 'Total Traces', value: String(ob.total_traces) },
          {
            label: 'Average Latency',
            value:
              ob.avg_total_latency_ms != null
                ? `${ob.avg_total_latency_ms} ms`
                : 'N/A',
          },
          {
            label: 'Input / Output Tokens',
            value: `${ob.total_prompt_tokens} / ${ob.total_completion_tokens}`,
            sub: `Total: ${ob.total_tokens}`,
          },
          {
            label: 'Errors & Blocked',
            value: `${ob.error_traces} / ${ob.blocked_traces}`,
          },
        ]}
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1">
          <p className="font-bold text-slate-900">Langfuse Connection &amp; Sync Status</p>
          <p className="text-slate-600">Status: {lf.status} (verified={String(lf.langfuse_verified)})</p>
          <p className="text-slate-600">{lf.detail}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1">
          <p className="font-bold text-slate-900">Local Telemetry Status</p>
          <p className="text-slate-600">{report.local_telemetry_status}</p>
        </div>
      </div>

      <div className="space-y-3">
        <h3 className="text-sm font-bold text-slate-900">
          Persisted Traces ({report.traces.length})
        </h3>
        {report.traces.length === 0 ? (
          <EmptyState
            title="No observability traces recorded yet"
            description="Traces emitted during chat, evaluation, and guardrail runs will populate here."
            badgeLabel="0 Traces"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-4 font-semibold">Trace ID</th>
                  <th className="py-2 pr-4 font-semibold">Operation</th>
                  <th className="py-2 pr-4 font-semibold">Model</th>
                  <th className="py-2 pr-4 font-semibold">Status</th>
                  <th className="py-2 pr-4 font-semibold">Sync Status</th>
                  <th className="py-2 pr-4 font-semibold">Latency</th>
                  <th className="py-2 font-semibold">Tokens</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.traces.map((tr) => (
                  <tr key={tr.id}>
                    <td className="py-2.5 pr-4 font-mono">{tr.trace_id.slice(0, 12)}...</td>
                    <td className="py-2.5 pr-4">{tr.operation}</td>
                    <td className="py-2.5 pr-4">{tr.model_name}</td>
                    <td className="py-2.5 pr-4">{tr.status}</td>
                    <td className="py-2.5 pr-4">{tr.sync_status}</td>
                    <td className="py-2.5 pr-4">{tr.total_latency_ms} ms</td>
                    <td className="py-2.5">{tr.total_tokens}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
