import { ChefHat, HardHat, Laptop, Scissors, Sparkles, Sprout, Truck, Wrench, type LucideIcon } from 'lucide-react'

/**
 * DONNÉES DE DÉMONSTRATION — catégories provisoires affichées sur l'accueil.
 * Elles seront remplacées par le référentiel administrable chargé depuis
 * l'API (/api/v1/categories/) en phase 3. Ne pas utiliser ailleurs.
 */
export type DemoCategory = { slug: string; name: string; examples: string; icon: LucideIcon }

export const demoCategories: DemoCategory[] = [
  { slug: 'artisanat', name: 'Artisanat', examples: 'Couture, tissage, poterie, vannerie', icon: Scissors },
  { slug: 'agriculture', name: 'Agriculture', examples: 'Maraîchage, élevage, transformation', icon: Sprout },
  { slug: 'beaute', name: 'Beauté', examples: 'Coiffure, tresses, maquillage', icon: Sparkles },
  { slug: 'construction', name: 'Construction', examples: 'Maçonnerie, plomberie, électricité', icon: HardHat },
  { slug: 'reparation', name: 'Réparation', examples: 'Informatique, électronique, automobile', icon: Wrench },
  { slug: 'restauration', name: 'Restauration', examples: 'Cuisine, pâtisserie, traiteur', icon: ChefHat },
  { slug: 'transport', name: 'Transport', examples: 'Livraison, logistique, manutention', icon: Truck },
  { slug: 'services-numeriques', name: 'Services numériques', examples: 'Graphisme, web, bureautique', icon: Laptop },
]
