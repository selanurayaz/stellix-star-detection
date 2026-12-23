import { AnimatePresence, motion } from 'motion/react'
import { Menu, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { NAV_ITEMS } from '../lib/nav'
import { Logo, LogoMark } from './Logo'

interface Props {
  collapsed: boolean
  onToggle: () => void
  mobile: boolean
  open: boolean
  onOpenChange: (open: boolean) => void
}

function NavList({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  return (
    <nav className="mt-6 flex flex-col gap-1.5 px-3" aria-label="Ana gezinme">
      {NAV_ITEMS.map((item) => (
        <NavLink
          key={item.path}
          to={item.path}
          end={item.path === '/'}
          onClick={onNavigate}
          title={collapsed ? item.label : undefined}
          className="group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm no-underline"
        >
          {({ isActive }) => (
            <>
              {isActive && (
                <motion.span
                  layoutId="nav-active"
                  className="absolute inset-0 rounded-xl border border-aqua/30 bg-gradient-to-r from-nebula/20 via-cosmic/10 to-transparent"
                  transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                >
                  <span className="absolute top-2 bottom-2 -left-px w-[3px] rounded-full bg-aqua shadow-[0_0_12px_2px_rgba(45,212,191,0.8)]" />
                </motion.span>
              )}
              <item.icon
                size={19}
                className={`relative shrink-0 transition-colors ${
                  isActive ? 'text-aqua' : 'text-mist group-hover:text-starlight'
                }`}
              />
              {!collapsed && (
                <span
                  className={`relative whitespace-nowrap ${
                    isActive ? 'font-semibold text-white' : 'text-mist group-hover:text-ink'
                  }`}
                >
                  {item.label}
                </span>
              )}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  )
}

/** Collapsible icon navigation (desktop) or slide-in drawer (mobile). */
export function Sidebar({ collapsed, onToggle, mobile, open, onOpenChange }: Props) {
  if (mobile) {
    return (
      <>
        <header className="glass fixed inset-x-0 top-0 z-40 flex h-14 items-center justify-between rounded-none border-x-0 border-t-0 px-4">
          <Logo markSize={30} />
          <button aria-label="Menüyü aç" onClick={() => onOpenChange(true)} className="text-ink">
            <Menu />
          </button>
        </header>
        <AnimatePresence>
          {open && (
            <>
              <motion.div
                className="fixed inset-0 z-40 bg-black/60"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => onOpenChange(false)}
              />
              <motion.aside
                className="glass fixed top-0 bottom-0 left-0 z-50 w-72 rounded-none border-y-0 border-l-0"
                initial={{ x: -300 }}
                animate={{ x: 0 }}
                exit={{ x: -300 }}
                transition={{ type: 'spring', stiffness: 320, damping: 34 }}
              >
                <div className="flex items-center justify-between px-5 pt-5">
                  <Logo markSize={34} />
                  <button aria-label="Menüyü kapat" onClick={() => onOpenChange(false)}>
                    <X />
                  </button>
                </div>
                <NavList collapsed={false} onNavigate={() => onOpenChange(false)} />
              </motion.aside>
            </>
          )}
        </AnimatePresence>
      </>
    )
  }

  return (
    <motion.aside
      className="glass fixed top-0 bottom-0 left-0 z-30 flex flex-col rounded-none border-y-0 border-l-0"
      animate={{ width: collapsed ? 76 : 264 }}
      transition={{ type: 'spring', stiffness: 300, damping: 32 }}
    >
      <div className={`flex items-center px-4 pt-5 ${collapsed ? 'justify-center' : ''}`}>
        {collapsed ? <LogoMark size={36} /> : <Logo markSize={38} />}
      </div>
      <NavList collapsed={collapsed} />
      <div className="mt-auto p-3">
        {!collapsed && (
          <p className="mb-3 px-2 text-[0.7rem] leading-relaxed text-mist/80">
            Cosmic Observatory
            <br />
            Sayısal Görüntü İşleme projesi
          </p>
        )}
        <button
          onClick={onToggle}
          aria-label={collapsed ? 'Menüyü genişlet' : 'Menüyü daralt'}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/5 py-2 text-xs text-mist transition-colors hover:border-aqua/30 hover:text-starlight"
        >
          {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          {!collapsed && 'Daralt'}
        </button>
      </div>
    </motion.aside>
  )
}
