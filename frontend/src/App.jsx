import React, { useState, useEffect, useRef, useCallback } from 'react'
import ChatMessage from './components/ChatMessage'
import Sidebar from './components/Sidebar'
import SetupScreen from './components/SetupScreen'
import { apiPost, apiGet } from './hooks/useApi'

export default function App() {
  const [familyId, setFamilyId] = useState(() => localStorage.getItem('familyId') || '')
  const [familyName, setFamilyName] = useState('')
  const [members, setMembers] = useState([])
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [conversationId, setConversationId] = useState(null)
  const messagesEndRef = useRef(null)

  // Scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Load family data
  useEffect(() => {
    if (!familyId) return
    localStorage.setItem('familyId', familyId)

    const load = async () => {
      try {
        const family = await apiGet(`/families/${familyId}`)
        setFamilyName(family.name)
        const memberList = await apiGet(`/families/${familyId}/members`)
        setMembers(memberList)
      } catch {
        // Family may have been deleted
        localStorage.removeItem('familyId')
        setFamilyId('')
      }
    }
    load()
  }, [familyId])

  const sendMessage = useCallback(async (text) => {
    if (!text.trim() || loading) return

    const userMsg = { role: 'user', content: text.trim() }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const resp = await apiPost('/chat', {
        family_id: familyId,
        message: text.trim(),
        conversation_id: conversationId,
      })

      setConversationId(resp.conversation_id)
      setMessages(prev => [...prev, { role: 'assistant', content: resp.reply }])

      // Refresh members in case the AI created/modified them
      const memberList = await apiGet(`/families/${familyId}/members`)
      setMembers(memberList)
    } catch (err) {
      setMessages(prev => [
        ...prev,
        { role: 'assistant', content: `Sorry, something went wrong: ${err.message}` },
      ])
    } finally {
      setLoading(false)
    }
  }, [familyId, conversationId, loading])

  const handleSubmit = (e) => {
    e.preventDefault()
    sendMessage(input)
  }

  const handleQuickAction = (text) => {
    sendMessage(text)
  }

  const handleSetupComplete = (newFamilyId) => {
    setFamilyId(newFamilyId)
    setMessages([{
      role: 'assistant',
      content: "Hi! I'm your family calendar secretary. I can help you schedule events, check who's free, set reminders, and keep everyone organized. What would you like to do?",
    }])
  }

  // Show setup if no family
  if (!familyId) {
    return <SetupScreen onComplete={handleSetupComplete} />
  }

  return (
    <div className="app-container">
      <Sidebar
        familyName={familyName}
        members={members}
        onQuickAction={handleQuickAction}
      />

      <div className="main-content">
        <div className="chat-area">
          <div className="chat-header">
            <h2>Chat with your Calendar Secretary</h2>
          </div>

          <div className="chat-messages">
            {messages.length === 0 && (
              <div style={{
                textAlign: 'center',
                color: 'var(--text-secondary)',
                marginTop: '20vh',
                fontSize: 15,
              }}>
                <div style={{ fontSize: 48, marginBottom: 16 }}>📅</div>
                <div>Ask me anything about your family&apos;s schedule!</div>
                <div style={{ fontSize: 13, marginTop: 8 }}>
                  Try: &quot;Schedule soccer practice for Alex on Saturdays at 10am&quot;
                </div>
              </div>
            )}

            {messages.map((msg, i) => (
              <ChatMessage key={i} role={msg.role} content={msg.content} />
            ))}

            {loading && (
              <div className="message assistant">
                <div className="message-avatar">AI</div>
                <div className="message-content">
                  <div className="typing-indicator">
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                  </div>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          <div className="chat-input-area">
            <form className="chat-input-wrapper" onSubmit={handleSubmit}>
              <input
                className="chat-input"
                type="text"
                placeholder="Ask about schedules, create events, check availability..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={loading}
                autoFocus
              />
              <button className="send-btn" type="submit" disabled={loading || !input.trim()}>
                Send
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  )
}
