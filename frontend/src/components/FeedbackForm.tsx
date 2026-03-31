import { useState, useEffect } from 'react'
import { Send, Smile, Meh, Frown, Calculator } from 'lucide-react'

interface Props {
  distanceKm?: number
  onSubmit: (feedback: {
    actual_duration_min?: number
    actual_pace?: string
    feeling: number
    comment?: string
  }) => void
}

/**
 * Format minutes per km as M:SS/km string.
 */
function formatPace(totalMinutes: number): string {
  const mins = Math.floor(totalMinutes)
  const secs = Math.round((totalMinutes - mins) * 60)
  return `${mins}:${secs.toString().padStart(2, '0')}/km`
}

export default function FeedbackForm({ distanceKm, onSubmit }: Props) {
  const [duration, setDuration] = useState<string>('')
  const [pace, setPace] = useState('')
  const [paceAutoCalculated, setPaceAutoCalculated] = useState(false)
  const [feeling, setFeeling] = useState(7)
  const [comment, setComment] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // Auto-calculate pace when duration changes and distance is known
  useEffect(() => {
    if (duration && distanceKm && distanceKm > 0) {
      const durationNum = Number(duration)
      if (durationNum > 0) {
        const paceMin = durationNum / distanceKm
        setPace(formatPace(paceMin))
        setPaceAutoCalculated(true)
      }
    } else {
      if (paceAutoCalculated) {
        setPace('')
        setPaceAutoCalculated(false)
      }
    }
  }, [duration, distanceKm])

  const handleSubmit = async () => {
    setSubmitting(true)
    await onSubmit({
      actual_duration_min: duration ? Number(duration) : undefined,
      actual_pace: pace || undefined,
      feeling,
      comment: comment || undefined,
    })
    setSubmitting(false)
  }

  const getFeelingEmoji = () => {
    if (feeling <= 3) return <Frown className="w-6 h-6 text-red-500" />
    if (feeling <= 6) return <Meh className="w-6 h-6 text-amber-500" />
    return <Smile className="w-6 h-6 text-jamaica-green" />
  }

  const getFeelingLabel = () => {
    if (feeling <= 2) return 'Très difficile'
    if (feeling <= 4) return 'Difficile'
    if (feeling <= 6) return 'Correct'
    if (feeling <= 8) return 'Bien'
    return 'Excellent !'
  }

  return (
    <div className="space-y-5">
      {/* Duration + Pace */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-jamaica-black mb-1.5">
            Durée réelle (min)
          </label>
          <input
            type="number"
            value={duration}
            onChange={e => setDuration(e.target.value)}
            placeholder="Ex: 45"
            className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-jamaica-black mb-1.5">
            Allure réelle
          </label>
          <div className="relative">
            <input
              type="text"
              value={pace}
              onChange={e => {
                setPace(e.target.value)
                setPaceAutoCalculated(false)
              }}
              placeholder="Ex: 5:30/km"
              className={`w-full rounded-xl border px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30 ${
                paceAutoCalculated ? 'border-jamaica-green/40 bg-jamaica-green/5' : 'border-cream-200'
              }`}
            />
            {paceAutoCalculated && (
              <span className="absolute right-3 top-1/2 -translate-y-1/2 text-jamaica-green" title="Calculé automatiquement">
                <Calculator className="w-4 h-4" />
              </span>
            )}
          </div>
          {paceAutoCalculated && (
            <p className="text-[11px] text-jamaica-green mt-0.5">Calculé depuis la durée et la distance ({distanceKm} km)</p>
          )}
        </div>
      </div>

      {/* Feeling slider */}
      <div>
        <label className="block text-sm font-medium text-jamaica-black mb-2">
          Ressenti
        </label>
        <div className="flex items-center gap-4">
          {getFeelingEmoji()}
          <div className="flex-1">
            <input
              type="range"
              min={1}
              max={10}
              value={feeling}
              onChange={e => setFeeling(Number(e.target.value))}
              className="w-full h-2 rounded-full appearance-none cursor-pointer accent-jamaica-green"
              style={{
                background: `linear-gradient(to right, ${feeling <= 3 ? '#ef4444' : feeling <= 6 ? '#f59e0b' : '#009B3A'} ${(feeling - 1) * 11.1}%, #EBE3D6 ${(feeling - 1) * 11.1}%)`
              }}
            />
            <div className="flex justify-between mt-1">
              <span className="text-xs text-gray-500">1</span>
              <span className={`text-xs font-medium ${feeling <= 3 ? 'text-red-500' : feeling <= 6 ? 'text-amber-500' : 'text-jamaica-green'}`}>
                {feeling}/10 - {getFeelingLabel()}
              </span>
              <span className="text-xs text-gray-500">10</span>
            </div>
          </div>
        </div>
      </div>

      {/* Comment */}
      <div>
        <label className="block text-sm font-medium text-jamaica-black mb-1.5">
          Commentaire (optionnel)
        </label>
        <textarea
          value={comment}
          onChange={e => setComment(e.target.value)}
          rows={2}
          placeholder="Comment s'est passée la séance ? Douleurs, fatigue, sensations..."
          className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30 resize-none"
        />
      </div>

      {/* Submit */}
      <button
        onClick={handleSubmit}
        disabled={submitting}
        className="w-full flex items-center justify-center gap-2 bg-jamaica-green hover:bg-jamaica-green-dark text-white font-semibold py-3 rounded-xl transition-colors disabled:opacity-50 shadow-sm"
      >
        <Send className="w-4 h-4" />
        {submitting ? 'Envoi en cours...' : 'Valider la séance'}
      </button>
    </div>
  )
}
