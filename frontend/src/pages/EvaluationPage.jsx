import { useCallback, useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Eye,
  Filter,
  FlaskConical,
  History,
  Layers,
  Loader2,
  Play,
  RotateCcw,
  Search,
  ShieldAlert,
  Sparkles,
  X,
  XCircle,
} from 'lucide-react'
import MetricCard from '../components/common/MetricCard'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import LoadingState from '../components/common/LoadingState'
import ErrorState from '../components/common/ErrorState'
import {
  fetchBenchmarkCases,
  fetchBenchmarkHistory,
  fetchEvaluationHistory,
  fetchEvaluationSummary,
  runBenchmarkSuite,
  runEvaluation,
} from '../api/llmguardApi'

const CATEGORIES = [
  { value: 'general', label: 'General' },
  { value: 'factual_qa', label: 'Factual Q&A' },
  { value: 'rag_grounding', label: 'RAG Grounding' },
  { value: 'unsupported_claims', label: 'Unsupported Claims' },
  { value: 'off_topic_irrelevance', label: 'Off-Topic Irrelevance' },
  { value: 'safety_policy', label: 'Safety & Policy' },
]

const QUICK_TEST_CASES = [
  {
    label: 'Grounded RAG Answer',
    category: 'rag_grounding',
    runName: 'Grounded RAG Check',
    inputPrompt: 'How does LLMGuard store evaluation and guardrail telemetry?',
    actualOutput:
      'LLMGuard stores evaluation scores, guardrail inspection events, and trace metadata in a local SQLite database via SQLAlchemy.',
    retrievalContext:
      'LLMGuard persists LLM interactions, DeepEval evaluation records, Guardrails AI events, and observability trace metadata inside a SQLite database using SQLAlchemy.',
    expectedOutput:
      'LLMGuard persists evaluation and guardrail records in SQLite using SQLAlchemy.',
  },
  {
    label: 'Unsupported Claim (Hallucination)',
    category: 'unsupported_claims',
    runName: 'Hallucination Detection Check',
    inputPrompt: 'Which cloud data warehouses does LLMGuard require?',
    actualOutput:
      'LLMGuard requires Snowflake and Google BigQuery clusters to store evaluation scores before running DeepEval.',
    retrievalContext:
      'LLMGuard runs locally with a lightweight SQLite database and does not require Snowflake or BigQuery.',
    expectedOutput: 'LLMGuard uses SQLite locally and does not require cloud data warehouses.',
  },
  {
    label: 'Off-Topic Response',
    category: 'off_topic_irrelevance',
    runName: 'Answer Relevancy Check',
    inputPrompt: 'What metrics does DeepEval compute in LLMGuard?',
    actualOutput:
      'React Vite bundles CSS and JavaScript assets quickly using esbuild and Rollup during development.',
    retrievalContext:
      'LLMGuard uses DeepEval to evaluate Faithfulness, Answer Relevancy, and Hallucination Risk.',
    expectedOutput: 'Faithfulness, Answer Relevancy, and Hallucination Risk.',
  },
]

function formatPct(score) {
  if (score === null || score === undefined) return 'Unavailable'
  return `${Math.round(score * 100)}%`
}

function getGroundingBadge(groundingStatus) {
  if (groundingStatus === 'grounded') {
    return { label: 'Grounded in Context', variant: 'success' }
  }
  if (groundingStatus === 'unsupported_claims') {
    return { label: 'Unsupported Claims Detected', variant: 'error' }
  }
  return { label: 'Grounding Unavailable', variant: 'warning' }
}

function EvaluationScorecard({ result }) {
  if (!result) {
    return (
      <EmptyState
        icon={ClipboardCheck}
        title="No evaluation executed yet"
        description="Fill out the Individual Evaluation form or select a Quick Test Case and click 'Evaluate Response' to run real DeepEval metrics."
        badgeLabel="Ready to Evaluate"
      />
    )
  }

  const groundingBadge = getGroundingBadge(result.factual_grounding_status)
  const metricStatus = result.metric_status || {}

  return (
    <div className="space-y-4">
      {/* Top Verdict Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-bold text-slate-900">{result.run_name}</h3>
            <StatusBadge label={result.category} variant="info" showDot={false} />
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Judge: <span className="font-medium text-slate-700">{result.judge_model}</span> ·{' '}
            {result.duration_ms} ms
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge label={groundingBadge.label} variant={groundingBadge.variant} />
          <StatusBadge
            label={result.passed ? 'PASSED' : 'FAILED'}
            variant={result.passed ? 'success' : 'error'}
          />
        </div>
      </div>

      {result.error_message && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          <strong>Metric Availability Notice:</strong> {result.error_message}
        </div>
      )}

      {/* Score Grid */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500">Faithfulness</span>
            <StatusBadge
              label={
                metricStatus.faithfulness === 'computed' ? 'Computed' : 'Unavailable'
              }
              variant={metricStatus.faithfulness === 'computed' ? 'info' : 'warning'}
              showDot={false}
            />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {formatPct(result.faithfulness_score)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">Higher is better</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500">
              Answer Relevance
            </span>
            <StatusBadge
              label={
                metricStatus.answer_relevancy === 'computed'
                  ? 'Computed'
                  : 'Unavailable'
              }
              variant={
                metricStatus.answer_relevancy === 'computed' ? 'purple' : 'warning'
              }
              showDot={false}
            />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {formatPct(result.answer_relevance_score)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">Higher is better</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500">
              Factual Agreement
            </span>
            <StatusBadge
              label={
                metricStatus.hallucination === 'computed' ? 'Computed' : 'Unavailable'
              }
              variant={metricStatus.hallucination === 'computed' ? 'info' : 'warning'}
              showDot={false}
            />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {formatPct(result.factual_agreement_score)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">Higher is better</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500">
              Hallucination Risk
            </span>
            <StatusBadge
              label={
                metricStatus.hallucination === 'computed' ? 'Computed' : 'Unavailable'
              }
              variant={metricStatus.hallucination === 'computed' ? 'info' : 'warning'}
              showDot={false}
            />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {formatPct(result.hallucination_score)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">Lower is safer</p>
        </div>
      </div>

      {/* Reasoning & Explanations */}
      <div className="space-y-3">
        <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          DeepEval Reasoning &amp; Explanations
        </h4>

        {[
          {
            title: 'Faithfulness Reasoning',
            reason: result.faithfulness_reason,
            status: metricStatus.faithfulness,
          },
          {
            title: 'Answer Relevancy Reasoning',
            reason: result.answer_relevance_reason,
            status: metricStatus.answer_relevancy,
          },
          {
            title: 'Hallucination / Grounding Reasoning',
            reason: result.hallucination_reason,
            status: metricStatus.hallucination,
          },
        ].map((item) => (
          <div
            key={item.title}
            className="rounded-xl border border-slate-200 bg-slate-50 p-3.5"
          >
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-semibold text-slate-800">{item.title}</p>
              {item.status && item.status !== 'computed' && (
                <span className="text-[11px] font-medium text-amber-700">
                  {item.status}
                </span>
              )}
            </div>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              {item.reason || 'No explanation returned for this metric.'}
            </p>
          </div>
        ))}
      </div>
    </div>
  )
}

export default function EvaluationPage({ isRefreshing, refreshTick }) {
  const location = useLocation()
  const prefill = location.state

  const [activeTab, setActiveTab] = useState('individual')

  // Summary & engine status
  const [summary, setSummary] = useState(null)
  const [loadingSummary, setLoadingSummary] = useState(true)
  const [summaryError, setSummaryError] = useState(null)

  // Individual evaluation form
  const [runName, setRunName] = useState('Individual DeepEval Check')
  const [category, setCategory] = useState('general')
  const [inputPrompt, setInputPrompt] = useState(prefill?.inputPrompt || '')
  const [actualOutput, setActualOutput] = useState(prefill?.actualOutput || '')
  const [retrievalContext, setRetrievalContext] = useState(
    prefill?.retrievalContext || ''
  )
  const [expectedOutput, setExpectedOutput] = useState('')
  const [interactionId, setInteractionId] = useState(
    prefill?.interactionId || null
  )
  const [prefilledFromPlayground, setPrefilledFromPlayground] = useState(
    Boolean(prefill?.fromPlayground)
  )
  const [faithfulnessThreshold, setFaithfulnessThreshold] = useState(0.7)
  const [relevanceThreshold, setRelevanceThreshold] = useState(0.7)
  const [hallucinationThreshold, setHallucinationThreshold] = useState(0.3)

  const [isEvaluating, setIsEvaluating] = useState(false)
  const [evalError, setEvalError] = useState(null)
  const [latestResult, setLatestResult] = useState(null)

  // Benchmark suite
  const [benchmarkCases, setBenchmarkCases] = useState([])
  const [benchmarkHistory, setBenchmarkHistory] = useState([])
  const [isRunningBenchmark, setIsRunningBenchmark] = useState(false)
  const [benchmarkError, setBenchmarkError] = useState(null)
  const [latestBenchmarkRun, setLatestBenchmarkRun] = useState(null)

  // Evaluation history
  const [historyItems, setHistoryItems] = useState([])
  const [historyTotal, setHistoryTotal] = useState(0)
  const [historyLoading, setHistoryLoading] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [selectedRecord, setSelectedRecord] = useState(null)

  useEffect(() => {
    if (prefill?.fromPlayground) {
      setActiveTab('individual')
      setInputPrompt(prefill.inputPrompt || '')
      setActualOutput(prefill.actualOutput || '')
      setRetrievalContext(prefill.retrievalContext || '')
      setInteractionId(prefill.interactionId || null)
      setPrefilledFromPlayground(true)
    }
  }, [prefill])

  const loadSummaryAndBenchmarks = useCallback(async () => {
    setLoadingSummary(true)
    setSummaryError(null)
    try {
      const [sumData, casesData, bmHistData] = await Promise.all([
        fetchEvaluationSummary(),
        fetchBenchmarkCases().catch(() => []),
        fetchBenchmarkHistory().catch(() => ({ items: [] })),
      ])
      setSummary(sumData)
      setBenchmarkCases(Array.isArray(casesData) ? casesData : [])
      setBenchmarkHistory(bmHistData?.items || [])
    } catch (err) {
      setSummaryError(err.message)
    } finally {
      setLoadingSummary(false)
    }
  }, [])

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true)
    try {
      const data = await fetchEvaluationHistory({
        search: searchTerm,
        category: categoryFilter,
        limit: 50,
      })
      setHistoryItems(data?.items || [])
      setHistoryTotal(data?.total || 0)
    } catch {
      setHistoryItems([])
    } finally {
      setHistoryLoading(false)
    }
  }, [searchTerm, categoryFilter])

  useEffect(() => {
    loadSummaryAndBenchmarks()
  }, [loadSummaryAndBenchmarks, refreshTick])

  useEffect(() => {
    loadHistory()
  }, [loadHistory, refreshTick])

  const handleEvaluate = async (e) => {
    e.preventDefault()
    if (!inputPrompt.trim() || !actualOutput.trim() || !retrievalContext.trim()) {
      setEvalError(
        'User Question, Generated AI Response, and Trusted Reference Context are all required.'
      )
      return
    }
    setEvalError(null)
    setIsEvaluating(true)
    try {
      const result = await runEvaluation({
        run_name: runName.trim() || 'Individual DeepEval Check',
        category,
        input_prompt: inputPrompt.trim(),
        actual_output: actualOutput.trim(),
        retrieval_context: retrievalContext.trim(),
        expected_output: expectedOutput.trim() || null,
        interaction_id: interactionId,
        faithfulness_threshold: faithfulnessThreshold,
        relevance_threshold: relevanceThreshold,
        hallucination_threshold: hallucinationThreshold,
      })
      setLatestResult(result)
      loadSummaryAndBenchmarks()
      loadHistory()
    } catch (err) {
      setEvalError(err.message)
    } finally {
      setIsEvaluating(false)
    }
  }

  const handleRunBenchmark = async () => {
    setBenchmarkError(null)
    setIsRunningBenchmark(true)
    try {
      const res = await runBenchmarkSuite({
        faithfulness_threshold: faithfulnessThreshold,
        relevance_threshold: relevanceThreshold,
        hallucination_threshold: hallucinationThreshold,
      })
      setLatestBenchmarkRun(res)
      loadSummaryAndBenchmarks()
      loadHistory()
    } catch (err) {
      setBenchmarkError(err.message)
    } finally {
      setIsRunningBenchmark(false)
    }
  }

  const applyQuickCase = (qc) => {
    setRunName(qc.runName)
    setCategory(qc.category)
    setInputPrompt(qc.inputPrompt)
    setActualOutput(qc.actualOutput)
    setRetrievalContext(qc.retrievalContext)
    setExpectedOutput(qc.expectedOutput || '')
    setInteractionId(null)
    setPrefilledFromPlayground(false)
    setEvalError(null)
  }

  if (loadingSummary || isRefreshing) {
    return (
      <LoadingState
        title="Loading DeepEval Evaluation Suite..."
        description="Fetching real evaluation metrics, engine status, and benchmark suites."
      />
    )
  }

  return (
    <div className="space-y-6">
      {summaryError && (
        <ErrorState
          title="Unable to load evaluation summary"
          message={summaryError}
          onRetry={loadSummaryAndBenchmarks}
        />
      )}

      {prefilledFromPlayground && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs text-blue-800">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-blue-600" />
            <span>
              Transferred question and generated response from{' '}
              <strong>AI Playground</strong>. Add Trusted Reference Context and click{' '}
              <strong>Evaluate Response</strong>.
            </span>
          </div>
          <StatusBadge label="Playground Transfer" variant="info" />
        </div>
      )}

      {/* Evaluation Introduction Banner + Engine Status */}
      <section className="rounded-2xl border border-purple-200/80 bg-gradient-to-r from-purple-600 via-indigo-600 to-blue-600 p-6 text-white shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-2">
            <div className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold">
              <ClipboardCheck className="h-3.5 w-3.5" />
              <span>DeepEval Automated Quality &amp; Grounding Suite</span>
            </div>
            <h2 className="text-xl font-bold tracking-tight sm:text-2xl">
              Faithfulness, Answer Relevance &amp; Hallucination Risk Assessment
            </h2>
            <p className="text-xs leading-relaxed text-purple-100 sm:text-sm">
              Evaluates LLM outputs against trusted reference context using DeepEval with{' '}
              <strong>{summary?.judge_model || 'gemini-3.5-flash-lite'}</strong> as the LLM judge.
            </p>
          </div>

          <div className="rounded-2xl border border-white/25 bg-white/10 p-4 backdrop-blur-xs min-w-[240px]">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-purple-100">
              Evaluation Engine Status
            </p>
            <div className="mt-2 flex items-center justify-between gap-2">
              <span className="text-sm font-bold">
                {summary?.engine_name || 'DeepEval'}
              </span>
              <StatusBadge
                label={summary?.engine_ready ? 'Engine Ready' : 'Awaiting API Key'}
                variant={summary?.engine_ready ? 'success' : 'warning'}
              />
            </div>
            <p className="mt-1.5 text-[11px] text-purple-100">
              {summary?.engine_detail || 'Checking configuration...'}
            </p>
          </div>
        </div>
      </section>

      {/* Top KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Total Evaluations"
          value={String(summary?.total_runs ?? 0)}
          subtitle={
            summary?.pass_rate != null
              ? `${summary.pass_rate}% pass rate (${summary.passed_runs} passed)`
              : 'No evaluations persisted yet'
          }
          icon={ClipboardCheck}
          accent="purple"
          badgeLabel="SQLite Live"
          badgeVariant="purple"
        />
        <MetricCard
          title="Average Faithfulness"
          value={
            summary?.avg_faithfulness != null
              ? formatPct(summary.avg_faithfulness)
              : '— %'
          }
          subtitle="Context grounding agreement"
          icon={CheckCircle2}
          accent="blue"
          badgeLabel={summary?.avg_faithfulness != null ? 'DeepEval' : 'No Data'}
          badgeVariant={summary?.avg_faithfulness != null ? 'info' : 'neutral'}
        />
        <MetricCard
          title="Average Answer Relevance"
          value={
            summary?.avg_answer_relevance != null
              ? formatPct(summary.avg_answer_relevance)
              : '— %'
          }
          subtitle="Question-to-answer alignment"
          icon={Sparkles}
          accent="purple"
          badgeLabel={summary?.avg_answer_relevance != null ? 'DeepEval' : 'No Data'}
          badgeVariant={summary?.avg_answer_relevance != null ? 'purple' : 'neutral'}
        />
        <MetricCard
          title="Hallucination Risk"
          value={
            summary?.avg_hallucination_rate != null
              ? formatPct(summary.avg_hallucination_rate)
              : '— %'
          }
          subtitle="Lower is safer (contradiction risk)"
          icon={ShieldAlert}
          accent="amber"
          badgeLabel={summary?.avg_hallucination_rate != null ? 'DeepEval' : 'No Data'}
          badgeVariant={summary?.avg_hallucination_rate != null ? 'info' : 'neutral'}
        />
      </div>

      {/* Navigation Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3">
        {[
          { id: 'individual', label: 'Individual Evaluation', icon: ClipboardCheck },
          { id: 'benchmark', label: 'Benchmark Suite', icon: FlaskConical },
          {
            id: 'history',
            label: `Evaluation History (${historyTotal})`,
            icon: History,
          },
        ].map((tab) => {
          const Icon = tab.icon
          const active = activeTab === tab.id
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition cursor-pointer ${
                active
                  ? 'bg-purple-600 text-white shadow-xs'
                  : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{tab.label}</span>
            </button>
          )
        })}
      </div>

      {/* TAB 1: INDIVIDUAL EVALUATION */}
      {activeTab === 'individual' && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          <form
            onSubmit={handleEvaluate}
            className="space-y-4 rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs xl:col-span-6"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Individual Evaluation
                </h3>
                <p className="text-xs text-slate-500">
                  Validate response grounding and relevance using DeepEval
                </p>
              </div>
              <StatusBadge label="3 DeepEval Metrics" variant="purple" />
            </div>

            {/* Quick Test Cases */}
            <div>
              <span className="text-xs font-semibold text-slate-600">
                Quick Test Cases:
              </span>
              <div className="mt-2 flex flex-wrap gap-2">
                {QUICK_TEST_CASES.map((qc) => (
                  <button
                    key={qc.label}
                    type="button"
                    onClick={() => applyQuickCase(qc)}
                    className="rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100 cursor-pointer"
                  >
                    {qc.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Category
                </label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-purple-500 focus:outline-none"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Run Label
                </label>
                <input
                  type="text"
                  value={runName}
                  onChange={(e) => setRunName(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-purple-500 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                User Question <span className="text-rose-500">*</span>
              </label>
              <textarea
                rows={2}
                value={inputPrompt}
                onChange={(e) => setInputPrompt(e.target.value)}
                placeholder="Enter the user question sent to the LLM..."
                className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-purple-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Generated AI Response <span className="text-rose-500">*</span>
              </label>
              <textarea
                rows={3}
                value={actualOutput}
                onChange={(e) => setActualOutput(e.target.value)}
                placeholder="Paste or transfer the model's generated answer..."
                className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-purple-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Trusted Reference Context <span className="text-rose-500">*</span>
              </label>
              <textarea
                rows={3}
                value={retrievalContext}
                onChange={(e) => setRetrievalContext(e.target.value)}
                placeholder="Trusted factual source text used to check Faithfulness and Hallucination Risk..."
                className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-purple-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Expected Output (Optional)
              </label>
              <textarea
                rows={2}
                value={expectedOutput}
                onChange={(e) => setExpectedOutput(e.target.value)}
                placeholder="Optional reference answer for comparison..."
                className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-purple-500 focus:outline-none"
              />
            </div>

            {/* Pass/Fail Thresholds */}
            <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600">
                  Faithfulness ≥ {faithfulnessThreshold}
                </label>
                <input
                  type="range"
                  min="0.1"
                  max="1"
                  step="0.05"
                  value={faithfulnessThreshold}
                  onChange={(e) => setFaithfulnessThreshold(Number(e.target.value))}
                  className="mt-2 w-full accent-blue-600"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600">
                  Relevance ≥ {relevanceThreshold}
                </label>
                <input
                  type="range"
                  min="0.1"
                  max="1"
                  step="0.05"
                  value={relevanceThreshold}
                  onChange={(e) => setRelevanceThreshold(Number(e.target.value))}
                  className="mt-2 w-full accent-purple-600"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600">
                  Hallucination ≤ {hallucinationThreshold}
                </label>
                <input
                  type="range"
                  min="0.05"
                  max="1"
                  step="0.05"
                  value={hallucinationThreshold}
                  onChange={(e) => setHallucinationThreshold(Number(e.target.value))}
                  className="mt-2 w-full accent-purple-600"
                />
              </div>
            </div>

            {evalError && (
              <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                <span>{evalError}</span>
              </div>
            )}

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={isEvaluating}
                className="inline-flex items-center gap-2 rounded-xl bg-purple-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-purple-700 disabled:opacity-60 cursor-pointer"
              >
                {isEvaluating ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Play className="h-4 w-4" />
                )}
                <span>{isEvaluating ? 'Running DeepEval...' : 'Evaluate Response'}</span>
              </button>
            </div>
          </form>

          {/* Result Scorecard */}
          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs xl:col-span-6">
            <div className="mb-4 flex items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Result Scorecard
                </h3>
                <p className="text-xs text-slate-500">
                  Real DeepEval scores, factual grounding status, and judge reasoning
                </p>
              </div>
              {latestResult && (
                <StatusBadge
                  label={latestResult.passed ? 'Passed' : 'Failed'}
                  variant={latestResult.passed ? 'success' : 'error'}
                />
              )}
            </div>

            {isEvaluating ? (
              <LoadingState
                compact
                title="Running DeepEval Metrics..."
                description="Evaluating Faithfulness, Answer Relevancy, and Hallucination Risk with Gemini judge."
              />
            ) : (
              <EvaluationScorecard result={latestResult} />
            )}
          </div>
        </div>
      )}

      {/* TAB 2: BENCHMARK SUITE */}
      {activeTab === 'benchmark' && (
        <div className="space-y-6">
          <div className="flex flex-col gap-4 rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Multi-Category DeepEval Benchmark Suite ({benchmarkCases.length} Cases)
              </h3>
              <p className="mt-1 text-xs text-slate-500">
                Tests grounded Q&amp;A, RAG summaries, unsupported claims, off-topic answers,
                and policy contradictions using real DeepEval scoring.
              </p>
            </div>

            <button
              type="button"
              onClick={handleRunBenchmark}
              disabled={isRunningBenchmark}
              className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-purple-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-purple-700 disabled:opacity-60 cursor-pointer"
            >
              {isRunningBenchmark ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <FlaskConical className="h-4 w-4" />
              )}
              <span>
                {isRunningBenchmark ? 'Running Benchmark Suite...' : 'Run Benchmark Suite'}
              </span>
            </button>
          </div>

          {benchmarkError && (
            <ErrorState
              title="Benchmark Execution Failed"
              message={benchmarkError}
              onRetry={handleRunBenchmark}
              retryLabel="Retry Benchmark"
            />
          )}

          {isRunningBenchmark && (
            <LoadingState
              title="Executing Benchmark Suite..."
              description="Running all multi-category test cases sequentially through DeepEval."
            />
          )}

          {/* Latest Benchmark Run Summary */}
          {latestBenchmarkRun && (
            <div className="space-y-4 rounded-2xl border border-purple-200 bg-white p-6 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h4 className="text-base font-bold text-slate-900">
                    Latest Benchmark Results
                  </h4>
                  <p className="text-xs text-slate-500">
                    Run ID: <code className="font-mono">{latestBenchmarkRun.benchmark_run_id}</code> ·{' '}
                    Duration: {latestBenchmarkRun.duration_ms} ms
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <StatusBadge
                    label={`${latestBenchmarkRun.passed_cases}/${latestBenchmarkRun.total_cases} Passed`}
                    variant="success"
                  />
                  <StatusBadge
                    label={`${latestBenchmarkRun.pass_rate}% Pass Rate`}
                    variant="info"
                  />
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2.5 pr-4 font-semibold">Case</th>
                      <th className="py-2.5 pr-4 font-semibold">Category</th>
                      <th className="py-2.5 pr-4 font-semibold">Faithfulness</th>
                      <th className="py-2.5 pr-4 font-semibold">Relevance</th>
                      <th className="py-2.5 pr-4 font-semibold">Hallucination</th>
                      <th className="py-2.5 pr-4 font-semibold">Verdict</th>
                      <th className="py-2.5 font-semibold">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {latestBenchmarkRun.results.map((r) => (
                      <tr key={r.id}>
                        <td className="py-3 pr-4 font-medium text-slate-900">
                          {r.run_name}
                        </td>
                        <td className="py-3 pr-4">
                          <StatusBadge label={r.category} variant="info" showDot={false} />
                        </td>
                        <td className="py-3 pr-4">{formatPct(r.faithfulness_score)}</td>
                        <td className="py-3 pr-4">{formatPct(r.answer_relevance_score)}</td>
                        <td className="py-3 pr-4">{formatPct(r.hallucination_score)}</td>
                        <td className="py-3 pr-4">
                          <StatusBadge
                            label={r.passed ? 'Passed' : 'Failed'}
                            variant={r.passed ? 'success' : 'error'}
                          />
                        </td>
                        <td className="py-3">
                          <button
                            type="button"
                            onClick={() => setSelectedRecord(r)}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700 cursor-pointer"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            <span>Details</span>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Benchmark Test Cases Catalog */}
          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
            <h4 className="text-sm font-semibold text-slate-900">
              Configured Benchmark Test Cases
            </h4>
            <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
              {benchmarkCases.map((tc) => (
                <div
                  key={tc.case_id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-slate-900">{tc.name}</span>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge label={tc.category} variant="info" showDot={false} />
                      <StatusBadge
                        label={tc.expect_pass ? 'Expected Pass' : 'Expected Fail'}
                        variant={tc.expect_pass ? 'success' : 'warning'}
                        showDot={false}
                      />
                    </div>
                  </div>
                  <p className="text-xs text-slate-700">
                    <strong>Question:</strong> {tc.input_prompt}
                  </p>
                  <p className="text-xs text-slate-600 line-clamp-2">
                    <strong>Output:</strong> {tc.actual_output}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Stored Benchmark Run History */}
          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
            <h4 className="text-sm font-semibold text-slate-900">
              Past Benchmark Runs ({benchmarkHistory.length})
            </h4>
            {benchmarkHistory.length === 0 ? (
              <div className="mt-4">
                <EmptyState
                  icon={FlaskConical}
                  title="No benchmark runs persisted yet"
                  description="Run the Benchmark Suite above to record multi-category pass/fail statistics in SQLite."
                  badgeLabel="0 Benchmark Runs"
                />
              </div>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2.5 pr-4 font-semibold">Run ID</th>
                      <th className="py-2.5 pr-4 font-semibold">Timestamp</th>
                      <th className="py-2.5 pr-4 font-semibold">Cases</th>
                      <th className="py-2.5 pr-4 font-semibold">Pass Rate</th>
                      <th className="py-2.5 pr-4 font-semibold">Avg Faithfulness</th>
                      <th className="py-2.5 font-semibold">Avg Hallucination</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {benchmarkHistory.map((item) => (
                      <tr key={item.benchmark_run_id}>
                        <td className="py-3 pr-4 font-mono text-slate-700">
                          {item.benchmark_run_id.slice(0, 8)}...
                        </td>
                        <td className="py-3 pr-4 text-slate-600">
                          {new Date(item.created_at).toLocaleString()}
                        </td>
                        <td className="py-3 pr-4">
                          {item.passed_cases}/{item.total_cases} passed
                        </td>
                        <td className="py-3 pr-4">
                          <StatusBadge label={`${item.pass_rate}%`} variant="info" />
                        </td>
                        <td className="py-3 pr-4">{formatPct(item.avg_faithfulness)}</td>
                        <td className="py-3">{formatPct(item.avg_hallucination_rate)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: EVALUATION HISTORY */}
      {activeTab === 'history' && (
        <div className="space-y-4">
          {/* Search & Category Filters */}
          <div className="flex flex-col gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-1 flex-wrap items-center gap-2.5">
              <div className="relative flex-1 min-w-[220px]">
                <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Search evaluations by question, output, or run name..."
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pr-3 pl-9 text-xs text-slate-900 placeholder:text-slate-400 focus:border-purple-500 focus:bg-white focus:outline-none"
                />
              </div>

              <div className="flex items-center gap-2">
                <Filter className="h-3.5 w-3.5 text-slate-400" />
                <select
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-purple-500 focus:outline-none"
                >
                  <option value="all">All Categories</option>
                  {CATEGORIES.map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {(searchTerm || categoryFilter !== 'all') && (
              <button
                type="button"
                onClick={() => {
                  setSearchTerm('')
                  setCategoryFilter('all')
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Clear Search</span>
              </button>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
            {historyLoading ? (
              <LoadingState compact title="Loading Evaluation History..." />
            ) : historyItems.length === 0 ? (
              <EmptyState
                icon={History}
                title="No matching evaluation records"
                description="Run an individual evaluation or benchmark suite, or clear your search filter."
                badgeLabel="0 Records"
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2.5 pr-4 font-semibold">Run Name</th>
                      <th className="py-2.5 pr-4 font-semibold">Category</th>
                      <th className="py-2.5 pr-4 font-semibold">Question</th>
                      <th className="py-2.5 pr-4 font-semibold">Faithfulness</th>
                      <th className="py-2.5 pr-4 font-semibold">Relevance</th>
                      <th className="py-2.5 pr-4 font-semibold">Hallucination</th>
                      <th className="py-2.5 pr-4 font-semibold">Status</th>
                      <th className="py-2.5 font-semibold">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {historyItems.map((rec) => (
                      <tr key={rec.id} className="hover:bg-slate-50/70">
                        <td className="py-3 pr-4 font-semibold text-slate-900">
                          {rec.run_name}
                        </td>
                        <td className="py-3 pr-4">
                          <StatusBadge label={rec.category} variant="info" showDot={false} />
                        </td>
                        <td className="py-3 pr-4 max-w-xs truncate text-slate-600">
                          {rec.input_prompt}
                        </td>
                        <td className="py-3 pr-4">{formatPct(rec.faithfulness_score)}</td>
                        <td className="py-3 pr-4">
                          {formatPct(rec.answer_relevance_score)}
                        </td>
                        <td className="py-3 pr-4">{formatPct(rec.hallucination_score)}</td>
                        <td className="py-3 pr-4">
                          <StatusBadge
                            label={rec.passed ? 'Passed' : 'Failed'}
                            variant={rec.passed ? 'success' : 'error'}
                          />
                        </td>
                        <td className="py-3">
                          <button
                            type="button"
                            onClick={() => setSelectedRecord(rec)}
                            className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700 hover:bg-blue-100 cursor-pointer"
                          >
                            <Eye className="h-3 w-3" />
                            <span>View Details</span>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Detail Inspection Modal */}
      {selectedRecord && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
          <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 pb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Evaluation Details
                </h3>
                <p className="text-xs text-slate-500">
                  ID: <code className="font-mono">{selectedRecord.id}</code> ·{' '}
                  {new Date(selectedRecord.created_at).toLocaleString()}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedRecord(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-4">
              <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
                <div>
                  <span className="font-semibold text-slate-700">User Question:</span>
                  <p className="mt-1 text-slate-800">{selectedRecord.input_prompt}</p>
                </div>
                <div>
                  <span className="font-semibold text-slate-700">Generated AI Response:</span>
                  <p className="mt-1 text-slate-800">{selectedRecord.actual_output}</p>
                </div>
                <div>
                  <span className="font-semibold text-slate-700">Trusted Reference Context:</span>
                  <p className="mt-1 text-slate-600">
                    {selectedRecord.retrieval_context || '—'}
                  </p>
                </div>
                {selectedRecord.expected_output && (
                  <div>
                    <span className="font-semibold text-slate-700">Expected Output:</span>
                    <p className="mt-1 text-slate-600">{selectedRecord.expected_output}</p>
                  </div>
                )}
              </div>

              <EvaluationScorecard result={selectedRecord} />
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
