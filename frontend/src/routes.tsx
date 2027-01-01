import { Navigate, Route, Routes } from 'react-router';
import { AppLayout } from './components/AppLayout';
import { RequireLoggedIn } from './session/RequireLoggedIn';
import { RequireLoggedOut } from './session/RequireLoggedOut';
import { RequireAdmin } from './session/RequireAdmin';
import { LogoutPage } from './session/LogoutPage';
import { useClearCacheOnUserChange } from './session/useClearCacheOnUserChange';
import SignupPage from './pages/auth/SignupPage';
import LoginPage from './pages/auth/LoginPage';
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage';
import ResetPasswordPage from './pages/auth/ResetPasswordPage';
import AccountPage from './pages/account/AccountPage';
import { PROFILE_URL } from './pages/profile/useProfileDialog';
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
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/" element={<Navigate to="/jobs" replace />} />
      {/* The profile used to be a page, so old links still point here. */}
      <Route path="/profile" element={<Navigate to={PROFILE_URL} replace />} />
      <Route element={<RequireLoggedIn />}>
        <Route path="/logout" element={<LogoutPage />} />
        <Route element={<AppLayout />}>
          <Route path="/account" element={<AccountPage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/applications" element={<ApplicationsPage />} />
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
