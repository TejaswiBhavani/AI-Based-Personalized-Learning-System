import React, { useEffect, useState } from "react";
import { apiFetch } from "../services/api";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import {
  User,
  Mail,
  Calendar,
  BookOpen,
  Trophy,
  ArrowLeft,
  LogOut,
  Shield,
  CheckCircle,
  XCircle,
} from "lucide-react";

const Profile: React.FC = () => {
  const { currentUser, logout } = useAuth();
  const navigate = useNavigate();
  const [learnerProfile, setLearnerProfile] = useState<any>(null);
  const [loadingProfile, setLoadingProfile] = useState(true);

  useEffect(() => {
    if (!currentUser) return;
    apiFetch(`/api/learners/${currentUser.uid}`)
      .then((res) => res.json())
      .then((data) => {
        setLearnerProfile(data);
        setLoadingProfile(false);
      })
      .catch(() => setLoadingProfile(false));
  }, [currentUser]);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  // Compute age from DOB stored in backend profile
  const computeAge = (dob: string): string => {
    if (!dob) return "—";
    const birth = new Date(dob);
    const today = new Date();
    const age = today.getFullYear() - birth.getFullYear();
    return `${age} years old`;
  };

  const initials = currentUser?.displayName
    ? currentUser.displayName
        .split(" ")
        .map((n) => n[0])
        .join("")
        .toUpperCase()
        .slice(0, 2)
    : currentUser?.email?.[0].toUpperCase() ?? "?";

  return (
    <div className="min-h-screen p-8 font-sans text-gray-200">
      <div className="max-w-3xl mx-auto">
        {/* Header */}
        <header className="flex items-center justify-between mb-10 animate-fade-in">
          <Link
            to="/"
            className="flex items-center gap-2 text-indigo-300 hover:text-white transition-colors font-medium px-4 py-2 rounded-xl hover:bg-white/10"
          >
            <ArrowLeft size={20} /> Dashboard
          </Link>
          <button
            id="profile-logout"
            onClick={handleLogout}
            className="flex items-center gap-2 text-red-400 hover:text-red-300 font-medium px-4 py-2 rounded-xl hover:bg-red-500/10 transition-all border border-red-500/20 hover:border-red-500/40"
          >
            <LogOut size={18} /> Sign Out
          </button>
        </header>

        {/* Avatar + Identity Card */}
        <div className="glass-panel rounded-3xl p-8 border border-white/10 mb-6 relative overflow-hidden animate-slide-up">
          <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-indigo-500 to-purple-500" />
          <div className="flex items-center gap-6">
            {/* Avatar */}
            <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white text-2xl font-bold shadow-xl shrink-0">
              {initials}
            </div>
            <div className="flex-1 min-w-0">
              <h1 className="text-2xl font-bold text-white truncate">
                {currentUser?.displayName || "Learner"}
              </h1>
              <div className="flex items-center gap-2 mt-1">
                <Mail size={14} className="text-gray-400" />
                <span className="text-gray-400 text-sm truncate">
                  {currentUser?.email}
                </span>
              </div>
              <div className="flex items-center gap-2 mt-2">
                {currentUser?.emailVerified ? (
                  <span className="flex items-center gap-1 text-xs text-green-400 bg-green-500/10 border border-green-500/20 px-2 py-0.5 rounded-full">
                    <CheckCircle size={11} /> Email verified
                  </span>
                ) : (
                  <span className="flex items-center gap-1 text-xs text-yellow-400 bg-yellow-500/10 border border-yellow-500/20 px-2 py-0.5 rounded-full">
                    <XCircle size={11} /> Email not verified
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Firebase UID (for developers/debugging) */}
        <div className="glass-panel rounded-2xl p-5 border border-white/10 mb-6 animate-slide-up" style={{ animationDelay: "0.05s" }}>
          <div className="flex items-center gap-3">
            <Shield size={16} className="text-indigo-400 shrink-0" />
            <div className="min-w-0">
              <p className="text-xs text-gray-500 mb-0.5">Account ID</p>
              <p className="text-xs text-gray-400 font-mono truncate">
                {currentUser?.uid}
              </p>
            </div>
          </div>
        </div>

        {/* Learner Profile */}
        {loadingProfile ? (
          <div className="glass-panel rounded-3xl p-8 border border-white/10 animate-pulse">
            <div className="h-4 bg-white/10 rounded w-1/3 mb-4" />
            <div className="h-3 bg-white/5 rounded w-2/3 mb-3" />
            <div className="h-3 bg-white/5 rounded w-1/2" />
          </div>
        ) : learnerProfile ? (
          <div
            className="glass-panel rounded-3xl p-8 border border-white/10 relative overflow-hidden animate-slide-up"
            style={{ animationDelay: "0.1s" }}
          >
            <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-purple-500 to-pink-500" />
            <h2 className="text-lg font-bold text-white mb-6 flex items-center gap-2">
              <BookOpen size={18} className="text-purple-400" />
              Learning Profile
            </h2>
            <div className="grid sm:grid-cols-2 gap-6">
              {[
                {
                  icon: <Calendar size={16} className="text-indigo-400" />,
                  label: "Age",
                  value: computeAge(learnerProfile.dob),
                },
                {
                  icon: <Trophy size={16} className="text-yellow-400" />,
                  label: "Skill Level",
                  value: learnerProfile.skill_level || "—",
                },
                {
                  icon: <BookOpen size={16} className="text-purple-400" />,
                  label: "Current Domain",
                  value: learnerProfile.current_domain || "—",
                },
                {
                  icon: <User size={16} className="text-green-400" />,
                  label: "Preferred Style",
                  value: learnerProfile.preferred_style || "—",
                },
              ].map((item) => (
                <div
                  key={item.label}
                  className="flex items-center gap-3 p-4 bg-white/5 rounded-xl border border-white/10"
                >
                  <div className="p-2 bg-white/5 rounded-lg">{item.icon}</div>
                  <div>
                    <p className="text-xs text-gray-500">{item.label}</p>
                    <p className="text-white font-medium capitalize">
                      {item.value}
                    </p>
                  </div>
                </div>
              ))}
            </div>

            {learnerProfile.learning_goal && (
              <div className="mt-6 p-4 bg-white/5 rounded-xl border border-white/10">
                <p className="text-xs text-gray-500 mb-1">Learning Goal</p>
                <p className="text-white text-sm">{learnerProfile.learning_goal}</p>
              </div>
            )}

            <div className="mt-6 p-4 bg-white/5 rounded-xl border border-white/10">
              <p className="text-xs text-gray-500 mb-1">Progress</p>
              <p className="text-white font-medium">
                {learnerProfile.completed_concepts?.length ?? 0} concepts completed
              </p>
              <div className="h-2 bg-white/10 rounded-full mt-2 overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 rounded-full transition-all duration-1000"
                  style={{
                    width: `${Math.min(
                      (learnerProfile.completed_concepts?.length ?? 0) * 5,
                      100
                    )}%`,
                  }}
                />
              </div>
            </div>
          </div>
        ) : (
          <div className="glass-panel rounded-3xl p-8 border border-white/10 text-center text-gray-400">
            <p>Could not load learner profile from backend.</p>
          </div>
        )}

        {/* Settings Link */}
        <div className="mt-6 text-center animate-slide-up" style={{ animationDelay: "0.15s" }}>
          <Link
            to="/settings"
            className="text-indigo-400 hover:text-indigo-300 text-sm font-medium transition-colors"
          >
            Edit preferences in Settings →
          </Link>
        </div>
      </div>
    </div>
  );
};

export default Profile;
