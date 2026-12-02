import { useEffect, useState } from 'react'

// Shape of the backend's /api/health response
type Health = {
  status: string
  sample_data_available: boolean
}

type ConnectionState =
  | { kind: 'loading' }
  | { kind: 'connected'; health: Health }
  | { kind: 'error'; message: string }

function App() {
  const [connection, setConnection] = useState<ConnectionState>({ kind: 'loading' })

  useEffect(() => {
    fetch('/api/health')
      .then((response) => {
        if (!response.ok) throw new Error(`Backend returned ${response.status}`)
        return response.json() as Promise<Health>
      })
      .then((health) => setConnection({ kind: 'connected', health }))
      .catch((error: Error) => setConnection({ kind: 'error', message: error.message }))
  }, [])

  return (
    <main style={{ fontFamily: 'system-ui, sans-serif', maxWidth: 720, margin: '4rem auto', padding: '0 1rem' }}>
      <h1>FSAE Accumulator Telemetry</h1>
      <p>Battery temperature dashboard for a Formula SAE Electric endurance run.</p>

      {connection.kind === 'loading' && <p>Connecting to the backend...</p>}
      {connection.kind === 'connected' && (
        <p>
          ✅ Backend connected. Sample data:{' '}
          {connection.health.sample_data_available ? 'available' : 'missing'}
        </p>
      )}
      {connection.kind === 'error' && (
        <p>
          ❌ Couldn't reach the backend ({connection.message}). Is it running on port 8000?
        </p>
      )}
    </main>
  )
}

export default App
