import React, { useEffect, useRef, useState } from 'react';
import { Network } from 'vis-network/standalone';
import { studyPlanService } from '../../services/api';
import { RefreshCw, Info } from 'lucide-react';

interface KnowledgeGraphVisualizationProps {
    domain: string;
    completedConcepts?: string[];
    currentConceptId?: string;
}

function getNodeStatus(
    nodeId: string,
    links: any[],
    completed: Set<string>
): 'completed' | 'unlocked' | 'locked' {
    if (completed.has(nodeId)) return 'completed';
    const prereqs = links
        .filter((l: any) => String(l.target) === String(nodeId))
        .map((l: any) => String(l.source));
    const allPrereqsDone =
        prereqs.length === 0 || prereqs.every((p) => completed.has(p));
    return allPrereqsDone ? 'unlocked' : 'locked';
}

const KnowledgeGraphVisualization: React.FC<KnowledgeGraphVisualizationProps> = ({
    domain,
    completedConcepts = [],
    currentConceptId,
}) => {
    const containerRef = useRef<HTMLDivElement>(null);
    const networkRef = useRef<Network | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [stats, setStats] = useState({ total: 0, completed: 0, unlocked: 0, locked: 0 });
    const [tooltip, setTooltip] = useState<{
        name: string;
        ips: number;
        status: string;
    } | null>(null);

    useEffect(() => {
        let cancelled = false;

        const fetchAndRender = async () => {
            setLoading(true);
            setError(null);
            setTooltip(null);

            try {
                const response = await studyPlanService.getGraph(domain);
                const graphData = response.data;

                if (cancelled) return;

                if (!graphData?.nodes?.length) {
                    setError('No graph data available for this domain.');
                    setLoading(false);
                    return;
                }

                const rawNodes: any[] = graphData.nodes;
                const links: any[] = graphData.links || [];

                const completed = new Set(completedConcepts.map(String));

                // ── IPS from backend (Eq. 4) ──────────────────────────────
                const ipsMap: Record<string, number> = {};
                rawNodes.forEach((n) => {
                    ipsMap[String(n.id)] = typeof n.ips === 'number' ? n.ips : 0;
                });
                const maxIPS = Math.max(...Object.values(ipsMap), 0.001);

                // ── Count statuses ────────────────────────────────────────
                let completedCount = 0, unlockedCount = 0, lockedCount = 0;

                const nodesArray = rawNodes.map((node) => {
                    const idStr = String(node.id);
                    const status = getNodeStatus(idStr, links, completed);
                    const ips = ipsMap[idStr] ?? 0;
                    const normalizedIPS = ips / maxIPS;
                    const minWidth = Math.round(80 + normalizedIPS * 50);

                    let bgColor: string;
                    let borderColor: string;
                    let fontColor = '#ffffff';

                    if (idStr === currentConceptId) {
                        bgColor = '#f59e0b'; borderColor = '#d97706';
                    } else if (status === 'completed') {
                        bgColor = '#10b981'; borderColor = '#059669'; completedCount++;
                    } else if (status === 'unlocked') {
                        bgColor = '#6366f1'; borderColor = '#4f46e5'; unlockedCount++;
                    } else {
                        bgColor = '#f3f4f6'; borderColor = '#9ca3af';
                        fontColor = '#6b7280'; lockedCount++;
                    }

                    return {
                        id: idStr,
                        label: String(node.name || node.id),
                        color: {
                            background: bgColor,
                            border: borderColor,
                            highlight: { background: bgColor, border: borderColor },
                            hover:      { background: bgColor, border: borderColor },
                        },
                        font: {
                            color: fontColor,
                            size: 12,
                            face: 'Inter, system-ui, sans-serif',
                            bold: { color: fontColor, size: 12, mod: 'bold' },
                        },
                        shape: 'box',
                        borderWidth: status === 'unlocked' ? 2.5 : 1.5,
                        margin: { top: 8, bottom: 8, left: 12, right: 12 },
                        widthConstraint: { minimum: minWidth, maximum: 180 },
                        shadow: status !== 'locked'
                            ? { enabled: true, color: `${bgColor}55`, size: 8, x: 0, y: 3 }
                            : { enabled: false },
                        dashes: status === 'locked',
                        opacity: 1,
                    };
                });

                const edgesArray = links.map((link: any, i: number) => {
                    const srcStr = String(link.source);
                    const tgtStr = String(link.target);
                    const traversable = completed.has(srcStr);
                    return {
                        id: `e${i}`,
                        from: srcStr,
                        to: tgtStr,
                        arrows: { to: { enabled: true, scaleFactor: 0.8, type: 'arrow' } },
                        color: {
                            color:     traversable ? '#10b981' : '#6b7280',
                            highlight: '#f59e0b',
                            hover:     '#f59e0b',
                            opacity:   traversable ? 1 : 0.45,
                        },
                        dashes: !traversable,
                        width: traversable ? 2.5 : 1.5,
                        smooth: { enabled: true, type: 'curvedCW', roundness: 0.15 },
                    };
                });

                if (cancelled) return;

                setStats({
                    total: rawNodes.length,
                    completed: completedCount,
                    unlocked: unlockedCount,
                    locked: lockedCount,
                });
                setLoading(false);

                // Wait a frame so the container is fully painted at the new size
                requestAnimationFrame(() => {
                    requestAnimationFrame(() => {
                        if (cancelled || !containerRef.current) return;

                        if (networkRef.current) {
                            networkRef.current.destroy();
                            networkRef.current = null;
                        }

                        const options = {
                            layout: {
                                hierarchical: {
                                    enabled: true,
                                    direction: 'LR',
                                    sortMethod: 'directed',
                                    levelSeparation: 220,
                                    nodeSpacing: 120,
                                    treeSpacing: 150,
                                    parentCentralization: false,
                                    edgeMinimization: true,
                                    blockShifting: true,
                                },
                            },
                            physics: { enabled: false },
                            interaction: {
                                dragNodes: false,
                                dragView: true,
                                zoomView: true,
                                hover: true,
                                tooltipDelay: 100,
                                keyboard: false,
                            },
                            edges: {
                                smooth: { 
                                    enabled: true, 
                                    type: 'cubicBezier', 
                                    forceDirection: 'horizontal',
                                    roundness: 0.4
                                },
                            },
                        };

                        const network = new Network(
                            containerRef.current!,
                            { nodes: nodesArray, edges: edgesArray },
                            options
                        );
                        networkRef.current = network;

                        // Fit view after layout settles
                        network.once('afterDrawing', () => {
                            network.fit({
                                animation: {
                                    duration: 600,
                                    easingFunction: 'easeInOutQuad',
                                },
                            });
                        });

                        // Tooltip on hover
                        network.on('hoverNode', (params) => {
                            const nodeId = String(params.node);
                            const node = rawNodes.find((n) => String(n.id) === nodeId);
                            if (node) {
                                setTooltip({
                                    name: node.name || nodeId,
                                    ips: ipsMap[nodeId] ?? 0,
                                    status: getNodeStatus(nodeId, links, completed),
                                });
                            }
                        });
                        network.on('blurNode', () => setTooltip(null));
                    });
                });
            } catch (err) {
                if (!cancelled) {
                    console.error('Knowledge graph error:', err);
                    setError('Could not load the knowledge graph.');
                    setLoading(false);
                }
            }
        };

        fetchAndRender();

        return () => {
            cancelled = true;
            if (networkRef.current) {
                networkRef.current.destroy();
                networkRef.current = null;
            }
        };
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [domain, completedConcepts.join(','), currentConceptId]);

    const handleFit = () => {
        networkRef.current?.fit({
            animation: { duration: 400, easingFunction: 'easeInOutQuad' },
        });
    };

    return (
        <div className="h-full flex flex-col bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
            {/* Header */}
            <div className="px-4 py-3 border-b border-gray-100 flex justify-between items-center shrink-0">
                <div>
                    <h3 className="text-sm font-bold text-gray-900 flex items-center gap-2">
                        Knowledge Graph
                        <span className="text-xs font-normal text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded-full border border-indigo-100">
                            Prerequisite Map
                        </span>
                    </h3>
                    {!loading && !error && (
                        <p className="text-xs text-gray-400 mt-0.5">
                            {stats.completed} done · {stats.unlocked} ready ·{' '}
                            {stats.locked} locked · {stats.total} total
                        </p>
                    )}
                </div>
                <button
                    onClick={handleFit}
                    title="Re-centre graph"
                    className="p-1.5 rounded-lg hover:bg-gray-100 text-gray-400 hover:text-indigo-600 transition-colors"
                >
                    <RefreshCw size={13} />
                </button>
            </div>

            {/* Canvas area — always mounted so containerRef is always valid */}
            <div className="flex-1 relative bg-gray-50/40" style={{ minHeight: 0 }}>

                {/* Loading overlay */}
                {loading && (
                    <div className="absolute inset-0 flex flex-col items-center justify-center bg-white/90 z-10">
                        <div className="w-9 h-9 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mb-3" />
                        <p className="text-indigo-600 font-medium text-sm animate-pulse">
                            Building prerequisite map…
                        </p>
                        <p className="text-xs text-gray-400 mt-1">
                            Running IPS scoring · {domain}
                        </p>
                    </div>
                )}

                {/* Error overlay */}
                {!loading && error && (
                    <div className="absolute inset-0 flex flex-col items-center justify-center text-center p-6 z-10">
                        <div className="text-4xl mb-3">🗺️</div>
                        <p className="text-gray-500 text-sm font-medium">{error}</p>
                        <p className="text-gray-400 text-xs mt-1">Domain: {domain}</p>
                    </div>
                )}

                {/* vis-network target — ALWAYS in DOM, always full size */}
                <div
                    ref={containerRef}
                    style={{ position: 'absolute', inset: 0 }}
                />

                {/* Hover tooltip */}
                {tooltip && !loading && (
                    <div className="absolute top-3 left-3 bg-white/95 backdrop-blur-sm border border-gray-200 rounded-xl p-3 shadow-lg text-xs max-w-[190px] z-20 pointer-events-none">
                        <p className="font-bold text-gray-800 mb-1">{tooltip.name}</p>
                        <div className="space-y-0.5 text-gray-500">
                            <p>
                                IPS:{' '}
                                <span className="font-mono text-indigo-600">
                                    {tooltip.ips.toFixed(4)}
                                </span>
                            </p>
                            <p>
                                Status:{' '}
                                <span
                                    className={
                                        tooltip.status === 'completed'
                                            ? 'text-emerald-600 font-semibold'
                                            : tooltip.status === 'unlocked'
                                            ? 'text-indigo-600 font-semibold'
                                            : 'text-gray-400 font-semibold'
                                    }
                                >
                                    {tooltip.status}
                                </span>
                            </p>
                            <p className="text-gray-400 text-[10px] italic mt-1">
                                {tooltip.status === 'locked'
                                    ? 'Complete prerequisites first'
                                    : tooltip.status === 'unlocked'
                                    ? 'Ready to learn!'
                                    : 'Completed ✓'}
                            </p>
                        </div>
                    </div>
                )}

                {/* Legend */}
                {!loading && !error && (
                    <div className="absolute bottom-3 right-3 bg-white/95 backdrop-blur-md p-3 rounded-xl border border-gray-200 text-xs shadow-md z-20 pointer-events-none">
                        <p className="text-gray-500 font-semibold mb-2 flex items-center gap-1">
                            <Info size={10} /> Node Status
                        </p>
                        {[
                            { color: 'bg-emerald-500', label: 'Completed' },
                            { color: 'bg-indigo-500',  label: 'Unlocked (ready)' },
                            { color: 'bg-amber-400',   label: 'Current' },
                            { color: 'bg-gray-600',    label: 'Locked' },
                        ].map((item) => (
                            <div key={item.label} className="flex items-center gap-1.5 mb-1">
                                <span className={`w-2.5 h-2.5 rounded-sm ${item.color}`} />
                                <span className="text-gray-600">{item.label}</span>
                            </div>
                        ))}
                        <div className="border-t border-gray-100 pt-1.5 mt-1.5 text-gray-400 text-[10px]">
                            Size ∝ IPS (Eq.4) · Green = traversable
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
};

export default KnowledgeGraphVisualization;
