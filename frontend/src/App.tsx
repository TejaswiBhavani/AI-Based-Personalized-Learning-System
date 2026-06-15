import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import Dashboard from './pages/Dashboard';
import Learning from './pages/Learning';
import Progress from './pages/Progress';
import Settings from './pages/Settings';
import TopicLearning from './pages/TopicLearning';
import RoadmapGenerator from './pages/RoadmapGenerator';
import StudyBuddy from './pages/StudyBuddy';
import Login from './pages/Login';
import Signup from './pages/Signup';
import ForgotPassword from './pages/ForgotPassword';
import Profile from './pages/Profile';
import Background3D from './components/UI/Background3D';
import ChatWidget from './components/Assistant/ChatWidget';
import ProtectedRoute from './components/Auth/ProtectedRoute';

const App: React.FC = () => {
    return (
        <Router>
            <Background3D />
            <div className="relative z-10">
                <Routes>
                    {/* Public auth routes */}
                    <Route path="/login" element={<Login />} />
                    <Route path="/signup" element={<Signup />} />
                    <Route path="/forgot-password" element={<ForgotPassword />} />

                    {/* Protected routes — require authentication */}
                    <Route path="/" element={
                        <ProtectedRoute>
                            <ChatWidget />
                            <Dashboard />
                        </ProtectedRoute>
                    } />
                    <Route path="/learn/:conceptId" element={
                        <ProtectedRoute><Learning /></ProtectedRoute>
                    } />
                    <Route path="/tutor" element={
                        <ProtectedRoute><TopicLearning /></ProtectedRoute>
                    } />
                    <Route path="/roadmap" element={
                        <ProtectedRoute><RoadmapGenerator /></ProtectedRoute>
                    } />
                    <Route path="/study-buddy" element={
                        <ProtectedRoute><StudyBuddy /></ProtectedRoute>
                    } />
                    <Route path="/progress" element={
                        <ProtectedRoute><Progress /></ProtectedRoute>
                    } />
                    <Route path="/settings" element={
                        <ProtectedRoute><Settings /></ProtectedRoute>
                    } />
                    <Route path="/profile" element={
                        <ProtectedRoute><Profile /></ProtectedRoute>
                    } />

                    <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
            </div>
        </Router>
    );
};

export default App;
