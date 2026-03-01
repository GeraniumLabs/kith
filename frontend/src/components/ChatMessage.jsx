import React from 'react'
import ReactMarkdown from 'react-markdown'

export default function ChatMessage({ role, content }) {
  const isUser = role === 'user'

  return (
    <div className={`message ${role}`}>
      <div className="message-avatar">
        {isUser ? 'You' : 'AI'}
      </div>
      <div className="message-content">
        {isUser ? (
          <p>{content}</p>
        ) : (
          <ReactMarkdown>{content}</ReactMarkdown>
        )}
      </div>
    </div>
  )
}
