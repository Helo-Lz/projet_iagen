import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { Zap, Calendar, MessageCircle, TrendingUp, MapPin, Clock, ChevronRight } from 'lucide-react'
import { programApi, sessionApi, profileApi, type TrainingProgram, type TrainingSession, type UserProfile } from '@/api/client'

export default function Dashboard() {
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [program, setProgram] = useState<TrainingProgram | null>(null)
  const [sessions, setSessions] = useState<TrainingSession[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      // Try to load user 1 (default)
      const profileRes = await profileApi.get(1)
      setProfile(profileRes.data)
      
      const programRes = await programApi.getActive(1)
      setProgram(programRes.data)
      
      if (programRes.data?.id) {
        const sessionsRes = await sessionApi.list(programRes.data.id)
        setSessions(sessionsRes.data)
      }
    } catch {
      // No data yet, show empty state
    } finally {
      setLoading(false)
    }
  }

  const completedSessions = sessions.filter(s => s.status === 'completed')
  const plannedSessions = sessions.filter(s => s.status === 'planned')
  const nextSession = plannedSessions[0]
  const totalKm = sessions.reduce((acc, s) => acc + (s.distance_km || 0), 0)
  const completedKm = completedSessions.reduce((acc, s) => acc + (s.distance_km || 0), 0)

  const sessionTypeLabels: Record<string, string> = {
    easy_run: 'Footing facile',
    tempo: 'Tempo',
    interval: 'Fractionné',
    long_run: 'Sortie longue',
    recovery: 'Récupération',
    rest: 'Repos',
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-pulse flex items-center gap-3">
          <Zap className="w-6 h-6 text-jamaica-green animate-bounce" />
          <span className="text-gray-500 text-lg">Chargement...</span>
        </div>
      </div>
    )
  }

  // Empty state - no profile yet
  if (!profile) {
    return (
      <div className="max-w-2xl mx-auto text-center py-16">
        <div className="w-20 h-20 bg-jamaica-green/10 rounded-2xl flex items-center justify-center mx-auto mb-6">
          <Zap className="w-10 h-10 text-jamaica-green" />
        </div>
        <h1 className="text-3xl font-bold text-jamaica-black mb-3">
          Bienvenue sur UsAIn Bot
        </h1>
        <p className="text-gray-500 text-lg mb-8">
          Votre coach de course à pied propulsé par l'Intelligence Artificielle.
          Commencez par créer votre profil pour recevoir un programme personnalisé.
        </p>
        <Link
          to="/profile"
          className="inline-flex items-center gap-2 bg-jamaica-green hover:bg-jamaica-green-dark text-white font-semibold px-6 py-3 rounded-xl transition-colors shadow-sm"
        >
          Créer mon profil
          <ChevronRight className="w-4 h-4" />
        </Link>
      </div>
    )
  }

  return (
    <div className="space-y-8">
      {/* Welcome Header */}
      <div>
        <h1 className="text-2xl font-bold text-jamaica-black">
          Bonjour {profile.name} !
        </h1>
        <p className="text-gray-500 mt-1">
          {program ? `Programme actif : ${program.name}` : 'Aucun programme actif'}
        </p>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-cream-200 shadow-sm">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 bg-jamaica-green-light rounded-xl flex items-center justify-center">
              <MapPin className="w-5 h-5 text-jamaica-green" />
            </div>
            <span className="text-sm text-gray-500">Distance totale</span>
          </div>
          <p className="text-2xl font-bold text-jamaica-black">{completedKm.toFixed(1)} km</p>
          <p className="text-xs text-gray-500 mt-1">sur {totalKm.toFixed(1)} km prévus</p>
        </div>
        
        <div className="bg-white rounded-2xl p-5 border border-cream-200 shadow-sm">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 bg-jamaica-green-light rounded-xl flex items-center justify-center">
              <TrendingUp className="w-5 h-5 text-jamaica-green" />
            </div>
            <span className="text-sm text-gray-500">Séances réalisées</span>
          </div>
          <p className="text-2xl font-bold text-jamaica-black">{completedSessions.length}</p>
          <p className="text-xs text-gray-500 mt-1">sur {sessions.length} séances</p>
        </div>
        
        <div className="bg-white rounded-2xl p-5 border border-cream-200 shadow-sm">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 bg-cream-200 rounded-xl flex items-center justify-center">
              <Clock className="w-5 h-5 text-jamaica-black" />
            </div>
            <span className="text-sm text-gray-500">Séances restantes</span>
          </div>
          <p className="text-2xl font-bold text-jamaica-black">{plannedSessions.length}</p>
          <p className="text-xs text-gray-500 mt-1">
            {program?.target_date ? `Objectif : ${new Date(program.target_date).toLocaleDateString('fr-FR')}` : ''}
          </p>
        </div>
      </div>

      {/* Next Session + Quick Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Next Session */}
        {nextSession ? (
          <Link to={`/session/${nextSession.id}`} className="block">
            <div className="bg-white rounded-2xl p-6 border-2 border-jamaica-green/30 hover:border-jamaica-green transition-colors shadow-sm">
              <div className="flex items-center justify-between mb-4">
                <span className="text-sm font-medium text-jamaica-green bg-jamaica-green-light px-3 py-1 rounded-full">
                  Prochaine séance
                </span>
                <span className="text-sm text-gray-500">
                  {new Date(nextSession.date).toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })}
                </span>
              </div>
              <h3 className="text-lg font-semibold text-jamaica-black mb-2">
                {sessionTypeLabels[nextSession.session_type] || nextSession.session_type}
              </h3>
              <p className="text-gray-500 text-sm mb-3">{nextSession.description}</p>
              <div className="flex items-center gap-4 text-sm">
                <span className="flex items-center gap-1 text-jamaica-black">
                  <MapPin className="w-4 h-4 text-jamaica-green" />
                  {nextSession.distance_km} km
                </span>
                {nextSession.target_pace && (
                  <span className="flex items-center gap-1 text-jamaica-black">
                    <Clock className="w-4 h-4 text-gray-400" />
                    {nextSession.target_pace}
                  </span>
                )}
              </div>
            </div>
          </Link>
        ) : (
          <div className="bg-white rounded-2xl p-6 border border-cream-200 shadow-sm">
            <p className="text-gray-500">Aucune séance planifiée. Demandez au coach de créer un programme !</p>
          </div>
        )}

        {/* Quick Actions */}
        <div className="space-y-3">
          <Link
            to="/chat"
            className="flex items-center gap-4 bg-white rounded-2xl p-5 border border-cream-200 hover:border-jamaica-green transition-colors shadow-sm group"
          >
            <div className="w-12 h-12 bg-jamaica-green-light rounded-xl flex items-center justify-center group-hover:bg-jamaica-green/20 transition-colors">
              <MessageCircle className="w-6 h-6 text-jamaica-green" />
            </div>
            <div>
              <h3 className="font-semibold text-jamaica-black">Parler au Coach</h3>
              <p className="text-sm text-gray-500">Posez vos questions ou créez un programme</p>
            </div>
            <ChevronRight className="w-5 h-5 text-gray-500 ml-auto" />
          </Link>
          
          <Link
            to="/calendar"
            className="flex items-center gap-4 bg-white rounded-2xl p-5 border border-cream-200 hover:border-jamaica-green transition-colors shadow-sm group"
          >
            <div className="w-12 h-12 bg-jamaica-green-light rounded-xl flex items-center justify-center group-hover:bg-jamaica-green/20 transition-colors">
              <Calendar className="w-6 h-6 text-jamaica-green" />
            </div>
            <div>
              <h3 className="font-semibold text-jamaica-black">Voir le Calendrier</h3>
              <p className="text-sm text-gray-500">Consultez toutes vos séances</p>
            </div>
            <ChevronRight className="w-5 h-5 text-gray-500 ml-auto" />
          </Link>
        </div>
      </div>
    </div>
  )
}
