import { Link } from 'react-router-dom'
import { ArrowRight, Bot, Eye, ShieldCheck, Sparkles, Truck } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'

const AGENTS = [
  {
    icon: Eye,
    title: 'Image Understanding Agent',
    desc: 'Uses Gemini Vision to extract category, colors, visible brand logos, and distinctive marks.',
  },
  {
    icon: Sparkles,
    title: 'Intelligent Matching Agent',
    desc: 'Combines CLIP image embeddings, Sentence Transformers, attributes, location, and time scoring.',
  },
  {
    icon: ShieldCheck,
    title: 'Ownership Verification Agent',
    desc: 'Generates targeted questions from private item details and evaluates answers securely.',
  },
  {
    icon: Truck,
    title: 'Recovery Coordination Agent',
    desc: 'Notifies both parties, proposes safe campus handover locations, and tracks confirmation.',
  },
]

export function LandingPage() {
  const { user } = useAuth()

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-indigo-600 text-white flex items-center justify-center font-bold">
              LF
            </div>
            <span className="font-bold text-slate-900">The Lost &amp; Found Detective</span>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
              >
                Open Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-4 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100"
                >
                  Log In
                </Link>
                <Link
                  to="/register"
                  className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-24">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-50 text-indigo-700 text-xs font-semibold mb-6">
              <Bot className="w-4 h-4" />
              LangGraph Multi-Agent Campus Recovery
            </div>
            <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-slate-900 leading-tight">
              Reuniting campus belongings with autonomous multi-agent intelligence.
            </h1>
            <p className="mt-5 text-lg text-slate-600 leading-relaxed">
              Report lost or found items in seconds. A LangGraph Supervisor coordinates four
              specialized AI agents to inspect item images, score bidirectional matches, verify
              private ownership details, and guide safe campus handovers.
            </p>
            <div className="mt-8 flex flex-wrap gap-4">
              <Link
                to={user ? '/report-lost' : '/register'}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-indigo-600 text-white font-semibold hover:bg-indigo-700"
              >
                Report a Lost Item
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to={user ? '/report-found' : '/login'}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-white border border-slate-300 text-slate-800 font-semibold hover:bg-slate-100"
              >
                Report a Found Item
              </Link>
            </div>
          </div>

          <div className="mt-16 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {AGENTS.map(({ icon: Icon, title, desc }) => (
              <div
                key={title}
                className="bg-white border border-slate-200 rounded-xl p-6 shadow-xs"
              >
                <div className="w-10 h-10 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h2 className="font-semibold text-slate-900">{title}</h2>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </section>
      </main>
    </div>
  )
}

