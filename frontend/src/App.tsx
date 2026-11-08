import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState } from 'react'
import { RouterProvider } from 'react-router'

import { BackendStatus } from './components/BackendStatus'
import { createAppRouter } from './routes/router'

function createQueryClient() {
  return new QueryClient({ defaultOptions: { queries: { staleTime: 30_000 } } })
}

export function App() {
  const [router] = useState(createAppRouter)
  const [queryClient] = useState(createQueryClient)

  return (
    <QueryClientProvider client={queryClient}>
      <div className="flex min-h-screen flex-col bg-slate-50">
        <div className="flex-1">
          <RouterProvider router={router} />
        </div>
        <footer className="p-4 text-center">
          <BackendStatus />
        </footer>
      </div>
    </QueryClientProvider>
  )
}
