import { BenefitsSection } from '../modules/home/BenefitsSection'
import { CategoriesSection } from '../modules/home/CategoriesSection'
import { ActionTiles } from '../modules/home/ActionTiles'
import { JoinSection } from '../modules/home/JoinSection'

export function HomePage() {
  return (
    <>
      <ActionTiles />
      <CategoriesSection />
      <BenefitsSection />
      <JoinSection />
    </>
  )
}
