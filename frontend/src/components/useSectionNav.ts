import { useEffect, useState } from 'react'

/**
 * Tracks which page sections exist and which one is on screen, for the sidebar.
 * Sections appear as results load, so presence is re-checked whenever the page changes.
 */
export function useSectionNav(ids: string[]) {
  const key = ids.join('|')
  const [present, setPresent] = useState<Set<string>>(new Set())
  const [active, setActive] = useState<string | null>(null)

  useEffect(() => {
    const list = key.split('|')
    const visible = new Map<string, number>()
    let io: IntersectionObserver | null = null

    const pickActive = () => {
      let best: string | null = null
      let bestRatio = 0
      for (const id of list) {
        const r = visible.get(id) ?? 0
        if (r > bestRatio) {
          best = id
          bestRatio = r
        }
      }
      setActive(best)
    }

    const observe = () => {
      io?.disconnect()
      visible.clear()
      io = new IntersectionObserver(
        (entries) => {
          for (const e of entries) visible.set(e.target.id, e.isIntersecting ? e.intersectionRatio : 0)
          pickActive()
        },
        { rootMargin: '-15% 0px -45% 0px', threshold: [0, 0.1, 0.25, 0.5, 0.75, 1] },
      )
      const found = new Set<string>()
      for (const id of list) {
        const el = document.getElementById(id)
        if (el) {
          found.add(id)
          io.observe(el)
        }
      }
      setPresent((prev) => (prev.size === found.size && [...found].every((id) => prev.has(id)) ? prev : found))
    }

    observe()
    let pending = 0
    const mo = new MutationObserver(() => {
      cancelAnimationFrame(pending)
      pending = requestAnimationFrame(observe)
    })
    mo.observe(document.body, { childList: true, subtree: true })
    return () => {
      cancelAnimationFrame(pending)
      mo.disconnect()
      io?.disconnect()
    }
  }, [key])

  const go = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })

  return { present, active, go }
}
