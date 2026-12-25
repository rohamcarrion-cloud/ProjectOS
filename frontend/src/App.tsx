import { useEffect, useState } from 'react'
import NotesPage from './NotesPage'
import TasksPage from './TasksPage'
import TodayPage from './TodayPage'

type View = 'today' | 'tasks' | 'notes'

function viewFromHash(): View {
  if (window.location.hash === '#/tasks') {
    return 'tasks'
  }
  if (window.location.hash === '#/notes') {
    return 'notes'
  }
  return 'today'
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
    if (view === 'tasks') {
      document.title = 'ProjectOS · Tasks'
      return
    }
    if (view === 'notes') {
      document.title = 'ProjectOS · Notes'
      return
    }
    document.title = 'ProjectOS · Today'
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
        <a
          href="#/notes"
          className={view === 'notes' ? 'nav-link current' : 'nav-link'}
          data-testid="nav-notes"
        >
          Notes
        </a>
      </nav>
      {view === 'tasks' ? <TasksPage /> : null}
      {view === 'notes' ? <NotesPage /> : null}
      {view === 'today' ? <TodayPage /> : null}
    </main>
  )
}
