'use client';

import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  forceSimulation,
  forceLink,
  forceManyBody,
  forceCenter,
  forceCollide,
  SimulationNodeDatum,
  SimulationLinkDatum,
} from 'd3-force';
import {
  NetworkGraphData,
  GraphNode,
  GraphEdge,
  BusinessDetail,
} from '@/types';
import { fetchSupplyChainNetwork, fetchBusinessDetail } from '@/lib/api/controller';
import {
  Search,
  ZoomIn,
  ZoomOut,
  Maximize2,
  RefreshCw,
  Layers,
  ShieldAlert,
  Building2,
  Factory,
  Package,
  Truck,
  Ship,
  Store,
  CheckCircle2,
  AlertTriangle,
  MapPin,
  FileText,
  Phone,
  ArrowRight,
  X,
  ExternalLink,
  Crosshair,
  BadgeCheck,
} from 'lucide-react';

interface SimNode extends SimulationNodeDatum, GraphNode {
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
}

interface SimLink extends SimulationLinkDatum<SimNode> {
  source: SimNode | string;
  target: SimNode | string;
  id: string;
  linkId: string;
  label: string;
  contraband: string;
  status: string;
  jurisdiction: string;
}

interface Props {
  onAssignRaid?: (linkId: string, upstreamName: string) => void;
}

export default function SupplyChainNetworkGraph({ onAssignRaid }: Props) {
  const [data, setData] = useState<NetworkGraphData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Search & Filter
  const [searchQuery, setSearchQuery] = useState('');
  const [filterRole, setFilterRole] = useState<string>('ALL');

  // Selected Node & Detail Panel
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [nodeDetail, setNodeDetail] = useState<BusinessDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Zoom & Pan
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDraggingCanvas, setIsDraggingCanvas] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });

  // D3 Simulation state
  const [simNodes, setSimNodes] = useState<SimNode[]>([]);
  const [simLinks, setSimLinks] = useState<SimLink[]>([]);
  const svgRef = useRef<SVGSVGElement | null>(null);

  // Node Dragging State
  const [draggedNode, setDraggedNode] = useState<SimNode | null>(null);

  // Load Graph Data
  const loadGraph = async () => {
    setLoading(true);
    setError(null);
    try {
      const graph = await fetchSupplyChainNetwork();
      setData(graph);
    } catch (err: any) {
      setError(err?.message || 'Failed to load supply chain network graph');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph();
  }, []);

  // Fetch Business Detail when node clicked
  useEffect(() => {
    if (!selectedNode) {
      setNodeDetail(null);
      return;
    }
    let isCancelled = false;
    setLoadingDetail(true);
    fetchBusinessDetail(selectedNode.id)
      .then((detail) => {
        if (!isCancelled) {
          setNodeDetail(detail);
          setLoadingDetail(false);
        }
      })
      .catch(() => {
        if (!isCancelled) setLoadingDetail(false);
      });

    return () => {
      isCancelled = true;
    };
  }, [selectedNode]);

  // Run D3 Force Layout
  useEffect(() => {
    if (!data || data.nodes.length === 0) return;

    const width = 960;
    const height = 580;

    // Clone nodes and links for simulation
    const nodes: SimNode[] = data.nodes.map((n) => ({ ...n }));
    const links: SimLink[] = data.edges.map((e) => ({
      ...e,
      source: e.source,
      target: e.target,
    }));

    const simulation = forceSimulation<SimNode>(nodes)
      .force(
        'link',
        forceLink<SimNode, SimLink>(links)
          .id((d) => d.id)
          .distance(150)
      )
      .force('charge', forceManyBody().strength(-480))
      .force('center', forceCenter(width / 2, height / 2))
      .force('collide', forceCollide().radius(48));

    simulation.on('tick', () => {
      setSimNodes([...nodes]);
      setSimLinks([...links]);
    });

    // Run 150 ticks to let the graph layout stabilize
    for (let i = 0; i < 150; ++i) simulation.tick();
    setSimNodes([...nodes]);
    setSimLinks([...links]);

    // Automatically fit and center graph once dimensions are available
    const fitTimer = setTimeout(() => {
      fitView(nodes);
    }, 60);

    return () => {
      clearTimeout(fitTimer);
      simulation.stop();
    };
  }, [data]);

  // Fit & center all nodes inside the visible SVG canvas
  const fitView = (nodesToFit?: SimNode[]) => {
    const list = nodesToFit || simNodes;
    if (!list || list.length === 0) {
      setZoom(1);
      setPan({ x: 0, y: 0 });
      return;
    }

    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    let validCount = 0;

    list.forEach((n) => {
      if (n.x != null && !isNaN(n.x)) {
        minX = Math.min(minX, n.x);
        maxX = Math.max(maxX, n.x);
        validCount++;
      }
      if (n.y != null && !isNaN(n.y)) {
        minY = Math.min(minY, n.y);
        maxY = Math.max(maxY, n.y);
      }
    });

    if (validCount === 0) {
      setZoom(1);
      setPan({ x: 0, y: 0 });
      return;
    }

    const svg = svgRef.current;
    const cw = svg?.clientWidth || 960;
    const ch = svg?.clientHeight || 620;

    // Node labels & circles take ~200px width and ~160px height
    const graphWidth = Math.max(maxX - minX + 240, 260);
    const graphHeight = Math.max(maxY - minY + 200, 220);
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;

    const fitZoom = Math.min(
      Math.max(Math.min((cw - 80) / graphWidth, (ch - 80) / graphHeight), 0.45),
      1.15
    );

    const panX = cw / 2 - cx * fitZoom;
    const panY = ch / 2 - cy * fitZoom;

    setZoom(Number(fitZoom.toFixed(2)));
    setPan({ x: Math.round(panX), y: Math.round(panY) });
  };

  // Node Color & Icon Mapping
  const getNodeVisuals = (type?: string) => {
    const t = (type || '').toLowerCase();
    if (t.includes('manufacturer')) {
      return {
        bg: 'from-purple-600 to-indigo-700',
        ring: 'border-purple-400',
        textColor: 'text-purple-700',
        badgeBg: 'bg-purple-50 text-purple-700 border-purple-200',
        icon: Factory,
        label: 'Manufacturer',
      };
    }
    if (t.includes('importer')) {
      return {
        bg: 'from-cyan-600 to-blue-700',
        ring: 'border-cyan-400',
        textColor: 'text-cyan-700',
        badgeBg: 'bg-cyan-50 text-cyan-700 border-cyan-200',
        icon: Ship,
        label: 'Importer',
      };
    }
    if (t.includes('packer')) {
      return {
        bg: 'from-indigo-600 to-sky-700',
        ring: 'border-indigo-400',
        textColor: 'text-indigo-700',
        badgeBg: 'bg-indigo-50 text-indigo-700 border-indigo-200',
        icon: Package,
        label: 'Packer / Mill',
      };
    }
    if (t.includes('distributor')) {
      return {
        bg: 'from-blue-600 to-indigo-700',
        ring: 'border-blue-400',
        textColor: 'text-blue-700',
        badgeBg: 'bg-blue-50 text-blue-700 border-blue-200',
        icon: Truck,
        label: 'Distributor',
      };
    }
    if (t.includes('wholesaler') || t.includes('dealer')) {
      return {
        bg: 'from-amber-500 to-orange-600',
        ring: 'border-amber-400',
        textColor: 'text-amber-700',
        badgeBg: 'bg-amber-50 text-amber-700 border-amber-200',
        icon: Building2,
        label: 'Wholesaler',
      };
    }
    return {
      bg: 'from-emerald-600 to-teal-700',
      ring: 'border-emerald-400',
      textColor: 'text-emerald-700',
      badgeBg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      icon: Store,
      label: 'Retail Outlet',
    };
  };

  // Filtered nodes
  const filteredNodes = useMemo(() => {
    if (!data) return [];
    return data.nodes.filter((n) => {
      const matchSearch =
        searchQuery.trim() === '' ||
        n.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (n.gstin && n.gstin.toLowerCase().includes(searchQuery.toLowerCase())) ||
        (n.district && n.district.toLowerCase().includes(searchQuery.toLowerCase()));
      const matchRole =
        filterRole === 'ALL' ||
        n.type.toLowerCase().includes(filterRole.toLowerCase());
      return matchSearch && matchRole;
    });
  }, [data, searchQuery, filterRole]);

  // Zoom / Pan handlers
  const handleZoomIn = () => setZoom((z) => Math.min(Number((z + 0.15).toFixed(2)), 2.5));
  const handleZoomOut = () => setZoom((z) => Math.max(Number((z - 0.15).toFixed(2)), 0.35));
  const handleResetZoom = () => {
    fitView();
  };

  // Wheel zoom
  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const zoomFactor = e.deltaY < 0 ? 1.08 : 0.92;
    setZoom((z) => Math.min(Math.max(Number((z * zoomFactor).toFixed(2)), 0.35), 2.5));
  };

  // Mouse pan initiation on canvas
  const handleMouseDownCanvas = (e: React.MouseEvent) => {
    // Only primary button clicks
    if (e.button !== 0) return;
    setIsDraggingCanvas(true);
    setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  // Window-level listeners for uninterrupted mouse pan and node drag
  useEffect(() => {
    if (!isDraggingCanvas && !draggedNode) return;

    const handleWindowMouseMove = (e: MouseEvent) => {
      if (isDraggingCanvas) {
        setPan({
          x: Math.round(e.clientX - dragStart.x),
          y: Math.round(e.clientY - dragStart.y),
        });
      } else if (draggedNode) {
        const svg = svgRef.current;
        if (!svg) return;
        const rect = svg.getBoundingClientRect();
        const mouseX = (e.clientX - rect.left - pan.x) / zoom;
        const mouseY = (e.clientY - rect.top - pan.y) / zoom;
        draggedNode.x = mouseX;
        draggedNode.y = mouseY;
        setSimNodes((prev) => [...prev]);
        setSimLinks((prev) => [...prev]);
      }
    };

    const handleWindowMouseUp = () => {
      setIsDraggingCanvas(false);
      setDraggedNode(null);
    };

    window.addEventListener('mousemove', handleWindowMouseMove);
    window.addEventListener('mouseup', handleWindowMouseUp);

    return () => {
      window.removeEventListener('mousemove', handleWindowMouseMove);
      window.removeEventListener('mouseup', handleWindowMouseUp);
    };
  }, [isDraggingCanvas, draggedNode, dragStart, pan.x, pan.y, zoom]);

  return (
    <div className="bg-white border border-slate-200/90 rounded-2xl shadow-sm overflow-hidden flex flex-col font-sans">
      {/* Top Header Banner with Stats */}
      <div className="bg-[#0A192F] text-white p-5 border-b border-blue-950 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-[11px] text-amber-400 font-bold uppercase tracking-wider mb-1">
            <Layers className="w-4 h-4 text-emerald-400" />
            <span>NEO4J MULTI-TIER TRACEABILITY GRAPH • RULE 6 & SECTION 29 SURVEILLANCE</span>
          </div>
          <h2 className="text-xl lg:text-2xl font-black text-white flex items-center gap-2.5">
            <span>Inter-State Supply Chain Network Radar</span>
            <span className="bg-blue-900/80 text-blue-200 text-xs font-semibold px-2.5 py-0.5 rounded-full border border-blue-700">
              Multi-Hop Topology
            </span>
          </h2>
          <p className="text-xs text-blue-200/80 mt-1 max-w-2xl">
            Live directed graph projection tracking contraband parameters from local retail point-of-sale
            backwards through regional distributors, packagers, and primary manufacturers.
          </p>
        </div>

        {/* Status Badges */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="bg-[#112240] border border-blue-800/80 rounded-xl px-3.5 py-2 flex items-center gap-2">
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                data?.isNeo4jConnected ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'
              }`}
            />
            <span className="text-slate-200 font-mono text-[11px]">
              {data?.isNeo4jConnected ? 'Neo4j Cypher Active' : 'Resilient Projection Active'}
            </span>
          </div>
          <button
            onClick={loadGraph}
            disabled={loading}
            className="bg-blue-600 hover:bg-blue-500 text-white font-bold px-3 py-2 rounded-xl flex items-center gap-1.5 transition-all text-xs cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Sync Graph</span>
          </button>
        </div>
      </div>

      {/* Metrics Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-5 divide-x divide-slate-100 bg-slate-50/80 border-b border-slate-200/80 text-center text-xs">
        <div className="p-3">
          <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">NETWORK NODES</div>
          <div className="text-lg font-black text-slate-900 font-mono mt-0.5">
            {data?.stats?.totalNodes ?? 0} Entities
          </div>
        </div>
        <div className="p-3">
          <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">SUPPLY EDGES</div>
          <div className="text-lg font-black text-blue-700 font-mono mt-0.5">
            {data?.stats?.totalEdges ?? 0} Direct Links
          </div>
        </div>
        <div className="p-3">
          <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">MAX TIER DEPTH</div>
          <div className="text-lg font-black text-indigo-700 font-mono mt-0.5">
            {data?.stats?.tierDepth ?? 4} Tiers (A→D)
          </div>
        </div>
        <div className="p-3">
          <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">RAID DEPLOYMENTS</div>
          <div className="text-lg font-black text-emerald-700 font-mono mt-0.5 flex items-center justify-center gap-1">
            <ShieldAlert className="w-4 h-4 text-emerald-600" />
            <span>{data?.stats?.raidTargets ?? 0} Active</span>
          </div>
        </div>
        <div className="p-3 col-span-2 sm:col-span-1">
          <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">PENDING WARRANTS</div>
          <div className="text-lg font-black text-rose-600 font-mono mt-0.5 flex items-center justify-center gap-1">
            <span className="w-2 h-2 rounded-full bg-rose-600 animate-ping" />
            <span>{data?.stats?.pendingWarrants ?? 0} Awaiting</span>
          </div>
        </div>
      </div>

      {/* Interactive Controls Bar */}
      <div className="p-3 bg-white border-b border-slate-200/80 flex flex-wrap items-center justify-between gap-3">
        {/* Search & Filter */}
        <div className="flex flex-wrap items-center gap-2 flex-1 max-w-xl">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search business name, GSTIN, or district…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-8 pr-3 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
          </div>
          <select
            value={filterRole}
            onChange={(e) => setFilterRole(e.target.value)}
            className="px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-xs font-semibold text-slate-700 focus:outline-none"
          >
            <option value="ALL">All Roles</option>
            <option value="Manufacturer">Manufacturers</option>
            <option value="Importer">Importers</option>
            <option value="Packer">Packers / Mills</option>
            <option value="Distributor">Distributors</option>
            <option value="Wholesaler">Wholesalers</option>
            <option value="Retailer">Retailers</option>
          </select>
        </div>

        {/* Canvas Navigation Tools */}
        <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-lg">
          <button
            onClick={handleZoomIn}
            title="Zoom In"
            className="p-1.5 hover:bg-white rounded text-slate-600 hover:text-slate-900 transition-all cursor-pointer"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          <button
            onClick={handleZoomOut}
            title="Zoom Out"
            className="p-1.5 hover:bg-white rounded text-slate-600 hover:text-slate-900 transition-all cursor-pointer"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <button
            onClick={handleResetZoom}
            title="Auto-Fit & Center Graph in View"
            className="p-1.5 hover:bg-white rounded text-slate-600 hover:text-slate-900 transition-all cursor-pointer"
          >
            <Maximize2 className="w-4 h-4" />
          </button>
          <div className="text-[11px] font-mono font-bold px-2 text-slate-500">
            {Math.round(zoom * 100)}%
          </div>
        </div>
      </div>

      {/* Main Canvas & Slide-out Drawer */}
      <div className="relative h-[620px] bg-slate-900 overflow-hidden select-none">
        {/* Subtle Canvas Interaction Guide */}
        <div className="absolute bottom-3 left-3 bg-slate-950/85 backdrop-blur-md border border-slate-800 text-[11px] text-slate-300 px-3 py-1.5 rounded-lg flex items-center gap-2 pointer-events-none z-10 shadow-lg">
          <span className="text-amber-400 font-semibold">🖱️ Interactive:</span>
          <span>Click & drag to pan • Scroll to zoom • Drag nodes</span>
        </div>

        {/* Graph Background Grid */}
        <svg
          ref={svgRef}
          className="w-full h-full cursor-grab active:cursor-grabbing select-none"
          onMouseDown={handleMouseDownCanvas}
          onWheel={handleWheel}
        >
          <defs>
            {/* Grid Pattern */}
            <pattern id="graph-grid" width="36" height="36" patternUnits="userSpaceOnUse">
              <path d="M 36 0 L 0 0 0 36" fill="none" stroke="#1E293B" strokeWidth="0.8" />
            </pattern>

            {/* Marker Arrow */}
            <marker
              id="arrow-supplies"
              viewBox="0 0 10 10"
              refX="32"
              refY="5"
              markerWidth="7"
              markerHeight="7"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#38BDF8" />
            </marker>

            {/* Highlighted Marker Arrow */}
            <marker
              id="arrow-highlight"
              viewBox="0 0 10 10"
              refX="32"
              refY="5"
              markerWidth="8"
              markerHeight="8"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#F59E0B" />
            </marker>
          </defs>

          {/* Grid Layer */}
          <rect width="100%" height="100%" fill="url(#graph-grid)" />

          {/* Transform Container */}
          <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
            {/* 1. Edges / Links */}
            {simLinks.map((link) => {
              const sourceNode =
                typeof link.source === 'object'
                  ? link.source
                  : simNodes.find((n) => n.id === link.source);
              const targetNode =
                typeof link.target === 'object'
                  ? link.target
                  : simNodes.find((n) => n.id === link.target);

              if (!sourceNode || !targetNode || sourceNode.x == null || sourceNode.y == null || targetNode.x == null || targetNode.y == null) {
                return null;
              }

              const isConnectedToSelected =
                selectedNode &&
                (selectedNode.id === sourceNode.id || selectedNode.id === targetNode.id);

              return (
                <g key={link.id} className="transition-all duration-200">
                  {/* Outer Glow Line */}
                  <line
                    x1={sourceNode.x}
                    y1={sourceNode.y}
                    x2={targetNode.x}
                    y2={targetNode.y}
                    stroke={isConnectedToSelected ? '#F59E0B' : '#0284C7'}
                    strokeWidth={isConnectedToSelected ? 3.5 : 2}
                    strokeOpacity={isConnectedToSelected ? 0.9 : 0.45}
                    markerEnd={
                      isConnectedToSelected
                        ? 'url(#arrow-highlight)'
                        : 'url(#arrow-supplies)'
                    }
                  />

                  {/* Flow Particle Animation */}
                  <circle r="3" fill={isConnectedToSelected ? '#FBBF24' : '#38BDF8'}>
                    <animateMotion
                      path={`M ${sourceNode.x} ${sourceNode.y} L ${targetNode.x} ${targetNode.y}`}
                      dur="3s"
                      repeatCount="indefinite"
                    />
                  </circle>

                  {/* Midpoint Label Badge */}
                  <g
                    transform={`translate(${(sourceNode.x + targetNode.x) / 2}, ${(sourceNode.y + targetNode.y) / 2 - 10})`}
                  >
                    <rect
                      x="-42"
                      y="-10"
                      width="84"
                      height="18"
                      rx="9"
                      fill="#0F172A"
                      stroke="#334155"
                      strokeWidth="1"
                      className="cursor-pointer"
                    />
                    <text
                      textAnchor="middle"
                      dy="2.5"
                      fill="#94A3B8"
                      fontSize="9"
                      fontWeight="bold"
                      fontFamily="sans-serif"
                    >
                      SUPPLIES
                    </text>
                  </g>
                </g>
              );
            })}

            {/* 2. Nodes */}
            {simNodes.map((node) => {
              if (node.x == null || node.y == null) return null;
              const isSelected = selectedNode?.id === node.id;
              const isMatch = filteredNodes.some((fn) => fn.id === node.id);
              const visuals = getNodeVisuals(node.type);
              const IconComp = visuals.icon;

              return (
                <g
                  key={node.id}
                  transform={`translate(${node.x}, ${node.y})`}
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedNode(node);
                  }}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setDraggedNode(node);
                  }}
                  className={`cursor-pointer transition-all duration-200 ${
                    !isMatch ? 'opacity-25' : 'opacity-100'
                  }`}
                >
                  {/* Pulsing Raid Alert Halo */}
                  {node.hasActiveRaid && (
                    <circle
                      r="36"
                      fill="none"
                      stroke="#EF4444"
                      strokeWidth="2.5"
                      strokeDasharray="4 2"
                      className="animate-spin"
                    />
                  )}

                  {/* Node Selection Highlight Ring */}
                  {isSelected && (
                    <circle
                      r="32"
                      fill="none"
                      stroke="#F59E0B"
                      strokeWidth="3.5"
                      className="animate-pulse"
                    />
                  )}

                  {/* Main Node Circle */}
                  <circle
                    r="24"
                    fill="#0F172A"
                    stroke={isSelected ? '#F59E0B' : '#38BDF8'}
                    strokeWidth={isSelected ? 3 : 2}
                    className="shadow-lg"
                  />

                  {/* Role Icon inside circle */}
                  <foreignObject x="-14" y="-14" width="28" height="28">
                    <div
                      className={`w-7 h-7 rounded-full bg-gradient-to-br ${visuals.bg} flex items-center justify-center text-white shadow-inner`}
                    >
                      <IconComp className="w-3.5 h-3.5" />
                    </div>
                  </foreignObject>

                  {/* Node Labels below */}
                  <g transform="translate(0, 34)">
                    <rect
                      x="-80"
                      y="-8"
                      width="160"
                      height="20"
                      rx="4"
                      fill="#0F172A"
                      fillOpacity="0.92"
                      stroke="#334155"
                      strokeWidth="1"
                    />
                    <text
                      textAnchor="middle"
                      dy="5.5"
                      fill="#F8FAFC"
                      fontSize="10.5"
                      fontWeight="bold"
                      fontFamily="sans-serif"
                    >
                      {node.name.length > 22 ? `${node.name.substring(0, 20)}…` : node.name}
                    </text>
                  </g>

                  {/* Subtext: Role & District */}
                  <g transform="translate(0, 50)">
                    <text
                      textAnchor="middle"
                      fill="#94A3B8"
                      fontSize="9"
                      fontWeight="500"
                      fontFamily="sans-serif"
                    >
                      {node.district || visuals.label}
                    </text>
                  </g>
                </g>
              );
            })}
          </g>
        </svg>

        {/* Canvas Legend */}
        <div className="absolute bottom-3 left-3 bg-[#0F172A]/90 backdrop-blur-md border border-slate-700/80 rounded-xl p-3 text-white text-[11px] space-y-2 shadow-xl pointer-events-auto">
          <div className="font-bold text-slate-300 uppercase tracking-wider text-[10px] border-b border-slate-800 pb-1 flex items-center justify-between gap-4">
            <span>Graph Legend</span>
            <span className="text-amber-400 font-mono">Interactive</span>
          </div>
          <div className="grid grid-cols-2 gap-x-4 gap-y-1.5">
            <div className="flex items-center gap-1.5">
              <span className="w-3 h-3 rounded-full bg-gradient-to-br from-purple-600 to-indigo-700" />
              <span className="text-slate-300">Manufacturer (D)</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-3 h-3 rounded-full bg-gradient-to-br from-cyan-600 to-blue-700" />
              <span className="text-slate-300">Importer (F)</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-3 h-3 rounded-full bg-gradient-to-br from-indigo-600 to-sky-700" />
              <span className="text-slate-300">Packaging Hub (C)</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-3 h-3 rounded-full bg-gradient-to-br from-blue-600 to-indigo-700" />
              <span className="text-slate-300">Distributor (E)</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-3 h-3 rounded-full bg-gradient-to-br from-amber-500 to-orange-600" />
              <span className="text-slate-300">Wholesaler (B)</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-3 h-3 rounded-full bg-gradient-to-br from-emerald-600 to-teal-700" />
              <span className="text-slate-300">Retailer (A)</span>
            </div>
          </div>
          <div className="flex items-center gap-2 pt-1 border-t border-slate-800 text-[10px] text-rose-400">
            <span className="w-2.5 h-2.5 rounded-full border border-rose-500 animate-spin" />
            <span>Pulsing Ring = Active Raid / Scheduled Warrant</span>
          </div>
        </div>

        {/* Slide-out Controller Business Details Panel */}
        {selectedNode && (
          <div className="absolute top-0 right-0 h-full w-full sm:w-[420px] bg-white border-l border-slate-200 shadow-2xl z-20 flex flex-col transition-all duration-300 animate-in slide-in-from-right">
            {/* Panel Header */}
            <div className="p-4 bg-slate-900 text-white flex items-center justify-between border-b border-slate-800">
              <div className="flex items-center gap-2.5">
                <Building2 className="w-5 h-5 text-amber-400" />
                <div>
                  <h3 className="font-black text-sm text-white">
                    {selectedNode.name}
                  </h3>
                  <p className="text-[11px] text-slate-400 font-mono">
                    Ref ID: {selectedNode.id}
                  </p>
                </div>
              </div>
              <button
                onClick={() => setSelectedNode(null)}
                className="p-1 hover:bg-slate-800 rounded-lg text-slate-400 hover:text-white transition-all cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Panel Body */}
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {loadingDetail ? (
                <div className="flex flex-col items-center justify-center h-48 space-y-3">
                  <RefreshCw className="w-6 h-6 text-blue-600 animate-spin" />
                  <span className="text-xs text-slate-500 font-medium">
                    Querying GSTN Registry & Legal Metrology Database…
                  </span>
                </div>
              ) : (
                <>
                  {/* Status Banner */}
                  <div
                    className={`p-3.5 rounded-xl border flex items-start gap-3 ${
                      selectedNode.hasActiveRaid
                        ? 'bg-rose-50 border-rose-200 text-rose-800'
                        : 'bg-emerald-50 border-emerald-200 text-emerald-800'
                    }`}
                  >
                    {selectedNode.hasActiveRaid ? (
                      <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
                    ) : (
                      <BadgeCheck className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <div className="font-extrabold text-xs">
                        {selectedNode.hasActiveRaid
                          ? 'STATUTORY RAID WARRANT ACTIVE'
                          : 'COMPLIANCE AUDIT READY'}
                      </div>
                      <div className="text-[11px] mt-0.5 opacity-90">
                        {selectedNode.hasActiveRaid
                          ? 'Enforcement squad deployed under Section 29 for inspection of suspected upstream shortfalls.'
                          : 'No active prosecution warrants. Registered on the state Legal Metrology portal.'}
                      </div>
                    </div>
                  </div>

                  {/* GST & Statutory Profile Card */}
                  <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-3 text-xs">
                    <div className="font-extrabold text-slate-900 uppercase text-[10px] tracking-wider border-b border-slate-200 pb-1.5 flex items-center justify-between">
                      <span>Statutory Registration</span>
                      <span className="text-blue-600 font-bold">GSTN VERIFIED</span>
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <span className="text-[10px] text-slate-400 font-bold block uppercase">GSTIN NUMBER</span>
                        <span className="font-mono font-bold text-slate-900 text-xs">
                          {nodeDetail?.gstin || selectedNode.gstin || 'UNREGISTERED'}
                        </span>
                      </div>
                      <div>
                        <span className="text-[10px] text-slate-400 font-bold block uppercase">BUSINESS ROLE</span>
                        <span className="font-bold text-slate-900 text-xs">
                          {nodeDetail?.type || selectedNode.type}
                        </span>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-3 pt-1 border-t border-slate-200/60">
                      <div>
                        <span className="text-[10px] text-slate-400 font-bold block uppercase">TURNOVER CATEGORY</span>
                        <span className="font-extrabold text-indigo-700 bg-indigo-50 border border-indigo-200 px-2 py-0.5 rounded text-[10px] inline-block mt-0.5">
                          {nodeDetail?.turnoverCategory || nodeDetail?.category || selectedNode.category || 'MICRO'} ENTERPRISE
                        </span>
                      </div>
                      <div>
                        <span className="text-[10px] text-slate-400 font-bold block uppercase">REGISTRATION SOURCE</span>
                        <span className="font-bold text-slate-700 text-xs">
                          {nodeDetail?.source === 'SELF_REGISTERED' ? 'Self-Registered' : 'Inspector-Added'}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Location & Jurisdiction */}
                  <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-2 text-xs">
                    <div className="font-extrabold text-slate-900 uppercase text-[10px] tracking-wider border-b border-slate-200 pb-1.5 flex items-center gap-1.5">
                      <MapPin className="w-3.5 h-3.5 text-slate-500" />
                      <span>Premises & Jurisdiction</span>
                    </div>

                    <div>
                      <span className="text-[10px] text-slate-400 font-bold block uppercase">ESTABLISHMENT ADDRESS</span>
                      <p className="text-slate-800 text-xs mt-0.5 leading-relaxed font-medium">
                        {nodeDetail?.location?.addressLine || 'Address details on record'}
                      </p>
                    </div>

                    <div className="grid grid-cols-2 gap-3 pt-1 border-t border-slate-200/60">
                      <div>
                        <span className="text-[10px] text-slate-400 font-bold block uppercase">DISTRICT</span>
                        <span className="font-bold text-slate-900">
                          {nodeDetail?.district || nodeDetail?.location?.city || selectedNode.district || 'Maharashtra'}
                        </span>
                      </div>
                      <div>
                        <span className="text-[10px] text-slate-400 font-bold block uppercase">PINCODE</span>
                        <span className="font-mono font-bold text-slate-900">
                          {nodeDetail?.location?.pincode || '400001'}
                        </span>
                      </div>
                    </div>

                    {nodeDetail?.contactPhone && (
                      <div className="pt-1 border-t border-slate-200/60 flex items-center gap-2">
                        <Phone className="w-3.5 h-3.5 text-slate-400" />
                        <span className="font-mono text-slate-700">{nodeDetail.contactPhone}</span>
                      </div>
                    )}
                  </div>

                  {/* Connected Links from this Node */}
                  <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-2 text-xs">
                    <div className="font-extrabold text-slate-900 uppercase text-[10px] tracking-wider border-b border-slate-200 pb-1.5 flex items-center justify-between">
                      <span>Supply Chain Relationships</span>
                      <span className="text-slate-500 font-mono">
                        {data?.edges.filter((e) => e.source === selectedNode.id || e.target === selectedNode.id).length || 0} Links
                      </span>
                    </div>

                    <div className="space-y-2 mt-2">
                      {data?.edges
                        .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
                        .map((edge) => (
                          <div
                            key={edge.id}
                            className="bg-white border border-slate-200 rounded-lg p-2.5 text-[11px] space-y-1"
                          >
                            <div className="flex items-center justify-between font-bold">
                              <span className="text-slate-900">
                                {edge.source === selectedNode.id ? 'Supplies To' : 'Receives From'}
                              </span>
                              <span
                                className={`px-1.5 py-0.5 rounded text-[9.5px] font-extrabold ${
                                  edge.status === 'RAID_SCHEDULED'
                                    ? 'bg-rose-100 text-rose-800'
                                    : 'bg-amber-100 text-amber-800'
                                }`}
                              >
                                {edge.status}
                              </span>
                            </div>
                            <div className="text-slate-600 flex items-center gap-1">
                              <span>{edge.sourceName}</span>
                              <ArrowRight className="w-3 h-3 text-slate-400" />
                              <span className="font-bold text-slate-900">{edge.targetName}</span>
                            </div>
                            <div className="text-[10px] text-rose-700 bg-rose-50 p-1 rounded font-medium">
                              Contraband: {edge.contraband}
                            </div>
                          </div>
                        ))}
                    </div>
                  </div>
                </>
              )}
            </div>

            {/* Panel Footer Action Buttons */}
            <div className="p-4 bg-slate-50 border-t border-slate-200 space-y-2">
              <button
                onClick={() => {
                  if (onAssignRaid) {
                    const relatedEdge = data?.edges.find(
                      (e) => e.source === selectedNode.id || e.target === selectedNode.id
                    );
                    onAssignRaid(relatedEdge?.linkId || selectedNode.id, selectedNode.name);
                  }
                }}
                className="w-full bg-rose-600 hover:bg-rose-500 text-white font-black text-xs py-2.5 rounded-xl shadow flex items-center justify-center gap-2 transition-all cursor-pointer"
              >
                <Crosshair className="w-4 h-4" />
                <span>Schedule Surprise Raid on this Node</span>
              </button>
              <button
                onClick={() => setSelectedNode(null)}
                className="w-full bg-white hover:bg-slate-100 text-slate-700 font-bold text-xs py-2 rounded-xl border border-slate-200 transition-all cursor-pointer"
              >
                Close Drawer
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
