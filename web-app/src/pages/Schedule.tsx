import React from 'react'
import { Card, Row, Col, Badge } from 'react-bootstrap'

export const Schedule: React.FC = () => {
  const scheduledPosts = [
    { id: 1, platform: 'YouTube', title: 'Weekly Update', time: '2026-12-19 13:30 UTC', status: 'Scheduled' },
    { id: 2, platform: 'Instagram', title: 'Daily Tip', time: '2026-12-19 16:30 UTC', status: 'Scheduled' },
    { id: 3, platform: 'TikTok', title: 'Quick Fix', time: '2026-12-20 13:30 UTC', status: 'Pending' },
  ]

  return (
    <div className="schedule-container">
      <h2 className="mb-4">Scheduling</h2>
      <Card>
        <Card.Header>Scheduled Posts</Card.Header>
        <Card.Body>
          <table className="table table-striped table-sm">
            <thead className="table-light">
              <tr>
                <th>Platform</th>
                <th>Title</th>
                <th>Scheduled For</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {scheduledPosts.map((post, idx) => (
                <tr key={idx}>
                  <td>{post.platform}</td>
                  <td>{post.title}</td>
                  <td>{post.time}</td>
                  <td>
                    <Badge className={`bg-${post.status === 'Scheduled' ? 'success' : 'warning'}`}>
                      {post.status}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card.Body>
      </Card>
    </div>
  )
}

export default Schedule