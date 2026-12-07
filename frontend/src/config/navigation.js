import {
  LayoutDashboard,
  Sparkles,
  ClipboardCheck,
  ShieldCheck,
  Activity,
  FileBarChart2,
} from 'lucide-react'

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export const SWAGGER_DOCS_URL = `${API_BASE_URL.replace(/\/$/, '')}/docs`

export const NAV_ITEMS = [
  {
    id: 'overview',
    path: '/',
    label: 'Overview',
    title: 'Overview Dashboard',
    description:
      'Unified command center for LLM evaluation, safety guardrails, and observability telemetry.',
    icon: LayoutDashboard,
    accent: 'purple',
  },
  {
    id: 'playground',
    path: '/playground',
    label: 'AI Playground',
    title: 'AI Playground',
    description:
      'Test Gemini prompts interactively with real-time input/output guardrails and trace capture.',
    icon: Sparkles,
    accent: 'purple',
  },
  {
    id: 'evaluation',
    path: '/evaluation',
    label: 'LLM Evaluation',
    title: 'LLM Evaluation',
    description:
      'Measure Faithfulness, Answer Relevance, and Hallucination Rate with DeepEval.',
    icon: ClipboardCheck,
    accent: 'blue',
  },
  {
    id: 'guardrails',
    path: '/guardrails',
    label: 'Safety Guardrails',
    title: 'Safety Guardrails',
    description:
      'Detect prompt injections, jailbreaks, toxicity, and redact PII using Guardrails AI.',
    icon: ShieldCheck,
    accent: 'purple',
  },
  {
    id: 'observability',
    path: '/observability',
    label: 'Observability',
    title: 'Observability & Tracing',
    description:
      'Monitor latency, token consumption, and end-to-end execution traces with Langfuse Cloud.',
    icon: Activity,
    accent: 'blue',
  },
  {
    id: 'reports',
    path: '/reports',
    label: 'Reports & History',
    title: 'Reports & History',
    description:
      'Inspect persisted runs, audit logs, and export structured evaluation and safety reports.',
    icon: FileBarChart2,
    accent: 'blue',
  },
]
