import { Link, useLocation } from 'react-router-dom'
import { Zap, Home, MessageCircle, CalendarDays, User } from 'lucide-react'

const navItems = [
  { to: '/', label: 'Tableau de bord', icon: Home },
  { to: '/chat', label: 'UsAIn Bot', icon: MessageCircle },
  { to: '/calendar', label: 'Calendrier', icon: CalendarDays },
  { to: '/profile', label: 'Profil', icon: User },
]

export default function Navbar() {
  const location = useLocation()

  return (
    <nav className="bg-white border-b border-cream-200 sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <Link to="/" className="flex items-center gap-2 group">
            <div className="w-10 h-10 bg-jamaica-gold rounded-xl flex items-center justify-center group-hover:bg-jamaica-gold-dark transition-colors shadow-sm">
              <Zap className="w-5 h-5 text-jamaica-black" />
            </div>
            <div>
              <span className="font-bold text-lg text-jamaica-black tracking-tight">
                Us<span className="text-jamaica-gold-dark">AI</span>n Bot
              </span>
              <span className="hidden sm:block text-xs text-gray-500 -mt-1">
                Coach Course IA
              </span>
            </div>
          </Link>

          {/* Navigation links */}
          <div className="flex items-center gap-1">
            {navItems.map(({ to, label, icon: Icon }) => {
              const isActive = location.pathname === to
              return (
                <Link
                  key={to}
                  to={to}
                  className={`
                    flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-all
                    ${isActive
                      ? 'bg-jamaica-green/10 text-jamaica-black'
                      : 'text-gray-500 hover:text-jamaica-black hover:bg-cream-200/50'
                    }
                  `}
                >
                  <Icon className={`w-4 h-4 ${isActive ? 'text-jamaica-green' : ''}`} />
                  <span className="hidden md:inline">{label}</span>
                </Link>
              )
            })}
          </div>
        </div>
      </div>
    </nav>
  )
}
