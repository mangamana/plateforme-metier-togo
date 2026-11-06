import { paths } from '../../routes/paths'

/** Liens vers les pages à paramètre : une seule façon de les construire. */
export const links = {
  requestDetail: (id: string) => paths.requestDetail.replace(':id', id),
  editRequest: (id: string) => paths.editRequest.replace(':id', id),
  proposalDetail: (id: string) => paths.proposalDetail.replace(':id', id),
  availableRequest: (id: string) => paths.availableRequest.replace(':id', id),
  conversation: (id: string) => paths.conversation.replace(':id', id),
  publicProfile: (slug: string) => paths.publicProfile.replace(':slug', slug),
}
