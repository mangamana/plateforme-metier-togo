import { Link } from 'react-router'
import { brand } from '../../config/brand'
import { cn } from '../../utils/cn'

/** Symbole du logo (le A, le personnage et l'étoile). */
export function LogoMark({ className }: { className?: string }) {
  return (
    <img
      src={brand.logoMark}
      alt=""
      aria-hidden="true"
      width={256}
      height={256}
      className={cn('size-10 shrink-0 object-contain', className)}
    />
  )
}

/** Logo complet (avec signature) : fond transparent, à poser sur un fond clair. */
export function LogoFull({ className }: { className?: string }) {
  return <img src={brand.logo} alt={brand.name} width={900} height={567} className={cn('h-auto', className)} />
}

export function Logo({ inverted = false }: { inverted?: boolean }) {
  return (
    <Link to="/" className="flex items-center gap-2" aria-label={`${brand.name} — accueil`}>
      <LogoMark className="size-11" />
      <span className={cn('text-xl leading-tight font-extrabold tracking-tight', inverted ? 'text-white' : 'text-primary-800')}>
        {brand.name}
      </span>
    </Link>
  )
}
