import React from 'react'
import { Card, Row, Col } from 'react-bootstrap'

export const Features: React.FC = () => {
  return (
    <div className="features-container">
      <h2 className="mb-4">Features</h2>
      <Row className="g-3">
        <Col md="4">
          <Card>
            <Card.Header className="bg-primary text-white">📤 Publish</Card.Header>
            <Card.Body>
              <ul className="list-unstyled">
                <li className="mb-2">YouTube videos & Shorts</li>
                <li className="mb-2">Instagram Reels & Posts</li>
                <li className="mb-2">TikTok videos</li>
                <li className="mb-2">X/Twitter posts & threads</li>
                <li className="mb-2">Facebook Pages</li>
              </ul>
            </Card.Body>
          </Card>
        </Col>
        <Col md="4">
          <Card>
            <Card.Header className="bg-info text-white">📊 Analytics</Card.Header>
            <Card.Body>
              <ul className="list-unstyled">
                <li className="mb-2">Post insights & engagement</li>
                <li className="mb-2">Comment monitoring</li>
                <li className="mb-2">Keyword auto-reply</li>
                <li className="mb-2">DM automation</li>
                <li className="mb-2">Follow-gate enforcement</li>
              </ul>
            </Card.Body>
          </Card>
        </Col>
        <Col md="4">
          <Card>
            <Card.Header className="bg-success text-white">🔑 AI Providers</Card.Header>
            <Card.Body>
              <ul className="list-unstyled">
                <li className="mb-2">20+ providers</li>
                <li className="mb-2">Free models auto-selected</li>
                <li className="mb-2">Dynamic model resolution</li>
                <li className="mb-2">User-friendly errors</li>
              </ul>
            </Card.Body>
          </Card>
        </Col>
      </Row>
    </div>
  )
}

export default Features