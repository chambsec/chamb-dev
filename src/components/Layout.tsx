// src/components/Layout.tsx
import './Layout.css'
import { Outlet } from 'react-router-dom'
import { Topbar } from './Topbar'
import { Sidebar } from './Sidebar'

export function Layout() {
  return (
    <>
      <Topbar />
      <Sidebar />
      <main className="layout-main">
        <Outlet />
      </main>
    </>
  )
}
