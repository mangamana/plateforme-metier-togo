import { Outlet } from 'react-router'
import { MobileBottomNav } from '../components/common/MobileBottomNav'
import { PlatformBanner } from '../components/common/PlatformBanner'

/** Mise en page du fil : plein écran noir, sans en-tête ni pied de page ; seule la navigation reste en bas. */
export function FeedLayout() {
  return (
    <div className="flex h-dvh flex-col bg-black pb-16">
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2"
      >
        Aller au contenu
      </a>
      <PlatformBanner />
      <main id="contenu" className="min-h-0 flex-1">
        <Outlet />
      </main>
      <MobileBottomNav dark />
    </div>
  )
}
