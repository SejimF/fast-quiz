import { useState } from 'react'
import { RouterProvider } from 'react-router'

import { BackendStatus } from './components/BackendStatus'
import { createAppRouter } from './routes/router'

export function App() {
  const [router] = useState(createAppRouter)

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <div className="flex-1">
        <RouterProvider router={router} />
      </div>
      <footer className="p-4 text-center">
        <BackendStatus />
      </footer>
    </div>
  )
}
