
import React, { useState } from 'react';
import { Sparkles, ArrowRight, FileText, CheckCircle, AlertCircle } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

interface QuizQuestion {
    question: string;
    options: string[];
    correct_answer: string;
    explanation: string;
}

const StudyBuddy: React.FC = () => {
    const navigate = useNavigate();
    const [text, setText] = useState('');
    const [quiz, setQuiz] = useState<QuizQuestion[]>([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [showQuiz, setShowQuiz] = useState(false);

    // Quiz State
    const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
    const [score, setScore] = useState(0);
    const [selectedAnswer, setSelectedAnswer] = useState<string | null>(null);
    const [showExplanation, setShowExplanation] = useState(false);
    const [quizFinished, setQuizFinished] = useState(false);

    const handleGenerate = async () => {
        if (!text.trim()) return;

        setLoading(true);
        setError(null);
        setQuiz([]);
        setShowQuiz(false);
        setQuizFinished(false);
        setCurrentQuestionIndex(0);
        setScore(0);

        try {
            const response = await fetch('http://localhost:5000/api/study/generate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: text })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Failed to generate quiz');
            }

            setQuiz(data.quiz);
            setShowQuiz(true);
        } catch (err: any) {
            setError(err.message || 'Something went wrong');
        } finally {
            setLoading(false);
        }
    };

    const handleAnswerSelect = (option: string) => {
        if (selectedAnswer) return; // Prevent changing answer
        setSelectedAnswer(option);
        setShowExplanation(true);

        if (option === quiz[currentQuestionIndex].correct_answer) {
            setScore(prev => prev + 1);
        }
    };

    const handleNextQuestion = () => {
        setSelectedAnswer(null);
        setShowExplanation(false);
        if (currentQuestionIndex < quiz.length - 1) {
            setCurrentQuestionIndex(prev => prev + 1);
        } else {
            setQuizFinished(true);
        }
    };

    return (
        <div className="min-h-screen bg-gray-50 dark:bg-gray-900 text-gray-900 dark:text-white p-6 transition-colors duration-200">
            <div className="max-w-4xl mx-auto space-y-8">

                {/* Header */}
                <div className="flex items-center space-x-4 mb-4">
                    <button onClick={() => navigate('/dashboard')} className="p-2 hover:bg-gray-200 dark:hover:bg-gray-800 rounded-lg transition-colors">
                        <ArrowRight className="transform rotate-180" />
                    </button>
                    <div>
                        <h1 className="text-3xl font-black bg-clip-text text-transparent bg-gradient-to-r from-teal-500 to-blue-500">
                            Study Buddy
                        </h1>
                        <p className="text-gray-500 dark:text-gray-400">Generate quizzes from your notes instantly</p>
                    </div>
                </div>

                {!showQuiz ? (
                    /* Input Mode */
                    <div className="bg-white dark:bg-gray-800 p-8 rounded-3xl shadow-xl border border-gray-100 dark:border-gray-700 animate-fade-in-up">
                        <div className="flex flex-col gap-6">

                            {/* File Upload Option */}
                            <div className="border-2 border-dashed border-gray-300 dark:border-gray-600 rounded-xl p-8 text-center hover:border-teal-500 hover:bg-teal-50 dark:hover:bg-teal-900/10 transition-colors group cursor-pointer relative">
                                <input
                                    type="file"
                                    accept=".pdf"
                                    onChange={async (e) => {
                                        const file = e.target.files?.[0];
                                        if (!file) return;

                                        setLoading(true);
                                        setError(null);

                                        const formData = new FormData();
                                        formData.append('file', file);

                                        try {
                                            const res = await fetch('http://localhost:5000/api/study/upload-pdf', {
                                                method: 'POST',
                                                body: formData
                                            });
                                            const data = await res.json();

                                            if (!res.ok) throw new Error(data.error || 'Upload failed');

                                            // Immediately generate quiz from hidden text
                                            setText(data.text);
                                            // Trigger generation manually since state update is async
                                            // Re-using handleGenerate logic but passing text directly
                                            const genRes = await fetch('http://localhost:5000/api/study/generate', {
                                                method: 'POST',
                                                headers: { 'Content-Type': 'application/json' },
                                                body: JSON.stringify({ text: data.text })
                                            });

                                            const genData = await genRes.json();
                                            if (!genRes.ok) throw new Error(genData.error || 'Generation failed');

                                            setQuiz(genData.quiz);
                                            setShowQuiz(true);

                                        } catch (err: any) {
                                            setError(err.message);
                                        } finally {
                                            setLoading(false);
                                        }
                                    }}
                                    className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                                />
                                <div className="flex flex-col items-center gap-2 text-gray-500 group-hover:text-teal-600 transition-colors">
                                    <FileText size={40} />
                                    <span className="font-bold text-lg">Drop PDF or Click to Upload</span>
                                    <span className="text-sm">Auto-generates quiz from file</span>
                                </div>
                            </div>

                            <div className="relative flex py-2 items-center">
                                <div className="flex-grow border-t border-gray-200 dark:border-gray-700"></div>
                                <span className="flex-shrink-0 mx-4 text-gray-400">OR PASTE TEXT</span>
                                <div className="flex-grow border-t border-gray-200 dark:border-gray-700"></div>
                            </div>

                            <textarea
                                value={text}
                                onChange={(e) => setText(e.target.value)}
                                placeholder="Paste chapter text, article content, or your own notes here..."
                                className="w-full h-48 bg-gray-50 dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-xl p-6 text-lg focus:ring-4 focus:ring-teal-500/20 focus:border-teal-500 outline-none transition-all resize-none"
                            />
                        </div>
                        <div className="mt-6 flex justify-end">
                            <button
                                onClick={handleGenerate}
                                disabled={loading || !text.trim()}
                                className="bg-teal-600 hover:bg-teal-500 disabled:opacity-50 disabled:cursor-not-allowed text-white px-8 py-4 rounded-xl font-bold text-lg flex items-center gap-2 transition-all shadow-lg shadow-teal-500/30"
                            >
                                {loading ? (
                                    <span className="animate-spin">⏳</span>
                                ) : (
                                    <Sparkles size={20} />
                                )}
                                Generate Quiz
                            </button>
                        </div>
                        {error && (
                            <div className="mt-4 p-4 bg-red-500/10 border border-red-500/20 text-red-500 rounded-xl flex items-center gap-2">
                                <AlertCircle size={20} /> {error}
                            </div>
                        )}
                    </div>
                ) : (
                    /* Quiz Mode */
                    <div className="bg-white dark:bg-gray-800 p-8 rounded-3xl shadow-2xl border border-gray-100 dark:border-gray-700 animate-fade-in relative min-h-[400px]">

                        {!quizFinished ? (
                            <>
                                <div className="flex justify-between items-center mb-6">
                                    <span className="text-sm font-bold text-gray-400 uppercase tracking-wider">Question {currentQuestionIndex + 1} / {quiz.length}</span>
                                    <button onClick={() => setShowQuiz(false)} className="text-sm text-gray-400 hover:text-white">Exit</button>
                                </div>

                                <h3 className="text-2xl font-bold mb-8 leading-relaxed">
                                    {quiz[currentQuestionIndex].question}
                                </h3>

                                <div className="space-y-4">
                                    {quiz[currentQuestionIndex].options.map((option, idx) => {
                                        let btnClass = "w-full text-left p-4 rounded-xl border-2 font-medium transition-all ";

                                        if (selectedAnswer === option) {
                                            if (option === quiz[currentQuestionIndex].correct_answer) {
                                                btnClass += "border-green-500 bg-green-500/10 text-green-600";
                                            } else {
                                                btnClass += "border-red-500 bg-red-500/10 text-red-600";
                                            }
                                        } else if (showExplanation && option === quiz[currentQuestionIndex].correct_answer) {
                                            btnClass += "border-green-500 bg-green-500/10 text-green-600";
                                        } else {
                                            btnClass += "border-gray-200 dark:border-gray-700 hover:border-teal-500 hover:bg-teal-50 dark:hover:bg-teal-900/20";
                                        }

                                        return (
                                            <button
                                                key={idx}
                                                onClick={() => handleAnswerSelect(option)}
                                                disabled={!!selectedAnswer}
                                                className={btnClass}
                                            >
                                                {option}
                                            </button>
                                        );
                                    })}
                                </div>

                                {showExplanation && (
                                    <div className="mt-6 p-4 bg-blue-50 dark:bg-blue-900/20 rounded-xl border border-blue-100 dark:border-blue-800 animate-fade-in-up">
                                        <div className="flex items-start gap-3">
                                            <div className="mt-1 text-blue-500"><CheckCircle size={20} /></div>
                                            <div>
                                                <p className="font-bold text-blue-600 dark:text-blue-300">Explanation</p>
                                                <p className="text-gray-700 dark:text-gray-300">{quiz[currentQuestionIndex].explanation}</p>
                                            </div>
                                        </div>
                                        <div className="mt-4 flex justify-end">
                                            <button
                                                onClick={handleNextQuestion}
                                                className="bg-blue-600 hover:bg-blue-500 text-white px-6 py-2 rounded-lg font-bold"
                                            >
                                                {currentQuestionIndex < quiz.length - 1 ? "Next Question" : "Finish Quiz"}
                                            </button>
                                        </div>
                                    </div>
                                )}
                            </>
                        ) : (
                            /* Results */
                            <div className="text-center py-12 flex flex-col items-center">
                                <div className="w-24 h-24 bg-teal-100 dark:bg-teal-900/50 rounded-full flex items-center justify-center mb-6 text-teal-500">
                                    <Sparkles size={48} />
                                </div>
                                <h2 className="text-4xl font-black mb-2">Quiz Complete!</h2>
                                <p className="text-xl text-gray-500 mb-8">You scored <strong className="text-teal-500">{score}</strong> out of {quiz.length}</p>

                                <div className="flex gap-4">
                                    <button
                                        onClick={() => setShowQuiz(false)}
                                        className="bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 text-gray-900 dark:text-white px-8 py-3 rounded-xl font-bold"
                                    >
                                        Study Another Text
                                    </button>
                                </div>
                            </div>
                        )}

                    </div>
                )}
            </div>
        </div>
    );
};

export default StudyBuddy;
