import React from 'react'
import { Card, Row, Col, Table } from 'react-bootstrap'

export const Analytics: React.FC = () => {
  const analyticsData = [
    { platform: 'YouTube', posts: 42, views: '1.2M', engagement: '4.2%', growth: '+12%' },
    { platform: 'Instagram', posts: 28, views: '890K', engagement: '5.8%', growth: '+8%' },
    { platform: 'TikTok', posts: 15, views: '2.3M', engagement: '9.1%', growth: '+24%' },
    { platform: 'X/Twitter', posts: 56, views: '450K', engagement: '3.5%', growth: '+3%' },
    { platform: 'Facebook', posts: 12, views: '210K', engagement: '2.1%', growth: '+1%' }
  ]

  return (
    <div className="analytics-container">
      <h2 className="mb-4">Analytics</h2>
      <Card>
        <Card.Header>Performance Overview</Card.Header>
        <Card.Body>
          <Table striped bordered hover size="sm">
            <thead className="table-light">
              <tr>
                <th>Platform</th>
                <th>Posts</th>
                <th>Views</th>
                <th>Engagement</th>
                <th>Growth</th>
              </tr>
            </thead>
            <tbody>
              {analyticsData.map((row, idx) => (
                <tr key={idx}>
                  <td><strong>{row.platform}</strong></td>
                  <td>{row.posts}</td>
                  <td>{row.views}</td>
                  <td>{row.engagement}</td>
                  <td className="text-success">{row.growth}</td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Card.Body>
      </Card>
    </div>
  )
}

export default Analytics