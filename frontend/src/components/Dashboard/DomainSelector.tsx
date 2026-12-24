import React, { useEffect, useState } from 'react';
import { studyPlanService, learnerService } from '../../services/api';
import { ChevronDown } from 'lucide-react';

interface DomainSelectorProps {
    userId: string;
    currentDomain: string;
    onDomainChanged: () => void;
}

const DomainSelector: React.FC<DomainSelectorProps> = ({ userId, currentDomain, onDomainChanged }) => {
    const [domains, setDomains] = useState<any[]>([]);
    const [isOpen, setIsOpen] = useState(false);
    const [isSwitching, setIsSwitching] = useState(false);

    useEffect(() => {
        studyPlanService.getDomains().then(res => setDomains(res.data));
    }, []);

    const handleSwitch = async (domainId: string) => {
        if (!userId || !domainId || isSwitching) return;
        
        setIsSwitching(true);
        try {
            await learnerService.switchDomain(userId, domainId);
            setIsOpen(false);
            onDomainChanged();
        } catch (error) {
            console.error("Failed to switch domain", error);
        } finally {
            setIsSwitching(false);
        }
    };

    return (
        // At least as wide as the w-56 menu until xl, so the menu stays on screen
        <div className="relative max-w-full min-w-[14rem] xl:min-w-0">
            <button
                onClick={() => setIsOpen(!isOpen)}
                disabled={isSwitching}
                className="w-full flex items-center justify-between gap-2 bg-white px-4 py-2 rounded-lg shadow-sm border border-gray-200 hover:bg-gray-50 disabled:opacity-50"
            >
                <span className="font-medium text-gray-700 truncate">
                    {isSwitching ? 'Switching...' : currentDomain || 'Select Domain'}
                </span>
                <ChevronDown size={16} className={`shrink-0 text-gray-500 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
            </button>

            {isOpen && (
                <div className="absolute top-full right-0 mt-2 w-56 bg-white rounded-lg shadow-lg border border-gray-100 py-1 z-[100]">
                    {domains.map(domain => (
                        <button
                            key={domain.id}
                            onClick={() => handleSwitch(domain.id)}
                            className={`w-full text-left px-4 py-2 text-sm hover:bg-gray-50 ${
                                currentDomain === domain.id ? 'text-indigo-600 font-semibold' : 'text-gray-700'
                            }`}
                        >
                            {domain.name}
                        </button>
                    ))}

                    {/* Add Custom Domain */}
                    <div className="border-t border-gray-100 mt-1 pt-1 px-2 pb-2">
                        <input
                            type="text"
                            placeholder="+ Add Custom Domain"
                            className="w-full text-sm px-2 py-1.5 border border-gray-200 rounded focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500"
                            onKeyDown={(e) => {
                                if (e.key === 'Enter') {
                                    handleSwitch(e.currentTarget.value);
                                }
                            }}
                        />
                        <p className="text-[10px] text-gray-400 mt-1 px-1">Press Enter to create via AI</p>
                    </div>
                </div>
            )}
        </div>
    );
};

export default DomainSelector;
