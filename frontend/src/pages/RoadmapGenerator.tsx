
import React, { useState } from 'react';
import { apiFetch } from '../services/api';
import { Sparkles, ArrowRight, BookOpen, Clock, Map } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

interface RoadmapStep {
    step: number;
    topic: string;
    description: string;
    estimated_time: string;
}

const RoadmapGenerator: React.FC = () => {
    const navigate = useNavigate();
    const [goal, setGoal] = useState('');
    const [roadmap, setRoadmap] = useState<RoadmapStep[]>([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleGenerate = async () => {
        if (!goal.trim()) return;

        setLoading(true);
        setError(null);
        setRoadmap([]);

        try {
            const response = await apiFetch('/api/roadmap', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ goal: goal })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Failed to generate roadmap');
            }

            setRoadmap(data.steps);
        } catch (err: any) {
            setError(err.message || 'Something went wrong');
        } finally {
            setLoading(false);
        }
    };

    const handleStartTopic = (topic: string) => {
        navigate(`/tutor?topic=${encodeURIComponent(topic)}`);
    };

    return (
        <div className="min-h-screen bg-gray-50 dark:bg-gray-900 text-gray-900 dark:text-white p-6 transition-colors duration-200">
            <div className="max-w-4xl mx-auto space-y-8">

                {/* Header */}
                <div className="flex items-center space-x-4 mb-8">
                    <button onClick={() => navigate('/dashboard')} className="p-2 hover:bg-gray-200 dark:hover:bg-gray-800 rounded-lg transition-colors">
                        <ArrowRight className="transform rotate-180" />
                    </button>
                    <div>
                        <h1 className="text-3xl font-black bg-clip-text text-transparent bg-gradient-to-r from-indigo-500 to-purple-500">
                            Learning Roadmap
                        </h1>
                        <p className="text-gray-500 dark:text-gray-400">Design your personalized curriculum</p>
                    </div>
                </div>

                {/* Input Area */}
                <div className="bg-white dark:bg-gray-800 p-8 rounded-3xl shadow-xl border border-gray-100 dark:border-gray-700">
                    <label className="block text-lg font-bold mb-4">What do you want to learn?</label>
                    <div className="flex gap-4">
                        <input
                            type="text"
                            value={goal}
                            onChange={(e) => setGoal(e.target.value)}
                            placeholder="e.g. Master Python Data Science, Learn French History..."
                            className="flex-1 bg-gray-50 dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-xl px-6 py-4 text-lg focus:ring-4 focus:ring-indigo-500/20 focus:border-indigo-500 outline-none transition-all"
                            onKeyDown={(e) => e.key === 'Enter' && handleGenerate()}
                        />
                        <button
                            onClick={handleGenerate}
                            disabled={loading || !goal.trim()}
                            className="bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed text-white px-8 py-4 rounded-xl font-bold text-lg flex items-center gap-2 transition-all shadow-lg shadow-indigo-500/30"
                        >
                            {loading ? (
                                <span className="animate-spin">⏳</span>
                            ) : (
                                <Sparkles size={20} />
                            )}
                            Generate
                        </button>
                    </div>
                    {error && (
                        <div className="mt-4 p-4 bg-red-500/10 border border-red-500/20 text-red-500 rounded-xl">
                            {error}
                        </div>
                    )}
                </div>

                {/* Roadmap Display */}
                {roadmap.length > 0 && (
                    <div className="space-y-6 animate-fade-in-up">
                        <div className="flex items-center justify-between">
                            <h2 className="text-2xl font-bold">Your Path to Mastery</h2>
                            <Map className="text-indigo-500" />
                        </div>

                        <div className="grid gap-6">
                            {roadmap.map((step, index) => (
                                <div key={index} className="bg-white dark:bg-gray-800 p-6 rounded-2xl shadow-lg border-l-8 border-indigo-500 flex flex-col md:flex-row gap-6 hover:shadow-2xl transition-all transform hover:-translate-y-1">
                                    <div className="flex-shrink-0 flex flex-col items-center justify-center bg-indigo-50 dark:bg-indigo-900/30 w-16 h-16 rounded-xl">
                                        <span className="text-xs font-bold text-indigo-500 uppercase">Step</span>
                                        <span className="text-2xl font-black text-indigo-600 dark:text-indigo-400">{step.step}</span>
                                    </div>

                                    <div className="flex-1 space-y-2">
                                        <h3 className="text-xl font-bold text-gray-900 dark:text-white">{step.topic}</h3>
                                        <p className="text-gray-600 dark:text-gray-300">{step.description}</p>
                                        <div className="flex items-center gap-2 text-sm text-gray-500 font-mono">
                                            <Clock size={14} />
                                            {step.estimated_time || 'Flexible'}
                                        </div>
                                    </div>

                                    <div className="flex items-center">
                                        <button
                                            onClick={() => handleStartTopic(step.topic)}
                                            className="w-full md:w-auto bg-gray-100 dark:bg-gray-700 hover:bg-indigo-600 hover:text-white text-gray-900 dark:text-white px-6 py-3 rounded-xl font-bold transition-all flex items-center justify-center gap-2 group"
                                        >
                                            Start Lesson
                                            <BookOpen size={18} className="group-hover:scale-110 transition-transform" />
                                        </button>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                )}

            </div>
        </div>
    );
};

export default RoadmapGenerator;
