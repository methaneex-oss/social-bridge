import React, { useState } from 'react'
import { Card, Form, Button, Row, Col } from 'react-bootstrap'

interface PublishFormProps {
  onPublish: (formData: PublishFormValues) => void
}

interface PublishFormValues {
  platform: string
  title: string
  description: string
  caption: string
  hashtags: string
  scheduledFor: string | null
}

export const Publish: React.FC<PublishFormProps> = ({ onPublish }) => {
  const [form, setForm] = React.useState<PublishFormValues>({
    platform: 'youtube',
    title: '',
    description: '',
    caption: '',
    hashtags: '',
    scheduledFor: null
  })

  const handleChange = (e: React.ChangeEvent) => {
    const { name, value } = e.target
    setForm(prev => ({ ...prev, [name]: value }))
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onPublish(form)
  }

  return (
    <Card className="p-4">
      <Card.Header>
        <h5 className="mb-0">Publish Content</h5>
      </Card.Header>
      <Form onSubmit={handleSubmit}>
        <Form.Group controlId="formPlatform" className="mb-3">
          <Form.Select
            name="platform"
            value={form.platform}
            onChange={handleChange}
            className="mb-2"
          >
            <option value="youtube">YouTube</option>
            <option value="instagram">Instagram</option>
            <option value="tiktok">TikTok</option>
            <option value="x">X/Twitter</option>
            <option value="facebook">Facebook</option>
          </Form.Select>
          <label className="form-label">Platform</label>
        </Form.Group>

        <Form.Group controlId="formTitle" className="mb-3">
          <Form.Control
            name="title"
            type="text"
            placeholder="Video title"
            value={form.title}
            onChange={handleChange}
            className="mb-2"
          />
          <label className="form-label">Title</label>
        </Form.Group>

        <Form.Group controlId="formDescription" className="mb-3">
          <Form.Control
            name="description"
            placeholder="Description..."
            value={form.description}
            onChange={handleChange}
            className="mb-2"
          />
          <label className="form-label">Description</label>
        </Form.Group>

        <Form.Group controlId="formCaption" className="mb-3">
          <Form.Control
            name="caption"
            placeholder="Caption..."
            value={form.caption}
            onChange={handleChange}
            className="mb-2"
          />
          <label className="form-label">Caption (for Instagram/TikTok)</label>
        </Form.Group>

        <Form.Group controlId="formHashtags" className="mb-3">
          <Form.Control
            name="hashtags"
            placeholder="#hashtags"
            value={form.hashtags}
            onChange={handleChange}
            className="mb-2"
          />
          <label className="form-label">Hashtags</label>
        </Form.Group>

        <Form.Group controlId="formScheduled">
          <Form.Check
            type="checkbox"
            name="scheduled"
            checked={form.scheduledFor}
            onChange={(e) => setForm(prev => ({ ...form, scheduledFor: e.target.checked }))}
          />
          <label className="form-label">
            Schedule post
          </label>
        </Form.Group>

        <Button type="submit" className="w-100 mb-3 mb-2" styleName="primary">
          Publish
        </Button>
      </Form>
    </Card>
  )
}

export default Publish