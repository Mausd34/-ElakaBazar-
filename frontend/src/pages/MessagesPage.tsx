import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import axios from 'axios'
import { MessageCircle, RefreshCw, Store } from 'lucide-react'
import { useAuth } from '../auth'
import { ChatPanel } from '../components/ChatPanel'
import {
  listConversations,
  listMessages,
  markConversationRead,
  reportConversation,
  sendMessage,
  startOrGetConversation,
  subscribeToConversationUpdates,
  type ChatMessage,
  type Conversation,
} from '../services/messaging'

type MessagesPageProps = {
  onUnreadChanged?: () => void
}

function extractError(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status
    if (status === 401 || status === 403) {
      return 'মেসেজ দেখতে অনুগ্রহ করে লগইন করুন।'
    }
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    const shopErr = error.response?.data?.shop
    if (Array.isArray(shopErr) && typeof shopErr[0] === 'string') {
      return 'আপনি নিজের দোকানকে ক্রেতা হিসেবে মেসেজ করতে পারবেন না।'
    }
  }
  return fallback
}

export default function MessagesPage({ onUnreadChanged }: MessagesPageProps) {
  const { user, isAuthenticated } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selectedId, setSelectedId] = useState<string>('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loadingList, setLoadingList] = useState(true)
  const [loadingChat, setLoadingChat] = useState(false)
  const [sending, setSending] = useState(false)
  const [listError, setListError] = useState('')
  const [chatError, setChatError] = useState('')
  const [unauthorized, setUnauthorized] = useState(false)
  const [mobileChatOpen, setMobileChatOpen] = useState(false)

  const shopParam = searchParams.get('shop')
  const productParam = searchParams.get('product')
  const convParam = searchParams.get('conversation')

  const selectedConversation = conversations.find((c) => c.id === selectedId) || null

  const refreshInbox = useCallback(async (silent = false) => {
    if (!silent) setLoadingList(true)
    try {
      const rows = await listConversations({ role: 'customer' })
      setConversations(rows)
      setListError('')
      setUnauthorized(false)
      return rows
    } catch (error) {
      if (axios.isAxiosError(error) && (error.response?.status === 401 || error.response?.status === 403)) {
        setUnauthorized(true)
      }
      setListError(extractError(error, 'কথোপকথনের তালিকা লোড করা যায়নি।'))
      return []
    } finally {
      if (!silent) setLoadingList(false)
    }
  }, [])

  const loadActiveChat = useCallback(
    async (conversationId: string, silent = false) => {
      if (!conversationId) return
      if (!silent) setLoadingChat(true)
      try {
        const rows = await listMessages(conversationId)
        setMessages(rows)
        setChatError('')

        const hasUnreadFromOther = rows.some(
          (msg) => !msg.is_read && msg.sender !== user?.id,
        )
        if (hasUnreadFromOther) {
          await markConversationRead(conversationId)
          setMessages((prev) =>
            prev.map((msg) => (msg.sender !== user?.id ? { ...msg, is_read: true } : msg)),
          )
          setConversations((prev) =>
            prev.map((conv) => (conv.id === conversationId ? { ...conv, unread_count: 0 } : conv)),
          )
          onUnreadChanged?.()
        }
      } catch (error) {
        if (axios.isAxiosError(error) && (error.response?.status === 401 || error.response?.status === 403)) {
          setUnauthorized(true)
        }
        setChatError(extractError(error, 'মেসেজ লোড করা যায়নি।'))
      } finally {
        if (!silent) setLoadingChat(false)
      }
    },
    [user?.id, onUnreadChanged],
  )

  useEffect(() => {
    if (!isAuthenticated) {
      setUnauthorized(true)
      setLoadingList(false)
      return
    }

    let cancelled = false
    async function init() {
      let targetId = convParam || ''
      if (shopParam) {
        try {
          const started = await startOrGetConversation({
            shop: Number(shopParam),
            product: productParam ? Number(productParam) : undefined,
          })
          if (cancelled) return
          targetId = started.id
          setSearchParams({ conversation: started.id }, { replace: true })
          setMobileChatOpen(true)
        } catch (error) {
          if (!cancelled) {
            setListError(extractError(error, 'দোকানের সাথে চ্যাট শুরু করা যায়নি।'))
          }
        }
      }

      const rows = await refreshInbox(false)
      if (cancelled) return

      if (targetId && rows.some((row) => row.id === targetId)) {
        setSelectedId(targetId)
        setMobileChatOpen(true)
      } else if (!targetId && rows.length > 0) {
        setSelectedId((prev) => prev || rows[0].id)
      }
    }

    void init()
    return () => {
      cancelled = true
    }
  }, [isAuthenticated, shopParam, productParam, convParam, refreshInbox, setSearchParams])

  useEffect(() => {
    if (!selectedId || !isAuthenticated) return
    void loadActiveChat(selectedId, false)

    return subscribeToConversationUpdates({
      activeIntervalMs: 5000,
      onRefresh: async () => {
        await loadActiveChat(selectedId, true)
        await refreshInbox(true)
      },
    })
  }, [selectedId, isAuthenticated, loadActiveChat, refreshInbox])

  async function handleSend(text: string) {
    if (!selectedId) return
    setSending(true)
    setChatError('')
    try {
      const created = await sendMessage(selectedId, text)
      setMessages((prev) => [...prev, created])
      setConversations((prev) =>
        prev.map((conv) =>
          conv.id === selectedId
            ? {
                ...conv,
                latest_message: created,
                last_message_at: created.created_at,
              }
            : conv,
        ),
      )
      onUnreadChanged?.()
    } catch (error) {
      setChatError(extractError(error, 'মেসেজ পাঠানো যায়নি। আবার চেষ্টা করুন।'))
      throw error
    } finally {
      setSending(false)
    }
  }

  async function handleReport(reason: string) {
    if (!selectedId) return
    setChatError('')
    try {
      const updated = await reportConversation(selectedId, reason)
      setConversations((prev) =>
        prev.map((conv) => (conv.id === updated.id ? updated : conv)),
      )
    } catch (error) {
      setChatError(extractError(error, 'কথোপকথন রিপোর্ট করা যায়নি।'))
      throw error
    }
  }

  function selectConversation(conversation: Conversation) {
    setSelectedId(conversation.id)
    setMobileChatOpen(true)
    setSearchParams({ conversation: conversation.id }, { replace: true })
  }

  if (unauthorized) {
    return (
      <main className="page">
        <div className="empty">
          <MessageCircle size={34} />
          <h3>মেসেজ দেখতে লগইন করুন</h3>
          <p>দোকানের সাথে কথা বলতে আপনার অ্যাকাউন্টে লগইন প্রয়োজন।</p>
          <Link className="primary-btn" to="/login">
            লগইন করুন
          </Link>
        </div>
      </main>
    )
  }

  return (
    <main className="page messages-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">CUSTOMER INBOX</span>
          <h1>আমার মেসেজ</h1>
          <p className="muted">স্থানীয় দোকানদারদের সাথে সরাসরি পণ্যের খোঁজ ও কথা বলুন।</p>
        </div>
        <button
          type="button"
          className="secondary-btn"
          disabled={loadingList}
          onClick={() => void refreshInbox(false)}
        >
          <RefreshCw size={15} /> রিফ্রেশ
        </button>
      </div>

      {listError && (
        <div className="dashboard-message error-message" role="alert">
          {listError}
        </div>
      )}

      {loadingList ? (
        <div className="empty">
          <MessageCircle size={32} />
          <p>কথোপকথন লোড হচ্ছে…</p>
        </div>
      ) : conversations.length === 0 ? (
        <div className="empty">
          <MessageCircle size={36} />
          <h3>এখনো কোনো মেসেজ নেই</h3>
          <p>যেকোনো দোকান বা পণ্যের পাশে থাকা &ldquo;দোকানকে মেসেজ করুন&rdquo; বাটনে ক্লিক করে কথা শুরু করুন।</p>
          <Link className="primary-btn" to="/shops">
            দোকান দেখুন
          </Link>
        </div>
      ) : (
        <div className={`messages-layout ${mobileChatOpen ? 'chat-open' : ''}`}>
          <aside className="conversation-list" aria-label="কথোপকথনের তালিকা">
            {conversations.map((conv) => (
              <button
                type="button"
                key={conv.id}
                className={`conversation-item ${conv.id === selectedId ? 'selected' : ''}`}
                onClick={() => selectConversation(conv)}
              >
                <div className="conversation-avatar">
                  <Store size={19} />
                </div>
                <div className="conversation-meta">
                  <div className="conversation-top">
                    <b>{conv.shop_name}</b>
                    {conv.unread_count > 0 && (
                      <span className="unread-pill">{conv.unread_count}</span>
                    )}
                  </div>
                  <small className="muted">{conv.shop_area_name}</small>
                  <p className="conversation-preview">
                    {conv.latest_message
                      ? conv.latest_message.text
                      : conv.product_info
                        ? `পণ্য: ${conv.product_info.name_bn || conv.product_info.name}`
                        : 'নতুন কথোপকথন'}
                  </p>
                </div>
              </button>
            ))}
          </aside>

          <section className="conversation-thread-wrap">
            {selectedConversation && user ? (
              <ChatPanel
                conversation={selectedConversation}
                currentUserId={user.id}
                messages={messages}
                loading={loadingChat}
                sending={sending}
                error={chatError}
                partnerTitle={selectedConversation.shop_name}
                partnerSubtitle={selectedConversation.shop_area_name}
                onSend={handleSend}
                onReport={handleReport}
                onRetry={() => void loadActiveChat(selectedConversation.id, false)}
                onBack={() => setMobileChatOpen(false)}
              />
            ) : (
              <div className="empty">
                <MessageCircle size={32} />
                <p>বাম দিক থেকে একটি দোকান নির্বাচন করুন।</p>
              </div>
            )}
          </section>
        </div>
      )}
    </main>
  )
}
