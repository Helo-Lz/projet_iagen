import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { Calendar as BigCalendar, momentLocalizer, type Event } from 'react-big-calendar'
import moment from 'moment'
import 'moment/locale/fr'
import 'react-big-calendar/lib/css/react-big-calendar.css'
import { Zap } from 'lucide-react'
import { sessionApi, type TrainingSession } from '@/api/client'

moment.locale('fr')
const localizer = momentLocalizer(moment)

const sessionTypeColors: Record<string, { bg: string; text: string; label: string }> = {
  easy_run:  { bg: 'bg-jamaica-green-light', text: 'text-jamaica-green-dark', label: 'Footing facile' },
  tempo:     { bg: 'bg-amber-100',           text: 'text-amber-800',          label: 'Tempo' },
  interval:  { bg: 'bg-red-100',             text: 'text-red-800',            label: 'Fractionné' },
  long_run:  { bg: 'bg-blue-100',            text: 'text-blue-800',           label: 'Sortie longue' },
  recovery:  { bg: 'bg-purple-100',          text: 'text-purple-800',         label: 'Récupération' },
  rest:      { bg: 'bg-cream-200',           text: 'text-gray-500',          label: 'Repos' },
}

interface CalendarEvent extends Event {
  id: number
  sessionType: string
  distance: number
  pace: string
  status: string
}

export default function CalendarPage() {
  const [sessions, setSessions] = useState<TrainingSession[]>([])
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    sessionApi.listAll(1).then(res => {
      setSessions(res.data)
    }).catch(() => {}).finally(() => setLoading(false))
  }, [])

  const events: CalendarEvent[] = sessions.map(s => ({
    id: s.id,
    title: `${sessionTypeColors[s.session_type]?.label || s.session_type} - ${s.distance_km}km`,
    start: new Date(s.date),
    end: new Date(s.date),
    allDay: true,
    sessionType: s.session_type,
    distance: s.distance_km,
    pace: s.target_pace,
    status: s.status,
  }))

  const handleSelectEvent = useCallback((event: CalendarEvent) => {
    navigate(`/session/${event.id}`)
  }, [navigate])

  const eventStyleGetter = (event: CalendarEvent) => {
    const colors = sessionTypeColors[event.sessionType]
    const opacity = event.status === 'completed' ? 'opacity-60' : ''
    return {
      className: `${colors?.bg || 'bg-cream-200'} ${colors?.text || 'text-jamaica-black'} ${opacity} rounded-lg px-2 py-1 text-xs font-medium border-0 cursor-pointer`,
      style: {
        backgroundColor: undefined, // Let Tailwind handle it
        border: 'none',
      },
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Zap className="w-6 h-6 text-jamaica-green animate-bounce" />
      </div>
    )
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-jamaica-black">Calendrier</h1>
        <div className="flex items-center gap-3 flex-wrap">
          {Object.entries(sessionTypeColors).map(([key, { bg, text, label }]) => (
            <div key={key} className="flex items-center gap-1.5">
              <div className={`w-3 h-3 rounded ${bg}`} />
              <span className="text-xs text-gray-500">{label}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-cream-200 shadow-sm p-6" style={{ height: 700 }}>
        <BigCalendar
          localizer={localizer}
          events={events}
          startAccessor="start"
          endAccessor="end"
          onSelectEvent={handleSelectEvent}
          eventPropGetter={eventStyleGetter}
          views={['month', 'week']}
          defaultView="month"
          messages={{
            today: "Aujourd'hui",
            previous: 'Précédent',
            next: 'Suivant',
            month: 'Mois',
            week: 'Semaine',
            day: 'Jour',
            noEventsInRange: 'Aucune séance sur cette période.',
          }}
          popup
        />
      </div>
    </div>
  )
}
