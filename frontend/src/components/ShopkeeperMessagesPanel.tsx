import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import axios from 'axios'
import { MessageCircle, Package, RefreshCw, UserRound } from 'lucide-react'
import { useAuth } from '../auth'
import { ChatPanel } from './ChatPanel'
import {
  listConversationOrders,
  listConversations,
  listMessages,
  markConversationRead,
  reportConversation,
  sendMessage,
  subscribeToConversationUpdates,
  updateConversationLinks,
  type ChatMessage,
  type Conversation,
  type ConversationOrder,
} from '../services/messaging'

type ShopkeeperMessagesPanelProps = {
  onUnreadChanged?: () => void
}

function formatShortTime(iso: string | null): string {
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleString('bn-BD', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return ''
  }
}

function extractError(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status
    if (status === 401 || status === 403) {
      return 'এই সেকশন দেখতে Shopkeeper অ্যাকাউন্ট দিয়ে লগইন করুন।'
    }
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
  }
  return fallback
}

export function ShopkeeperMessagesPanel({ onUnreadChanged }: ShopkeeperMessagesPanelProps) {
  const { user, isAuthenticated, hasRole } = useAuth()
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [orders, setOrders] = useState<ConversationOrder[]>([])
  const [loadingList, setLoadingList] = useState(true)
  const [loadingChat, setLoadingChat] = useState(false)
  const [sending, setSending] = useState(false)
  const [linkingOrder, setLinkingOrder] = useState(false)
  const [listError, setListError] = useState('')
  const [chatError, setChatError] = useState('')
  const [unauthorized, setUnauthorized] = useState(false)
  const [mobileChatOpen, setMobileChatOpen] = useState(false)

  const selectedConversation = conversations.find((c) => c.id === selectedId) || null

  const refreshInbox = useCallback(async (silent = false) => {
    if (!silent) setLoadingList(true)
    try {
      const rows = await listConversations({ role: 'shopkeeper' })
      setConversations(rows)
      setListError('')
      setUnauthorized(false)
      if (rows.length > 0) {
        setSelectedId((prev) => (prev && rows.some((r) => r.id === prev) ? prev : rows[0].id))
      }
      return rows
    } catch (error) {
      if (axios.isAxiosError(error) && (error.response?.status === 401 || error.response?.status === 403)) {
        setUnauthorized(true)
      }
      setListError(extractError(error, 'ক্রেতাদের মেসেজ তালিকা লোড করা যায়নি।'))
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
        const [msgRows, orderRows] = await Promise.all([
          listMessages(conversationId),
          silent ? Promise.resolve(null) : listConversationOrders(conversationId),
        ])
        setMessages(msgRows)
        if (orderRows !== null) setOrders(orderRows)
        setChatError('')

        const hasUnreadFromCustomer = msgRows.some(
          (msg) => !msg.is_read && msg.sender !== user?.id,
        )
        if (hasUnreadFromCustomer) {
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
        setChatError(extractError(error, 'কথোপকথন লোড করা যায়নি।'))
      } finally {
        if (!silent) setLoadingChat(false)
      }
    },
    [user?.id, onUnreadChanged],
  )

  useEffect(() => {
    if (!isAuthenticated || !hasRole('SHOPKEEPER')) {
      setUnauthorized(true)
      setLoadingList(false)
      return
    }
    void refreshInbox(false)
  }, [isAuthenticated, hasRole, refreshInbox])

  useEffect(() => {
    if (!selectedId || !isAuthenticated || !hasRole('SHOPKEEPER')) return
    void loadActiveChat(selectedId, false)

    return subscribeToConversationUpdates({
      activeIntervalMs: 5000,
      onRefresh: async () => {
        await loadActiveChat(selectedId, true)
        await refreshInbox(true)
      },
    })
  }, [selectedId, isAuthenticated, hasRole, loadActiveChat, refreshInbox])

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
      setChatError(extractError(error, 'উত্তর পাঠানো যায়নি। আবার চেষ্টা করুন।'))
      throw error
    } finally {
      setSending(false)
    }
  }

  async function handleOrderLinkChange(orderId: string) {
    if (!selectedConversation) return
    setLinkingOrder(true)
    setChatError('')
    try {
      const updated = await updateConversationLinks(selectedConversation.id, {
        order: orderId || null,
      })
      setConversations((prev) =>
        prev.map((conv) => (conv.id === updated.id ? updated : conv)),
      )
    } catch (error) {
      setChatError(extractError(error, 'অর্ডার যুক্ত করা যায়নি।'))
    } finally {
      setLinkingOrder(false)
    }
  }

  async function handleReport(reason: string) {
    if (!selectedConversation) return
    setChatError('')
    try {
      const updated = await reportConversation(selectedConversation.id, reason)
      setConversations((prev) =>
        prev.map((conv) => (conv.id === updated.id ? updated : conv)),
      )
    } catch (error) {
      setChatError(extractError(error, 'কথোপকথন রিপোর্ট করা যায়নি।'))
      throw error
    }
  }

  return (
    <section className="dashboard-panel" id="shopkeeper-messages">
      <div className="dashboard-section-title">
        <div>
          <h2>ক্রেতাদের মেসেজ</h2>
          <p className="muted">আপনার দোকানের ক্রেতাদের প্রশ্ন ও অর্ডার-সংক্রান্ত বার্তার উত্তর দিন।</p>
        </div>
        <button
          type="button"
          className="dashboard-refresh"
          disabled={loadingList}
          onClick={() => void refreshInbox(false)}
        >
          <RefreshCw size={14} /> রিফ্রেশ
        </button>
      </div>

      {unauthorized ? (
        <div className="dashboard-message error-message" role="alert">
          ক্রেতাদের মেসেজ দেখতে Shopkeeper অ্যাকাউন্ট দিয়ে লগইন করুন।{' '}
          <Link className="text-link" to="/login">
            লগইন করুন
          </Link>
        </div>
      ) : (
        <>
          {listError && (
            <div className="dashboard-message error-message" role="alert">
              {listError}
            </div>
          )}

          {loadingList ? (
            <div className="empty dashboard-empty">
              <MessageCircle size={30} />
              <p>মেসেজ ইনবক্স লোড হচ্ছে…</p>
            </div>
          ) : conversations.length === 0 ? (
            <div className="empty dashboard-empty">
              <MessageCircle size={30} />
              <p>এখনো কোনো ক্রেতা মেসেজ করেননি।</p>
            </div>
          ) : (
            <div className={`messages-layout ${mobileChatOpen ? 'chat-open' : ''}`}>
              <aside className="conversation-list" aria-label="দোকানের কথোপকথন">
                {conversations.map((conv) => {
                  const timeValue =
                    conv.latest_message?.created_at || conv.last_message_at || conv.updated_at
                  return (
                    <button
                      type="button"
                      key={conv.id}
                      className={`conversation-item ${conv.id === selectedId ? 'selected' : ''}`}
                      onClick={() => {
                        setSelectedId(conv.id)
                        setMobileChatOpen(true)
                      }}
                    >
                      <div className="conversation-avatar">
                        <UserRound size={18} />
                      </div>
                      <div className="conversation-meta">
                        <div className="conversation-top">
                          <b>{conv.customer_name}</b>
                          <div className="conversation-top-right">
                            {timeValue && (
                              <small className="muted">{formatShortTime(timeValue)}</small>
                            )}
                            {conv.unread_count > 0 && (
                              <span className="unread-pill">{conv.unread_count}</span>
                            )}
                          </div>
                        </div>
                        <small className="muted">{conv.shop_name}</small>
                        <p className="conversation-preview">
                          {conv.latest_message
                            ? conv.latest_message.text
                            : conv.product_info
                              ? `পণ্য: ${conv.product_info.name_bn || conv.product_info.name}`
                              : 'নতুন কথোপকথন'}
                        </p>
                      </div>
                    </button>
                  )
                })}
              </aside>

              <div className="conversation-thread-wrap">
                {selectedConversation && user ? (
                  <ChatPanel
                    conversation={selectedConversation}
                    currentUserId={user.id}
                    messages={messages}
                    loading={loadingChat}
                    sending={sending}
                    error={chatError}
                    partnerTitle={selectedConversation.customer_name}
                    partnerSubtitle={selectedConversation.shop_name}
                    onSend={handleSend}
                    onReport={handleReport}
                    onRetry={() => void loadActiveChat(selectedConversation.id, false)}
                    onBack={() => setMobileChatOpen(false)}
                    headerActions={
                      <label className="order-link-control">
                        <Package size={14} />
                        <select
                          aria-label="অর্ডার যুক্ত করুন"
                          value={selectedConversation.order || ''}
                          disabled={linkingOrder}
                          onChange={(e) => void handleOrderLinkChange(e.target.value)}
                        >
                          <option value="">অর্ডার যুক্ত করুন (ঐচ্ছিক)</option>
                          {orders.map((order) => (
                            <option key={order.id} value={order.id}>
                              {order.order_number} · {order.status} · ৳{Number(order.total).toFixed(0)}
                            </option>
                          ))}
                        </select>
                      </label>
                    }
                  />
                ) : (
                  <div className="empty dashboard-empty">
                    <MessageCircle size={30} />
                    <p>উত্তর দিতে একটি কথোপকথন নির্বাচন করুন।</p>
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  )
}

export default ShopkeeperMessagesPanel
