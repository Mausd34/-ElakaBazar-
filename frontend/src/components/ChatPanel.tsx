import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { AlertTriangle, ArrowLeft, Check, CheckCheck, Flag, Package, Send, ShoppingBag } from 'lucide-react'
import {
  detectOffPlatformContact,
  MAX_MESSAGE_LENGTH,
  type ChatMessage,
  type Conversation,
} from '../services/messaging'

type ChatPanelProps = {
  conversation: Conversation
  currentUserId: string
  messages: ChatMessage[]
  loading: boolean
  sending: boolean
  error: string
  partnerTitle: string
  partnerSubtitle?: string
  onSend: (text: string) => Promise<void>
  onReport?: (reason: string) => Promise<void>
  onRetry?: () => void
  onBack?: () => void
  headerActions?: ReactNode
}

function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString('bn-BD', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

export function ChatPanel({
  conversation,
  currentUserId,
  messages,
  loading,
  sending,
  error,
  partnerTitle,
  partnerSubtitle,
  onSend,
  onReport,
  onRetry,
  onBack,
  headerActions,
}: ChatPanelProps) {
  const [text, setText] = useState('')
  const [validationError, setValidationError] = useState('')
  const [reportOpen, setReportOpen] = useState(false)
  const [reportReason, setReportReason] = useState('')
  const [reporting, setReporting] = useState(false)
  const threadEndRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    setValidationError('')
    setReportOpen(false)
    setReportReason('')
  }, [conversation.id])

  useEffect(() => {
    threadEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages.length, conversation.id])

  const contactWarning = detectOffPlatformContact(text)
  const showContactWarning = contactWarning.hasPhone || contactWarning.hasLink

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = text.trim()
    if (!trimmed) {
      setValidationError('মেসেজ খালি রাখা যাবে না।')
      return
    }
    if (trimmed.length > MAX_MESSAGE_LENGTH) {
      setValidationError(`মেসেজ সর্বোচ্চ ${MAX_MESSAGE_LENGTH} অক্ষরের মধ্যে লিখুন।`)
      return
    }
    setValidationError('')
    try {
      await onSend(trimmed)
      setText('')
    } catch {
      // Parent sets error banner when request fails
    }
  }

  async function handleReportSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!onReport) return
    setReporting(true)
    try {
      await onReport(reportReason.trim())
      setReportOpen(false)
      setReportReason('')
    } catch {
      // Parent sets error banner
    } finally {
      setReporting(false)
    }
  }

  return (
    <div className="chat-panel">
      <div className="chat-panel-header">
        <div className="chat-panel-title">
          {onBack && (
            <button
              type="button"
              className="chat-back-btn"
              onClick={onBack}
              aria-label="তালিকায় ফিরুন"
            >
              <ArrowLeft size={18} />
            </button>
          )}
          <div>
            <h3>{partnerTitle}</h3>
            {partnerSubtitle && <small className="muted">{partnerSubtitle}</small>}
          </div>
        </div>
        <div className="chat-header-actions">
          {headerActions}
          {conversation.is_reported ? (
            <span className="reported-badge">
              <Flag size={13} /> রিপোর্ট করা হয়েছে
            </span>
          ) : (
            onReport && (
              <button
                type="button"
                className="report-btn"
                onClick={() => setReportOpen((prev) => !prev)}
              >
                <Flag size={13} /> রিপোর্ট
              </button>
            )
          )}
        </div>
      </div>

      {reportOpen && !conversation.is_reported && (
        <form className="chat-report-bar" onSubmit={handleReportSubmit}>
          <input
            value={reportReason}
            maxLength={500}
            onChange={(e) => setReportReason(e.target.value)}
            placeholder="রিপোর্টের কারণ লিখুন (ঐচ্ছিক)"
            disabled={reporting}
          />
          <button type="submit" className="delete-button" disabled={reporting}>
            {reporting ? 'পাঠানো হচ্ছে…' : 'রিপোর্ট পাঠান'}
          </button>
          <button
            type="button"
            className="dashboard-refresh"
            disabled={reporting}
            onClick={() => setReportOpen(false)}
          >
            বাতিল
          </button>
        </form>
      )}

      {(conversation.product_info || conversation.order_info) && (
        <div className="chat-context-bar">
          {conversation.product_info && (
            <div className="chat-context-chip">
              <ShoppingBag size={15} />
              <span>
                পণ্য: <b>{conversation.product_info.name_bn || conversation.product_info.name}</b> · ৳
                {Number(conversation.product_info.price).toFixed(2)} / {conversation.product_info.unit}
              </span>
            </div>
          )}
          {conversation.order_info && (
            <div className="chat-context-chip order-chip">
              <Package size={15} />
              <span>
                অর্ডার: <b>{conversation.order_info.order_number}</b> ({conversation.order_info.status}) · ৳
                {Number(conversation.order_info.total).toFixed(2)}
              </span>
            </div>
          )}
        </div>
      )}

      {error && (
        <div className="dashboard-message error-message chat-error-banner" role="alert">
          <span>{error}</span>
          {onRetry && (
            <button type="button" className="text-link" onClick={onRetry}>
              আবার চেষ্টা করুন
            </button>
          )}
        </div>
      )}

      <div className="chat-thread" aria-live="polite">
        {loading && messages.length === 0 ? (
          <div className="chat-empty">মেসেজ লোড হচ্ছে…</div>
        ) : messages.length === 0 ? (
          <div className="chat-empty">
            <p>এখনো কোনো মেসেজ নেই। কথা শুরু করতে নিচে লিখুন।</p>
          </div>
        ) : (
          messages.map((message) => {
            const isOwn = message.sender === currentUserId
            return (
              <div
                key={message.id}
                className={`chat-bubble-row ${isOwn ? 'own' : 'other'}`}
              >
                <div className={`chat-bubble ${isOwn ? 'own' : 'other'}`}>
                  {!isOwn && <small className="chat-sender">{message.sender_name}</small>}
                  <p className="chat-text">{message.text}</p>
                  <div className="chat-meta">
                    <span>{formatTime(message.created_at)}</span>
                    {isOwn && (
                      <span className="chat-read-status" title={message.is_read ? 'পঠিত' : 'পাঠানো হয়েছে'}>
                        {message.is_read ? (
                          <>
                            <CheckCheck size={13} /> পঠিত
                          </>
                        ) : (
                          <>
                            <Check size={13} /> অপঠিত
                          </>
                        )}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            )
          })
        )}
        <div ref={threadEndRef} />
      </div>

      {showContactWarning && (
        <div className="chat-contact-warning" role="status">
          <AlertTriangle size={15} />
          <span>
            সতর্কতা: ফোন নম্বর বা বাইরের লিংক শেয়ার করে প্ল্যাটফর্মের বাইরে লেনদেন করলে অর্ডার সুরক্ষা প্রযোজ্য হবে না।
          </span>
        </div>
      )}

      {validationError && (
        <p className="error chat-validation-error" role="alert">
          {validationError}
        </p>
      )}

      <form className="chat-composer" onSubmit={handleSubmit}>
        <textarea
          rows={2}
          value={text}
          maxLength={MAX_MESSAGE_LENGTH}
          onChange={(e) => {
            setText(e.target.value)
            if (validationError) setValidationError('')
          }}
          placeholder="আপনার মেসেজ লিখুন..."
          disabled={sending}
        />
        <button
          type="submit"
          className="primary-btn chat-send-btn"
          disabled={sending || !text.trim()}
          aria-label="মেসেজ পাঠান"
        >
          <Send size={16} />
          <span>{sending ? 'পাঠানো হচ্ছে…' : 'পাঠান'}</span>
        </button>
      </form>
    </div>
  )
}

export default ChatPanel
