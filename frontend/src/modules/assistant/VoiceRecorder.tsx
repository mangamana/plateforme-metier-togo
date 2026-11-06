import { Mic, Square } from 'lucide-react'
import { useRef, useState } from 'react'
import { Button } from '../../components/ui/Button'
import { canRecord, extensionFor } from './voice'

/**
 * Enregistrement vocal : l'autorisation du micro n'est demandée qu'au clic. Le fichier est transmis au parent
 * (envoi d'un message vocal ou transcription) ; rien n'est envoyé sans action de l'utilisateur.
 */
export function VoiceRecorder({
  onRecorded,
  label = 'Enregistrer un message vocal',
  disabled,
}: {
  onRecorded: (audio: Blob, filename: string) => void
  label?: string
  disabled?: boolean
}) {
  const [recording, setRecording] = useState(false)
  const [error, setError] = useState('')
  const recorder = useRef<MediaRecorder | null>(null)

  if (!canRecord()) return null

  const start = async () => {
    setError('')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const chunks: Blob[] = []
      const instance = new MediaRecorder(stream)
      instance.ondataavailable = (event) => event.data.size > 0 && chunks.push(event.data)
      instance.onstop = () => {
        stream.getTracks().forEach((track) => track.stop())
        const type = instance.mimeType || 'audio/webm'
        onRecorded(new Blob(chunks, { type }), `voix.${extensionFor(type)}`)
      }
      instance.start()
      recorder.current = instance
      setRecording(true)
    } catch {
      setError('Micro inaccessible : autorisez-le dans votre navigateur pour enregistrer.')
    }
  }
  const stop = () => {
    recorder.current?.stop()
    setRecording(false)
  }

  return (
    <span className="inline-flex flex-col gap-1">
      <Button type="button" variant={recording ? 'primary' : 'secondary'} disabled={disabled} aria-pressed={recording} onClick={recording ? stop : start}>
        {recording ? <Square aria-hidden="true" className="size-4" /> : <Mic aria-hidden="true" className="size-4" />}
        {recording ? 'Arrêter' : label}
      </Button>
      {error && <span role="alert" className="text-xs text-danger">{error}</span>}
    </span>
  )
}
