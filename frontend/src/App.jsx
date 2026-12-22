import { Route, Routes } from 'react-router-dom'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import OfflineBanner from './components/OfflineBanner'
import WicketBanner from './components/WicketBanner'
import ToastContainer from './components/ToastContainer'
import ProtectedRoute from './components/ProtectedRoute'
import MatchCentrePage from './pages/MatchCentrePage'
import LoginPage from './pages/LoginPage'
import SignupPage from './pages/SignupPage'
import PredictionsPage from './pages/PredictionsPage'
import LeaderboardPage from './pages/LeaderboardPage'
import ChatPage from './pages/ChatPage'
import AskMatchPage from './pages/AskMatchPage'
import ProfilePage from './pages/ProfilePage'
import AdminDashboardPage from './pages/AdminDashboardPage'

export default function App() {
  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <OfflineBanner />
      <WicketBanner />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<MatchCentrePage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />
          <Route path="/predictions" element={<PredictionsPage />} />
          <Route path="/leaderboard" element={<LeaderboardPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/ask" element={<AskMatchPage />} />
          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <ProfilePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin"
            element={
              <ProtectedRoute requireAdmin>
                <AdminDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<MatchCentrePage />} />
        </Routes>
      </main>
      <Footer />
      <ToastContainer />
    </div>
  )
}

