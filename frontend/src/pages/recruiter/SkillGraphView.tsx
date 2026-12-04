import { useEffect, useMemo, useRef } from 'react'
import CytoscapeComponent from 'react-cytoscapejs'
import type { Core, EdgeSingular, ElementDefinition, StylesheetJson } from 'cytoscape'
import type { GraphNode, SkillGraph } from '../../types/recruiter'

interface Props {
  graph: SkillGraph
  selected: string | null // candidate id
  onSelect: (candidateId: string | null) => void
}

// Ocean mist palette; the graph canvas can't read CSS variables, so colours are listed here.
const COLORS = {
  job: '#1D4E9E',
  candidate: '#2F6FDB',
  requirement: '#14A3A0',
  uncovered: '#D64545',
  extra: '#A5B4C8',
  domain: '#D9922E',
}

const DARK = typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches
const INK = DARK ? '#C7D2DE' : '#334155'
const LINE = DARK ? '#2F3D50' : '#D5DEE9'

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
      color: INK,
      'font-family': 'Manrope, system-ui, sans-serif',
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
  { selector: 'node[?required]', style: { 'border-width': 2, 'border-color': '#0E6E6C' } },
  {
    selector: 'edge',
    style: {
      width: 1.5,
      'line-color': LINE,
      'curve-style': 'bezier',
      'target-arrow-shape': 'none',
      opacity: 0.8,
    },
  },
  { selector: 'edge[relation = "has"]', style: { 'line-color': '#9DBCEF' } },
  { selector: 'edge[relation = "partial"]', style: { 'line-color': '#9DBCEF', 'line-style': 'dashed' } },
  { selector: 'edge[relation = "requires"]', style: { 'line-color': '#8FD6D4' } },
  { selector: 'edge[relation = "in_domain"]', style: { 'line-color': '#F0D2A4', width: 1 } },
  { selector: '.faded', style: { opacity: 0.12 } },
  { selector: 'node.focus', style: { 'border-width': 4, 'border-color': '#9DBCEF' } },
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
      <div className="rc-graph-header rc-card-head">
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
