import { createBrowserRouter, Navigate, type RouteObject } from 'react-router'

import { LoginPage } from '../features/auth/LoginPage'
import { RegisterPage } from '../features/auth/RegisterPage'
import { HomePage } from '../features/home/HomePage'
import { LibraryPage } from '../features/library/LibraryPage'
import { MyQuestionsPage } from '../features/questions/MyQuestionsPage'
import { QuestionEditorPage } from '../features/questions/QuestionEditorPage'
import { QuizEditorPage } from '../features/quizzes/QuizEditorPage'
import { HistoryPage } from '../features/results/HistoryPage'
import { JoinPage } from '../features/rooms/JoinPage'
import { LobbyPage } from '../features/rooms/LobbyPage'
import { AuthenticatedLayout } from './AuthenticatedLayout'
import { RequireAuth } from './RequireAuth'

export const routes: RouteObject[] = [
  { path: '/login', element: <LoginPage /> },
  { path: '/register', element: <RegisterPage /> },
  // Guests may browse the library (docs/SPEC.md, roles).
  { path: '/library', element: <LibraryPage /> },
  {
    element: <RequireAuth />,
    children: [{
      element: <AuthenticatedLayout />,
      children: [
        { path: '/', element: <HomePage /> },
        { path: '/questions', element: <MyQuestionsPage /> },
        { path: '/questions/new', element: <QuestionEditorPage /> },
        { path: '/questions/:id', element: <QuestionEditorPage /> },
        { path: '/quizzes/:id/edit', element: <QuizEditorPage /> },
        { path: '/history', element: <HistoryPage /> },
        { path: '/rooms/:id', element: <LobbyPage /> },
        { path: '/join/:code', element: <JoinPage /> },
      ],
    }],
  },
  { path: '*', element: <Navigate to="/" replace /> },
]

export function createAppRouter() {
  return createBrowserRouter(routes)
}
