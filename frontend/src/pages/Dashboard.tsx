import React, { useState, useEffect } from 'react';
import { apiFetch } from '../services/api';
import StudyPlanDisplay from '../components/StudyPlan/StudyPlanDisplay';
import KnowledgeGraphVisualization from '../components/StudyPlan/KnowledgeGraphVisualization';
import { Settings as SettingsIcon, Brain, Map as MapIcon, User as UserIcon } from 'lucide-react';
import { Link } from 'react-router-dom';
import DomainSelector from '../components/Dashboard/DomainSelector';
import RecommendationsWidget from '../components/Dashboard/RecommendationsWidget';
import { useAuth } from '../context/AuthContext';

const Dashboard: React.FC = () => {
    const { currentUser } = useAuth();
    const [user, setUser] = useState<any>(null);

    useEffect(() => {
        if (!currentUser) return;
        // Fetch learner profile using Firebase UID
        apiFetch(`/api/learners/${currentUser.uid}`)
            .then(res => res.json())
            .then(data => setUser(data))
            .catch(err => console.error("Failed to fetch user", err));
    }, [currentUser]);

    if (!user) return <div className="p-8">Loading...</div>;

    return (
        <div className="min-h-screen bg-transparent animate-fade-in">
            {/* Header */}
            {/* Wraps onto several rows on narrow screens, so it only sticks on wide ones */}
            <header className="glass-panel m-4 mb-8 relative xl:sticky xl:top-4 z-50">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 flex flex-wrap justify-between items-center gap-x-6 gap-y-3">
                    <h1 className="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-indigo-400 to-purple-400">
                        AI Learning System
                    </h1>
                    <div className="flex flex-wrap items-center gap-x-6 gap-y-3 min-w-0">
                        <span className="text-gray-300 font-medium">Welcome, {user?.name || currentUser?.displayName || 'Learner'}</span>
                        <DomainSelector 
                            userId={user.id} 
                            currentDomain={user.current_domain}
                            onDomainChanged={() => window.location.reload()}
                        />
                        <Link to="/roadmap" className="text-pink-400 hover:text-pink-300 font-medium transition-colors flex items-center gap-1">
                            <MapIcon size={18} /> Roadmap
                        </Link>
                        <Link to="/study-buddy" className="text-teal-400 hover:text-teal-300 font-medium transition-colors flex items-center gap-1">
                            <Brain size={18} /> Study Buddy
                        </Link>
                        <Link to="/tutor" className="text-indigo-400 hover:text-indigo-300 font-medium transition-colors flex items-center gap-1">
                            <Brain size={18} /> AI Tutor
                        </Link>
                        <Link to="/progress" className="text-indigo-400 hover:text-indigo-300 font-medium transition-colors">Progress</Link>
                        <Link to="/profile" className="text-gray-400 hover:text-white transition-colors" title="Profile">
                            <UserIcon size={20} />
                        </Link>
                        <Link to="/settings" className="text-gray-400 hover:text-white transition-colors">
                            <SettingsIcon size={20} />
                        </Link>
                    </div>
                </div>
            </header>

            {/* Main Content */}
            <main className="max-w-7xl mx-auto px-4 py-4 grid grid-cols-1 lg:grid-cols-3 gap-8">

                {/* Left Column: Study Plan */}
                <div className="lg:col-span-2 space-y-8 animate-slide-up" style={{ animationDelay: '0.1s' }}>
                    {user && <RecommendationsWidget user={user} />}
                    <div className="premium-card p-6">
                        <StudyPlanDisplay learnerId={user.id} />
                    </div>
                </div>

                {/* Right Column: Graph & Stats */}
                <div className="space-y-8 animate-slide-up" style={{ animationDelay: '0.2s' }}>
                    <div className="h-[500px]">
                        <KnowledgeGraphVisualization
                            domain={user?.current_domain || 'Programming Basics'}
                            completedConcepts={user?.completed_concepts || []}
                        />
                    </div>

                    <div className="bg-white p-8 rounded-2xl shadow-sm border border-gray-100">
                        <h3 className="text-xl font-bold mb-6 text-gray-900 flex items-center gap-2">
                            Current Progress
                            <div className="h-px flex-1 bg-gray-100 ml-2"></div>
                        </h3>
                        <div className="space-y-6">
                            <div className="flex justify-between items-center group">
                                <span className="text-gray-500 group-hover:text-indigo-600 transition-colors">Domain</span>
                                <span className="font-bold text-indigo-600 bg-indigo-50 px-4 py-1.5 rounded-lg border border-indigo-100">
                                    {user?.current_domain}
                                </span>
                            </div>
                            <div className="flex justify-between items-center group">
                                <span className="text-gray-500 group-hover:text-green-600 transition-colors">Completed</span>
                                <span className="font-bold text-green-600 bg-green-50 px-4 py-1.5 rounded-lg border border-green-100">
                                    {user?.completed_concepts.length} Concepts
                                </span>
                            </div>
                        </div>

                        <div className="mt-8 pt-6 border-t border-gray-100">
                            <div className="flex justify-between text-xs text-gray-500 mb-2">
                                <span>Overall Completion</span>
                                <span>{Math.min(user?.completed_concepts.length * 5, 100)}%</span>
                            </div>
                            <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                                <div
                                    className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 rounded-full transition-all duration-1000 ease-out"
                                    style={{ width: `${Math.min(user?.completed_concepts.length * 5, 100)}%` }}
                                ></div>
                            </div>
                        </div>
                    </div>
                </div>

            </main>
        </div>
    );
};

export default Dashboard;
