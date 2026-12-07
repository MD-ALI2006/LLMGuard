import { useEffect, useState, useRef, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  Bot,
  Check,
  ClipboardCheck,
  Clock,
  Copy,
  Database,
  Hash,
  Loader2,
  Send,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  User,
} from 'lucide-react'
import StatusBadge from '../components/common/StatusBadge'
import {
  fetchAvailableModels,
  fetchChatHistory,
  sendChatMessage,
} from '../api/llmguardApi'

const DEFAULT_MODELS = [
  'gemini-3.5-flash-lite',
  'gemini-3.5-flash',
  'gemini-3.6-flash',
  'gemini-2.5-pro',
]

function createSessionId() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID()
  }
  return `sess-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

export default function PlaygroundPage({ isRefreshing, refreshTick, backendHealth }) {
  const navigate = useNavigate()
  const messagesEndRef = useRef(null)

  const [sessionId, setSessionId] = useState(() => createSessionId())
  const [models, setModels] = useState(DEFAULT_MODELS)
  const [model, setModel] = useState('gemini-3.5-flash-lite')
  const [systemPrompt, setSystemPrompt] = useState(
    'You are a helpful, accurate enterprise AI assistant.'
  )
  const [context, setContext] = useState('')
  const [temperature, setTemperature] = useState(0.3)
  const [maxTokens, setMaxTokens] = useState(1024)
  const [showConfig, setShowConfig] = useState(true)

  const [inputText, setInputText] = useState('')
  const [messages, setMessages] = useState([])
  const [isSending, setIsSending] = useState(false)
  const [validationError, setValidationError] = useState(null)
  const [copiedId, setCopiedId] = useState(null)

  const [recentHistory, setRecentHistory] = useState([])
  const [historyLoading, setHistoryLoading] = useState(false)

  const loadModelsAndHistory = useCallback(async () => {
    setHistoryLoading(true)
    try {
      const [modelsData, historyData] = await Promise.all([
        fetchAvailableModels().catch(() => DEFAULT_MODELS),
        fetchChatHistory({ limit: 8 }).catch(() => ({ items: [] })),
      ])
      if (Array.isArray(modelsData) && modelsData.length > 0) {
        setModels(modelsData)
        setModel((prev) => (modelsData.includes(prev) ? prev : modelsData[0]))
      }
      setRecentHistory(historyData?.items || [])
    } finally {
      setHistoryLoading(false)
    }
  }, [])

  useEffect(() => {
    loadModelsAndHistory()
  }, [loadModelsAndHistory, refreshTick])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isSending])

  const geminiStatus = backendHealth?.data?.subsystems?.gemini

  const handleClearConversation = () => {
    setMessages([])
    setSessionId(createSessionId())
    setValidationError(null)
  }

  const handleCopy = async (id, text) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedId(id)
      setTimeout(() => {
        setCopiedId((current) => (current === id ? null : current))
      }, 2000)
    } catch {
      // Fallback if clipboard permission is unavailable
      setCopiedId(null)
    }
  }

  const handleEvaluateInDeepEval = (assistantMsg) => {
    navigate('/evaluation', {
      state: {
        fromPlayground: true,
        interactionId: assistantMsg.requestId,
        inputPrompt: assistantMsg.userPrompt,
        actualOutput: assistantMsg.content,
        retrievalContext: assistantMsg.context || context || '',
      },
    })
  }

  const handleSend = async (e) => {
    if (e) e.preventDefault()
    const trimmed = inputText.trim()
    if (!trimmed) {
      setValidationError('Please enter a message before sending.')
      return
    }
    if (isSending) return

    setValidationError(null)
    const userMsgId = `user-${Date.now()}`
    const conversationHistory = messages
      .filter((m) => m.role === 'user' || (m.role === 'assistant' && !m.isError))
      .map((m) => ({ role: m.role, content: m.content }))

    setMessages((prev) => [
      ...prev,
      {
        id: userMsgId,
        role: 'user',
        content: trimmed,
        timestamp: new Date().toLocaleTimeString(),
      },
    ])
    setInputText('')
    setIsSending(true)

    try {
      const data = await sendChatMessage({
        prompt: trimmed,
        session_id: sessionId,
        history: conversationHistory,
        model,
        system_prompt: systemPrompt.trim() || null,
        context: context.trim() || null,
        temperature,
        max_tokens: maxTokens,
      })

      const isBlocked =
        data.status === 'blocked_input' || data.status === 'blocked_output'
      setMessages((prev) => [
        ...prev,
        {
          id: data.id,
          requestId: data.id,
          role: 'assistant',
          content: isBlocked
            ? data.error_message || 'Request blocked by Guardrails AI safety policy.'
            : data.final_response || data.response || '',
          userPrompt: trimmed,
          context: context.trim() || '',
          modelName: data.model_name,
          latencyMs: data.latency_ms,
          promptTokens: data.prompt_tokens,
          completionTokens: data.completion_tokens,
          totalTokens: data.total_tokens,
          traceId: data.trace_id,
          inputVerified: data.input_guardrail_passed,
          outputVerified: data.output_guardrail_passed,
          guardrailSummary: data.guardrail_summary,
          generationStatus: data.status,
          timestamp: new Date(data.created_at).toLocaleTimeString(),
          isError: isBlocked,
          isBlocked,
        },
      ])
      loadModelsAndHistory()
    } catch (err) {
      const errDetail = err.payload?.detail
      const requestId =
        typeof errDetail === 'object' ? errDetail?.request_id : null
      const traceId = typeof errDetail === 'object' ? errDetail?.trace_id : null

      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          requestId,
          role: 'assistant',
          content: err.message,
          userPrompt: trimmed,
          modelName: model,
          traceId,
          inputVerified: true,
          generationStatus: 'error',
          timestamp: new Date().toLocaleTimeString(),
          isError: true,
        },
      ])
      loadModelsAndHistory()
    } finally {
      setIsSending(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
      {/* Left: Chat Workspace */}
      <div className="flex flex-col rounded-2xl border border-slate-200/80 bg-white shadow-xs xl:col-span-8">
        {/* Chat Top Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-purple-600 to-blue-600 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-bold text-slate-900">
                  Gemini Multi-Turn Chat
                </h2>
                <StatusBadge label={`Model: ${model}`} variant="purple" />
              </div>
              <p className="text-[11px] text-slate-500">
                Session: <code className="font-mono">{sessionId.slice(0, 8)}...</code>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {geminiStatus && (
              <StatusBadge
                label={
                  geminiStatus.ready
                    ? 'Gemini API Ready'
                    : 'Set GEMINI_API_KEY in .env'
                }
                variant={geminiStatus.ready ? 'success' : 'warning'}
              />
            )}

            <button
              type="button"
              onClick={() => setShowConfig((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer xl:hidden"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              <span>Settings</span>
            </button>

            <button
              type="button"
              onClick={handleClearConversation}
              disabled={messages.length === 0 && !isSending}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
            >
              <Trash2 className="h-3.5 w-3.5 text-slate-500" />
              <span>Clear Conversation</span>
            </button>
          </div>
        </div>

        {/* Messages Thread */}
        <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50/70 p-5 min-h-[420px] max-h-[580px]">
          {messages.length === 0 && !isSending ? (
            <div className="flex h-full min-h-[360px] flex-col items-center justify-center text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-purple-200 bg-purple-50 text-purple-600">
                <Bot className="h-6 w-6" />
              </div>
              <h3 className="mt-3 text-sm font-semibold text-slate-900">
                Start a Multi-Turn Conversation with Gemini
              </h3>
              <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">
                Every prompt and response is sent to Google Gemini via FastAPI, persisted in
                SQLite with latency and token telemetry, and ready for one-click DeepEval
                evaluation.
              </p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {[
                  'Explain RAG in 3 concise bullet points.',
                  'What is prompt injection and how do guardrails stop it?',
                ].map((sample) => (
                  <button
                    key={sample}
                    type="button"
                    onClick={() => setInputText(sample)}
                    className="rounded-xl border border-blue-200 bg-white px-3 py-1.5 text-xs font-medium text-blue-700 shadow-2xs hover:bg-blue-50 cursor-pointer"
                  >
                    {sample}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) =>
              msg.role === 'user' ? (
                <div key={msg.id} className="flex justify-end">
                  <div className="max-w-[85%] space-y-1">
                    <div className="flex items-center justify-end gap-1.5 text-[11px] text-slate-500">
                      <span>You</span>
                      <span>·</span>
                      <span>{msg.timestamp}</span>
                      <User className="h-3.5 w-3.5 text-purple-600" />
                    </div>
                    <div className="rounded-2xl rounded-tr-sm bg-gradient-to-r from-purple-600 to-indigo-600 px-4 py-3 text-sm leading-relaxed text-white shadow-xs whitespace-pre-wrap">
                      {msg.content}
                    </div>
                  </div>
                </div>
              ) : (
                <div key={msg.id} className="flex justify-start">
                  <div className="w-full max-w-[92%] space-y-2">
                    <div className="flex items-center justify-between gap-2 text-[11px] text-slate-500">
                      <div className="flex items-center gap-1.5">
                        <Bot
                          className={`h-3.5 w-3.5 ${
                            msg.isError ? 'text-rose-600' : 'text-blue-600'
                          }`}
                        />
                        <span className="font-semibold text-slate-700">
                          {msg.modelName || model}
                        </span>
                        <span>·</span>
                        <span>{msg.timestamp}</span>
                      </div>

                      {!msg.isError && (
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => handleCopy(msg.id, msg.content)}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50 cursor-pointer"
                          >
                            {copiedId === msg.id ? (
                              <>
                                <Check className="h-3 w-3 text-emerald-600" />
                                <span className="text-emerald-700">Copied</span>
                              </>
                            ) : (
                              <>
                                <Copy className="h-3 w-3" />
                                <span>Copy</span>
                              </>
                            )}
                          </button>

                          <button
                            type="button"
                            onClick={() => handleEvaluateInDeepEval(msg)}
                            className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700 hover:bg-blue-100 cursor-pointer"
                          >
                            <ClipboardCheck className="h-3 w-3" />
                            <span>Evaluate in DeepEval</span>
                          </button>
                        </div>
                      )}
                    </div>

                    {/* Response or Blocked/Error Bubble */}
                    {msg.isError ? (
                      <div className="rounded-2xl rounded-tl-sm border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 shadow-2xs">
                        <div className="flex items-start gap-2.5">
                          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                          <div className="space-y-1">
                            <p className="font-semibold">
                              {msg.isBlocked
                                ? 'Blocked by Safety Guardrails'
                                : 'Request Failed'}
                            </p>
                            <p className="text-xs leading-relaxed">{msg.content}</p>
                          </div>
                        </div>
                      </div>
                    ) : (
                      <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-3.5 text-sm leading-relaxed text-slate-800 shadow-2xs whitespace-pre-wrap">
                        {msg.content}
                      </div>
                    )}

                    {/* Required Telemetry Strip Below Each AI Response */}
                    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200/80 bg-white px-3 py-2 text-[11px] text-slate-600">
                      <StatusBadge
                        label={
                          msg.inputVerified
                            ? 'Input: Verified'
                            : 'Input: Blocked'
                        }
                        variant={msg.inputVerified ? 'success' : 'error'}
                      />
                      <StatusBadge
                        label={`Generation: ${
                          msg.isError ? 'Failed' : msg.generationStatus || 'Completed'
                        }`}
                        variant={msg.isError ? 'error' : 'info'}
                      />
                      <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                        <Sparkles className="h-3 w-3 text-purple-600" />
                        {msg.modelName || model}
                      </span>
                      {msg.latencyMs != null && (
                        <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                          <Clock className="h-3 w-3 text-blue-600" />
                          {msg.latencyMs} ms
                        </span>
                      )}
                      {!msg.isError && (
                        <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                          <Hash className="h-3 w-3 text-purple-600" />
                          In: {msg.promptTokens ?? 0} · Out: {msg.completionTokens ?? 0}
                        </span>
                      )}
                      {msg.traceId && (
                        <span
                          className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-600"
                          title={msg.traceId}
                        >
                          Trace: {msg.traceId.slice(0, 8)}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              )
            )
          )}

          {isSending && (
            <div className="flex justify-start">
              <div className="inline-flex items-center gap-2.5 rounded-2xl rounded-tl-sm border border-purple-200 bg-white px-4 py-3 text-xs font-medium text-purple-700 shadow-2xs">
                <Loader2 className="h-4 w-4 animate-spin text-purple-600" />
                <span>Generating response from {model}...</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input Composer */}
        <form
          onSubmit={handleSend}
          className="border-t border-slate-200 bg-white p-4 rounded-b-2xl"
        >
          {validationError && (
            <p className="mb-2 text-xs font-medium text-rose-600">
              {validationError}
            </p>
          )}
          <div className="flex flex-col gap-2.5 sm:flex-row sm:items-end">
            <textarea
              rows={2}
              value={inputText}
              onChange={(e) => {
                setInputText(e.target.value)
                if (validationError) setValidationError(null)
              }}
              onKeyDown={handleKeyDown}
              placeholder="Ask Gemini a question... (Enter to send, Shift+Enter for newline)"
              className="flex-1 resize-none rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-purple-500 focus:bg-white focus:outline-none"
            />
            <button
              type="submit"
              disabled={isSending}
              className="inline-flex h-11 shrink-0 items-center justify-center gap-2 rounded-xl bg-purple-600 px-5 text-sm font-semibold text-white shadow-xs transition hover:bg-purple-700 disabled:opacity-60 cursor-pointer"
            >
              {isSending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
              <span>{isSending ? 'Sending...' : 'Send'}</span>
            </button>
          </div>
        </form>
      </div>

      {/* Right: Context, Model Parameters & Persisted SQLite History */}
      <div
        className={`space-y-6 xl:col-span-4 ${
          showConfig ? 'block' : 'hidden xl:block'
        }`}
      >
        <div className="space-y-4 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="h-4 w-4 text-purple-600" />
              <h3 className="text-sm font-semibold text-slate-900">
                Conversation Context &amp; Model
              </h3>
            </div>
            <ShieldCheck className="h-4 w-4 text-blue-600" />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Gemini Model
            </label>
            <select
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-purple-500 focus:outline-none"
            >
              {models.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Temperature ({temperature})
              </label>
              <input
                type="range"
                min="0"
                max="1.5"
                step="0.1"
                value={temperature}
                onChange={(e) => setTemperature(Number(e.target.value))}
                className="mt-2.5 w-full accent-purple-600"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Max Tokens
              </label>
              <input
                type="number"
                min={64}
                max={8192}
                step={64}
                value={maxTokens}
                onChange={(e) => setMaxTokens(Number(e.target.value))}
                className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-900 focus:border-purple-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">
              System Instruction
            </label>
            <textarea
              rows={2}
              value={systemPrompt}
              onChange={(e) => setSystemPrompt(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-purple-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Grounding / Reference Context (Optional)
            </label>
            <textarea
              rows={3}
              value={context}
              onChange={(e) => setContext(e.target.value)}
              placeholder="Optional reference context passed to Gemini and carried over to DeepEval..."
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-purple-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Persisted SQLite Recent Requests */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Database className="h-4 w-4 text-blue-600" />
              <h3 className="text-sm font-semibold text-slate-900">
                Recent Persisted Requests
              </h3>
            </div>
            <StatusBadge
              label={historyLoading || isRefreshing ? 'Syncing...' : `${recentHistory.length} Shown`}
              variant="info"
            />
          </div>

          <div className="mt-3 space-y-2.5 max-h-[260px] overflow-y-auto">
            {recentHistory.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-4 text-center text-xs text-slate-500">
                No requests saved in SQLite yet. Send a message to record live telemetry.
              </p>
            ) : (
              recentHistory.map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-800 truncate">
                      {item.model_name}
                    </span>
                    <StatusBadge
                      label={item.status}
                      variant={item.status === 'completed' ? 'success' : 'error'}
                    />
                  </div>
                  <p className="mt-1 line-clamp-2 text-slate-600">{item.prompt}</p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
                    <span>{item.latency_ms} ms</span>
                    <span>{item.total_tokens} tokens</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
