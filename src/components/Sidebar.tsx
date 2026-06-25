// src/components/Sidebar.tsx
import './Sidebar.css'
import { NavLink } from 'react-router-dom'

const NAV = [
  {
    label: 'Main',
    items: [
      { to: '/', label: 'Dashboard', end: true },
      { to: '/draft', label: 'Draft' },
      { to: '/content', label: 'Content' },
      { to: '/tracker', label: 'Tracker' },
    ],
  },
  {
    label: 'Insights',
    items: [
      { to: '/analytics', label: 'Analytics' },
      { to: '/repos', label: 'Repos' },
    ],
  },
  {
    label: 'Brand',
    items: [
      { to: '/assets', label: 'Assets' },
      { to: '/settings', label: 'Settings' },
    ],
  },
]

export function Sidebar() {
  return (
    <nav className="sidebar" aria-label="Command Center">
      {NAV.map(section => (
        <div className="nav-section" key={section.label}>
          <span className="nav-section-label">{section.label}</span>
          {section.items.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
              aria-current={undefined}
            >
              {item.label}
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  )
}
