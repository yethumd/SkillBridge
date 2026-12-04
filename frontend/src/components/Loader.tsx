import { useEffect, useState } from 'react'
import './components.css'

interface Props {
  message: string
}

/** Spinner, message and a soft skeleton, with elapsed seconds so slow AI calls don't look frozen. */
export default function Loader({ message }: Props) {
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    const started = Date.now()
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [])

  return (
    <div className="sb-loader" role="status" aria-live="polite">
      <div className="sb-loader-head">
        <div className="sb-spinner" aria-hidden="true" />
        <div>
          <div>{message}</div>
          {seconds >= 2 && (
            <div className="sb-hint">
              {seconds}s{seconds >= 45 ? ' · the shared AI model is busy, still working…' : ''}
            </div>
          )}
        </div>
      </div>
      <div className="sb-skeleton" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
    </div>
  )
}
