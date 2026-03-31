import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { User, Save, Zap, Play, Trash2 } from 'lucide-react'
import { profileApi, programApi, type UserProfile } from '@/api/client'
import ConfirmDialog from '@/components/ConfirmDialog'

const LEVELS = [
  { value: 'beginner', label: 'Débutant', desc: 'Je commence la course ou cours < 2x/semaine' },
  { value: 'intermediate', label: 'Intermédiaire', desc: 'Je cours 2-3x/semaine depuis > 6 mois' },
  { value: 'advanced', label: 'Avancé', desc: 'Je cours 4-5x/semaine, j\'ai fait des courses' },
  { value: 'expert', label: 'Expert', desc: 'Compétiteur régulier, > 5 ans d\'expérience' },
]

const DAYS = [
  { value: 'lundi', label: 'Lun' },
  { value: 'mardi', label: 'Mar' },
  { value: 'mercredi', label: 'Mer' },
  { value: 'jeudi', label: 'Jeu' },
  { value: 'vendredi', label: 'Ven' },
  { value: 'samedi', label: 'Sam' },
  { value: 'dimanche', label: 'Dim' },
]

export default function Profile() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false)
  const [hasActiveProgram, setHasActiveProgram] = useState(false)
  const [profileId, setProfileId] = useState<number | null>(null)
  const [form, setForm] = useState({
    name: '',
    age: 30,
    weight_kg: 70,
    level: 'beginner',
    goal: '10km',
    target_date: '',
    availability_days: [] as string[],
    injuries: '',
    location_city: 'Paris',
  })

  useEffect(() => {
    profileApi.get(1).then(res => {
      const p = res.data
      setProfileId(p.id)
      setForm({
        name: p.name,
        age: p.age,
        weight_kg: p.weight_kg,
        level: p.level,
        goal: p.goal,
        target_date: p.target_date?.split('T')[0] || '',
        availability_days: p.availability_days ? (() => {
          try { return JSON.parse(p.availability_days) } catch { return p.availability_days.split(',') }
        })() : [],
        injuries: p.injuries || '',
        location_city: p.location_city,
      })
    }).catch(() => {}).finally(() => setLoading(false))

    // Check for active program
    programApi.getActive(1).then(() => setHasActiveProgram(true)).catch(() => setHasActiveProgram(false))
  }, [])

  const handleDeleteProgram = async () => {
    setDeleting(true)
    try {
      await programApi.deleteActive(profileId || 1)
      setHasActiveProgram(false)
    } catch (err) {
      console.error('Delete error:', err)
    } finally {
      setDeleting(false)
      setShowDeleteConfirm(false)
    }
  }

  const toggleDay = (day: string) => {
    setForm(prev => ({
      ...prev,
      availability_days: prev.availability_days.includes(day)
        ? prev.availability_days.filter(d => d !== day)
        : [...prev.availability_days, day],
    }))
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      const payload = {
        ...form,
        availability_days: form.availability_days,
        injuries: form.injuries || null,
      }

      if (profileId) {
        await profileApi.update(profileId, payload as any)
      } else {
        const res = await profileApi.create(payload as any)
        setProfileId(res.data.id)
      }
    } catch (err) {
      console.error('Save error:', err)
    } finally {
      setSaving(false)
    }
  }

  const handleGenerateProgram = async () => {
    if (!profileId) {
      await handleSave()
    }
    setGenerating(true)
    try {
      await programApi.generate(profileId || 1, {
        level: form.level,
        goal: form.goal,
        target_date: form.target_date,
        availability_days: form.availability_days,
        injuries: form.injuries || undefined,
      })
      navigate('/calendar')
    } catch (err) {
      console.error('Generate error:', err)
    } finally {
      setGenerating(false)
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
    <div className="max-w-2xl mx-auto">
      <div className="flex items-center gap-3 mb-8">
        <div className="w-12 h-12 bg-jamaica-green/10 rounded-2xl flex items-center justify-center">
          <User className="w-6 h-6 text-jamaica-green" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-jamaica-black">Mon Profil</h1>
          <p className="text-sm text-gray-500">Configurez votre profil de coureur</p>
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-cream-200 shadow-sm p-6 space-y-6">
        {/* Name + Age + Weight */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-jamaica-black mb-1.5">Prénom</label>
            <input
              type="text"
              value={form.name}
              onChange={e => setForm(prev => ({ ...prev, name: e.target.value }))}
              className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30"
              placeholder="Votre prénom"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-jamaica-black mb-1.5">Âge</label>
            <input
              type="number"
              value={form.age}
              onChange={e => setForm(prev => ({ ...prev, age: Number(e.target.value) }))}
              className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-jamaica-black mb-1.5">Poids (kg)</label>
            <input
              type="number"
              value={form.weight_kg}
              onChange={e => setForm(prev => ({ ...prev, weight_kg: Number(e.target.value) }))}
              className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30"
            />
          </div>
        </div>

        {/* Level */}
        <div>
          <label className="block text-sm font-medium text-jamaica-black mb-2">Niveau</label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {LEVELS.map(lvl => (
              <button
                key={lvl.value}
                onClick={() => setForm(prev => ({ ...prev, level: lvl.value }))}
                className={`text-left p-4 rounded-xl border-2 transition-colors ${
                  form.level === lvl.value
                    ? 'border-jamaica-green bg-jamaica-green-light/30'
                    : 'border-cream-200 hover:border-cream-300'
                }`}
              >
                <p className="font-medium text-sm text-jamaica-black">{lvl.label}</p>
                <p className="text-xs text-gray-500 mt-0.5">{lvl.desc}</p>
              </button>
            ))}
          </div>
        </div>

        {/* Goal + Target Date */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-jamaica-black mb-1.5">Objectif</label>
            <select
              value={form.goal}
              onChange={e => setForm(prev => ({ ...prev, goal: e.target.value }))}
              className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green bg-white"
            >
              <option value="5km">5 km</option>
              <option value="10km">10 km</option>
              <option value="semi-marathon">Semi-marathon (21 km)</option>
              <option value="marathon">Marathon (42 km)</option>
              <option value="trail">Trail</option>
              <option value="forme">Remise en forme</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-jamaica-black mb-1.5">Date cible</label>
            <input
              type="date"
              value={form.target_date}
              onChange={e => setForm(prev => ({ ...prev, target_date: e.target.value }))}
              className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green"
            />
          </div>
        </div>

        {/* Availability days */}
        <div>
          <label className="block text-sm font-medium text-jamaica-black mb-2">Jours disponibles</label>
          <div className="flex gap-2">
            {DAYS.map(day => (
              <button
                key={day.value}
                onClick={() => toggleDay(day.value)}
                className={`flex-1 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                  form.availability_days.includes(day.value)
                    ? 'bg-jamaica-green text-white'
                    : 'bg-cream-100 text-gray-500 hover:bg-cream-200'
                }`}
              >
                {day.label}
              </button>
            ))}
          </div>
        </div>

        {/* Location */}
        <div>
          <label className="block text-sm font-medium text-jamaica-black mb-1.5">Ville (pour la météo)</label>
          <input
            type="text"
            value={form.location_city}
            onChange={e => setForm(prev => ({ ...prev, location_city: e.target.value }))}
            className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30"
            placeholder="Paris"
          />
        </div>

        {/* Injuries */}
        <div>
          <label className="block text-sm font-medium text-jamaica-black mb-1.5">Blessures / Limitations</label>
          <textarea
            value={form.injuries}
            onChange={e => setForm(prev => ({ ...prev, injuries: e.target.value }))}
            rows={2}
            className="w-full rounded-xl border border-cream-200 px-4 py-2.5 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30 resize-none"
            placeholder="Ex: Tendinite genou droit en rémission..."
          />
        </div>

        {/* Actions */}
        <div className="flex flex-wrap gap-3 pt-2">
          <button
            onClick={handleSave}
            disabled={saving || !form.name}
            className="flex items-center gap-2 px-6 py-3 rounded-xl border-2 border-jamaica-black text-jamaica-black font-semibold hover:bg-jamaica-black hover:text-white transition-colors disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Sauvegarde...' : 'Sauvegarder'}
          </button>
          
          <button
            onClick={handleGenerateProgram}
            disabled={generating || !form.name || !form.target_date || form.availability_days.length === 0}
            className="flex-1 flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-jamaica-green hover:bg-jamaica-green-dark text-white font-semibold transition-colors disabled:opacity-50 shadow-sm"
          >
            <Play className="w-4 h-4" />
            {generating ? 'Génération en cours...' : 'Générer un Programme IA'}
          </button>
        </div>

        {/* Delete program */}
        {hasActiveProgram && (
          <div className="border-t border-cream-200 pt-4">
            <button
              onClick={() => setShowDeleteConfirm(true)}
              disabled={deleting}
              className="flex items-center gap-2 text-sm text-red-500 hover:text-red-700 transition-colors disabled:opacity-50"
            >
              <Trash2 className="w-4 h-4" />
              {deleting ? 'Suppression...' : 'Supprimer le programme actif'}
            </button>
          </div>
        )}
      </div>

      {/* Confirm dialog for deleting program */}
      <ConfirmDialog
        open={showDeleteConfirm}
        title="Supprimer le programme"
        message="Le programme actif et toutes ses séances seront supprimés. Cette action est irréversible."
        confirmLabel="Supprimer"
        cancelLabel="Annuler"
        onConfirm={handleDeleteProgram}
        onCancel={() => setShowDeleteConfirm(false)}
      />
    </div>
  )
}
