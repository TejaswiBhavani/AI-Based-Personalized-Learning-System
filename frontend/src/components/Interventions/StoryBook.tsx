import React, { useState } from 'react';
import { ChevronLeft, ChevronRight, BookOpen, X, RefreshCw } from 'lucide-react';

interface StoryPage {
    text: string;
    image_prompt: string;
}

interface StoryBookProps {
    title: string;
    pages: StoryPage[];
    onComplete: () => void;
}

const StoryBook: React.FC<StoryBookProps> = ({ title, pages, onComplete }) => {
    const [currentPage, setCurrentPage] = useState(0);
    const [imageLoaded, setImageLoaded] = useState(false);

    const handleNext = () => {
        if (currentPage < pages.length - 1) {
            setCurrentPage(currentPage + 1);
            setImageLoaded(false);
        } else {
            onComplete();
        }
    };

    const handlePrev = () => {
        if (currentPage > 0) {
            setCurrentPage(currentPage - 1);
            setImageLoaded(false);
        }
    };

    const currentPrompt = encodeURIComponent(pages[currentPage].image_prompt);
    const imageUrl = `https://image.pollinations.ai/prompt/${currentPrompt}?nologo=true&private=true&enhance=false`;

    return (
        <div className="fixed inset-0 bg-black/90 flex items-center justify-center z-50 animate-fade-in p-4">
            <div className="bg-[#fdfbf7] dark:bg-gray-900 rounded-lg shadow-2xl w-full max-w-4xl h-[85vh] flex flex-col overflow-hidden relative border-8 border-gray-800 dark:border-gray-700">

                {/* Header */}
                <div className="bg-gray-800 text-white p-4 flex justify-between items-center z-10 shadow-md">
                    <div className="flex items-center gap-3">
                        <BookOpen className="text-amber-400" />
                        <h2 className="text-xl font-serif font-bold tracking-wide">{title}</h2>
                    </div>
                    <button onClick={onComplete} className="text-gray-400 hover:text-white transition-colors">
                        <X size={24} />
                    </button>
                </div>

                {/* Content Area */}
                <div className="flex-1 flex flex-col md:flex-row overflow-hidden relative">

                    {/* Illustration Side */}
                    <div className="flex-1 bg-gray-100 dark:bg-black flex items-center justify-center relative overflow-hidden">
                        {!imageLoaded && (
                            <div className="absolute inset-0 flex flex-col items-center justify-center text-gray-400">
                                <RefreshCw className="animate-spin mb-2" />
                                <span className="text-sm font-mono">Drawing Illustration...</span>
                            </div>
                        )}
                        <img
                            src={imageUrl}
                            alt="Story Illustration"
                            className={`w-full h-full object-cover transition-opacity duration-700 ${imageLoaded ? 'opacity-100' : 'opacity-0'}`}
                            onLoad={() => setImageLoaded(true)}
                        />
                        <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/60 to-transparent p-6 md:hidden">
                            <p className="text-white text-sm opacity-90 italic">Page {currentPage + 1} of {pages.length}</p>
                        </div>
                    </div>

                    {/* Text Side */}
                    <div className="flex-1 p-8 md:p-12 flex flex-col justify-center bg-[#fffcf5] dark:bg-gray-800 overflow-y-auto">
                        <div className="max-w-md mx-auto">
                            <h3 className="text-4xl font-serif text-gray-800 dark:text-gray-100 mb-6 opacity-20 absolute top-4 right-8 select-none">
                                {currentPage + 1}
                            </h3>

                            <p className="text-lg md:text-xl leading-relaxed font-serif text-gray-800 dark:text-gray-200 first-letter:text-5xl first-letter:font-bold first-letter:text-indigo-600 first-letter:mr-1 float-left">
                                {pages[currentPage].text.charAt(0)}
                            </p>
                            <p className="text-lg md:text-xl leading-relaxed font-serif text-gray-800 dark:text-gray-200">
                                {pages[currentPage].text.slice(1)}
                            </p>
                        </div>
                    </div>

                    {/* Navigation Overlays */}
                    <button
                        onClick={handlePrev}
                        disabled={currentPage === 0}
                        className="absolute left-4 top-1/2 transform -translate-y-1/2 bg-white/80 dark:bg-black/50 p-3 rounded-full shadow-lg hover:bg-white dark:hover:bg-black transition-all disabled:opacity-0"
                    >
                        <ChevronLeft size={32} className="text-gray-800 dark:text-white" />
                    </button>

                    <button
                        onClick={handleNext}
                        className="absolute right-4 top-1/2 transform -translate-y-1/2 bg-indigo-600 p-3 rounded-full shadow-lg hover:bg-indigo-500 transition-all group"
                    >
                        {currentPage === pages.length - 1 ? (
                            <span className="font-bold text-white px-2">Finish</span>
                        ) : (
                            <ChevronRight size={32} className="text-white group-hover:translate-x-1 transition-transform" />
                        )}
                    </button>

                </div>

                {/* Progress Bar */}
                <div className="h-1 bg-gray-200 dark:bg-gray-700 w-full">
                    <div
                        className="h-full bg-indigo-500 transition-all duration-300"
                        style={{ width: `${((currentPage + 1) / pages.length) * 100}%` }}
                    />
                </div>
            </div>
        </div>
    );
};

export default StoryBook;
//in detail subject of the firebase variables integrated with the given two forms and do not add the key word