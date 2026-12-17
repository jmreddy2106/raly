import * as d3 from "d3";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { fetchAuthorGraph, resolveSimilarityMatchUrl } from "../../services/api";
import type {
  AuthorGraphEdge,
  AuthorGraphNode,
  AuthorGraphResponse,
} from "../../types/raly";
import { downloadBibTeX, downloadRIS } from "../../utils/citations";

interface SimNode extends d3.SimulationNodeDatum, AuthorGraphNode {
  r: number;
}

interface SimLink extends d3.SimulationLinkDatum<SimNode> {
  weight: number;
  shared_papers: AuthorGraphEdge["shared_papers"];
  sourceId: string;
  targetId: string;
  isDirect: boolean;
}

type LayoutMode = "force" | "tree";
type HopFilter = "ALL" | "0" | "1" | "2";

function hopColor(hop: number): string {
  if (hop === 0) return "#4f46e5";
  if (hop === 1) return "#2563eb";
  return "#14b8a6";
}

function hopFill(hop: number): string {
  if (hop === 0) return "#eef2ff";
  if (hop === 1) return "#eff6ff";
  return "#f0fdfa";
}

export const AuthorGraphPanel: React.FC = () => {
  const [query, setQuery] = useState("");
  const [nodeSearch, setNodeSearch] = useState("");
  const [depth, setDepth] = useState<1 | 2>(1);
  const [layoutMode, setLayoutMode] = useState<LayoutMode>("force");
  const [hopFilter, setHopFilter] = useState<HopFilter>("ALL");
  const [physicsPaused, setPhysicsPaused] = useState(false);

  const [graph, setGraph] = useState<AuthorGraphResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<AuthorGraphEdge | null>(null);
  const [inspectorOpen, setInspectorOpen] = useState(true);

  const stageRef = useRef<HTMLDivElement | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const tooltipRef = useRef<HTMLDivElement | null>(null);
  const gRootRef = useRef<d3.Selection<SVGGElement, unknown, null, undefined> | null>(null);
  const zoomRef = useRef<d3.ZoomBehavior<SVGSVGElement, unknown> | null>(null);
  const simRef = useRef<d3.Simulation<SimNode, SimLink> | null>(null);
  const simNodesRef = useRef<SimNode[]>([]);
  const simLinksRef = useRef<SimLink[]>([]);
  const nodeSelRef = useRef<d3.Selection<SVGGElement, SimNode, SVGGElement, unknown> | null>(null);
  const linkSelRef = useRef<d3.Selection<SVGPathElement, SimLink, SVGGElement, unknown> | null>(null);
  const neighborsRef = useRef<Map<string, Set<string>>>(new Map());

  const loadGraph = async (searchQuery: string, searchDepth: 1 | 2) => {
    setLoading(true);
    setError(null);
    setSelectedEdge(null);
    try {
      const data = await fetchAuthorGraph(searchQuery, searchDepth);
      setGraph(data);
      const firstMatch = data.nodes.find((n) => n.is_query_match) || data.nodes[0] || null;
      setSelectedNodeId(firstMatch ? firstMatch.id : null);
      setInspectorOpen(Boolean(firstMatch));
      setPhysicsPaused(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load author collaboration graph.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadGraph("", 1);
  }, []);

  const fitGraph = useCallback(() => {
    const svgEl = svgRef.current;
    const gRoot = gRootRef.current;
    const zoom = zoomRef.current;
    const stage = stageRef.current;
    if (!svgEl || !gRoot || !zoom || !stage || simNodesRef.current.length === 0) return;

    const width = stage.clientWidth || 960;
    const height = stage.clientHeight || 620;
    const bounds = gRoot.node()?.getBBox();
    if (!bounds || !bounds.width || !bounds.height) return;

    const padding = 56;
    const scale = Math.min(
      2.0,
      0.9 / Math.max(bounds.width / (width - padding), bounds.height / (height - padding))
    );
    const tx = width / 2 - scale * (bounds.x + bounds.width / 2);
    const ty = height / 2 - scale * (bounds.y + bounds.height / 2);

    d3.select(svgEl)
      .transition()
      .duration(400)
      .call(zoom.transform, d3.zoomIdentity.translate(tx, ty).scale(scale));
  }, []);

  const highlightSubgraph = useCallback((visibleSet: Set<string>, singleLink: SimLink | null = null) => {
    const nodeSel = nodeSelRef.current;
    const linkSel = linkSelRef.current;
    if (!nodeSel || !linkSel) return;

    nodeSel
      .classed("dimmed", (d) => !visibleSet.has(d.id))
      .classed("highlighted", (d) => visibleSet.has(d.id));

    linkSel
      .classed("dimmed", (d) => {
        if (singleLink) return d !== singleLink;
        return !(visibleSet.has(d.sourceId) && visibleSet.has(d.targetId));
      })
      .classed("highlighted", (d) => {
        if (singleLink) return d === singleLink;
        return visibleSet.has(d.sourceId) && visibleSet.has(d.targetId);
      });
  }, []);

  const clearHighlight = useCallback(() => {
    const nodeSel = nodeSelRef.current;
    const linkSel = linkSelRef.current;
    if (!nodeSel || !linkSel) return;

    if (hopFilter !== "ALL") {
      const matching = new Set(
        simNodesRef.current
          .filter((n) => String(n.hop) === hopFilter)
          .map((n) => n.id)
      );
      highlightSubgraph(matching);
      return;
    }
    nodeSel.classed("dimmed", false).classed("highlighted", false);
    linkSel.classed("dimmed", false).classed("highlighted", false);
  }, [hopFilter, highlightSubgraph]);

  const ticked = useCallback(() => {
    const linkSel = linkSelRef.current;
    const nodeSel = nodeSelRef.current;
    if (!linkSel || !nodeSel) return;

    linkSel.attr("d", (d) => {
      const sx = (d.source as SimNode).x ?? 0;
      const sy = (d.source as SimNode).y ?? 0;
      const tx = (d.target as SimNode).x ?? 0;
      const ty = (d.target as SimNode).y ?? 0;
      const dx = tx - sx;
      const dy = ty - sy;
      const dr = Math.sqrt(dx * dx + dy * dy) * 1.8;
      return `M${sx},${sy}A${dr},${dr} 0 0,1 ${tx},${ty}`;
    });

    nodeSel.attr("transform", (d) => `translate(${d.x ?? 0},${d.y ?? 0})`);
  }, []);

  // Initialize D3 v7 graph whenever `graph` changes
  useEffect(() => {
    const svgEl = svgRef.current;
    const stage = stageRef.current;
    if (!svgEl || !stage || !graph || graph.nodes.length === 0) return;

    const width = stage.clientWidth || 960;
    const height = stage.clientHeight || 620;

    const simNodes: SimNode[] = graph.nodes.map((n) => ({
      ...n,
      r: n.hop === 0 ? 22 : n.hop === 1 ? 18 : 13,
    }));
    const nodeMap = new Map(simNodes.map((n) => [n.id, n]));
    const neighbors = new Map<string, Set<string>>();
    simNodes.forEach((n) => neighbors.set(n.id, new Set([n.id])));

    const simLinks: SimLink[] = graph.edges
      .filter((e) => nodeMap.has(e.source) && nodeMap.has(e.target))
      .map((e) => {
        const sNode = nodeMap.get(e.source)!;
        const tNode = nodeMap.get(e.target)!;
        neighbors.get(e.source)?.add(e.target);
        neighbors.get(e.target)?.add(e.source);
        return {
          source: e.source,
          target: e.target,
          sourceId: e.source,
          targetId: e.target,
          weight: e.weight,
          shared_papers: e.shared_papers,
          isDirect: sNode.hop === 0 || tNode.hop === 0,
        };
      });

    simNodesRef.current = simNodes;
    simLinksRef.current = simLinks;
    neighborsRef.current = neighbors;

    const svg = d3.select(svgEl).attr("viewBox", `0 0 ${width} ${height}`);
    svg.selectAll("*").remove();

    const gRoot = svg.append("g");
    gRootRef.current = gRoot;

    const zoom = d3
      .zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.15, 4])
      .on("zoom", (event: d3.D3ZoomEvent<SVGSVGElement, unknown>) => {
        gRoot.attr("transform", event.transform.toString());
      });

    zoomRef.current = zoom;
    svg.call(zoom);
    svg.on("click", (event: MouseEvent) => {
      if (event.target === svgEl) {
        setSelectedNodeId(null);
        setSelectedEdge(null);
        setInspectorOpen(false);
        clearHighlight();
      }
    });

    const linkSel = gRoot
      .append("g")
      .attr("class", "links")
      .selectAll<SVGPathElement, SimLink>("path")
      .data(simLinks)
      .join("path")
      .attr("class", "graph-link")
      .attr("stroke", (d) => (d.isDirect ? "#2563eb" : "#94a3b8"))
      .attr("stroke-width", (d) => Math.min(5, (d.isDirect ? 2.0 : 1.4) + (d.weight - 1) * 0.9))
      .attr("stroke-dasharray", (d) => (d.isDirect ? null : "5,4"))
      .style("cursor", "pointer")
      .on("mouseenter", (_event: MouseEvent, d: SimLink) => {
        highlightSubgraph(new Set([d.sourceId, d.targetId]), d);
      })
      .on("mouseleave", () => {
        clearHighlight();
      })
      .on("click", (event: MouseEvent, d: SimLink) => {
        event.stopPropagation();
        setSelectedEdge({
          source: d.sourceId,
          target: d.targetId,
          weight: d.weight,
          shared_papers: d.shared_papers,
        });
        setInspectorOpen(true);
      });

    linkSelRef.current = linkSel;

    const showTip = (event: MouseEvent, d: SimNode) => {
      const tip = tooltipRef.current;
      if (!tip) return;
      const roleLabel = d.hop === 0 ? "Searched Author" : d.hop === 1 ? "Direct Co-Author" : "Extended Co-Author (Hop 2)";
      const years = d.years.length > 0 ? `${d.years[0]}–${d.years[d.years.length - 1]}` : "N/A";
      tip.innerHTML =
        `<div class="fw-bold mb-1">${d.label}</div>` +
        `<div class="text-white-50 mb-1">${roleLabel}</div>` +
        `<div>Papers: <strong>${d.paper_count}</strong> &bull; Years: <strong>${years}</strong></div>`;
      tip.style.opacity = "1";
      tip.style.left = `${event.clientX + 14}px`;
      tip.style.top = `${event.clientY + 14}px`;
    };

    const moveTip = (event: MouseEvent) => {
      const tip = tooltipRef.current;
      if (!tip) return;
      tip.style.left = `${event.clientX + 14}px`;
      tip.style.top = `${event.clientY + 14}px`;
    };

    const hideTip = () => {
      const tip = tooltipRef.current;
      if (tip) tip.style.opacity = "0";
    };

    const nodeSel = gRoot
      .append("g")
      .attr("class", "nodes")
      .selectAll<SVGGElement, SimNode>("g")
      .data(simNodes)
      .join("g")
      .attr("class", "graph-node")
      .call(
        d3
          .drag<SVGGElement, SimNode>()
          .on("start", (event, d) => {
            if (!event.active && simRef.current && layoutMode === "force" && !physicsPaused) {
              simRef.current.alphaTarget(0.3).restart();
            }
            d.fx = d.x;
            d.fy = d.y;
          })
          .on("drag", (event, d) => {
            d.fx = event.x;
            d.fy = event.y;
            if (layoutMode === "tree" || physicsPaused) {
              d.x = event.x;
              d.y = event.y;
              ticked();
            }
          })
          .on("end", (event) => {
            if (!event.active && simRef.current && layoutMode === "force") {
              simRef.current.alphaTarget(0);
            }
          })
      )
      .on("mouseenter", (event: MouseEvent, d: SimNode) => {
        highlightSubgraph(neighbors.get(d.id) || new Set([d.id]));
        showTip(event, d);
      })
      .on("mousemove", (event: MouseEvent) => moveTip(event))
      .on("mouseleave", () => {
        hideTip();
        clearHighlight();
      })
      .on("click", (event: MouseEvent, d: SimNode) => {
        event.stopPropagation();
        setSelectedNodeId(d.id);
        setSelectedEdge(null);
        setInspectorOpen(true);
        highlightSubgraph(neighbors.get(d.id) || new Set([d.id]));
      })
      .on("dblclick", (event: MouseEvent, d: SimNode) => {
        event.stopPropagation();
        d.fx = null;
        d.fy = null;
        if (simRef.current && layoutMode === "force" && !physicsPaused) {
          simRef.current.alphaTarget(0.2).restart();
        }
      });

    nodeSelRef.current = nodeSel;

    nodeSel.each(function (d) {
      const g = d3.select(this);
      if (d.hop === 0) {
        g.append("rect")
          .attr("class", "node-shape")
          .attr("x", -76)
          .attr("y", -22)
          .attr("width", 152)
          .attr("height", 44)
          .attr("rx", 12)
          .attr("fill", hopFill(d.hop))
          .attr("stroke", hopColor(d.hop))
          .attr("stroke-width", 3.5);
      } else {
        g.append("circle")
          .attr("class", "node-shape")
          .attr("r", d.r)
          .attr("fill", hopFill(d.hop))
          .attr("stroke", hopColor(d.hop))
          .attr("stroke-width", d.hop === 1 ? 2.5 : 2);
      }

      const shortLabel = d.label.length > 20 ? `${d.label.slice(0, 18)}…` : d.label;
      g.append("text")
        .attr("class", "d3-node-label")
        .attr("text-anchor", "middle")
        .attr("dy", d.hop === 0 ? "0.35em" : d.r + 14)
        .text(shortLabel);

      if (d.hop !== 0) {
        g.append("text")
          .attr("class", "d3-node-sublabel")
          .attr("text-anchor", "middle")
          .attr("dy", d.r + 25)
          .text(`${d.paper_count} paper${d.paper_count === 1 ? "" : "s"}`);
      }
    });

    const simulation = d3
      .forceSimulation<SimNode>(simNodes)
      .force(
        "link",
        d3
          .forceLink<SimNode, SimLink>(simLinks)
          .id((d) => d.id)
          .distance((d) => (d.isDirect ? 140 : 100))
          .strength(0.75)
      )
      .force("charge", d3.forceManyBody<SimNode>().strength(-380))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force(
        "collide",
        d3.forceCollide<SimNode>().radius((d) => (d.hop === 0 ? 84 : 44))
      )
      .force(
        "y",
        d3
          .forceY<SimNode>((d) => {
            if (d.hop === 0) return height * 0.22;
            return Math.min(height * 0.85, height * 0.22 + d.hop * 145);
          })
          .strength(0.22)
      )
      .on("tick", ticked);

    simRef.current = simulation;
    const fitTimer = window.setTimeout(() => fitGraph(), 450);

    return () => {
      window.clearTimeout(fitTimer);
      simulation.stop();
    };
  }, [graph]);

  // Apply live node search filter
  useEffect(() => {
    const q = nodeSearch.trim().toLowerCase();
    if (!q) {
      clearHighlight();
      return;
    }
    const matches = new Set(
      simNodesRef.current
        .filter((n) => n.label.toLowerCase().includes(q))
        .map((n) => n.id)
    );
    if (matches.size > 0) {
      highlightSubgraph(matches);
    }
  }, [nodeSearch, clearHighlight, highlightSubgraph]);

  // Apply hop filter
  useEffect(() => {
    clearHighlight();
  }, [hopFilter, clearHighlight]);

  const switchLayout = (mode: LayoutMode) => {
    setLayoutMode(mode);
    const stage = stageRef.current;
    const width = stage?.clientWidth || 960;
    const height = stage?.clientHeight || 620;
    const simNodes = simNodesRef.current;
    const simLinks = simLinksRef.current;

    if (mode === "tree") {
      simRef.current?.stop();
      const rootNode = simNodes.find((n) => n.hop === 0) || simNodes[0];
      if (!rootNode) return;

      const visited = new Set([rootNode.id]);
      const treeChildren = new Map<string, string[]>(simNodes.map((n) => [n.id, []]));
      const queue = [rootNode.id];
      while (queue.length > 0) {
        const curr = queue.shift()!;
        for (const l of simLinks) {
          const nxt = l.sourceId === curr ? l.targetId : l.targetId === curr ? l.sourceId : null;
          if (nxt && !visited.has(nxt)) {
            visited.add(nxt);
            treeChildren.get(curr)?.push(nxt);
            queue.push(nxt);
          }
        }
      }
      simNodes.forEach((n) => {
        if (!visited.has(n.id)) {
          visited.add(n.id);
          treeChildren.get(rootNode.id)?.push(n.id);
        }
      });

      interface TreeItem {
        id: string;
        children: TreeItem[];
      }
      const buildHierarchy = (id: string): TreeItem => ({
        id,
        children: (treeChildren.get(id) || []).map(buildHierarchy),
      });

      const root = d3.hierarchy(buildHierarchy(rootNode.id));
      d3.tree<TreeItem>().nodeSize([160, 145])(root);

      const posMap = new Map<string, { x: number; y: number }>();
      root.descendants().forEach((n) => {
        posMap.set(n.data.id, { x: (n.x ?? 0) + width / 2, y: (n.y ?? 0) + 70 });
      });
      simNodes.forEach((d) => {
        const p = posMap.get(d.id);
        if (p) {
          d.x = p.x;
          d.y = p.y;
          d.fx = p.x;
          d.fy = p.y;
        }
      });
      ticked();
      fitGraph();
    } else {
      simNodes.forEach((d) => {
        d.fx = null;
        d.fy = null;
      });
      setPhysicsPaused(false);
      simRef.current?.alpha(0.8).restart();
      window.setTimeout(() => fitGraph(), 400);
    }
  };

  const togglePhysics = () => {
    if (layoutMode !== "force" || !simRef.current) return;
    const next = !physicsPaused;
    setPhysicsPaused(next);
    if (next) {
      simRef.current.stop();
    } else {
      simRef.current.alphaTarget(0.15).restart();
      window.setTimeout(() => simRef.current?.alphaTarget(0), 600);
    }
  };

  const zoomBy = (factor: number) => {
    if (svgRef.current && zoomRef.current) {
      d3.select(svgRef.current).transition().duration(200).call(zoomRef.current.scaleBy, factor);
    }
  };

  const focusNode = (nodeId: string) => {
    const d = simNodesRef.current.find((n) => n.id === nodeId);
    const stage = stageRef.current;
    if (!d || !svgRef.current || !zoomRef.current || !stage) return;
    setSelectedNodeId(nodeId);
    setSelectedEdge(null);
    setInspectorOpen(true);
    highlightSubgraph(neighborsRef.current.get(nodeId) || new Set([nodeId]));
    const w = stage.clientWidth || 960;
    const h = stage.clientHeight || 620;
    const scale = 1.25;
    d3.select(svgRef.current)
      .transition()
      .duration(450)
      .call(
        zoomRef.current.transform,
        d3.zoomIdentity.translate(w / 2 - (d.x ?? 0) * scale, h / 2 - (d.y ?? 0) * scale).scale(scale)
      );
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void loadGraph(query, depth);
  };

  const handleQuickAuthor = (authorName: string) => {
    setQuery(authorName);
    void loadGraph(authorName, depth);
  };

  const handleDepthChange = (nextDepth: 1 | 2) => {
    setDepth(nextDepth);
    void loadGraph(query, nextDepth);
  };

  const selectedNode = useMemo(() => {
    if (!graph || !selectedNodeId) return null;
    return graph.nodes.find((n) => n.id === selectedNodeId) || null;
  }, [graph, selectedNodeId]);

  const selectedNodeCollaborators = useMemo(() => {
    if (!selectedNode || !graph) return [];
    const list: Array<{ name: string; weight: number }> = [];
    for (const edge of graph.edges) {
      if (edge.source === selectedNode.id) {
        list.push({ name: edge.target, weight: edge.weight });
      } else if (edge.target === selectedNode.id) {
        list.push({ name: edge.source, weight: edge.weight });
      }
    }
    return list.sort((a, b) => b.weight - a.weight || a.name.localeCompare(b.name));
  }, [selectedNode, graph]);

  return (
    <div className="review-report">
      {/* Author Search Header Card */}
      <section className="card border-0 shadow-sm mb-3">
        <div className="card-body">
          <div className="d-flex justify-content-between align-items-start flex-wrap gap-2 mb-3">
            <div>
              <h2 className="h5 mb-1 fw-bold">
                <i className="bi bi-diagram-3-fill text-primary me-2" />
                Author Collaboration Graph
              </h2>
              <p className="text-muted small mb-0">
                Search any author in the database to explore undirected co-authorship networks, shared papers, and clusters.
              </p>
            </div>
            {graph && (
              <div className="d-flex flex-wrap gap-2 small">
                <span className="badge text-bg-light border">
                  Nodes: <strong>{graph.stats.total_nodes}</strong>
                </span>
                <span className="badge text-bg-light border">
                  Edges: <strong>{graph.stats.total_edges}</strong>
                </span>
                <span className="badge text-bg-light border">
                  Papers: <strong>{graph.stats.matched_papers}</strong>
                </span>
              </div>
            )}
          </div>

          <form onSubmit={handleSubmit} className="row g-2 align-items-center mb-3">
            <div className="col-12 col-lg-6">
              <div className="input-group">
                <span className="input-group-text bg-white">
                  <i className="bi bi-person-search text-primary" />
                </span>
                <input
                  type="search"
                  className="form-control"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search author name from database (e.g. Vaswani, Shazeer)..."
                  aria-label="Search author name"
                />
                {query && (
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    title="Clear author search"
                    onClick={() => handleQuickAuthor("")}
                  >
                    <i className="bi bi-x-lg" />
                  </button>
                )}
              </div>
            </div>

            <div className="col-auto">
              <div className="btn-group btn-group-sm" role="group" aria-label="Hop depth">
                <button
                  type="button"
                  className={`btn ${depth === 1 ? "btn-primary" : "btn-outline-primary"}`}
                  onClick={() => handleDepthChange(1)}
                >
                  <i className="bi bi-circle me-1" />
                  1-Hop Direct
                </button>
                <button
                  type="button"
                  className={`btn ${depth === 2 ? "btn-primary" : "btn-outline-primary"}`}
                  onClick={() => handleDepthChange(2)}
                >
                  <i className="bi bi-bullseye me-1" />
                  2-Hop Extended
                </button>
              </div>
            </div>

            <div className="col-auto">
              <button type="submit" className="btn btn-primary btn-sm px-3" disabled={loading}>
                <i className={`bi ${loading ? "bi-hourglass-split" : "bi-diagram-3"} me-1`} />
                {loading ? "Building..." : "Search & Build"}
              </button>
            </div>
          </form>

          {graph && graph.available_authors.length > 0 && (
            <div className="d-flex gap-2 flex-wrap align-items-center">
              <span className="text-muted small">
                <i className="bi bi-stars me-1" />
                Indexed authors:
              </span>
              {graph.available_authors.slice(0, 10).map((a) => (
                <button
                  key={a.name}
                  type="button"
                  className="btn btn-outline-secondary btn-sm rounded-pill py-0 px-2"
                  onClick={() => handleQuickAuthor(a.name)}
                >
                  <i className="bi bi-person me-1" />
                  {a.name} <span className="badge text-bg-light ms-1">{a.paper_count}</span>
                </button>
              ))}
            </div>
          )}

          {error && (
            <div className="alert alert-danger mt-3 mb-0" role="alert">
              <i className="bi bi-exclamation-triangle-fill me-2" />
              {error}
            </div>
          )}
        </div>
      </section>

      {graph && graph.nodes.length === 0 ? (
        <section className="card border-0 shadow-sm">
          <div className="card-body text-muted">
            <i className="bi bi-info-circle me-2" />
            No matching authors found in the database for &ldquo;{graph.query}&rdquo;. Try an indexed author chip above or trigger Admin Collect in Semantic Search &amp; Corpus.
          </div>
        </section>
      ) : (
        graph && (
          <section className="card border-0 shadow-sm mb-4">
            <div className="card-header bg-white border-bottom py-3">
              <div className="d-flex flex-wrap align-items-center justify-content-between gap-2">
                <div className="d-flex flex-wrap align-items-center gap-2">
                  <div className="input-group input-group-sm" style={{ width: "195px" }}>
                    <span className="input-group-text bg-white">
                      <i className="bi bi-search" />
                    </span>
                    <input
                      type="text"
                      className="form-control"
                      placeholder="Find node..."
                      value={nodeSearch}
                      onChange={(e) => setNodeSearch(e.target.value)}
                    />
                  </div>

                  <div className="btn-group btn-group-sm" role="group" aria-label="Layout mode">
                    <button
                      type="button"
                      className={`btn ${layoutMode === "force" ? "btn-primary active" : "btn-outline-primary"}`}
                      onClick={() => switchLayout("force")}
                    >
                      <i className="bi bi-stars me-1" />
                      Force
                    </button>
                    <button
                      type="button"
                      className={`btn ${layoutMode === "tree" ? "btn-primary active" : "btn-outline-primary"}`}
                      onClick={() => switchLayout("tree")}
                    >
                      <i className="bi bi-diagram-2 me-1" />
                      Tree
                    </button>
                  </div>

                  <div className="btn-group btn-group-sm" role="group" aria-label="Hop filter">
                    {(
                      [
                        ["ALL", "All"],
                        ["0", "Searched"],
                        ["1", "Direct"],
                        ["2", "Hop 2"],
                      ] as Array<[HopFilter, string]>
                    ).map(([val, lbl]) => (
                      <button
                        key={val}
                        type="button"
                        className={`btn btn-outline-secondary ${hopFilter === val ? "active" : ""}`}
                        onClick={() => setHopFilter(val)}
                      >
                        {lbl}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="btn-group btn-group-sm" role="group" aria-label="Zoom & physics controls">
                  <button type="button" className="btn btn-outline-secondary" onClick={fitGraph} title="Fit to screen">
                    <i className="bi bi-arrows-fullscreen" />
                  </button>
                  <button type="button" className="btn btn-outline-secondary" onClick={() => zoomBy(1.25)} title="Zoom in">
                    <i className="bi bi-zoom-in" />
                  </button>
                  <button type="button" className="btn btn-outline-secondary" onClick={() => zoomBy(0.8)} title="Zoom out">
                    <i className="bi bi-zoom-out" />
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={togglePhysics}
                    title={physicsPaused ? "Resume physics" : "Pause physics"}
                  >
                    <i className={`bi ${physicsPaused ? "bi-play-fill" : "bi-pause-fill"}`} />
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={() => {
                      setHopFilter("ALL");
                      setNodeSearch("");
                      switchLayout(layoutMode);
                    }}
                    title="Reset layout"
                  >
                    <i className="bi bi-arrow-counterclockwise" />
                  </button>
                </div>
              </div>
            </div>

            <div className="card-body p-3">
              <div id="graph-stage" ref={stageRef}>
                <svg id="author-d3-graph" ref={svgRef} />

                {/* Floating Node/Edge Inspector Drawer */}
                {inspectorOpen && (selectedEdge || selectedNode) && (
                  <div id="node-inspector" className="card shadow border">
                    <div className="card-header bg-white d-flex align-items-center justify-content-between py-2 px-3">
                      <span className="fw-bold small text-truncate">
                        <i className="bi bi-person-vcard me-1 text-primary" />
                        {selectedEdge
                          ? `${selectedEdge.source} ↔ ${selectedEdge.target}`
                          : selectedNode?.label || "Author Inspector"}
                      </span>
                      <button
                        type="button"
                        className="btn-close btn-sm"
                        aria-label="Close"
                        onClick={() => setInspectorOpen(false)}
                      />
                    </div>
                    <div className="card-body p-3 small">
                      {selectedEdge ? (
                        <>
                          <div className="mb-2">
                            <span className="badge text-bg-warning">
                              <i className="bi bi-link-45deg me-1" />
                              {selectedEdge.weight} Shared Paper(s)
                            </span>
                          </div>
                          <div className="list-group list-group-flush mb-2">
                            {selectedEdge.shared_papers.map((p) => (
                              <a
                                key={p.paper_id}
                                href={resolveSimilarityMatchUrl(p.paper_id, p.url)}
                                target="_blank"
                                rel="noreferrer"
                                className="list-group-item list-group-item-action px-0"
                              >
                                <div className="fw-semibold text-primary">
                                  <i className="bi bi-box-arrow-up-right me-1" />
                                  {p.title || p.paper_id}
                                </div>
                                {p.year && <small className="text-muted">{p.year}</small>}
                              </a>
                            ))}
                          </div>
                          <button
                            type="button"
                            className="btn btn-outline-secondary btn-sm w-100"
                            onClick={() => setSelectedEdge(null)}
                          >
                            <i className="bi bi-arrow-left me-1" />
                            Back to Author
                          </button>
                        </>
                      ) : (
                        selectedNode && (
                          <>
                            <div className="d-flex justify-content-between align-items-center mb-2">
                              <span
                                className={`badge ${
                                  selectedNode.hop === 0
                                    ? "text-bg-primary"
                                    : selectedNode.hop === 1
                                      ? "text-bg-info"
                                      : "text-bg-secondary"
                                }`}
                              >
                                {selectedNode.hop === 0
                                  ? "Searched Author"
                                  : `Co-Author (Hop ${selectedNode.hop})`}
                              </span>
                              <span className="text-body-secondary">
                                {selectedNode.paper_count} paper(s)
                              </span>
                            </div>

                            <table className="table table-sm table-borderless mb-2">
                              <tbody>
                                <tr>
                                  <td className="text-body-secondary ps-0">Years</td>
                                  <td className="fw-semibold text-end pe-0">
                                    {selectedNode.years.length > 0
                                      ? `${selectedNode.years[0]}–${selectedNode.years[selectedNode.years.length - 1]}`
                                      : "N/A"}
                                  </td>
                                </tr>
                                <tr>
                                  <td className="text-body-secondary ps-0">Affiliations</td>
                                  <td className="fw-semibold text-end pe-0">
                                    {selectedNode.affiliations.join(", ") || "—"}
                                  </td>
                                </tr>
                              </tbody>
                            </table>

                            <button
                              type="button"
                              className="btn btn-primary btn-sm w-100 mb-2"
                              onClick={() => handleQuickAuthor(selectedNode.label)}
                            >
                              <i className="bi bi-crosshair me-1" />
                              Center Graph on {selectedNode.label}
                            </button>

                            <div className="mb-2">
                              <div className="text-body-secondary fw-semibold mb-1">
                                Co-Authors ({selectedNodeCollaborators.length})
                              </div>
                              <div>
                                {selectedNodeCollaborators.map((c) => (
                                  <button
                                    key={c.name}
                                    type="button"
                                    className="btn btn-outline-secondary btn-sm py-0 px-2 me-1 mb-1"
                                    onClick={() => focusNode(c.name)}
                                  >
                                    {c.name} ({c.weight})
                                  </button>
                                ))}
                              </div>
                            </div>

                            <div>
                              <div className="d-flex justify-content-between align-items-center mb-1">
                                <span className="text-body-secondary fw-semibold">
                                  Papers ({selectedNode.papers.length})
                                </span>
                                {selectedNode.papers.length > 0 && (
                                  <div className="btn-group btn-group-sm">
                                    <button
                                      type="button"
                                      className="btn btn-outline-secondary py-0 px-1"
                                      title="Export author's papers as BibTeX"
                                      onClick={() =>
                                        downloadBibTeX(
                                          selectedNode.papers.map((p) => ({
                                            paper_id: p.paper_id,
                                            title: p.title,
                                            authors: [selectedNode.label],
                                            year: p.year,
                                            venue: p.venue,
                                            publisher: p.publisher,
                                            url: p.url,
                                          })),
                                          `${selectedNode.label.replace(/\s+/g, "_")}.bib`
                                        )
                                      }
                                    >
                                      .bib
                                    </button>
                                    <button
                                      type="button"
                                      className="btn btn-outline-secondary py-0 px-1"
                                      title="Export author's papers as RIS"
                                      onClick={() =>
                                        downloadRIS(
                                          selectedNode.papers.map((p) => ({
                                            paper_id: p.paper_id,
                                            title: p.title,
                                            authors: [selectedNode.label],
                                            year: p.year,
                                            venue: p.venue,
                                            publisher: p.publisher,
                                            url: p.url,
                                          })),
                                          `${selectedNode.label.replace(/\s+/g, "_")}.ris`
                                        )
                                      }
                                    >
                                      .ris
                                    </button>
                                  </div>
                                )}
                              </div>
                              <div className="list-group list-group-flush">
                                {selectedNode.papers.map((p) => (
                                  <a
                                    key={p.paper_id}
                                    href={resolveSimilarityMatchUrl(p.paper_id, p.url)}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="list-group-item list-group-item-action px-0"
                                  >
                                    <div className="fw-semibold text-primary">
                                      <i className="bi bi-box-arrow-up-right me-1" />
                                      {p.title || p.paper_id}
                                    </div>
                                    <small className="text-muted">
                                      {p.publisher || "open-access"} {p.year ? `· ${p.year}` : ""}
                                    </small>
                                  </a>
                                ))}
                              </div>
                            </div>
                          </>
                        )
                      )}
                    </div>
                  </div>
                )}
              </div>

              {/* Legend & Tips */}
              <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mt-2 pt-2 small text-body-secondary">
                <div className="d-flex flex-wrap align-items-center gap-3">
                  <span>
                    <span className="legend-dot me-1" style={{ background: "#4f46e5" }} />
                    Searched Author
                  </span>
                  <span>
                    <span className="legend-dot me-1" style={{ background: "#2563eb" }} />
                    Direct Co-Author
                  </span>
                  <span>
                    <span className="legend-dot me-1" style={{ background: "#14b8a6" }} />
                    Extended (Hop 2)
                  </span>
                  <span>
                    <span className="legend-line me-1" style={{ borderTop: "2px solid #2563eb" }} />
                    Direct Link
                  </span>
                  <span>
                    <span className="legend-line me-1" style={{ borderTop: "2px dashed #94a3b8" }} />
                    Extended Link
                  </span>
                </div>
                <div className="text-body-secondary">
                  <i className="bi bi-mouse me-1" />
                  Drag node to pin &bull; Double-click to unpin &bull; Hover to highlight neighbors &bull; Click to inspect
                </div>
              </div>
            </div>
          </section>
        )
      )}

      <div ref={tooltipRef} className="d3-tooltip" />
    </div>
  );
};
