import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { routes } from '../routes/routes'

/** Rend l'application complète (routes réelles) à l'adresse donnée. */
export function renderApp(initialPath = '/') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  const router = createMemoryRouter(routes, { initialEntries: [initialPath] })
  const view = render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { ...view, router }
}

/** Rend une page chargée à la demande et attend son titre principal. */
export async function renderLazyPage(path: string, title: string) {
  const result = renderApp(path)
  await screen.findByRole('heading', { level: 1, name: title }, { timeout: 10_000 })
  return result
}
