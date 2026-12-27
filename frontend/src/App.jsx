import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, roleHomePath, useAuth } from "./context/AuthContext";
import ProtectedRoute from "./components/common/ProtectedRoute";
import AppLayout from "./components/common/AppLayout";

import LoginPage from "./pages/auth/LoginPage";
import AdminDashboard from "./pages/admin/AdminDashboard";
import AdminUsers from "./pages/admin/AdminUsers";
import AdminCourses from "./pages/admin/AdminCourses";

import InstructorDashboard from "./pages/instructor/InstructorDashboard";
import InstructorCourses from "./pages/instructor/InstructorCourses";
import InstructorRequests from "./pages/instructor/InstructorRequests";
import InstructorAssessments from "./pages/instructor/InstructorAssessments";
import InstructorReviewStudio from "./pages/instructor/InstructorReviewStudio";
import InstructorAnalytics from "./pages/instructor/InstructorAnalytics";

import StudentDashboard from "./pages/student/StudentDashboard";
import StudentCourses from "./pages/student/StudentCourses";
import StudentRequestTest from "./pages/student/StudentRequestTest";
import StudentAssessments from "./pages/student/StudentAssessments";
import StudentExamScreen from "./pages/student/StudentExamScreen";
import StudentResults from "./pages/student/StudentResults";
import StudentResultDetail from "./pages/student/StudentResultDetail";
import StudentRecommendations from "./pages/student/StudentRecommendations";

function RootRedirect() {
  const { isAuthenticated, user, loading } = useAuth();
  if (loading) return null;
  if (!isAuthenticated || !user) return <Navigate to="/login" replace />;
  return <Navigate to={roleHomePath(user.role)} replace />;
}

function Wrap({ role, children }) {
  return (
    <ProtectedRoute allowedRoles={[role]}>
      <AppLayout>{children}</AppLayout>
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<RootRedirect />} />
          <Route path="/login" element={<LoginPage />} />

          {/* Admin */}
          <Route path="/admin/dashboard" element={<Wrap role="ADMIN"><AdminDashboard /></Wrap>} />
          <Route path="/admin/users" element={<Wrap role="ADMIN"><AdminUsers /></Wrap>} />
          <Route path="/admin/courses" element={<Wrap role="ADMIN"><AdminCourses /></Wrap>} />

          {/* Instructor */}
          <Route path="/instructor/dashboard" element={<Wrap role="INSTRUCTOR"><InstructorDashboard /></Wrap>} />
          <Route path="/instructor/courses" element={<Wrap role="INSTRUCTOR"><InstructorCourses /></Wrap>} />
          <Route path="/instructor/requests" element={<Wrap role="INSTRUCTOR"><InstructorRequests /></Wrap>} />
          <Route path="/instructor/assessments" element={<Wrap role="INSTRUCTOR"><InstructorAssessments /></Wrap>} />
          <Route path="/instructor/assessments/:id/review" element={<Wrap role="INSTRUCTOR"><InstructorReviewStudio /></Wrap>} />
          <Route path="/instructor/analytics" element={<Wrap role="INSTRUCTOR"><InstructorAnalytics /></Wrap>} />

          {/* Student */}
          <Route path="/student/dashboard" element={<Wrap role="STUDENT"><StudentDashboard /></Wrap>} />
          <Route path="/student/courses" element={<Wrap role="STUDENT"><StudentCourses /></Wrap>} />
          <Route path="/student/request-test" element={<Wrap role="STUDENT"><StudentRequestTest /></Wrap>} />
          <Route path="/student/assessments" element={<Wrap role="STUDENT"><StudentAssessments /></Wrap>} />
          <Route
            path="/student/attempts/:id"
            element={
              <ProtectedRoute allowedRoles={["STUDENT"]}>
                <StudentExamScreen />
              </ProtectedRoute>
            }
          />
          <Route path="/student/results" element={<Wrap role="STUDENT"><StudentResults /></Wrap>} />
          <Route path="/student/results/:id" element={<Wrap role="STUDENT"><StudentResultDetail /></Wrap>} />
          <Route path="/student/recommendations" element={<Wrap role="STUDENT"><StudentRecommendations /></Wrap>} />

          <Route path="*" element={<RootRedirect />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
