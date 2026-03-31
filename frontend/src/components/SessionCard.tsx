import { Link } from 'react-router-dom'
import { MapPin, Clock, CheckCircle, Circle, XCircle } from 'lucide-react'

interface Props {
  id: number
  date: string
  sessionType: string
  distanceKm: number
  targetPace: string
  description: string
  status: 'planned' | 'completed' | 'skipped'
}

const typeConfig: Record<string, { label: string; color: string }> = {
  easy_run:  { label: 'Footing facile', color: 'border-l-jamaica-green' },
  tempo:     { label: 'Tempo',          color: 'border-l-amber-400' },
  interval:  { label: 'Fractionné',     color: 'border-l-red-400' },
  long_run:  { label: 'Sortie longue',  color: 'border-l-blue-400' },
  recovery:  { label: 'Récupération',   color: 'border-l-purple-400' },
  rest:      { label: 'Repos',          color: 'border-l-cream-300' },
}

const statusIcons: Record<string, JSX.Element> = {
  planned:   <Circle className="w-4 h-4 text-blue-400" />,
  completed: <CheckCircle className="w-4 h-4 text-jamaica-green" />,
  skipped:   <XCircle className="w-4 h-4 text-gray-500" />,
}

export default function SessionCard({ id, date, sessionType, distanceKm, targetPace, description, status }: Props) {
  const config = typeConfig[sessionType] || { label: sessionType, color: 'border-l-cream-300' }

  return (
    <Link to={`/session/${id}`}>
      <div className={`bg-white rounded-xl border border-cream-200 border-l-4 ${config.color} p-4 hover:shadow-md transition-shadow`}>
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2">
            {statusIcons[status]}
            <span className="text-sm font-semibold text-jamaica-black">{config.label}</span>
          </div>
          <span className="text-xs text-gray-500">
            {new Date(date).toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short' })}
          </span>
        </div>
        
        <p className="text-xs text-gray-500 mb-2 line-clamp-1">{description}</p>
        
        <div className="flex items-center gap-3 text-xs">
          <span className="flex items-center gap-1 text-jamaica-black">
            <MapPin className="w-3 h-3 text-jamaica-green" />
            {distanceKm} km
          </span>
          {targetPace && (
            <span className="flex items-center gap-1 text-jamaica-black">
              <Clock className="w-3 h-3 text-gray-400" />
              {targetPace}
            </span>
          )}
        </div>
      </div>
    </Link>
  )
}
