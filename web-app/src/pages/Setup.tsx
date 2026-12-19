import React, { useState } from 'react'
import { Card, Form, Button, Row, Col } from 'react-bootstrap'

interface SetupFormProps {
  onAuth: (step: string, credentials: { [key: string]: string }) => void
}

interface Step1Props {
  onAuth: (credentials: { platform: string; token: string }) => void
}

export const Setup: React.FC<SetupFormProps> = ({ onAuth }) => {
  const [step, setStep] = React.useState(1)
  const [step1, setStep1] = React.useState<{ platform: string; token: string }>({ platform: '', token: '' })

  const handleAuth = (platform: string, token: string) => {
    setStep1({ platform, token })
    onAuth(step, { platform, token })
  }

  return (
    <div className="setup-container">
      <h3 className="mb-3">Setup (3 Steps)</h3>

      <Card className="mb-3">
        <Card.Header>Step 1: YouTube OAuth</h3>
        <p className="text-muted small">
          Connect your YouTube channel via Google OAuth
        </p>
        <Button
          type="button"
          className="btn btn-primary w-100"
          onClick={() => handleAuth('youtube', 'token'))
        >
          Connect YouTube OAuth
        </Button>
        <p className="text-muted small mt-2">
          Token saved to: <code>secrets/google_token.json</code>
        </p>
      </Card>

      <Card className="mb-3">
        <Card.Header>Step 2: Instagram OAuth</h3>
        <p className="text-muted small">
          Connect your Instagram Business/Business account via Meta
        </p>
        <Button
          type="button"
          className="btn btn-primary w-100"
          onClick={() => handleAuth('instagram', 'token'))
        >
          Connect Instagram OAuth
        </Button>
        <p className="text-muted small mt-2">
          Token saved to: <code>secrets/meta_token.json</code>
        </p>
      </Card>

      <Card className="mb-3">
        <Card.Header>Step 3: AI Key</h3>
        <p className="text-muted small">
          Add an AI provider API key for caption generation and analytics
        </p>
        <Form.Group controlId="aiKey">
          <Form.Control
            type="text"
            placeholder="sk-... or openrouter key"
            className="mb-2"
            onChange={(e) => setStep1(prev => ({ ...prev, token: e.target.value }))}
          />
          <Button
            type="button"
            className="btn btn-outline-primary w-100 mt-2"
            onClick={() => onAuth('ai', form.token))
          >
            Save AI Key
          </Button>
        </Form.Group>
      </Card>
    </div>
  )
}

export default Setup