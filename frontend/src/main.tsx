/** React entry point for the Telegram Mini App. */
import { Component, StrictMode, type ErrorInfo, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { Mascot } from './components/Mascot'

class AppErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean }> {
  state = { hasError: false }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Frontend rendering failed', error, errorInfo.componentStack)
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="boot-screen error-screen" role="alert">
          <div className="error-mascot"><Mascot variant="error" /></div>
          <p className="error-title">Что-то пошло не так</p>
          <p className="error-copy">Перезагрузи Mini App. Твои данные на сервере не изменятся.</p>
          <button className="button button-dark" onClick={() => window.location.reload()}>Перезагрузить</button>
        </main>
      )
    }
    return this.props.children
  }
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AppErrorBoundary>
      <App />
    </AppErrorBoundary>
  </StrictMode>,
)
