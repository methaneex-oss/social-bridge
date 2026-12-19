import React from 'react'
import { Card, Row, Col, Badge } from 'react-bootstrap'

export const Dashboard: React.FC = () => {
  const stats = [
    { label: 'Platforms Supported', value: '5', icon: 'bi-globe' },
    { label: 'AI Providers', value: '20+', icon: 'bi-robot' },
    { label: 'Cost per Month', value: '$0', icon: 'bi-currency-dollar' },
    { label: 'Tokens Stored', value: 'On Device', icon: 'bi-shield-lock' },
    { label: 'Subscriptions', value: 'None', icon: 'bi-infinity' }
  ]

  return (
    <div className="dashboard-container">
      <div className="d-flex justify-content-between align-items-center mb-4">
        <h1 className="text-primary">Overview</h1>
      </div>
      <Row className="mb-4 g-3">
        {stats.map((stat, idx) => (
          <Col key={idx} xs="12" sm="6" md="3">
            <Card className="text-center stat-card border-0 shadow-sm">
              <Card.Body>
                <i className={`bi ${stat.icon} text-success fs-1 mb-3`}></i>
                <h4 className="mb-0">{stat.value}</h4>
                <p className="text-muted small">{stat.label}</p>
              </Card.Body>
            </Card>
          </Col>
        ))}
      </Row>
      <Row className="g-3">
        <Col md="8">
          <Card border-0 shadow-sm>
            <Card.Header className="bg-transparent border-bottom">
              <h5 className="mb-0">Available Platforms</h5>
            </Card.Header>
            <Card.Body>
              <Row className="g-3">
                {[
                  { name: 'YouTube', color: 'text-danger', icon: 'bi-play-circle' },
                  { name: 'Instagram', color: 'text-danger', icon: 'bi-camera' },
                  { name: 'TikTok', color: 'text-danger', icon: 'bi-music-note' },
                  { name: 'X/Twitter', color: 'text-primary', icon: 'bi-chat-right' },
                  { name: 'Facebook', color: 'text-primary', icon: 'bi-facebook' }
                ].map((p, idx) => (
                  <Col key={idx} xs="6" sm="4" md="2" className="text-center">
                    <i className={`bi ${p.icon} ${p.color} fs-3 mb-2`}></i>
                    <p className="mb-0 small text-muted">{p.name}</p>
                  </Col>
                ))}
              </Row>
            </Card.Body>
          </Card>
        </Col>
        <Col md="4">
          <Card border-0 shadow-sm>
            <Card.Header className="bg-transparent border-bottom">
              <h5 className="mb-0">Why Social Bridge?</h5>
            </Card.Header>
            <Card.Body>
              <ul className="list-unstyled">
                <li className="mb-2">
                  <Badge className="bg-success text-white">✓</Badge>
                  <span className="ms-2">Free forever — $0/month</span>
                </li>
                <li className="mb-2">
                  <Badge className="bg-success text-white">✓</Badge>
                  <span className="ms-2">Self-hosted — tokens stay on your device</span>
                </li>
                <li className="mb-2">
                  <Badge className="bg-success text-white">✓</Badge>
                  <span className="ms-2">Official APIs only — no scraping</span>
                </li>
                <li className="mb-2">
                  <Badge className="bg-success text-white">✓</Badge>
                  <span className="ms-2">Claude Code MCP integration</span>
                </li>
              </ul>
            </Card.Body>
          </Card>
        </Col>
      </Row>
    </div>
  )
}

export default Dashboard