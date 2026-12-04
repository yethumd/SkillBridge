import { useEffect, useMemo, useRef } from 'react'
import CytoscapeComponent from 'react-cytoscapejs'
import type { Core, EdgeSingular, ElementDefinition, StylesheetJson } from 'cytoscape'
import type { GraphNode, SkillGraph } from '../../types/recruiter'

interface Props {
  graph: SkillGraph
  selected: string | null // candidate id
  onSelect: (candidateId: string | null) => void
}

const COLORS = {
  job: '#111827',
  candidate: '#2563eb',
  requirement: '#ea580c',
  uncovered: '#dc2626',
  extra: '#9ca3af',
  domain: '#16a34a',
}

function kind(n: GraphNode): keyof typeof COLORS {
  if (n.type !== 'skill') return n.type
  if (n.uncovered) return 'uncovered'
  return n.is_requirement ? 'requirement' : 'extra'
}

function size(n: GraphNode): number {
  if (n.type === 'job') return 54
  if (n.type === 'candidate') return 44
  if (n.type === 'domain') return 30
  return 18 + Math.min(n.covered_by, 5) * 6
}

const STYLESHEET: StylesheetJson = [
  {
    selector: 'node',
    style: {
      label: 'data(label)',
      width: 'data(size)',
      height: 'data(size)',
      'background-color': 'data(color)',
      'font-size': 10,
      color: '#374151',
      'text-valign': 'bottom',
      'text-margin-y': 4,
      'text-wrap': 'ellipsis',
      'text-max-width': '90px',
      'transition-property': 'opacity',
      'transition-duration': 150,
    },
  },
  { selector: 'node[type = "job"]', style: { shape: 'round-rectangle', 'font-weight': 'bold', 'font-size': 12 } },
  { selector: 'node[type = "candidate"]', style: { 'font-weight': 'bold', 'font-size': 12 } },
  { selector: 'node[type = "domain"]', style: { shape: 'diamond' } },
  { selector: 'node[?required]', style: { 'border-width': 2, 'border-color': '#7c2d12' } },
  {
    selector: 'edge',
    style: {
      width: 1.5,
      'line-color': '#d1d5db',
      'curve-style': 'bezier',
      'target-arrow-shape': 'none',
      opacity: 0.8,
    },
  },
  { selector: 'edge[relation = "has"]', style: { 'line-color': '#93c5fd' } },
  { selector: 'edge[relation = "partial"]', style: { 'line-color': '#93c5fd', 'line-style': 'dashed' } },
  { selector: 'edge[relation = "requires"]', style: { 'line-color': '#fdba74' } },
  { selector: 'edge[relation = "in_domain"]', style: { 'line-color': '#bbf7d0', width: 1 } },
  { selector: '.faded', style: { opacity: 0.12 } },
  { selector: 'node.focus', style: { 'border-width': 4, 'border-color': '#1d4ed8' } },
  { selector: 'edge.focus', style: { width: 3, opacity: 1 } },
]

// Spread out enough to read labels with ~40 nodes; domains sit close to their skills.
const LAYOUT = {
  name: 'cose',
  animate: false,
  padding: 24,
  nodeRepulsion: () => 60000,
  idealEdgeLength: (edge: EdgeSingular) => (edge.data('relation') === 'in_domain' ? 60 : 120),
  edgeElasticity: () => 80,
  gravity: 0.6,
  nodeOverlap: 40,
  numIter: 2500,
  componentSpacing: 60,
}

const LEGEND: [keyof typeof COLORS, string][] = [
  ['job', 'Job'],
  ['candidate', 'Candidate'],
  ['requirement', 'Requirement'],
  ['uncovered', 'Uncovered requirement'],
  ['extra', 'Extra skill'],
  ['domain', 'Domain'],
]

export default function SkillGraphView({ graph, selected, onSelect }: Props) {
  const cyRef = useRef<Core | null>(null)
  const onSelectRef = useRef(onSelect)
  useEffect(() => {
    onSelectRef.current = onSelect
  }, [onSelect])

  const elements = useMemo<ElementDefinition[]>(
    () => [
      ...graph.nodes.map((n) => ({
        data: { ...n, label: n.type === 'candidate' && n.rank ? `#${n.rank} ${n.label}` : n.label, color: COLORS[kind(n)], size: size(n) },
      })),
      ...graph.edges.map((e) => ({ data: { id: `${e.source}->${e.target}:${e.relation}`, ...e } })),
    ],
    [graph],
  )

  // Highlight the selected candidate's skills (and those skills' domains).
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    cy.elements().removeClass('faded focus')
    if (!selected) return
    const node = cy.getElementById(`cand:${selected}`)
    if (node.empty()) return
    const skills = node.outgoers()
    const keep = node.union(skills).union(skills.nodes().outgoers('edge[relation = "in_domain"]')).union(
      skills.nodes().outgoers('edge[relation = "in_domain"]').targets(),
    )
    cy.elements().not(keep).addClass('faded')
    node.addClass('focus')
    node.connectedEdges().addClass('focus')
  }, [selected, elements])

  const bindEvents = (cy: Core) => {
    if (cyRef.current === cy) return
    cyRef.current = cy
    cy.on('tap', 'node[type = "candidate"]', (evt) => onSelectRef.current(String(evt.target.id()).slice('cand:'.length)))
    cy.on('tap', (evt) => {
      if (evt.target === cy) onSelectRef.current(null)
    })
  }

  return (
    <div className="rc-card">
      <div className="rc-graph-header">
        <h3>Skill knowledge graph</h3>
        <div className="rc-legend">
          {LEGEND.map(([k, label]) => (
            <span key={k}>
              <i style={{ background: COLORS[k] }} />
              {label}
            </span>
          ))}
          <span>
            <i className="rc-legend-dash" />
            Partial match
          </span>
        </div>
      </div>
      <CytoscapeComponent
        elements={elements}
        stylesheet={STYLESHEET}
        layout={LAYOUT}
        cy={bindEvents}
        className="rc-graph"
        minZoom={0.3}
        maxZoom={2.5}
        wheelSensitivity={0.2}
      />
      <p className="rc-footnote muted">
        Click a candidate to highlight their skills; click empty space to reset. Bigger skill nodes are held by more
        candidates.
      </p>
    </div>
  )
}
