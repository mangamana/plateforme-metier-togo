import { Outlet } from 'react-router'
import { PlatformBanner } from '../components/common/PlatformBanner'
import { MobileBottomNav } from '../components/common/MobileBottomNav'
import { ScrollManager } from '../components/common/ScrollManager'
import { SiteFooter } from '../components/common/SiteFooter'
import { SiteHeader } from '../components/common/SiteHeader'

export function MainLayout() {
  return (
    <div className="flex min-h-dvh flex-col pb-14 lg:pb-0">
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2"
      >
        Aller au contenu
      </a>
      <ScrollManager />
      <PlatformBanner />
      <SiteHeader />
      <main id="contenu" className="flex-1">
        <Outlet />
      </main>
      <SiteFooter />
      <MobileBottomNav />
    </div>
  )
}
