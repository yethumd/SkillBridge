import { useId, useRef, useState, type DragEvent } from 'react'
import { errorMessage, parseFile } from '../api/client'
import { ACCEPT_ATTR, checkFile } from './helpers'
import { IconFile, IconUpload } from './icons'
import './components.css'

interface Props {
  label: string
  value: string
  onChange(text: string): void
  placeholder?: string
}

type Mode = 'upload' | 'paste'

/** One document (CV or JD): upload a PDF/DOCX/TXT file or paste the text. */
export default function DocumentInput({ label, value, onChange, placeholder }: Props) {
  const [mode, setMode] = useState<Mode>('upload')
  // The file name only describes the text while the text is still what the file produced.
  const [file, setFile] = useState<{ name: string; text: string } | null>(null)
  const fileName = file && file.text === value ? file.name : null
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const textId = useId()

  async function handleFile(file: File | undefined) {
    if (!file || busy) return
    setError(null)
    const problem = checkFile(file)
    if (problem) {
      setError(problem)
      return
    }
    setBusy(true)
    try {
      const res = await parseFile(file)
      onChange(res.data.text)
      setFile({ name: res.data.filename, text: res.data.text })
      setMode('paste') // show the extracted text so it can be checked or edited
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setDragging(false)
    void handleFile(e.dataTransfer.files?.[0])
  }

  return (
    <div className="sb-field">
      <div className="sb-field-header">
        <label className="sb-label" htmlFor={mode === 'paste' ? textId : undefined}>
          {label}
        </label>
        <div className="sb-tabs" role="tablist" aria-label={`${label} input`}>
          <button type="button" role="tab" aria-selected={mode === 'upload'} className={mode === 'upload' ? 'active' : ''} onClick={() => setMode('upload')}>
            Upload file
          </button>
          <button type="button" role="tab" aria-selected={mode === 'paste'} className={mode === 'paste' ? 'active' : ''} onClick={() => setMode('paste')}>
            Paste text
          </button>
        </div>
      </div>

      {mode === 'upload' ? (
        <div
          className={`sb-dropzone${dragging ? ' dragging' : ''}${busy ? ' disabled' : ''}`}
          role="button"
          tabIndex={0}
          aria-disabled={busy}
          onClick={() => !busy && inputRef.current?.click()}
          onKeyDown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !busy) {
              e.preventDefault()
              inputRef.current?.click()
            }
          }}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          {busy ? (
            'Reading file…'
          ) : (
            <>
              <span className="sb-dropzone-icon">
                <IconUpload />
              </span>
              <span>
                Drag a file here or <strong>choose a file</strong>
              </span>
              <div className="sb-hint">PDF, DOCX or TXT, up to 5 MB</div>
            </>
          )}
          <input ref={inputRef} type="file" accept={ACCEPT_ATTR} hidden onChange={(e) => void handleFile(e.target.files?.[0])} />
        </div>
      ) : (
        <textarea
          id={textId}
          className="sb-textarea"
          value={value}
          placeholder={placeholder ?? `Paste the ${label.toLowerCase()} here`}
          onChange={(e) => onChange(e.target.value)}
        />
      )}

      {(fileName || value) && !error && (
        <div className="sb-file-info">
          {fileName && (
            <span>
              <IconFile size={14} />
              {fileName}
            </span>
          )}
          <span className="sb-hint">{value.length.toLocaleString()} characters</span>
          {value && (
            <button
              type="button"
              className="sb-link-btn"
              onClick={() => {
                onChange('')
                setFile(null)
              }}
            >
              Clear
            </button>
          )}
        </div>
      )}
      {error && (
        <div className="sb-error-text" role="alert">
          {error}
        </div>
      )}
    </div>
  )
}
