import { api } from '../api'

export type ConversationProduct = {
  id: number
  product_id: number
  name: string
  name_bn: string
  unit: string
  price: string
  image_url: string
}

export type ConversationOrder = {
  id: string
  order_number: string
  status: string
  total: string
  created_at: string
}

export type ChatMessage = {
  id: string
  conversation: string
  sender: string
  sender_name: string
  sender_role: string
  text: string
  is_read: boolean
  created_at: string
}

export type Conversation = {
  id: string
  customer: string
  customer_name: string
  shop: number
  shop_name: string
  shop_area_name: string
  shop_owner_id: string
  product: number | null
  product_info: ConversationProduct | null
  order: string | null
  order_info: ConversationOrder | null
  latest_message: ChatMessage | null
  unread_count: number
  is_reported: boolean
  report_reason: string
  reported_at: string | null
  reported_by_name: string | null
  last_message_at: string | null
  created_at: string
  updated_at: string
}

export type UnreadSummary = {
  unread_count: number
  customer_unread: number
  shopkeeper_unread: number
}

export type ReportedConversationDetail = Conversation & {
  messages: ChatMessage[]
}

export const MAX_MESSAGE_LENGTH = 2000

const PHONE_PATTERN = /(?:\+?88[\s-]?)?01[3-9](?:[\s-]?\d){8}|(?:\+?৮৮[\s-]?)?০১[৩-৯](?:[\s-]?[০-৯]){8}/
const LINK_PATTERN = /(https?:\/\/|www\.|[a-z0-9-]+\.(?:com|net|org|bd|me|ly|io|xyz|info|co)\b)/i

export function detectOffPlatformContact(text: string): {
  hasPhone: boolean
  hasLink: boolean
} {
  return {
    hasPhone: PHONE_PATTERN.test(text),
    hasLink: LINK_PATTERN.test(text),
  }
}

export async function listConversations(params?: {
  role?: 'customer' | 'shopkeeper'
  shop?: number | string
}): Promise<Conversation[]> {
  const response = await api.get('/messages/conversations/', { params })
  return response.data.results ?? response.data
}

export async function startOrGetConversation(payload: {
  shop: number
  product?: number
  order?: string
}): Promise<Conversation> {
  const response = await api.post('/messages/conversations/', payload)
  return response.data
}

export async function getConversation(conversationId: string): Promise<Conversation> {
  const response = await api.get(`/messages/conversations/${conversationId}/`)
  return response.data
}

export async function updateConversationLinks(
  conversationId: string,
  payload: { product?: number | null; order?: string | null },
): Promise<Conversation> {
  const response = await api.patch(`/messages/conversations/${conversationId}/`, payload)
  return response.data
}

export async function listMessages(conversationId: string): Promise<ChatMessage[]> {
  const response = await api.get(`/messages/conversations/${conversationId}/messages/`)
  return response.data.results ?? response.data
}

export async function sendMessage(conversationId: string, text: string): Promise<ChatMessage> {
  const response = await api.post(`/messages/conversations/${conversationId}/messages/`, { text })
  return response.data
}

export async function markConversationRead(
  conversationId: string,
): Promise<{ updated: number; unread_count: number }> {
  const response = await api.post(`/messages/conversations/${conversationId}/read/`)
  return response.data
}

export async function listConversationOrders(
  conversationId: string,
): Promise<ConversationOrder[]> {
  const response = await api.get(`/messages/conversations/${conversationId}/orders/`)
  return response.data
}

export async function getUnreadCount(): Promise<UnreadSummary> {
  const response = await api.get('/messages/unread-count/')
  return response.data
}

export async function reportConversation(
  conversationId: string,
  reason: string,
): Promise<Conversation> {
  const response = await api.post(`/messages/conversations/${conversationId}/report/`, { reason })
  return response.data
}

export async function listReportedConversations(): Promise<Conversation[]> {
  const response = await api.get('/messages/admin/reported/')
  return response.data.results ?? response.data
}

export async function getReportedConversationDetail(
  conversationId: string,
): Promise<ReportedConversationDetail> {
  const response = await api.get(`/messages/admin/reported/${conversationId}/`)
  return response.data
}

export type RealtimeSubscriptionOptions = {
  onRefresh: () => void | Promise<void>
  activeIntervalMs?: number
}

/**
 * Visibility-aware polling transport for active conversations.
 * Structured as a subscription helper so a WebSocket client can replace it later.
 */
export function subscribeToConversationUpdates({
  onRefresh,
  activeIntervalMs = 5000,
}: RealtimeSubscriptionOptions): () => void {
  let timerId: number | null = null
  let disposed = false

  const clearTimer = () => {
    if (timerId !== null) {
      window.clearInterval(timerId)
      timerId = null
    }
  }

  const startTimer = () => {
    clearTimer()
    if (disposed || document.visibilityState === 'hidden') return
    timerId = window.setInterval(() => {
      if (document.visibilityState !== 'hidden') {
        void onRefresh()
      }
    }, activeIntervalMs)
  }

  const handleVisibilityChange = () => {
    if (document.visibilityState === 'hidden') {
      clearTimer()
    } else {
      void onRefresh()
      startTimer()
    }
  }

  startTimer()
  document.addEventListener('visibilitychange', handleVisibilityChange)

  return () => {
    disposed = true
    clearTimer()
    document.removeEventListener('visibilitychange', handleVisibilityChange)
  }
}
