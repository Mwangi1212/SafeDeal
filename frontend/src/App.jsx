import { Route, Routes } from 'react-router-dom'

import AppLayout from './components/layout/AppLayout.jsx'
import PublicLayout from './components/layout/PublicLayout.jsx'
import { GuestRoute, ProtectedRoute } from './components/routing/RouteGuards.jsx'
import AboutPage from './pages/AboutPage.jsx'
import DashboardPage from './pages/app/DashboardPage.jsx'
import NewTransactionPage from './pages/app/NewTransactionPage.jsx'
import ProfilePage from './pages/app/ProfilePage.jsx'
import TransactionDetailPage from './pages/app/TransactionDetailPage.jsx'
import TransactionsListPage from './pages/app/TransactionsListPage.jsx'
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage.jsx'
import LoginPage from './pages/auth/LoginPage.jsx'
import RegisterPage from './pages/auth/RegisterPage.jsx'
import ResetPasswordPage from './pages/auth/ResetPasswordPage.jsx'
import VerifyCodePage from './pages/auth/VerifyCodePage.jsx'
import ContactPage from './pages/ContactPage.jsx'
import HomePage from './pages/HomePage.jsx'
import HowItWorksPage from './pages/HowItWorksPage.jsx'
import InvitePage from './pages/InvitePage.jsx'
import NotFoundPage from './pages/NotFoundPage.jsx'
import PlaceholderPage from './pages/PlaceholderPage.jsx'
import RoleServicesPage from './pages/RoleServicesPage.jsx'

export default function App() {
  return (
    <Routes>
      {/* Public marketing site */}
      <Route element={<PublicLayout />}>
        <Route index element={<HomePage />} />
        <Route path="how-it-works" element={<HowItWorksPage />} />
        {/* Role pages behind the navbar's Buyers / Sellers / Agents dropdowns */}
        <Route path="buyers" element={<RoleServicesPage key="buyers" roleKey="buyers" />} />
        <Route path="sellers" element={<RoleServicesPage key="sellers" roleKey="sellers" />} />
        <Route path="agents" element={<RoleServicesPage key="agents" roleKey="agents" />} />
        <Route path="about" element={<AboutPage />} />
        <Route path="contact" element={<ContactPage />} />
        {/* Legal documents still to be written */}
        <Route path="terms" element={<PlaceholderPage title="Terms of Service" />} />
        <Route path="privacy" element={<PlaceholderPage title="Privacy Policy" />} />
        <Route path="dispute-policy" element={<PlaceholderPage title="Dispute Policy" />} />
        {/* Deal invitation link: works signed in or out (the page explains what to do) */}
        <Route path="deal/:token" element={<InvitePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      {/* Signed-out only */}
      <Route element={<GuestRoute />}>
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />
        <Route path="forgot-password" element={<ForgotPasswordPage />} />
        {/* Step 2 of sign-in / sign-up: the emailed code */}
        <Route path="verify" element={<VerifyCodePage />} />
      </Route>
      {/* Reachable from an email link whether or not you are signed in */}
      <Route path="reset-password/:uid/:token" element={<ResetPasswordPage />} />

      {/* Signed-in only */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="profile" element={<ProfilePage />} />
          <Route path="transactions" element={<TransactionsListPage />} />
          <Route path="transactions/new" element={<NewTransactionPage />} />
          <Route path="transactions/:reference" element={<TransactionDetailPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
