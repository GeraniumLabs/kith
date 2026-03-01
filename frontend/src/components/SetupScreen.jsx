import React, { useState } from 'react'
import { apiPost } from '../hooks/useApi'

export default function SetupScreen({ onComplete }) {
  const [familyName, setFamilyName] = useState('')
  const [memberNames, setMemberNames] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSetup = async (e) => {
    e.preventDefault()
    if (!familyName.trim()) return

    setLoading(true)
    setError('')

    try {
      // Create family
      const family = await apiPost('/families', { name: familyName.trim() })

      // Create members
      const names = memberNames.split(',').map(n => n.trim()).filter(Boolean)
      const colors = ['#3B82F6', '#EF4444', '#22C55E', '#F59E0B', '#8B5CF6', '#EC4899', '#06B6D4', '#F97316']

      for (let i = 0; i < names.length; i++) {
        await apiPost(`/families/${family.id}/members`, {
          name: names[i],
          color: colors[i % colors.length],
        })
      }

      onComplete(family.id)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="setup-screen">
      <form className="setup-card" onSubmit={handleSetup}>
        <h1>Welcome to Family Calendar</h1>
        <p>Set up your family to get started with your AI calendar secretary.</p>

        <div className="setup-field">
          <label>Family Name</label>
          <input
            type="text"
            placeholder="The Smiths"
            value={familyName}
            onChange={(e) => setFamilyName(e.target.value)}
            autoFocus
          />
        </div>

        <div className="setup-field">
          <label>Family Members (comma-separated)</label>
          <input
            type="text"
            placeholder="Alice, Bob, Charlie, Dana"
            value={memberNames}
            onChange={(e) => setMemberNames(e.target.value)}
          />
        </div>

        {error && (
          <div style={{ color: '#EF4444', fontSize: 13, marginBottom: 12 }}>{error}</div>
        )}

        <button className="setup-btn" type="submit" disabled={loading || !familyName.trim()}>
          {loading ? 'Setting up...' : 'Get Started'}
        </button>
      </form>
    </div>
  )
}
