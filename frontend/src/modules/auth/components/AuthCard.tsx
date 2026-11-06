import type { ReactNode } from 'react'
import { LogoMark } from '../../../components/common/Logo'
import { Container } from '../../../components/ui/Container'

/** Mise en page commune des écrans d'authentification (mobile d'abord). */
export function AuthCard({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string
  subtitle?: ReactNode
  children: ReactNode
  footer?: ReactNode
}) {
  return (
    <Container className="max-w-lg py-10 sm:py-16">
      <div className="rounded-3xl border border-line bg-white p-6 shadow-sm sm:p-8">
        <LogoMark className="mb-5 size-16" />
        <h1 className="text-2xl font-bold text-primary-900">{title}</h1>
        {subtitle && <p className="mt-2 text-muted">{subtitle}</p>}
        <div className="mt-6">{children}</div>
      </div>
      {footer && <div className="mt-6 text-center text-sm text-muted">{footer}</div>}
    </Container>
  )
}
