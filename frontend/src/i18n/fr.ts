/** Dictionnaire de référence (français) : toute clé doit exister ici ; les autres langues se replient dessus. */
export const fr = {
  'nav.marketplace': 'Marketplace',
  'nav.assistant': 'Assistant',
  'nav.subscriptions': 'Abonnements',
  'common.loading': 'Chargement…',
  'common.save': 'Enregistrer',
  'common.cancel': 'Annuler',
  'common.search': 'Rechercher',
  'common.fallbackNotice': 'Cette langue n’est pas encore traduite : le français est affiché.',
  'language.label': 'Langue de l’interface',
  'language.hint': 'Les textes non traduits s’affichent en français.',
  'market.title': 'Marketplace',
  'market.subtitle': 'Matériel, outils et fournitures de métier à vendre ou à louer entre membres.',
  'market.new': 'Publier une annonce',
  'market.mine': 'Mes annonces',
  'market.reservations': 'Mes réservations',
  'market.contact': 'Contacter le propriétaire',
  'market.noPayment': 'La plateforme met en relation : aucun paiement n’est effectué ici. Convenez des conditions avec le propriétaire.',
  'assistant.title': 'Assistant et recherche',
  'assistant.subtitle': 'Décrivez ce que vous cherchez : la recherche porte sur les données réelles de la plateforme.',
  'assistant.unavailable': 'L’assistant conversationnel n’est pas disponible : aucun fournisseur d’intelligence artificielle n’est configuré.',
  'billing.title': 'Abonnements',
  'billing.testMode': 'ENVIRONNEMENT DE TEST : aucun argent réel n’est débité.',
  'billing.disabled': 'Le paiement en ligne n’est pas encore activé : seules les formules gratuites peuvent être activées.',
} as const

export type TranslationKey = keyof typeof fr
