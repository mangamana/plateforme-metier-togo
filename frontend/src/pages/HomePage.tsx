import { BenefitsSection } from '../modules/home/BenefitsSection'
import { CategoriesSection } from '../modules/home/CategoriesSection'
import { HeroSection } from '../modules/home/HeroSection'
import { JoinSection } from '../modules/home/JoinSection'

export function HomePage() {
  return (
    <>
      <HeroSection />
      <CategoriesSection />
      <BenefitsSection />
      <JoinSection />
    </>
  )
}
