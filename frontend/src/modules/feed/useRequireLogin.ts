import { useLocation, useNavigate } from 'react-router'
import { paths } from '../../routes/paths'
import { useAuth } from '../auth/useAuth'

/** Renvoie une fonction qui exécute l'action si la personne est connectée, sinon l'envoie se connecter puis la ramène ici. */
export function useRequireLogin() {
  const { status } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  return (action: () => void) => {
    if (status === 'authenticated') action()
    else navigate(paths.login, { state: { from: location.pathname + location.search } })
  }
}
