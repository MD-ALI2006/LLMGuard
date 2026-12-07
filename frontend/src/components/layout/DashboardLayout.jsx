import { useState } from 'react'
import { useLocation } from 'react-router-dom'
import Sidebar from './Sidebar'
import Navbar from './Navbar'
import { NAV_ITEMS } from '../../config/navigation'

export default function DashboardLayout({
  children,
  onRefresh,
  isRefreshing,
  lastRefreshed,
  backendHealth,
}) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const location = useLocation()

  const activeNav =
    NAV_ITEMS.find((item) => item.path === location.pathname) || NAV_ITEMS[0]

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex min-h-screen flex-col lg:pl-64">
        <Navbar
          title={activeNav.title}
          description={activeNav.description}
          onMenuOpen={() => setSidebarOpen(true)}
          onRefresh={onRefresh}
          isRefreshing={isRefreshing}
          lastRefreshed={lastRefreshed}
          backendHealth={backendHealth}
        />

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl space-y-6">{children}</div>
        </main>
      </div>
    </div>
  )
}
