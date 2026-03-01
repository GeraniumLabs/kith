import React from 'react'

const QUICK_ACTIONS = [
  { label: "What's everyone doing today?", icon: '📅' },
  { label: "Schedule a family dinner", icon: '🍽️' },
  { label: "Who's free this weekend?", icon: '🔍' },
  { label: "Remind me about tomorrow's events", icon: '🔔' },
]

export default function Sidebar({ familyName, members, onQuickAction }) {
  return (
    <div className="sidebar">
      <h1>{familyName || 'Family Calendar'}</h1>
      <div className="subtitle">AI Secretary</div>

      <div className="members-section">
        <h3>Family Members</h3>
        {members.length === 0 ? (
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', padding: '8px' }}>
            No members yet. Ask the AI to add someone!
          </div>
        ) : (
          members.map((m) => (
            <div key={m.id} className="member-item">
              <div className="member-dot" style={{ background: m.color }} />
              <span className="member-name">{m.name}</span>
            </div>
          ))
        )}
      </div>

      <div className="quick-actions">
        <h3 style={{ fontSize: 12, textTransform: 'uppercase', color: 'var(--text-secondary)', marginBottom: 8, letterSpacing: '0.05em' }}>
          Quick Actions
        </h3>
        {QUICK_ACTIONS.map((action, i) => (
          <button
            key={i}
            className="quick-action-btn"
            onClick={() => onQuickAction(action.label)}
          >
            <span>{action.icon}</span>
            <span>{action.label}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
