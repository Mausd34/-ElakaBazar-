export type RoleNavLink = {
  to: string
  label: string
  role?: 'SHOPKEEPER' | 'DELIVERY_AGENT' | 'ADMIN'
}

const ROLE_NAV_LINKS: RoleNavLink[] = [
  { to: '/locations', label: 'এলাকা' },
  { to: '/shopkeeper/apply', label: 'দোকান আবেদন' },
  { to: '/shopkeeper', label: 'দোকানদার', role: 'SHOPKEEPER' },
  { to: '/shopkeeper/inventory', label: 'ইনভেন্টরি', role: 'SHOPKEEPER' },
  { to: '/delivery', label: 'ডেলিভারি', role: 'DELIVERY_AGENT' },
  { to: '/admin', label: 'অ্যাডমিন', role: 'ADMIN' },
]

/**
 * Returns navigation links visible to the current user based on their role.
 */
export function getRoleNavLinks(hasRole: (role: string) => boolean): RoleNavLink[] {
  return ROLE_NAV_LINKS.filter((item) => !item.role || hasRole(item.role))
}
