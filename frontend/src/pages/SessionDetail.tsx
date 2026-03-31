import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { ArrowLeft, MapPin, Clock, Target, CheckCircle2, AlertCircle, Zap } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { sessionApi, type TrainingSession } from '@/api/client'
import FeedbackForm from '@/components/FeedbackForm'

const sessionTypeLabels: Record<string, string> = {
  easy_run: 'Footing facile',
  tempo: 'Tempo',
  interval: 'Fractionné',
  long_run: 'Sortie longue',
  recovery: 'Récupération',
  rest: 'Repos',
}

const statusLabels: Record<string, { label: string; color: string }> = {
  planned:   { label: 'Planifiée', color: 'bg-blue-100 text-blue-800' },
  completed: { label: 'Terminée', color: 'bg-jamaica-green-light text-jamaica-green-dark' },
  skipped:   { label: 'Passée', color: 'bg-cream-200 text-gray-500' },
}

export default function SessionDetail() {
  const { id } = useParams<{ id: string }>()
  const [session, setSession] = useState<TrainingSession | null>(null)
  const [loading, setLoading] = useState(true)
  const [feedbackSubmitted, setFeedbackSubmitted] = useState(false)

  useEffect(() => {
    if (id) {
      sessionApi.get(Number(id)).then(res => {
        setSession(res.data)
        setFeedbackSubmitted(!!res.data.feedback)
      }).catch(() => {}).finally(() => setLoading(false))
    }
  }, [id])

  const handleFeedbackSubmit = async (feedback: {
    actual_duration_min?: number
    actual_pace?: string
    feeling: number
    comment?: string
  }) => {
    if (!session) return
    try {
      const res = await sessionApi.submitFeedback(session.id, feedback)
      setSession(prev => prev ? { ...prev, status: 'completed', feedback: res.data } : prev)
      setFeedbackSubmitted(true)
    } catch (err) {
      console.error('Feedback error:', err)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Zap className="w-6 h-6 text-jamaica-green animate-bounce" />
      </div>
    )
  }

  if (!session) {
    return (
      <div className="text-center py-16">
        <p className="text-gray-500">Séance non trouvée.</p>
        <Link to="/calendar" className="text-jamaica-green hover:underline mt-2 inline-block">
          Retour au calendrier
        </Link>
      </div>
    )
  }

  const status = statusLabels[session.status]

  return (
    <div className="max-w-3xl mx-auto">
      {/* Back link */}
      <Link to="/calendar" className="flex items-center gap-2 text-gray-500 hover:text-jamaica-black mb-6 text-sm transition-colors">
        <ArrowLeft className="w-4 h-4" />
        Retour au calendrier
      </Link>

      {/* Session header */}
      <div className="bg-white rounded-2xl border border-cream-200 shadow-sm p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <span className={`text-sm font-medium px-3 py-1 rounded-full ${status.color}`}>
            {status.label}
          </span>
          <span className="text-sm text-gray-500">
            {new Date(session.date).toLocaleDateString('fr-FR', {
              weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'
            })}
          </span>
        </div>

        <h1 className="text-2xl font-bold text-jamaica-black mb-2">
          {sessionTypeLabels[session.session_type] || session.session_type}
        </h1>
        
        <p className="text-gray-500 mb-6">{session.description}</p>

        <div className="grid grid-cols-3 gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-jamaica-green-light rounded-xl flex items-center justify-center">
              <MapPin className="w-5 h-5 text-jamaica-green" />
            </div>
            <div>
              <p className="text-xs text-gray-500">Distance</p>
              <p className="font-semibold text-jamaica-black">{session.distance_km} km</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-jamaica-green-light rounded-xl flex items-center justify-center">
              <Clock className="w-5 h-5 text-jamaica-green" />
            </div>
            <div>
              <p className="text-xs text-gray-500">Allure cible</p>
              <p className="font-semibold text-jamaica-black">{session.target_pace || '-'}</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-cream-200 rounded-xl flex items-center justify-center">
              <Target className="w-5 h-5 text-jamaica-black" />
            </div>
            <div>
              <p className="text-xs text-gray-500">Durée estimée</p>
              <p className="font-semibold text-jamaica-black">{session.duration_min ? `${session.duration_min} min` : '-'}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Feedback section */}
      {session.status === 'planned' && !feedbackSubmitted && (
        <div className="bg-white rounded-2xl border-2 border-jamaica-green/30 shadow-sm p-6">
          <h2 className="text-lg font-semibold text-jamaica-black mb-4 flex items-center gap-2">
            <CheckCircle2 className="w-5 h-5 text-jamaica-green" />
            Valider la séance
          </h2>
          <FeedbackForm distanceKm={session.distance_km} onSubmit={handleFeedbackSubmit} />
        </div>
      )}

      {/* Feedback display */}
      {session.feedback && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl border border-cream-200 shadow-sm p-6">
            <h2 className="text-lg font-semibold text-jamaica-black mb-4">Votre feedback</h2>
            <div className="grid grid-cols-2 gap-4 mb-4">
              {session.feedback.actual_duration_min && (
                <div>
                  <p className="text-xs text-gray-500">Durée réelle</p>
                  <p className="font-semibold">{session.feedback.actual_duration_min} min</p>
                </div>
              )}
              {session.feedback.actual_pace && (
                <div>
                  <p className="text-xs text-gray-500">Allure réelle</p>
                  <p className="font-semibold">{session.feedback.actual_pace}</p>
                </div>
              )}
              <div>
                <p className="text-xs text-gray-500">Ressenti</p>
                <p className="font-semibold">{session.feedback.feeling}/10</p>
              </div>
            </div>
            {session.feedback.comment && (
              <p className="text-sm text-gray-500 italic">"{session.feedback.comment}"</p>
            )}
          </div>

          {session.feedback.ai_recommendation && (
            <div className="bg-jamaica-green-light/50 rounded-2xl border border-jamaica-green/30 p-6">
              <h3 className="font-semibold text-jamaica-black mb-2 flex items-center gap-2">
                <AlertCircle className="w-5 h-5 text-jamaica-green" />
                Recommandation de UsAIn Bot
              </h3>
              <div className="prose prose-sm prose-gray max-w-none prose-strong:text-jamaica-black prose-p:my-1 prose-li:my-0.5 prose-ul:my-1">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{session.feedback.ai_recommendation}</ReactMarkdown>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
