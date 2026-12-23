import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'
import { Route, Routes, useLocation } from 'react-router-dom'
import { CosmosBackground } from './components/CosmosBackground'
import { Sidebar } from './components/Sidebar'
import { useIsMobile } from './hooks/useIsMobile'
import { Overview } from './pages/Overview'
import { About } from './pages/About'
import { Comparison } from './pages/Comparison'
import { ImageAnalysis } from './pages/ImageAnalysis'
import { NotFound } from './pages/NotFound'
import { Photometry } from './pages/Photometry'
import { SyntheticLab } from './pages/SyntheticLab'

const COLLAPSE_KEY = 'stellix.sidebar.collapsed'

export default function App() {
  const location = useLocation()
  const mobile = useIsMobile()
  const reduce = useReducedMotion()
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(COLLAPSE_KEY) === '1')
  const [drawerOpen, setDrawerOpen] = useState(false)

  const toggle = () => {
    setCollapsed((c) => {
      localStorage.setItem(COLLAPSE_KEY, c ? '0' : '1')
      return !c
    })
  }
  const offset = mobile ? 0 : collapsed ? 76 : 264

  return (
    <>
      <CosmosBackground />
      <Sidebar
        collapsed={collapsed}
        onToggle={toggle}
        mobile={mobile}
        open={drawerOpen}
        onOpenChange={setDrawerOpen}
      />
      <motion.main
        className="relative z-10 min-h-full"
        animate={{ paddingLeft: offset }}
        initial={false}
        transition={{ type: 'spring', stiffness: 300, damping: 32 }}
        style={{ paddingTop: mobile ? 56 : 0 }}
      >
        <AnimatePresence mode="wait">
          <motion.div
            key={location.pathname}
            initial={reduce ? false : { opacity: 0, y: 18, filter: 'blur(6px)' }}
            animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
            exit={reduce ? { opacity: 0 } : { opacity: 0, y: -12, filter: 'blur(6px)' }}
            transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
          >
            <Routes location={location}>
              <Route path="/" element={<Overview />} />
              <Route path="/goruntu-analizi" element={<ImageAnalysis />} />
              <Route path="/fotometri" element={<Photometry />} />
              <Route path="/sentetik-laboratuvar" element={<SyntheticLab />} />
              <Route path="/karsilastirma" element={<Comparison />} />
              <Route path="/hakkinda" element={<About />} />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </motion.div>
        </AnimatePresence>
      </motion.main>
    </>
  )
}
