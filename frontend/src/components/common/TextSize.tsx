import { ALargeSmall } from 'lucide-react'
import { useState } from 'react'
import { applyTextSize, readTextSize, TEXT_SIZE_KEY, TEXT_SIZES as SIZES, type TextSize as Size } from './textSizeStorage'

/** Bouton « Aa » : change la taille du texte de tout le site (normal → grand → très grand) et s'en souvient. */
export function TextSizeButton() {
  const [size, setSize] = useState<Size>(readTextSize)
  const index = SIZES.findIndex((item) => item.value === size)
  const next = SIZES[(index + 1) % SIZES.length]

  const change = () => {
    setSize(next.value)
    applyTextSize(next.value)
    try {
      localStorage.setItem(TEXT_SIZE_KEY, next.value)
    } catch {
      /* préférence non mémorisée */
    }
  }

  return (
    <button
      type="button"
      onClick={change}
      title={`${SIZES[index].label} — toucher pour : ${next.label}`}
      aria-label={`Taille du texte : ${SIZES[index].label.replace('Texte ', '')}. Toucher pour passer à : ${next.label.replace('Texte ', '')}`}
      className="flex min-h-12 items-center gap-1 rounded-xl px-2 text-primary-800 hover:bg-primary-50"
    >
      <ALargeSmall aria-hidden="true" className="size-6" />
      <span className="hidden text-sm font-semibold sm:inline">{SIZES[index].label.replace('Texte ', '')}</span>
    </button>
  )
}
