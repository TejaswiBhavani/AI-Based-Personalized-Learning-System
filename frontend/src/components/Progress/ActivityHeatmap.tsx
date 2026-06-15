import React from 'react';

interface ActivityHeatmapProps {
    data: { date: string; count: number }[];
}

const ActivityHeatmap: React.FC<ActivityHeatmapProps> = ({ data }) => {
    // Generate last 30 days for display
    const days = Array.from({ length: 30 }, (_, i) => {
        const d = new Date();
        d.setDate(d.getDate() - (29 - i));
        return d.toISOString().split('T')[0];
    });

    const getIntensity = (date: string) => {
        const dayData = data.find(d => d.date === date);
        const count = dayData ? dayData.count : 0;
        if (count === 0) return 'bg-gray-100 dark:bg-white/5';
        if (count <= 2) return 'bg-green-200 dark:bg-green-900/40';
        if (count <= 5) return 'bg-green-400 dark:bg-green-600/60';
        return 'bg-green-600 dark:bg-green-500';
    };

    return (
        <div className="flex flex-col gap-2">
            <h4 className="text-sm font-bold text-gray-500 mb-2">Last 30 Days Activity</h4>
            <div className="flex gap-1 flex-wrap justify-between">
                {days.map(date => (
                    <div
                        key={date}
                        className={`w-3 h-3 md:w-4 md:h-4 rounded-sm ${getIntensity(date)} transition-colors duration-300`}
                        title={`${date}: ${data.find(d => d.date === date)?.count || 0} activities`}
                    />
                ))}
            </div>
            <div className="flex justify-end items-center gap-2 mt-2 text-xs text-gray-400">
                <span>Less</span>
                <div className="w-3 h-3 bg-gray-100 dark:bg-white/5 rounded-sm"></div>
                <div className="w-3 h-3 bg-green-200 dark:bg-green-900/40 rounded-sm"></div>
                <div className="w-3 h-3 bg-green-400 dark:bg-green-600/60 rounded-sm"></div>
                <div className="w-3 h-3 bg-green-600 dark:bg-green-500 rounded-sm"></div>
                <span>More</span>
            </div>
        </div>
    );
};

export default ActivityHeatmap;
