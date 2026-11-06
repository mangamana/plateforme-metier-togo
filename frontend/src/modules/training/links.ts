import { paths } from '../../routes/paths'

export const trainingLinks = {
  detail: (id: string) => paths.trainingDetail.replace(':id', id),
  trainer: (id: string) => paths.trainerPublic.replace(':id', id),
  center: (slug: string) => paths.centerPublic.replace(':slug', slug),
  learnerTraining: (id: string) => paths.learnerTraining.replace(':id', id),
  manage: (id: string) => paths.trainerTraining.replace(':id', id),
  edit: (id: string) => paths.trainerEditTraining.replace(':id', id),
  verify: (code: string) => paths.verifyCertificateCode.replace(':code', encodeURIComponent(code)),
}
