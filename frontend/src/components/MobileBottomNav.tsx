import { Link, useLocation } from 'react-router-dom'
import { Home, Store, ShoppingCart, Package, UserRound } from 'lucide-react'
import { useAuth } from '../auth'

type MobileBottomNavProps = {
  cartCount: number
}

export function MobileBottomNav({ cartCount }: MobileBottomNavProps) {
  const { pathname } = useLocation()
  const { isAuthenticated } = useAuth()

  const accountPath = isAuthenticated ? '/account' : '/login'
  const isAccountActive =
    pathname === '/account' || pathname === '/login' || pathname === '/register'

  const items = [
    {
      to: '/',
      label: 'হোম',
      icon: Home,
      active: pathname === '/',
      badge: 0,
    },
    {
      to: '/shops',
      label: 'দোকান',
      icon: Store,
      active: pathname === '/shops',
      badge: 0,
    },
    {
      to: '/cart',
      label: 'কার্ট',
      icon: ShoppingCart,
      active: pathname === '/cart',
      badge: cartCount,
    },
    {
      to: '/orders',
      label: 'অর্ডার',
      icon: Package,
      active: pathname === '/orders',
      badge: 0,
    },
    {
      to: accountPath,
      label: 'অ্যাকাউন্ট',
      icon: UserRound,
      active: isAccountActive,
      badge: 0,
    },
  ]

  return (
    <nav className="mobile-bottom-nav" aria-label="মোবাইল নেভিগেশন">
      {items.map((item) => {
        const Icon = item.icon
        return (
          <Link
            key={item.label}
            to={item.to}
            className={`mobile-bottom-nav-item${item.active ? ' active' : ''}`}
            aria-current={item.active ? 'page' : undefined}
          >
            <span className="mobile-bottom-nav-icon">
              <Icon size={20} strokeWidth={item.active ? 2.25 : 1.9} />
              {item.badge > 0 && (
                <span className="mobile-bottom-nav-badge" aria-label={`${item.badge} টি পণ্য`}>
                  {item.badge > 99 ? '99+' : item.badge}
                </span>
              )}
            </span>
            <span className="mobile-bottom-nav-label">{item.label}</span>
          </Link>
        )
      })}
    </nav>
  )
}

export default MobileBottomNav
