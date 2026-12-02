import {
  BadgeCheck,
  Briefcase,
  Clock,
  Globe,
  GraduationCap,
  Languages,
  Mail,
  MapPin,
  Phone,
  Star,
  UserRound,
  Wrench,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { Badge } from '../../../components/ui/Badge'
import { Card } from '../../../components/ui/Card'
import type { AvailabilityStatus, PublicProfile, QualificationStatus } from '../../../types/profile'
import { formatMonthYear, formatPriceRange } from '../../../utils/format'

const AVAILABILITY_TONE: Record<AvailabilityStatus, 'success' | 'warning' | 'neutral' | 'primary'> = {
  AVAILABLE: 'success',
  BUSY: 'warning',
  UNAVAILABLE: 'neutral',
  BY_APPOINTMENT: 'primary',
  FROM_DATE: 'primary',
  PART_TIME: 'success',
  MISSIONS_ONLY: 'success',
}

const QUALIFICATION_TONE: Record<QualificationStatus, 'success' | 'warning' | 'neutral' | 'danger'> = {
  VERIFIED: 'success',
  PENDING: 'warning',
  DECLARED: 'neutral',
  REJECTED: 'danger',
}

function Section({ title, icon, children }: { title: string; icon: ReactNode; children: ReactNode }) {
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 text-lg font-semibold text-primary-900">
        {icon}
        {title}
      </h2>
      {children}
    </Card>
  )
}

/**
 * Affichage d'un profil tel que le public le voit (page publique et prévisualisation).
 * Seules les vérifications réellement effectuées sont présentées comme telles.
 */
export function ProfileView({
  profile,
  actions,
  titleAs: Title = 'h1',
}: {
  profile: PublicProfile
  actions?: ReactNode
  titleAs?: 'h1' | 'h2'
}) {
  const price = formatPriceRange(profile.pricing.min, profile.pricing.max)
  const hasContacts = Boolean(profile.contacts.phone || profile.contacts.email || profile.contacts.website)

  return (
    <article className="space-y-6">
      <header className="overflow-hidden rounded-3xl border border-line bg-white">
        <div className="h-32 bg-primary-800 sm:h-44">
          {profile.cover_photo_url && (
            <img src={profile.cover_photo_url} alt="" className="size-full object-cover" loading="lazy" />
          )}
        </div>
        <div className="flex flex-col gap-4 px-5 pb-5 sm:flex-row sm:items-end sm:px-8">
          <div className="-mt-12 size-24 shrink-0 overflow-hidden rounded-full border-4 border-white bg-sand-100 sm:size-28">
            {profile.profile_photo_url ? (
              <img src={profile.profile_photo_url} alt={profile.public_name} className="size-full object-cover" />
            ) : (
              <UserRound aria-hidden="true" className="m-auto mt-6 size-12 text-muted" />
            )}
          </div>
          <div className="min-w-0 flex-1">
            <Title className="text-2xl font-bold text-primary-900">{profile.public_name}</Title>
            <p className="font-medium text-ink">{profile.professional_title || profile.main_profession?.name}</p>
            {profile.location.label && (
              <p className="mt-1 flex items-center gap-1 text-sm text-muted">
                <MapPin aria-hidden="true" className="size-4" />
                {profile.location.label}
              </p>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge tone={AVAILABILITY_TONE[profile.availability.status]}>{profile.availability.label}</Badge>
            {profile.verifications.phone_verified && (
              <Badge tone="success" icon={<BadgeCheck aria-hidden="true" className="size-3.5" />}>
                Téléphone vérifié
              </Badge>
            )}
          </div>
        </div>
        {actions && <div className="border-t border-line px-5 py-3 sm:px-8">{actions}</div>}
      </header>

      <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <div className="space-y-6">
          {(profile.short_description || profile.biography) && (
            <Section title="Présentation" icon={<UserRound aria-hidden="true" className="size-5" />}>
              {profile.short_description && <p className="font-medium">{profile.short_description}</p>}
              {profile.biography && <p className="whitespace-pre-line text-muted">{profile.biography}</p>}
              {profile.years_of_experience != null && (
                <p className="text-sm text-muted">
                  Expérience déclarée : {profile.years_of_experience} an{profile.years_of_experience > 1 ? 's' : ''}
                </p>
              )}
            </Section>
          )}

          {profile.portfolio.length > 0 && (
            <Section title="Réalisations" icon={<Star aria-hidden="true" className="size-5" />}>
              <ul className="grid items-start gap-4 sm:grid-cols-2">
                {profile.portfolio.map((item) => {
                  const cover = item.media.find((m) => m.id === item.cover_id) ?? item.media[0]
                  return (
                    <li key={item.id} className="overflow-hidden rounded-2xl border border-line">
                      {cover?.media_type === 'IMAGE' && (
                        <img
                          src={cover.thumbnail_url ?? cover.url}
                          alt={item.title}
                          className="aspect-[4/3] w-full object-cover"
                          loading="lazy"
                        />
                      )}
                      {cover?.media_type === 'VIDEO' && (
                        <video src={cover.url} controls preload="none" className="aspect-[4/3] w-full bg-ink" />
                      )}
                      <div className="p-3">
                        <h3 className="font-semibold">{item.title}</h3>
                        {item.description && <p className="mt-1 line-clamp-3 text-sm text-muted">{item.description}</p>}
                        {item.media.length > 1 && (
                          <p className="mt-1 text-xs text-muted">{item.media.length} médias</p>
                        )}
                      </div>
                    </li>
                  )
                })}
              </ul>
            </Section>
          )}

          {profile.experiences.length > 0 && (
            <Section title="Parcours" icon={<Briefcase aria-hidden="true" className="size-5" />}>
              <ul className="space-y-3">
                {profile.experiences.map((experience, index) => (
                  <li key={index} className="border-l-2 border-primary-200 pl-3">
                    <p className="font-semibold">{experience.position}</p>
                    <p className="text-sm text-muted">
                      {[experience.organization, experience.location].filter(Boolean).join(' · ')}
                    </p>
                    <p className="text-xs text-muted">
                      {formatMonthYear(experience.start_date)} –{' '}
                      {experience.is_current ? 'aujourd’hui' : formatMonthYear(experience.end_date)}
                    </p>
                    {experience.description && <p className="mt-1 text-sm">{experience.description}</p>}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {profile.qualifications.length > 0 && (
            <Section title="Formations et qualifications" icon={<GraduationCap aria-hidden="true" className="size-5" />}>
              <ul className="space-y-3">
                {profile.qualifications.map((qualification, index) => (
                  <li key={index} className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold">{qualification.title}</p>
                      <p className="text-sm text-muted">
                        {[qualification.issuing_organization, formatMonthYear(qualification.issue_date)]
                          .filter(Boolean)
                          .join(' · ')}
                      </p>
                    </div>
                    <Badge tone={QUALIFICATION_TONE[qualification.verification_status]}>
                      {qualification.verification_status_label}
                    </Badge>
                  </li>
                ))}
              </ul>
            </Section>
          )}
        </div>

        <aside className="space-y-6">
          <Section title="Métier" icon={<Wrench aria-hidden="true" className="size-5" />}>
            {profile.main_profession ? (
              <p className="font-medium">{profile.main_profession.name}</p>
            ) : (
              <p className="text-sm text-muted">Non renseigné</p>
            )}
            {profile.other_professions.length > 0 && (
              <p className="text-sm text-muted">Aussi : {profile.other_professions.join(', ')}</p>
            )}
            {profile.specialties.length > 0 && (
              <ul className="flex flex-wrap gap-2" aria-label="Spécialités">
                {profile.specialties.map((name) => (
                  <li key={name}>
                    <Badge tone="primary">{name}</Badge>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          {profile.skills.length > 0 && (
            <Section title="Compétences" icon={<Star aria-hidden="true" className="size-5" />}>
              <ul className="space-y-2">
                {profile.skills.map((skill) => (
                  <li key={skill.name} className="flex items-center justify-between gap-2 text-sm">
                    <span className={skill.is_primary ? 'font-semibold' : ''}>{skill.name}</span>
                    <span className="text-muted">{skill.level_label}</span>
                  </li>
                ))}
              </ul>
              <p className="text-xs text-muted">Niveaux déclarés par le professionnel (non certifiés).</p>
            </Section>
          )}

          <Section title="Disponibilité et tarifs" icon={<Clock aria-hidden="true" className="size-5" />}>
            <p className="font-medium">{profile.availability.label}</p>
            {profile.availability.message && <p className="text-sm text-muted">{profile.availability.message}</p>}
            <ul className="space-y-1 text-sm text-muted">
              {profile.availability.can_travel && <li>Se déplace chez le client</li>}
              {profile.availability.accepts_remote_work && <li>Travaille aussi à distance</li>}
            </ul>
            <p className="text-sm">
              <span className="font-medium">{profile.pricing.mode_label}</span>
              {price && <> · {price}</>}
            </p>
            <p className="text-xs text-muted">Tarifs indicatifs déclarés, à confirmer par devis.</p>
          </Section>

          {(profile.service_areas.length > 0 || profile.location.label) && (
            <Section title="Zones d'intervention" icon={<MapPin aria-hidden="true" className="size-5" />}>
              {profile.service_areas.length > 0 ? (
                <ul className="space-y-1 text-sm">
                  {profile.service_areas.map((area) => (
                    <li key={area.label}>
                      {area.label}
                      {area.radius_km ? ` (rayon ${area.radius_km} km)` : ''}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm">{profile.location.label}</p>
              )}
            </Section>
          )}

          {profile.languages.length > 0 && (
            <Section title="Langues" icon={<Languages aria-hidden="true" className="size-5" />}>
              <ul className="space-y-1 text-sm">
                {profile.languages.map((language) => (
                  <li key={language.name} className="flex justify-between gap-2">
                    <span>{language.name}</span>
                    <span className="text-muted">{language.level_label}</span>
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {hasContacts && (
            <Section title="Contact" icon={<Phone aria-hidden="true" className="size-5" />}>
              <ul className="space-y-2 text-sm">
                {profile.contacts.phone && (
                  <li>
                    <a href={`tel:${profile.contacts.phone}`} className="flex items-center gap-2 text-primary-700 underline">
                      <Phone aria-hidden="true" className="size-4" />
                      {profile.contacts.phone}
                    </a>
                  </li>
                )}
                {profile.contacts.email && (
                  <li>
                    <a href={`mailto:${profile.contacts.email}`} className="flex items-center gap-2 text-primary-700 underline">
                      <Mail aria-hidden="true" className="size-4" />
                      {profile.contacts.email}
                    </a>
                  </li>
                )}
                {profile.contacts.website && (
                  <li>
                    <a
                      href={profile.contacts.website}
                      target="_blank"
                      rel="noopener noreferrer nofollow"
                      className="flex items-center gap-2 text-primary-700 underline"
                    >
                      <Globe aria-hidden="true" className="size-4" />
                      Site web
                    </a>
                  </li>
                )}
              </ul>
            </Section>
          )}

          <p className="text-xs text-muted">
            Les informations de ce profil sont déclarées par le professionnel. Seuls les éléments marqués « vérifié » ont été
            contrôlés.
          </p>
        </aside>
      </div>
    </article>
  )
}
