import { Navigate, Route, Routes } from 'react-router';
import { AppLayout } from './components/AppLayout';
import { RequireLoggedIn } from './session/RequireLoggedIn';
import { RequireLoggedOut } from './session/RequireLoggedOut';
import { RequireConfirmedProfile } from './session/RequireConfirmedProfile';
import { RequireAdmin } from './session/RequireAdmin';
import { LogoutPage } from './session/LogoutPage';
import { useClearCacheOnUserChange } from './session/useClearCacheOnUserChange';
import SignupPage from './pages/auth/SignupPage';
import LoginPage from './pages/auth/LoginPage';
import VerifyPage from './pages/auth/VerifyPage';
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage';
import ResetPasswordPage from './pages/auth/ResetPasswordPage';
import ProfilePage from './pages/profile/ProfilePage';
import AccountPage from './pages/account/AccountPage';
import JobsPage from './pages/jobs/JobsPage';
import ApplicationsPage from './pages/jobs/ApplicationsPage';
import CompaniesPage from './pages/admin/CompaniesPage';
import RunsPage from './pages/admin/RunsPage';
import RunDetailPage from './pages/admin/RunDetailPage';
import NotFoundPage from './pages/NotFoundPage';

export function AppRoutes() {
  useClearCacheOnUserChange();
  return (
    <Routes>
      <Route element={<RequireLoggedOut />}>
        <Route path="/signup" element={<SignupPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      </Route>
      <Route path="/verify" element={<VerifyPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/" element={<Navigate to="/jobs" replace />} />
      <Route element={<RequireLoggedIn />}>
        <Route path="/logout" element={<LogoutPage />} />
        <Route element={<AppLayout />}>
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/account" element={<AccountPage />} />
          <Route element={<RequireConfirmedProfile />}>
            <Route path="/jobs" element={<JobsPage />} />
            <Route path="/applications" element={<ApplicationsPage />} />
          </Route>
          <Route element={<RequireAdmin />}>
            <Route path="/admin/companies" element={<CompaniesPage />} />
            <Route path="/admin/runs" element={<RunsPage />} />
            <Route path="/admin/runs/:id" element={<RunDetailPage />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
