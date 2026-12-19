import React from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import Publish from './pages/Publish'
import Analytics from './pages/Analytics'
import Schedule from './pages/Schedule'
import AI from './pages/AI'
import Setup from './pages/Setup'
import { Container } from 'react-bootstrap'

function App() {
  return (
    <BrowserRouter>
      <Container className="app">
        <nav className="mb-3">
          <nav className="navbar navbar-expand-lg bg-body-tertiary rounded-pill pe-3">
            <a className="navbar-brand" href="#social-bridge">
              Social Bridge
            </a>
            <button className="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav" aria-controls="navbarNav" aria-controls="navbarNav" aria-controls="collapse" aria-expanded="false" aria-label="Toggle navigation">
              <span className="navbar-toggler-icon"></span>
            </button>
            <div className="collapse navbar-collapse" id="navbarNav">
              <ul className="navbar-nav">
                <li className="nav-item">
                  <a className="nav-link active" aria-current="page" href="/">
                    <i className="bi bi-house-door"></i> Overview
                  </a>
                </li>
                <li className="nav-item">
                  <a className="nav-link" href="/features">
                    <i className="bi bi-grid"></i> Features
                  </a>
                </li>
                <li className="nav-item">
                  <a className="nav-link" href="/pricing">
                    <i className="bi bi-currency-exchange"></i> Pricing
                  </a>
                </li>
                <li className="nav-item">
                  <a className="nav-link" href="/setup">
                    <i className="bi bi-gear"></i> Setup
                  </a>
                </li>
                <li className="nav-item">
                  <a className="nav-link" href="/ai">
                    <i className="bi bi-robot"></i> AI Providers
                  </a>
                </li>
              </ul>
            </div>
          </nav>
        </nav>

        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/features" element={<Features />} />
          <Route path="/pricing" element={<Pricing />} />
          <Route path="/setup" element={<Setup />} />
          <Route path="/ai" element={<AI />} />
        </Routes>
      </Container>
    </BrowserRouter>
  )
}

export default App
