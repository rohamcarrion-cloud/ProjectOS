import { useEffect, useState } from 'react'
import TasksPage from './TasksPage'
import TodayPage from './TodayPage'

type View = 'today' | 'tasks'

function viewFromHash(): View {
  return window.location.hash === '#/tasks' ? 'tasks' : 'today'
}

export default function App() {
  const [view, setView] = useState<View>(viewFromHash)

  useEffect(() => {
    function onHashChange() {
      setView(viewFromHash())
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  useEffect(() => {
    document.title = view === 'tasks' ? 'ProjectOS · Tasks' : 'ProjectOS · Today'
  }, [view])

  return (
    <main className="page">
      <nav className="nav" aria-label="ProjectOS">
        <a
          href="#/"
          className={view === 'today' ? 'nav-link current' : 'nav-link'}
          data-testid="nav-today"
        >
          Today
        </a>
        <a
          href="#/tasks"
          className={view === 'tasks' ? 'nav-link current' : 'nav-link'}
          data-testid="nav-tasks"
        >
          Tasks
        </a>
      </nav>
      {view === 'tasks' ? <TasksPage /> : <TodayPage />}
    </main>
  )
}
