import { Navigate, type RouteObject } from 'react-router'
import { FeedLayout } from '../layouts/FeedLayout'
import { MainLayout } from '../layouts/MainLayout'
import { RootLayout } from '../layouts/RootLayout'
import { GuestRoute, ProtectedRoute, RequireAccess } from '../modules/auth/RouteGuards'
import { AccountPage } from '../modules/auth/pages/AccountPage'
import { DashboardPage } from '../modules/auth/pages/DashboardPage'
import { ForgotPasswordPage } from '../modules/auth/pages/ForgotPasswordPage'
import { LoginPage } from '../modules/auth/pages/LoginPage'
import { PhoneVerificationPage } from '../modules/auth/pages/PhoneVerificationPage'
import { RegisterPage } from '../modules/auth/pages/RegisterPage'
import { ResetPasswordPage } from '../modules/auth/pages/ResetPasswordPage'
import { RoleRequestsAdminPage } from '../modules/auth/pages/RoleRequestsAdminPage'
import { ComingSoonPage, type ComingSoonContent } from '../pages/ComingSoonPage'
import { HomePage } from '../pages/HomePage'
import { NotFoundPage } from '../pages/NotFoundPage'
import { paths } from './paths'

/** Modules annoncés mais pas encore livrés : page explicite plutôt qu'un lien mort. */
const upcoming: Record<string, ComingSoonContent> = {
  [paths.explore]: {
    title: 'Explorer les métiers',
    description: 'La recherche de professionnels par métier, quartier et disponibilité est en cours de développement.',
    features: [
      'Rechercher un professionnel par métier et par localité',
      'Consulter les profils, les réalisations et les avis',
      'Afficher les résultats sur une carte',
    ],
  },
  [paths.terms]: {
    title: "Conditions d'utilisation",
    description: "Les conditions d'utilisation sont en cours de rédaction et seront publiées avant l'ouverture au public.",
    features: [],
  },
  [paths.privacy]: {
    title: 'Politique de confidentialité',
    description:
      "La politique de confidentialité et de protection des données personnelles est en cours de rédaction. Elle sera publiée avant l'ouverture au public.",
    features: [],
  },
}

export const routes: RouteObject[] = [
  {
    // RootLayout fournit la session (AuthProvider) à toute l'application.
    element: <RootLayout />,
    children: [
      {
        // Le fil des réalisations est l'accueil : pleine hauteur, sans pied de page.
        element: <FeedLayout />,
        children: [
          {
            index: true,
            lazy: async () => ({ Component: (await import('../modules/feed/pages/FeedPage')).FeedPage }),
          },
          {
            path: paths.post,
            lazy: async () => ({ Component: (await import('../modules/feed/pages/PostPage')).PostPage }),
          },
        ],
      },
      {
        element: <MainLayout />,
        children: [
          { path: paths.services, element: <HomePage /> },
          // Pages réservées aux visiteurs non connectés
          {
            element: <GuestRoute />,
            children: [
              { path: paths.login, element: <LoginPage /> },
              { path: paths.register, element: <RegisterPage /> },
              { path: paths.forgotPassword, element: <ForgotPasswordPage /> },
              { path: paths.resetPassword, element: <ResetPasswordPage /> },
            ],
          },
          // Pages privées (le backend contrôle de toute façon chaque appel)
          {
            element: <ProtectedRoute />,
            children: [
              { path: paths.dashboard, element: <DashboardPage /> },
              { path: paths.account, element: <AccountPage /> },
              { path: paths.phoneVerification, element: <PhoneVerificationPage /> },
              {
                path: paths.myVerifications,
                lazy: async () => ({ Component: (await import('../modules/admin/pages/MyVerificationsPage')).MyVerificationsPage }),
              },
              {
                path: paths.profile,
                lazy: async () => ({ Component: (await import('../modules/feed/pages/MyProfileRedirect')).MyProfileRedirect }),
              },
              {
                path: paths.publish,
                lazy: async () => ({ Component: (await import('../modules/feed/pages/PublishPage')).PublishPage }),
              },
              {
                path: paths.myPosts,
                lazy: async () => ({ Component: (await import('../modules/feed/pages/MyPostsPages')).MyPostsPage }),
              },
              {
                path: paths.savedPosts,
                lazy: async () => ({ Component: (await import('../modules/feed/pages/MyPostsPages')).SavedPostsPage }),
              },
              {
                element: <RequireAccess allow={(user) => user.is_platform_admin} />,
                children: [
                  { path: paths.adminRoleRequests, element: <RoleRequestsAdminPage /> },
                  {
                    path: paths.admin,
                    lazy: async () => ({ Component: (await import('../modules/admin/AdminLayout')).AdminLayout }),
                    children: [
                      {
                        index: true,
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/DashboardPage')).AdminDashboardPage }),
                      },
                      {
                        path: 'users',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/UsersPages')).UsersPage }),
                      },
                      {
                        path: 'users/:id',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/UsersPages')).UserDetailPage }),
                      },
                      {
                        path: 'roles',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/ManagementPages')).RolesPage }),
                      },
                      {
                        path: 'verifications',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/ManagementPages')).VerificationsPage }),
                      },
                      {
                        path: 'organizations',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/ManagementPages')).OrganizationsPage }),
                      },
                      {
                        path: 'moderation',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/ContentPages')).ModerationPage }),
                      },
                      {
                        path: 'reports',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/ContentPages')).ReportsPage }),
                      },
                      {
                        path: 'categories',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/SystemPages')).CategoriesPage }),
                      },
                      {
                        path: 'marketplace',
                        lazy: async () => {
                          const { ContentPage } = await import('../modules/admin/pages/ContentPages')
                          return { Component: () => <ContentPage kind="marketplace" title="Marketplace" subtitle="Suivez et suspendez les annonces de vente et de location." /> }
                        },
                      },
                      {
                        path: 'housing',
                        lazy: async () => {
                          const { ContentPage } = await import('../modules/admin/pages/ContentPages')
                          return { Component: () => <ContentPage kind="housing" title="Logements" subtitle="Suivez et suspendez les logements à louer ou à vendre." /> }
                        },
                      },
                      {
                        path: 'domestic',
                        lazy: async () => {
                          const { ContentPage } = await import('../modules/admin/pages/ContentPages')
                          return { Component: () => <ContentPage kind="domestic" title="Aide à domicile" subtitle="Suivez et suspendez les fiches d’aide à domicile. Les numéros ne sont jamais affichés ici." /> }
                        },
                      },
                      {
                        path: 'posts',
                        lazy: async () => {
                          const { ContentPage } = await import('../modules/admin/pages/ContentPages')
                          return { Component: () => <ContentPage kind="posts" title="Publications du fil" subtitle="Suivez et masquez les réalisations publiées dans le fil." /> }
                        },
                      },
                      {
                        path: 'plans',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/BillingAdminPages')).PlansPage }),
                      },
                      {
                        path: 'transactions',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/BillingAdminPages')).TransactionsAdminPage }),
                      },
                      {
                        path: 'audit-logs',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/SystemPages')).AuditPage }),
                      },
                      {
                        path: 'settings',
                        lazy: async () => ({ Component: (await import('../modules/admin/pages/SystemPages')).SettingsPage }),
                      },
                      {
                        path: 'trainings',
                        lazy: async () => {
                          const { ContentPage } = await import('../modules/admin/pages/ContentPages')
                          return { Component: () => <ContentPage kind="trainings" title="Formations" subtitle="Suivez et suspendez les formations publiées." /> }
                        },
                      },
                      {
                        path: 'jobs',
                        lazy: async () => {
                          const { ContentPage } = await import('../modules/admin/pages/ContentPages')
                          return { Component: () => <ContentPage kind="jobs" title="Offres d’emploi" subtitle="Suivez et suspendez les offres d’emploi." /> }
                        },
                      },
                      {
                        path: 'missions',
                        lazy: async () => {
                          const { ContentPage } = await import('../modules/admin/pages/ContentPages')
                          return { Component: () => <ContentPage kind="missions" title="Missions" subtitle="Suivez et suspendez les missions." /> }
                        },
                      },
                    ],
                  },
                ],
              },
              // Espace professionnel, formateur et organisation : chargés à la demande.
              {
                path: paths.professionalSpace,
                lazy: async () => ({
                  Component: (await import('../modules/professional/pages/ProfessionalDashboardPage'))
                    .ProfessionalDashboardPage,
                }),
              },
              {
                path: paths.professionalProfile,
                lazy: async () => ({
                  Component: (await import('../modules/professional/pages/ProfileEditorPage')).ProfileEditorPage,
                }),
              },
              {
                path: paths.professionalPortfolio,
                lazy: async () => ({
                  Component: (await import('../modules/professional/pages/PortfolioPage')).PortfolioPage,
                }),
              },
              {
                path: paths.professionalSkills,
                lazy: async () => ({ Component: (await import('../modules/professional/pages/SkillsPage')).SkillsPage }),
              },
              {
                path: paths.trainerProfile,
                lazy: async () => ({
                  Component: (await import('../modules/professional/pages/TrainerProfilePage')).TrainerProfilePage,
                }),
              },
              {
                path: paths.myRequests,
                lazy: async () => ({ Component: (await import('../modules/services/pages/MyRequestsPage')).MyRequestsPage }),
              },
              {
                path: paths.newRequest,
                lazy: async () => ({ Component: (await import('../modules/services/pages/RequestFormPage')).RequestFormPage }),
              },
              {
                path: paths.requestDetail,
                lazy: async () => ({ Component: (await import('../modules/services/pages/RequestDetailPage')).RequestDetailPage }),
              },
              {
                path: paths.editRequest,
                lazy: async () => ({ Component: (await import('../modules/services/pages/RequestFormPage')).RequestFormPage }),
              },
              {
                path: paths.proposalDetail,
                lazy: async () => ({ Component: (await import('../modules/services/pages/ProposalDetailPage')).ProposalDetailPage }),
              },
              {
                path: paths.availableRequests,
                lazy: async () => ({ Component: (await import('../modules/services/pages/AvailableRequestsPage')).AvailableRequestsPage }),
              },
              {
                path: paths.availableRequest,
                lazy: async () => ({ Component: (await import('../modules/services/pages/AvailableRequestPage')).AvailableRequestPage }),
              },
              {
                path: paths.myProposals,
                lazy: async () => ({ Component: (await import('../modules/services/pages/MyProposalsPage')).MyProposalsPage }),
              },
              {
                path: paths.myJobs,
                lazy: async () => ({ Component: (await import('../modules/services/pages/MyJobsPage')).MyJobsPage }),
              },
              {
                path: paths.professionalReviews,
                lazy: async () => ({ Component: (await import('../modules/services/pages/ProfessionalReviewsPage')).ProfessionalReviewsPage }),
              },
              {
                path: paths.conversations,
                lazy: async () => ({ Component: (await import('../modules/messaging/pages/ConversationsPage')).ConversationsPage }),
              },
              {
                path: paths.conversation,
                lazy: async () => ({ Component: (await import('../modules/messaging/pages/ConversationPage')).ConversationPage }),
              },
              {
                path: paths.notifications,
                lazy: async () => ({ Component: (await import('../modules/messaging/pages/NotificationsPage')).NotificationsPage }),
              },
              {
                path: paths.learnerSpace,
                lazy: async () => ({ Component: (await import('../modules/training/pages/LearnerPages')).LearnerDashboardPage }),
              },
              {
                path: paths.learnerTraining,
                lazy: async () => ({ Component: (await import('../modules/training/pages/LearnerPages')).LearnerTrainingPage }),
              },
              {
                path: paths.mySkills,
                lazy: async () => ({ Component: (await import('../modules/training/pages/LearnerPages')).MySkillsPage }),
              },
              {
                path: paths.myCertificates,
                lazy: async () => ({ Component: (await import('../modules/training/pages/LearnerPages')).MyCertificatesPage }),
              },
              {
                path: paths.trainerSpace,
                lazy: async () => ({ Component: (await import('../modules/training/pages/TrainerDashboardPage')).TrainerDashboardPage }),
              },
              {
                path: paths.trainerInvitations,
                lazy: async () => ({ Component: (await import('../modules/training/pages/TrainerDashboardPage')).TrainerDashboardPage }),
              },
              {
                path: paths.trainerNewTraining,
                lazy: async () => ({ Component: (await import('../modules/training/pages/TrainingFormPage')).TrainingFormPage }),
              },
              {
                path: paths.trainerEditTraining,
                lazy: async () => ({ Component: (await import('../modules/training/pages/TrainingFormPage')).TrainingFormPage }),
              },
              {
                path: paths.trainerTraining,
                lazy: async () => ({ Component: (await import('../modules/training/pages/TrainingManagePage')).TrainingManagePage }),
              },
              {
                path: paths.trainerTrainingApplications,
                lazy: async () => ({ Component: (await import('../modules/training/pages/TrainingManagePage')).TrainingManagePage }),
              },
              {
                path: paths.centerSpace,
                lazy: async () => ({ Component: (await import('../modules/training/pages/CenterDashboardPage')).CenterDashboardPage }),
              },
              {
                path: paths.centerTrainers,
                lazy: async () => ({ Component: (await import('../modules/training/pages/CenterDashboardPage')).CenterDashboardPage }),
              },
              {
                path: paths.candidateSpace,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/CandidatePages')).CandidateDashboardPage }),
              },
              {
                path: paths.candidateApplications,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/CandidatePages')).CandidateApplicationsPage }),
              },
              {
                path: paths.candidateInterviews,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/CandidatePages')).CandidateInterviewsPage }),
              },
              {
                path: paths.candidateAvailability,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/CandidatePages')).AvailabilityPage }),
              },
              {
                path: paths.recruiterSpace,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/RecruiterPages')).RecruiterDashboardPage }),
              },
              {
                path: paths.recruiterNewOffer,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/OfferFormPage')).OfferFormPage }),
              },
              {
                path: paths.recruiterEditOffer,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/OfferFormPage')).OfferFormPage }),
              },
              {
                path: paths.recruiterOffer,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/RecruiterPages')).OfferManagePage }),
              },
              {
                path: paths.recruiterOfferApplications,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/RecruiterPages')).OfferManagePage }),
              },
              {
                path: paths.recruiterProfessionals,
                lazy: async () => ({ Component: (await import('../modules/jobs/pages/RecruiterPages')).ProfessionalsSearchPage }),
              },
              {
                path: paths.organization,
                lazy: async () => ({
                  Component: (await import('../modules/organizations/OrganizationPage')).OrganizationPage,
                }),
              },
              {
                path: paths.marketplaceNew,
                lazy: async () => ({ Component: (await import('../modules/marketplace/pages/MyPages')).ListingFormPage }),
              },
              {
                path: paths.marketplaceEdit,
                lazy: async () => ({ Component: (await import('../modules/marketplace/pages/MyPages')).ListingFormPage }),
              },
              {
                path: paths.myListings,
                lazy: async () => ({ Component: (await import('../modules/marketplace/pages/MyPages')).MyListingsPage }),
              },
              {
                path: paths.myReservations,
                lazy: async () => ({ Component: (await import('../modules/marketplace/pages/MyPages')).MyReservationsPage }),
              },
              {
                path: paths.transactions,
                lazy: async () => ({ Component: (await import('../modules/billing/pages/BillingPages')).TransactionsPage }),
              },
              { path: paths.billing, element: <Navigate to={paths.subscriptions} replace /> },
              {
                path: paths.housingNew,
                lazy: async () => ({ Component: (await import('../modules/housing/pages/PropertyFormPage')).PropertyFormPage }),
              },
              {
                path: paths.housingEdit,
                lazy: async () => ({ Component: (await import('../modules/housing/pages/PropertyFormPage')).PropertyFormPage }),
              },
              {
                path: paths.myProperties,
                lazy: async () => ({ Component: (await import('../modules/housing/pages/MyHousingPages')).MyPropertiesPage }),
              },
              {
                path: paths.myVisits,
                lazy: async () => ({ Component: (await import('../modules/housing/pages/MyHousingPages')).MyVisitsPage }),
              },
              {
                path: paths.myDomesticOffer,
                lazy: async () => ({ Component: (await import('../modules/domestic/pages/MyDomesticOfferPage')).MyDomesticOfferPage }),
              },
            ],
          },
          { path: paths.help, lazy: async () => ({ Component: (await import('../pages/HelpPage')).HelpPage }) },
          // Pages publiques des logements et de l'aide à domicile (phase 9).
              {
                path: paths.housing,
                lazy: async () => ({ Component: (await import('../modules/housing/pages/HousingPage')).HousingPage }),
              },
              {
                path: paths.housingDetail,
                lazy: async () => ({ Component: (await import('../modules/housing/pages/PropertyDetailPage')).PropertyDetailPage }),
              },
              {
                path: paths.domestic,
                lazy: async () => ({ Component: (await import('../modules/domestic/pages/DomesticPages')).DomesticPage }),
              },
              {
                path: paths.domesticDetail,
                lazy: async () => ({ Component: (await import('../modules/domestic/pages/DomesticPages')).DomesticDetailPage }),
              },
          // Pages publiques de la marketplace, de l'assistant et des abonnements (phase 8).
              {
                path: paths.marketplace,
                lazy: async () => ({ Component: (await import('../modules/marketplace/pages/MarketplacePage')).MarketplacePage }),
              },
              {
                path: paths.marketplaceListing,
                lazy: async () => ({ Component: (await import('../modules/marketplace/pages/ListingDetailPage')).ListingDetailPage }),
              },
              {
                path: paths.assistant,
                lazy: async () => ({ Component: (await import('../modules/assistant/AssistantPage')).AssistantPage }),
              },
              {
                path: paths.subscriptions,
                lazy: async () => ({ Component: (await import('../modules/billing/pages/BillingPages')).SubscriptionsPage }),
              },
          // Profil public d'un professionnel (accessible sans compte).
          {
            path: paths.publicProfile,
            lazy: async () => ({
              Component: (await import('../modules/professional/pages/PublicProfilePage')).PublicProfilePage,
            }),
          },
          // Formations : catalogue, détail, formateurs, centres et vérification d'attestation (publics).
          {
            path: paths.trainings,
            lazy: async () => ({ Component: (await import('../modules/training/pages/CatalogPage')).CatalogPage }),
          },
          {
            path: paths.trainingDetail,
            lazy: async () => ({ Component: (await import('../modules/training/pages/TrainingDetailPage')).TrainingDetailPage }),
          },
          {
            path: paths.trainerPublic,
            lazy: async () => ({ Component: (await import('../modules/training/pages/PublicPages')).TrainerPublicPage }),
          },
          {
            path: paths.centers,
            lazy: async () => ({ Component: (await import('../modules/training/pages/PublicPages')).CentersPage }),
          },
          {
            path: paths.centerPublic,
            lazy: async () => ({ Component: (await import('../modules/training/pages/PublicPages')).CenterPublicPage }),
          },
          {
            path: paths.verifyCertificate,
            lazy: async () => ({ Component: (await import('../modules/training/pages/PublicPages')).VerifyCertificatePage }),
          },
          {
            path: paths.verifyCertificateCode,
            lazy: async () => ({ Component: (await import('../modules/training/pages/PublicPages')).VerifyCertificatePage }),
          },
          // Emploi et missions : catalogues, détail, recruteur (publics).
          {
            path: paths.jobs,
            lazy: async () => ({ Component: (await import('../modules/jobs/pages/CatalogPages')).JobsCatalogPage }),
          },
          {
            path: paths.missions,
            lazy: async () => ({ Component: (await import('../modules/jobs/pages/CatalogPages')).MissionsCatalogPage }),
          },
          {
            path: paths.jobDetail,
            lazy: async () => ({ Component: (await import('../modules/jobs/pages/OfferDetailPage')).OfferDetailPage }),
          },
          {
            path: paths.missionDetail,
            lazy: async () => ({ Component: (await import('../modules/jobs/pages/OfferDetailPage')).OfferDetailPage }),
          },
          {
            path: paths.recruiterPublic,
            lazy: async () => ({ Component: (await import('../modules/jobs/pages/RecruiterPublicPage')).RecruiterPublicPage }),
          },
          // Pages techniques chargées à la demande : elles ne pèsent pas sur l'accueil.
          {
            path: paths.systemStatus,
            lazy: async () => ({ Component: (await import('../pages/SystemStatusPage')).SystemStatusPage }),
          },
          {
            path: paths.apiDiagnostic,
            lazy: async () => ({ Component: (await import('../pages/ApiDiagnosticPage')).ApiDiagnosticPage }),
          },
          ...Object.entries(upcoming).map(([path, content]) => ({
            path,
            element: <ComingSoonPage {...content} />,
          })),
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]
