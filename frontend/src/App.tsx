import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { getHomePathForRole, useAuth } from "./contexts/AuthContext";
import type { RoleCode } from "./types";

import { LandingPage } from "./pages/public/LandingPage";
import { LoginPage } from "./pages/public/LoginPage";
import { RegisterPage } from "./pages/public/RegisterPage";
import { ForgotPasswordPage, ResetPasswordPage, VerifyEmailPage } from "./pages/public/AuthFlowPages";
import { VerifyDocumentPage } from "./pages/public/VerifyDocumentPage";
import { HelpCenterPage } from "./pages/public/HelpCenterPage";

import { StudentDashboard } from "./pages/student/StudentDashboard";
import { NewRequestWizard } from "./pages/student/NewRequestWizard";
import { MyRequestsPage } from "./pages/student/MyRequestsPage";
import { RequestDetailsPage } from "./pages/student/RequestDetailsPage";
import { MyDocumentsPage } from "./pages/student/MyDocumentsPage";

import { NotificationsPage, ProfilePage } from "./pages/shared/SharedPages";

import {
  ApplicationReviewPage,
  FacultyAvailabilityPage,
  FacultyDashboard,
  ReviewInboxPage,
} from "./pages/faculty/FacultyPages";

import {
  AdminDashboard,
  AuditLogsPage,
  DocumentTypesPage,
  EscalationsPage,
  HolidaysTemplatesPage,
  IssueDocumentsPage,
  UsersDepartmentsPage,
  WorkflowsPage,
} from "./pages/admin/AdminPages";

function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: React.ReactNode;
  allowedRoles?: RoleCode[];
}) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-ivory text-sm text-inkMuted">
        Opening CampusFlow…
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !user.roles.some((r) => allowedRoles.includes(r))) {
    return <Navigate to={getHomePathForRole(user)} replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <Routes>
      {/* Public pages */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verify" element={<VerifyDocumentPage />} />
      <Route path="/verify/:code" element={<VerifyDocumentPage />} />
      <Route path="/help" element={<HelpCenterPage />} />

      {/* Student portal */}
      <Route path="/student" element={<ProtectedRoute allowedRoles={["student"]}><StudentDashboard /></ProtectedRoute>} />
      <Route path="/student/new-request" element={<ProtectedRoute allowedRoles={["student"]}><NewRequestWizard /></ProtectedRoute>} />
      <Route path="/student/requests" element={<ProtectedRoute allowedRoles={["student"]}><MyRequestsPage /></ProtectedRoute>} />
      <Route path="/student/requests/:id" element={<ProtectedRoute allowedRoles={["student"]}><RequestDetailsPage /></ProtectedRoute>} />
      <Route path="/student/documents" element={<ProtectedRoute allowedRoles={["student"]}><MyDocumentsPage /></ProtectedRoute>} />

      {/* Shared authenticated pages */}
      <Route path="/notifications" element={<ProtectedRoute><NotificationsPage /></ProtectedRoute>} />
      <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />

      {/* Faculty & Department authority portal */}
      <Route path="/faculty" element={<ProtectedRoute allowedRoles={["faculty", "department_authority", "admin"]}><FacultyDashboard /></ProtectedRoute>} />
      <Route path="/faculty/inbox" element={<ProtectedRoute allowedRoles={["faculty", "department_authority", "admin"]}><ReviewInboxPage /></ProtectedRoute>} />
      <Route path="/faculty/review/:id" element={<ProtectedRoute allowedRoles={["faculty", "department_authority", "admin"]}><ApplicationReviewPage /></ProtectedRoute>} />
      <Route path="/faculty/availability" element={<ProtectedRoute allowedRoles={["faculty", "department_authority", "admin"]}><FacultyAvailabilityPage /></ProtectedRoute>} />

      {/* Administration portal */}
      <Route path="/admin" element={<ProtectedRoute allowedRoles={["admin", "department_authority"]}><AdminDashboard /></ProtectedRoute>} />
      <Route path="/admin/issuance" element={<ProtectedRoute allowedRoles={["admin"]}><IssueDocumentsPage /></ProtectedRoute>} />
      <Route path="/admin/document-types" element={<ProtectedRoute allowedRoles={["admin"]}><DocumentTypesPage /></ProtectedRoute>} />
      <Route path="/admin/workflows" element={<ProtectedRoute allowedRoles={["admin", "department_authority"]}><WorkflowsPage /></ProtectedRoute>} />
      <Route path="/admin/users" element={<ProtectedRoute allowedRoles={["admin", "department_authority"]}><UsersDepartmentsPage /></ProtectedRoute>} />
      <Route path="/admin/escalations" element={<ProtectedRoute allowedRoles={["admin", "department_authority"]}><EscalationsPage /></ProtectedRoute>} />
      <Route path="/admin/holidays" element={<ProtectedRoute allowedRoles={["admin"]}><HolidaysTemplatesPage /></ProtectedRoute>} />
      <Route path="/admin/audit" element={<ProtectedRoute allowedRoles={["admin", "department_authority"]}><AuditLogsPage /></ProtectedRoute>} />

      {/* Fallback */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
export default App;
