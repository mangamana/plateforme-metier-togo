import { useEffect } from 'react'
import { useLocation } from 'react-router'

/** Remonte en haut à chaque changement de page, ou défile vers l'ancre (#section) demandée. */
export function ScrollManager() {
  const { pathname, hash } = useLocation()

  useEffect(() => {
    if (hash) {
      document.getElementById(hash.slice(1))?.scrollIntoView()
      return
    }
    window.scrollTo?.(0, 0)
  }, [pathname, hash])

  return null
}
