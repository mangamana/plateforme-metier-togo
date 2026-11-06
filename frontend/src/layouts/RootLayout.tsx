import { Outlet } from 'react-router'
import { LanguageProvider } from '../i18n'
import { AuthProvider } from '../modules/auth/AuthContext'

/** Racine de l'application : la session et la langue sont disponibles pour toutes les pages. */
export function RootLayout() {
  return (
    <AuthProvider>
      <LanguageProvider>
        <Outlet />
      </LanguageProvider>
    </AuthProvider>
  )
}
