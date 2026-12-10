import { Route, Routes } from 'react-router-dom'

import AppLayout from './components/layout/AppLayout.jsx'
import PublicLayout from './components/layout/PublicLayout.jsx'
import { GuestRoute, ProtectedRoute } from './components/routing/RouteGuards.jsx'
import AboutPage from './pages/AboutPage.jsx'
import DashboardPage from './pages/app/DashboardPage.jsx'
import DisputeDetailPage from './pages/app/DisputeDetailPage.jsx'
import DisputesPage from './pages/app/DisputesPage.jsx'
import HistoryPage from './pages/app/HistoryPage.jsx'
import NewTransactionPage from './pages/app/NewTransactionPage.jsx'
import NotificationsPage from './pages/app/NotificationsPage.jsx'
import OpenDisputePage from './pages/app/OpenDisputePage.jsx'
import ProfilePage from './pages/app/ProfilePage.jsx'
import ShareLinkPage from './pages/app/ShareLinkPage.jsx'
import WalletPage from './pages/app/WalletPage.jsx'
import TransactionDetailPage from './pages/app/TransactionDetailPage.jsx'
import TransactionsListPage from './pages/app/TransactionsListPage.jsx'
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage.jsx'
import GoogleSignupPage from './pages/auth/GoogleSignupPage.jsx'
import LoginPage from './pages/auth/LoginPage.jsx'
import RegisterPage from './pages/auth/RegisterPage.jsx'
import ResetPasswordPage from './pages/auth/ResetPasswordPage.jsx'
import VerifyCodePage from './pages/auth/VerifyCodePage.jsx'
import ContactPage from './pages/ContactPage.jsx'
import HomePage from './pages/HomePage.jsx'
import HowItWorksPage from './pages/HowItWorksPage.jsx'
import InvitePage from './pages/InvitePage.jsx'
import NotFoundPage from './pages/NotFoundPage.jsx'
import PayLinkPage from './pages/PayLinkPage.jsx'
import JoinPage from './pages/JoinPage.jsx'
import LegalPage from './pages/LegalPage.jsx'
import RoleServicesPage from './pages/RoleServicesPage.jsx'
// Visual layer: loaded after every page's own styles so it can refine them.
import './styles/polish.css'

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
        {/* Terms, privacy and dispute rules (content in constants/legal.js) */}
        <Route path="terms" element={<LegalPage key="terms" docKey="terms" />} />
        <Route path="privacy" element={<LegalPage key="privacy" docKey="privacy" />} />
        <Route path="dispute-policy" element={<LegalPage key="dispute-policy" docKey="dispute-policy" />} />
        {/* Deal invitation link: works signed in or out (the page explains what to do) */}
        <Route path="deal/:token" element={<InvitePage />} />
        {/* A seller's or agent's personal link: buyers start a deal from it */}
        <Route path="pay/:code" element={<PayLinkPage />} />
        {/* A member's invite link, shared with friends */}
        <Route path="join/:code" element={<JoinPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      {/* Signed-out only */}
      <Route element={<GuestRoute />}>
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />
        {/* New "Continue with Google" users: choose role + phone */}
        <Route path="register/google" element={<GoogleSignupPage />} />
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
          <Route path="disputes" element={<DisputesPage />} />
          <Route path="disputes/new" element={<OpenDisputePage />} />
          <Route path="disputes/:reference" element={<DisputeDetailPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="notifications" element={<NotificationsPage />} />
          <Route path="share" element={<ShareLinkPage />} />
          <Route path="wallet" element={<WalletPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
