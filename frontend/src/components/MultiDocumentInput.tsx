import { useRef, useState, type DragEvent } from 'react'
import { errorMessage, parseFile } from '../api/client'
import { ACCEPT_ATTR, checkFile, displayNameFromFile, uid } from './helpers'
import { IconUpload } from './icons'
import './components.css'

export interface DocItem {
  id: string
  name: string
  text: string
}

interface Props {
  label: string
  items: DocItem[]
  onChange(items: DocItem[]): void
  max?: number
}

interface Upload {
  id: string
  name: string
  error: string | null // null while parsing
}

const PARALLEL_UPLOADS = 2

/** Several documents (e.g. CVs): multi-file upload parsed 2 at a time, plus pasted text. */
export default function MultiDocumentInput({ label, items, onChange, max = 5 }: Props) {
  const [uploads, setUploads] = useState<Upload[]>([])
  const [dragging, setDragging] = useState(false)
  const [pasting, setPasting] = useState(false)
  const [pasteName, setPasteName] = useState('')
  const [pasteText, setPasteText] = useState('')
  const [notice, setNotice] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  // Parses finish at different times; always add to the latest list, not a stale copy.
  const itemsRef = useRef(items)
  itemsRef.current = items
  const push = (item: DocItem) => {
    const next = [...itemsRef.current, item]
    itemsRef.current = next
    onChange(next)
  }

  const inFlight = uploads.filter((u) => u.error === null).length
  const room = max - items.length - inFlight

  async function addFiles(fileList: FileList | null) {
    if (!fileList?.length) return
    setNotice(null)
    const files = Array.from(fileList)
    const accepted = files.slice(0, Math.max(room, 0))
    if (files.length > accepted.length) setNotice(`You can add up to ${max} documents; ${files.length - accepted.length} file(s) were skipped.`)

    const queue = accepted.map((file) => ({ file, id: uid() }))
    setUploads((prev) => [...prev, ...queue.map(({ file, id }) => ({ id, name: file.name, error: checkFile(file) }))])

    const work = queue.filter(({ file }) => checkFile(file) === null)
    const worker = async () => {
      for (let job = work.shift(); job; job = work.shift()) {
        const { file, id } = job
        try {
          const res = await parseFile(file)
          push({ id, name: displayNameFromFile(res.data.filename), text: res.data.text })
          setUploads((prev) => prev.filter((u) => u.id !== id))
        } catch (err) {
          setUploads((prev) => prev.map((u) => (u.id === id ? { ...u, error: errorMessage(err) } : u)))
        }
      }
    }
    await Promise.all(Array.from({ length: PARALLEL_UPLOADS }, worker))
    if (inputRef.current) inputRef.current.value = ''
  }

  function addPasted() {
    const text = pasteText.trim()
    if (!text) return
    push({ id: uid(), name: pasteName.trim() || `Pasted CV ${items.length + 1}`, text })
    setPasteName('')
    setPasteText('')
    setPasting(false)
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setDragging(false)
    void addFiles(e.dataTransfer.files)
  }

  const full = room <= 0

  return (
    <div className="sb-field">
      <div className="sb-field-header">
        <span className="sb-label">{label}</span>
        <span className="sb-hint">
          {items.length} / {max}
        </span>
      </div>

      <div
        className={`sb-dropzone${dragging ? ' dragging' : ''}${full ? ' disabled' : ''}`}
        role="button"
        tabIndex={0}
        aria-disabled={full}
        onClick={() => !full && inputRef.current?.click()}
        onKeyDown={(e) => {
          if ((e.key === 'Enter' || e.key === ' ') && !full) {
            e.preventDefault()
            inputRef.current?.click()
          }
        }}
        onDragOver={(e) => {
          e.preventDefault()
          if (!full) setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => (full ? e.preventDefault() : onDrop(e))}
      >
        {full ? (
          `Maximum of ${max} documents reached`
        ) : (
          <>
            <span className="sb-dropzone-icon">
              <IconUpload />
            </span>
            <span>
              Drag several files here or <strong>choose files</strong>
            </span>
            <div className="sb-hint">PDF, DOCX or TXT, up to 5 MB each</div>
          </>
        )}
        <input ref={inputRef} type="file" accept={ACCEPT_ATTR} multiple hidden onChange={(e) => void addFiles(e.target.files)} />
      </div>

      {notice && <div className="sb-hint">{notice}</div>}

      {(items.length > 0 || uploads.length > 0) && (
        <ul className="sb-doc-list">
          {items.map((item) => (
            <li key={item.id} className="sb-doc-item">
              <span className="sb-doc-name" title={item.name}>
                {item.name}
              </span>
              <span className="sb-hint">{item.text.length.toLocaleString()} chars</span>
              <button type="button" className="sb-link-btn" onClick={() => onChange(items.filter((i) => i.id !== item.id))} aria-label={`Remove ${item.name}`}>
                Remove
              </button>
            </li>
          ))}
          {uploads.map((u) => (
            <li key={u.id} className={`sb-doc-item ${u.error ? 'failed' : 'pending'}`}>
              <span className="sb-doc-name" title={u.name}>
                {u.name}
              </span>
              {u.error ? (
                <>
                  <span className="sb-error-text">{u.error}</span>
                  <button type="button" className="sb-link-btn" onClick={() => setUploads((prev) => prev.filter((x) => x.id !== u.id))}>
                    Dismiss
                  </button>
                </>
              ) : (
                <span className="sb-hint">Reading…</span>
              )}
            </li>
          ))}
        </ul>
      )}

      {pasting ? (
        <div className="sb-paste-box">
          <input className="sb-input" placeholder="Candidate name (optional)" value={pasteName} onChange={(e) => setPasteName(e.target.value)} />
          <textarea className="sb-textarea" placeholder="Paste the CV text here" value={pasteText} onChange={(e) => setPasteText(e.target.value)} />
          <div className="sb-row">
            <button type="button" className="sb-btn sb-btn-primary" onClick={addPasted} disabled={!pasteText.trim()}>
              Add CV
            </button>
            <button type="button" className="sb-btn" onClick={() => setPasting(false)}>
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <div>
          <button type="button" className="sb-btn" onClick={() => setPasting(true)} disabled={full}>
            + Add pasted CV
          </button>
        </div>
      )}
    </div>
  )
}
