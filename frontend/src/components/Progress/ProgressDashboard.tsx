import React, { useEffect, useState } from 'react';
import { apiFetch, learnerService } from '../../services/api';
import StreakCounter from './StreakCounter';
import BadgesDisplay from './BadgesDisplay';
import SkillRadar from './SkillRadar';
import ActivityHeatmap from './ActivityHeatmap';
import { Trophy, Clock, BookOpen } from 'lucide-react';

const ProgressDashboard: React.FC = () => {
    const [stats, setStats] = useState<any>(null);
    const [badges, setBadges] = useState<any[]>([]);

    useEffect(() => {
        // 'me' is the signed-in learner (the guest profile when the backend runs without auth)
        apiFetch('/api/learners/me')
            .then(res => res.json())
            .then(userData => {
                return Promise.all([
                    learnerService.getProgress(userData.id),
                    learnerService.getBadges(userData.id)
                ]);
            })
            .then(([statsRes, badgesRes]) => {
                setStats(statsRes.data);
                setBadges(badgesRes.data);
            })
            .catch(err => console.error("Failed to fetch progress data", err));
    }, []);

    if (!stats) return <div>Loading progress...</div>;

    return (
        <div className="space-y-8">
            {/* Overview Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="bg-white p-6 rounded-lg shadow-md flex items-center">
                    <div className="p-3 bg-blue-100 text-blue-600 rounded-full mr-4">
                        <BookOpen size={24} />
                    </div>
                    <div>
                        <p className="text-gray-500 text-sm">Concepts Completed</p>
                        <p className="text-2xl font-bold">{stats.completed_concepts}</p>
                    </div>
                </div>

                <div className="bg-white p-6 rounded-lg shadow-md flex items-center">
                    <div className="p-3 bg-purple-100 text-purple-600 rounded-full mr-4">
                        <Clock size={24} />
                    </div>
                    <div>
                        <p className="text-gray-500 text-sm">Time Learned</p>
                        <p className="text-2xl font-bold">{stats.total_minutes_learned} mins</p>
                    </div>
                </div>

                <div className="bg-white p-6 rounded-lg shadow-md flex items-center justify-between">
                    <div>
                        <p className="text-gray-500 text-sm">Current Streak</p>
                        <StreakCounter streak={stats.streak_days} />
                    </div>
                </div>
            </div>

            {/* Insight & Analysis Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                {/* Skill Radar */}
                <div className="bg-white p-6 rounded-lg shadow-md">
                    <h3 className="text-xl font-bold mb-6 flex items-center">
                        <Trophy className="text-indigo-500 mr-2" size={20} /> Skill Breakdown
                    </h3>
                    <div className="flex items-center justify-center">
                        {stats.skill_distribution ? (
                            <SkillRadar data={stats.skill_distribution} />
                        ) : (
                            <div className="text-gray-400 italic">No skill data available yet.</div>
                        )}
                    </div>
                </div>

                {/* Activity & Recent */}
                <div className="space-y-8">
                    {/* Heatmap */}
                    <div className="bg-white p-6 rounded-lg shadow-md">
                        <h3 className="text-xl font-bold mb-4 flex items-center">
                            <Clock className="text-green-500 mr-2" size={20} /> Learning Consistency
                        </h3>
                        {stats.activity_heatmap && <ActivityHeatmap data={stats.activity_heatmap} />}
                    </div>

                    {/* Recent Activity */}
                    <div className="bg-white p-6 rounded-lg shadow-md">
                        <h3 className="text-xl font-bold mb-4 flex items-center">
                            <BookOpen className="text-blue-500 mr-2" size={20} /> Recent Activity
                        </h3>
                        <div className="space-y-4">
                            {stats.recent_activity && stats.recent_activity.length > 0 ? (
                                stats.recent_activity.map((log: any, i: number) => (
                                    <div key={i} className="flex items-start border-l-2 border-gray-200 pl-4 py-1">
                                        <div>
                                            <p className="font-medium text-gray-800">
                                                {log.is_correct === false ? 'Needs More Practice' : log.action === 'quiz_completed' ? 'Completed Quiz' : 'Learned Concept'}
                                            </p>
                                            <p className="text-sm text-gray-500 capitalize">{log.concept_id}</p>
                                            <span className="text-xs text-gray-400">{new Date(log.timestamp).toLocaleDateString()}</span>
                                        </div>
                                    </div>
                                ))
                            ) : (
                                <p className="text-gray-400 italic text-sm">Start learning to see your history!</p>
                            )}
                        </div>
                    </div>
                </div>
            </div>

            {/* Badges Section */}
            <div className="bg-white p-6 rounded-lg shadow-md">
                <div className="flex items-center mb-6">
                    <Trophy className="text-yellow-500 mr-2" />
                    <h3 className="text-xl font-bold">Your Achievements</h3>
                </div>
                <BadgesDisplay badges={badges} />
            </div>
        </div>
    );
};

export default ProgressDashboard;
