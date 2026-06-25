// src/App.tsx
import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import { AuthGate } from './components/AuthGate'
import { Layout } from './components/Layout'
import Dashboard from './pages/Dashboard'
import Draft from './pages/Draft'
import Content from './pages/Content'
import Tracker from './pages/Tracker'
import Analytics from './pages/Analytics'
import Repos from './pages/Repos'
import Assets from './pages/Assets'
import Settings from './pages/Settings'

const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    children: [
      { index: true, element: <Dashboard /> },
      { path: 'draft', element: <Draft /> },
      { path: 'content', element: <Content /> },
      { path: 'tracker', element: <Tracker /> },
      { path: 'analytics', element: <Analytics /> },
      { path: 'repos', element: <Repos /> },
      { path: 'assets', element: <Assets /> },
      { path: 'settings', element: <Settings /> },
    ],
  },
], { basename: '/command' })

export default function App() {
  return (
    <AuthGate>
      <RouterProvider router={router} />
    </AuthGate>
  )
}
