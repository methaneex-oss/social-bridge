import React from 'react'
import { Card, Row, Col, Badge } from 'react-bootstrap'

const providers = [
  { name: 'OpenRouter', base: 'openrouter.ai/api/v1', free: 'many' },
  { name: 'Groq', base: 'api.groq.com/openai/v1', free: 'llama-3.1-8b-instant' },
  { name: 'Ollama', base: 'localhost:11434/v1', free: 'llama3.1:8b' },
  { name: 'OpenAI', base: 'api.openai.com/v1', free: 'gpt-3.5-turbo' },
  { name: 'Anthropic', base: 'api.anthropic.com', free: 'claude-3-haiku' },
  { name: 'Google Gemini', base: 'generativelanguage.googleapis.com/v1beta', free: 'gemini-1.5-flash' },
  { name: 'DeepSeek', base: 'api.deepseek.com/v1', free: 'deepseek-chat' },
  { name: 'Mistral', base: 'api.mistral.ai/v1', free: 'mistral-tiny' },
  { name: 'Cohere', base: 'api.cohere.ai/v1', free: 'command-light' },
  { name: 'Perplexity', base: 'api.perplexity.ai', free: 'sonar-small-chat' }
]

export const AI: React.FC = () => {
  return (
    <div className="ai-container">
      <h2 className="mb-4">AI Providers</h2>
      <Card>
        <Card.Header>20+ AI Providers</Card.Header>
        <Card.Body>
          <Row className="g-3">
            {providers.map((p, idx) => (
              <Col key={idx} xs="6" sm="4" md="3" lg="2">
                <div className="text-center mb-3">
                  <Badge className="badge-primary p-2">{p.name}</Badge>
                  <p className="small text-muted mt-2">{p.free}</p>
                </div>
              </Col>
            ))}
          </Row>
          <div className="alert alert-info mt-3">
            <i className="bi bi-info-circle me-2"></i>
            Free models auto-load when API key is connected.
          </div>
        </Card.Body>
      </Card>
    </div>
  )
}

export default AI